from sqlalchemy.orm import Session

from app.models import Product
from app.repositories import product_repository
from app.utils.product_matching import rank_products


def to_dict(product: Product, exact: bool = True) -> dict:
    """Plain dict, safe to hand to worker threads (no ORM objects)."""
    return {
        "id": product.id,
        "name": product.name,
        "price": float(product.price),
        "category": product.category,
        "exact": exact,
    }


def resolve_products(db: Session, text: str) -> list[dict]:
    catalog = [to_dict(p) for p in product_repository.list_active(db)]
    return rank_products(catalog, text)