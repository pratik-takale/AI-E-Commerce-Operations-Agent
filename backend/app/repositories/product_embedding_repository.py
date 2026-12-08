from sqlalchemy import func
from sqlalchemy.orm import Session, selectinload

from app.models import Inventory, Product, ProductEmbedding


def count(db: Session, model_id: str) -> int:
    return db.query(func.count(ProductEmbedding.product_id)).filter(
        ProductEmbedding.embedding_model == model_id
    ).scalar() or 0


def search(
    db: Session, vector: list[float], model_id: str, top_k: int, category: str | None,
    brand: str | None, min_price: float | None, max_price: float | None, in_stock: bool,
):
    """Nearest active products by cosine distance (0 = identical)."""
    distance = ProductEmbedding.embedding.cosine_distance(vector).label("distance")
    query = (
        db.query(Product, distance)
        .join(ProductEmbedding, ProductEmbedding.product_id == Product.id)
        .options(selectinload(Product.inventory))
        .filter(Product.is_active.is_(True), ProductEmbedding.embedding_model == model_id)
    )
    if category:
        query = query.filter(func.lower(Product.category) == category.lower())
    if brand:
        query = query.filter(func.lower(Product.brand) == brand.lower())
    if min_price is not None:
        query = query.filter(Product.price >= min_price)
    if max_price is not None:
        query = query.filter(Product.price <= max_price)
    if in_stock:
        query = query.join(Inventory, Inventory.product_id == Product.id).filter(Inventory.quantity > 0)
    return query.order_by(distance).limit(top_k).all()