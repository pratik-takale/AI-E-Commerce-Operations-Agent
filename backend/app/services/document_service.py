import hashlib
import logging
import os
import uuid

from sqlalchemy.orm import Session

from app.config import settings
from app.models import Document
from app.repositories import document_repository
from app.schemas.rag import DocumentListOut, DocumentOut, UploadResult
from app.services import document_parser, embedding_service
from app.services.embedding_service import EmbeddingError
from app.utils.errors import fail
from app.utils.text_chunking import chunk_text

logger = logging.getLogger(__name__)


def _default_title(filename: str) -> str:
    stem = os.path.splitext(filename)[0]
    return stem.replace("_", " ").replace("-", " ").strip().title() or "Untitled"


def ingest(
    db: Session, filename: str, data: bytes, title: str | None, source: str, user_id: int
) -> UploadResult:
    """Upload pipeline: validate -> extract -> clean -> chunk -> embed -> store."""
    safe_name = os.path.basename(filename)[:255] or "upload"

    # 1) Duplicate check (same file bytes)
    file_hash = hashlib.sha256(data).hexdigest()
    existing = document_repository.find_by_hash(db, file_hash)
    if existing:
        fail(409, "DUPLICATE_DOCUMENT", f"This file was already uploaded as '{existing.title}'",
             doc_id=existing.doc_id)

    # 2) Extract and clean text, then chunk each page separately (keeps page numbers exact)
    pages = document_parser.extract_pages(safe_name, data)
    pieces: list[tuple[int | None, str]] = []
    for page_number, text in pages:
        for chunk in chunk_text(text, settings.RAG_CHUNK_CHARS, settings.RAG_CHUNK_OVERLAP):
            pieces.append((page_number, chunk))
    if len(pieces) > settings.MAX_CHUNKS_PER_DOCUMENT:
        fail(413, "DOCUMENT_TOO_LARGE",
             f"This document makes {len(pieces)} chunks; the limit is {settings.MAX_CHUNKS_PER_DOCUMENT}")

    # 3) Embed outside the database transaction (it can be slow)
    try:
        vectors = embedding_service.embed_texts([text for _, text in pieces])
    except EmbeddingError:
        logger.exception("Embedding failed during upload")
        fail(503, "EMBEDDING_FAILED", "Embeddings could not be created. Please try again.")

    # 4) Store all chunks in one transaction: either every chunk is saved or none
    doc_id = uuid.uuid4().hex
    final_title = ((title or "").strip() or _default_title(safe_name))[:200]
    model_id = embedding_service.current_model_id()
    rows = [
        Document(
            doc_id=doc_id, title=final_title, content=text, source=source, filename=safe_name,
            page_number=page_number, chunk_index=index, file_hash=file_hash,
            embedding_model=model_id, embedding=vector, uploaded_by=user_id,
        )
        for index, ((page_number, text), vector) in enumerate(zip(pieces, vectors))
    ]
    try:
        db.add_all(rows)
        db.commit()
    except Exception:
        db.rollback()
        raise

    page_count = len({number for number, _ in pages if number is not None}) or None
    return UploadResult(
        doc_id=doc_id, title=final_title, filename=safe_name, source=source,
        pages=page_count, chunks=len(rows), embedding_model=model_id,
        message="Document uploaded and indexed successfully",
    )


def list_documents(db: Session) -> DocumentListOut:
    items = [
        DocumentOut(
            doc_id=r[0], title=r[1], filename=r[2], source=r[3], chunks=r[4],
            embedded_chunks=r[5], embedding_model=r[6], created_at=r[7],
        )
        for r in document_repository.list_documents(db)
    ]
    return DocumentListOut(items=items, total=len(items))


def delete_document(db: Session, doc_id: str) -> None:
    if document_repository.delete_by_doc_id(db, doc_id) == 0:
        fail(404, "DOCUMENT_NOT_FOUND", "Document not found")