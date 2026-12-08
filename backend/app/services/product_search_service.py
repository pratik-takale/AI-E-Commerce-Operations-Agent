"""Search products by meaning."""
from sqlalchemy.orm import Session

from app.config import settings
from app.repositories import product_embedding_repository
from app.schemas.product import ProductHit
from app.services import embedding_service, product_service


def semantic_search(
    db: Session, query: str, top_k: int = 5, *, category: str | None = None, brand: str | None = None,
    min_price: float | None = None, max_price: float | None = None, in_stock: bool = False,
    threshold: float | None = None,
) -> list[ProductHit] | None:
    """Returns hits (best first). Returns None when no product has been indexed yet,
    so callers can fall back to the normal list. Raises EmbeddingError if the query cannot be embedded."""
    query = " ".join(query.split())[:300]
    model_id = embedding_service.current_model_id()
    if not query or product_embedding_repository.count(db, model_id) == 0:
        return None

    minimum = settings.PRODUCT_SEMANTIC_MIN_SIMILARITY if threshold is None else threshold
    vector = embedding_service.embed_texts([query])[0]
    rows = product_embedding_repository.search(
        db, vector, model_id, top_k, category, brand, min_price, max_price, in_stock
    )
    hits = []
    for product, distance in rows:
        similarity = round(1.0 - float(distance), 4)
        if similarity >= minimum:
            hits.append(ProductHit(**product_service.to_out(product).model_dump(), similarity=similarity))
    return hits