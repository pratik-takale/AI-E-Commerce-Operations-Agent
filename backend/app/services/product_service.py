import math

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Product
from app.repositories import product_repository
from app.schemas.product import (
    FacetItem, FacetsOut, ProductCreate, ProductListOut, ProductOut, ProductUpdate,
)
from app.services.inventory_service import check_inventory
from app.config import settings
from app.services import cache_service, product_index_service


def to_out(product: Product) -> ProductOut:
    quantity = product.inventory.quantity if product.inventory else 0
    price = float(product.price)
    mrp = float(product.mrp) if product.mrp is not None else None
    discount = round((mrp - price) / mrp * 100) if mrp and mrp > price else 0

    return ProductOut(
        id=product.id,
        name=product.name,
        description=product.description,
        price=price,
        category=product.category,
        is_active=product.is_active,
        is_demo=product.is_demo,
        quantity=quantity,
        stock_status=check_inventory(quantity),
        brand=product.brand,
        subcategory=product.subcategory,
        image_url=product.image_url,
        mrp=mrp,
        discount_percent=discount,
        rating=float(product.rating) if product.rating is not None else None,
        rating_count=product.rating_count or 0,
        warranty_months=product.warranty_months,
        specs=product.specs or {},
        highlights=product.highlights or [],
    )


def list_products(
    db: Session, category, q, min_price, max_price, in_stock, page, page_size,
    *, brand=None, subcategory=None, min_rating=None, sort="relevance",
) -> ProductListOut:
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(
            status_code=400,
            detail="min_price cannot be greater than max_price"
        )

    items, total = product_repository.list_products(
        db, category, q, min_price, max_price, in_stock, page, page_size,
        brand=brand, subcategory=subcategory, min_rating=min_rating, sort=sort,
    )

    return ProductListOut(
        items=[to_out(p) for p in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=math.ceil(total / page_size) if total else 0,
    )


def get_product(db: Session, product_id: int) -> ProductOut:
    key = cache_service.product_key(product_id)

    # 1) Try the cache first
    cached = cache_service.get_value(key)

    if cached:
        try:
            return ProductOut.model_validate_json(cached)
        except ValueError:
            pass  # corrupted cache entry: ignore it and read from the database

    # 2) Cache miss: read from the database and store the result
    product = product_repository.get_by_id(db, product_id)

    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    result = to_out(product)

    cache_service.set_value(
        key,
        result.model_dump_json(),
        settings.PRODUCT_CACHE_TTL_SECONDS
    )

    return result


def create_product(db: Session, body: ProductCreate) -> ProductOut:
    data = body.model_dump(exclude={"initial_stock", "reorder_level"})

    product = product_repository.create(
        db, data, body.initial_stock, body.reorder_level
    )

    product_index_service.index_product_safely(db, product.id)

    return to_out(product)

# These can never be cleared. Optional fields (brand, image_url, mrp...) are cleared by sending null.
REQUIRED_FIELDS = ("name", "description", "price", "category", "specs", "highlights")


def update_product(db: Session, product_id: int, body: ProductUpdate) -> ProductOut:
    data = body.model_dump(exclude_unset=True)       # only the fields the client sent
    for key in REQUIRED_FIELDS:
        if key in data and data[key] is None:
            del data[key]
    if not data:
        raise HTTPException(status_code=400, detail="Send at least one field to update")

    product = product_repository.get_by_id(db, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    # MRP must not be lower than the selling price (checked with the values after this update)
    new_price = float(data.get("price", product.price))
    if "mrp" in data:
        new_mrp = data["mrp"]
    else:
        new_mrp = float(product.mrp) if product.mrp is not None else None
    if new_mrp is not None and new_mrp < new_price:
        raise HTTPException(
            status_code=400,
            detail={"code": "MRP_BELOW_PRICE", "message": "MRP cannot be lower than the selling price"},
        )

    updated = product_repository.update(db, product, data)
    cache_service.invalidate_products([product_id])
    product_index_service.index_product_safely(db, product_id)   # refresh the search embedding
    return to_out(updated)

def delete_product(db: Session, product_id: int) -> None:
    product = product_repository.get_by_id(db, product_id)

    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    product_repository.soft_delete(db, product)
    cache_service.invalidate_products([product_id])


def get_facets(db: Session, category: str | None) -> FacetsOut:
    data = product_repository.facets(db, category)

    return FacetsOut(
        categories=[FacetItem(name=n, count=c) for n, c in data["categories"]],
        brands=[FacetItem(name=n, count=c) for n, c in data["brands"]],
        subcategories=[FacetItem(name=n, count=c) for n, c in data["subcategories"]],
        price_min=float(data["low"]) if data["low"] is not None else None,
        price_max=float(data["high"]) if data["high"] is not None else None,
    )


def related_products(
    db: Session, product_id: int, limit: int = 8
) -> list[ProductOut]:
    product = product_repository.get_by_id(db, product_id)

    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    return [
        to_out(p)
        for p in product_repository.related(db, product, limit)
    ]