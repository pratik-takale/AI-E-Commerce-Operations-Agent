"""Create and refresh product embeddings."""
import hashlib
import logging

from sqlalchemy.orm import Session

from app.models import Product, ProductEmbedding
from app.services import embedding_service
from app.utils.product_text import product_text

logger = logging.getLogger(__name__)
BATCH = 64


def index_products(db: Session, product_ids: list[int] | None = None, force: bool = False) -> dict:
    """Embed active products that are new or changed. Raises EmbeddingError on failure."""
    model_id = embedding_service.current_model_id()
    query = db.query(Product).filter(Product.is_active.is_(True))
    if product_ids is not None:
        query = query.filter(Product.id.in_(product_ids))
    products = query.order_by(Product.id).all()
    if not products:
        return {"active_products": 0, "indexed": 0, "skipped": 0}

    existing = {
        row.product_id: row
        for row in db.query(ProductEmbedding).filter(
            ProductEmbedding.product_id.in_([p.id for p in products])
        )
    }
    todo = []
    for product in products:
        text = product_text(product)
        digest = hashlib.sha256(f"{model_id}|{text}".encode()).hexdigest()
        row = existing.get(product.id)
        if force or row is None or row.text_hash != digest:
            todo.append((product, text, digest, row))

    try:
        for start in range(0, len(todo), BATCH):
            batch = todo[start:start + BATCH]
            vectors = embedding_service.embed_texts([text for _, text, _, _ in batch])
            for (product, _, digest, row), vector in zip(batch, vectors):
                if row is not None:
                    row.embedding, row.embedding_model, row.text_hash = vector, model_id, digest
                else:
                    db.add(ProductEmbedding(
                        product_id=product.id, embedding=vector, embedding_model=model_id, text_hash=digest
                    ))
            db.commit()   # one commit per batch: a failure keeps earlier batches
    except Exception:
        db.rollback()
        raise
    return {"active_products": len(products), "indexed": len(todo), "skipped": len(products) - len(todo)}


def index_product_safely(db: Session, product_id: int) -> None:
    """Used after an admin saves a product. Search quality must never block saving."""
    try:
        index_products(db, [product_id])
    except Exception:
        db.rollback()
        logger.exception("Could not index product %s", product_id)