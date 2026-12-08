from typing import Literal

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.database import get_db
from app.schemas.product import (
    FacetsOut, ProductCreate, ProductListOut, ProductOut, ProductUpdate,
)
from app.services import product_service
from app.api.deps import rate_limit_ip
from app.schemas.product import ProductHit
from app.services import product_search_service
from app.services.embedding_service import EmbeddingError
from app.utils.errors import fail
router = APIRouter()


@router.get("", response_model=ProductListOut, summary="Get all products")
def get_products(
    category: str | None = Query(None, description="Example: Smartphones"),
    subcategory: str | None = Query(None),
    brand: str | None = Query(None),
    q: str | None = Query(None, min_length=2, description="Search name, description, brand"),
    min_price: float | None = Query(None, ge=0),
    max_price: float | None = Query(None, ge=0),
    min_rating: float | None = Query(None, ge=0, le=5),
    in_stock: bool = Query(False, description="If true, return only products in stock"),
    sort: Literal["relevance", "price_asc", "price_desc", "rating", "discount", "newest"] = Query("relevance"),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return product_service.list_products(
        db, category, q, min_price, max_price, in_stock, page, page_size,
        brand=brand, subcategory=subcategory, min_rating=min_rating, sort=sort,
    )
@router.get(
    "/semantic-search",
    response_model=list[ProductHit],
    summary="Search products by meaning",
    dependencies=[Depends(rate_limit_ip("semantic", 30))],
)
def semantic_search(
    q: str = Query(min_length=3, max_length=200, description="Example: good laptop for gaming"),
    category: str | None = Query(None),
    brand: str | None = Query(None),
    min_price: float | None = Query(None, ge=0),
    max_price: float | None = Query(None, ge=0),
    in_stock: bool = Query(False),
    limit: int = Query(8, ge=1, le=20),
    min_similarity: float | None = Query(None, ge=0, le=1, description="0 shows every score (for tuning)"),
    db: Session = Depends(get_db),
):
    try:
        hits = product_search_service.semantic_search(
            db, q, limit, category=category, brand=brand, min_price=min_price,
            max_price=max_price, in_stock=in_stock, threshold=min_similarity,
        )
    except EmbeddingError:
        fail(503, "EMBEDDING_UNAVAILABLE", "The embedding service is not available")
    if hits is None:
        fail(409, "INDEX_EMPTY", "Products are not indexed yet. Run scripts/index_products.py")
    return hits

@router.get("/facets", response_model=FacetsOut, summary="Filter options and counts")
def get_facets(category: str | None = Query(None), db: Session = Depends(get_db)):
    return product_service.get_facets(db, category)


@router.get("/{product_id}", response_model=ProductOut, summary="Product details")
def get_product(product_id: int, db: Session = Depends(get_db)):
    return product_service.get_product(db, product_id)


@router.get("/{product_id}/related", response_model=list[ProductOut], summary="Related products")
def get_related(product_id: int, db: Session = Depends(get_db)):
    return product_service.related_products(db, product_id)


# Endpoints below change data: admin only

@router.post("", response_model=ProductOut, status_code=status.HTTP_201_CREATED,
             summary="Add product (admin)", dependencies=[Depends(require_admin)])
def create_product(body: ProductCreate, db: Session = Depends(get_db)):
    return product_service.create_product(db, body)


@router.put("/{product_id}", response_model=ProductOut, summary="Update product (admin)",
            dependencies=[Depends(require_admin)])
def update_product(product_id: int, body: ProductUpdate, db: Session = Depends(get_db)):
    return product_service.update_product(db, product_id, body)


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT,
               summary="Delete product, soft delete (admin)", dependencies=[Depends(require_admin)])
def delete_product(product_id: int, db: Session = Depends(get_db)):
    product_service.delete_product(db, product_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)