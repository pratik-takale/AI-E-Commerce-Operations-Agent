
from sqlalchemy.orm import Session

from app.models import Product
from app.repositories import product_repository
from app.utils.product_matching import rank_products
from app.utils.brand_guard import find_requested_brand


def to_dict(product: Product, exact: bool = True) -> dict:
    """Plain dict safe to pass between agent threads."""

    return {
        "id": product.id,
        "name": product.name,
        "price": float(product.price),
        "category": product.category,
        "brand": product.brand,
        "exact": exact,
    }


def resolve_products(db: Session, text: str) -> list[dict]:

    products = product_repository.list_active(db)

    catalog = [
        to_dict(product)
        for product in products
    ]

    brands = list({
        product["brand"]
        for product in catalog
        if product["brand"]
    })

    requested_brand = find_requested_brand(
        text,
        brands,
    )

    # Never substitute a different brand.
    if requested_brand:

        catalog = [
            product
            for product in catalog
            if (
                product.get("brand") or ""
            ).casefold() == requested_brand.casefold()
        ]

        if not catalog:
            return []

    return rank_products(catalog, text)
