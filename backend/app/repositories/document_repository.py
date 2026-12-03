from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Document


def find_by_hash(db: Session, file_hash: str) -> Document | None:
    return db.query(Document).filter(Document.file_hash == file_hash).first()


def list_documents(db: Session):
    """One row per uploaded document, with its chunk counts."""
    return (
        db.query(
            Document.doc_id,
            func.min(Document.title),
            func.min(Document.filename),
            func.min(Document.source),
            func.count(Document.id),
            func.count(Document.embedding),     # counts only rows that have an embedding
            func.min(Document.embedding_model),
            func.min(Document.created_at),
        )
        .group_by(Document.doc_id)
        .order_by(func.min(Document.created_at).desc())
        .all()
    )


def delete_by_doc_id(db: Session, doc_id: str) -> int:
    count = db.query(Document).filter(Document.doc_id == doc_id).delete(synchronize_session=False)
    db.commit()
    return count


def search_similar(
    db: Session, query_vector: list[float], model_id: str, top_k: int, source: str | None
):
    """Nearest chunks by cosine distance (0 = identical). Only vectors from the same model."""
    distance = Document.embedding.cosine_distance(query_vector).label("distance")
    query = db.query(Document, distance).filter(
        Document.embedding.isnot(None), Document.embedding_model == model_id
    )
    if source:
        query = query.filter(Document.source == source)
    return query.order_by(distance).limit(top_k).all()