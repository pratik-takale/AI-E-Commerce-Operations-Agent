from fastapi import APIRouter, Depends, File, Form, Path, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import rate_limit_user, require_admin
from app.config import settings
from app.database import get_db
from app.models import User
from app.schemas.rag import (
    AskOut, AskRequest, ChunkOut, DocumentListOut, DocumentSource,
    SearchOut, SearchRequest, UploadResult,
)
from app.services import document_service, rag_service
from app.services.embedding_service import EmbeddingError
from app.utils.errors import fail

router = APIRouter()

ask_rate_limit = rate_limit_user("rag", settings.CHAT_RATE_LIMIT_PER_MINUTE)
DOC_ID_PATTERN = r"^[A-Za-z0-9\-]{1,36}$"


@router.post("/upload", response_model=UploadResult, status_code=201, summary="Upload a document (admin)")
def upload_document(
    file: UploadFile = File(...),
    title: str | None = Form(None, max_length=200),
    source: DocumentSource = Form(DocumentSource.POLICY),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    # Read at most limit + 1 bytes, so an oversized file is detected without loading all of it
    data = file.file.read(settings.MAX_UPLOAD_BYTES + 1)
    if len(data) > settings.MAX_UPLOAD_BYTES:
        fail(413, "FILE_TOO_LARGE", f"Files can be at most {settings.MAX_UPLOAD_BYTES // (1024 * 1024)} MB")
    return document_service.ingest(db, file.filename or "upload", data, title, source.value, admin.id)


@router.get("", response_model=DocumentListOut, summary="List documents (admin)",
            dependencies=[Depends(require_admin)])
def list_documents(db: Session = Depends(get_db)):
    return document_service.list_documents(db)


@router.delete("/{doc_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a document (admin)",
               dependencies=[Depends(require_admin)])
def delete_document(doc_id: str = Path(pattern=DOC_ID_PATTERN), db: Session = Depends(get_db)):
    document_service.delete_document(db, doc_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/search", response_model=SearchOut, summary="Raw semantic search for debugging (admin)",
             dependencies=[Depends(require_admin)])
def search_documents(body: SearchRequest, db: Session = Depends(get_db)):
    threshold = settings.RAG_MIN_SIMILARITY if body.min_similarity is None else body.min_similarity
    try:
        chunks = rag_service.search(
            db, body.query, body.top_k, body.source.value if body.source else None, body.min_similarity
        )
    except EmbeddingError:
        fail(503, "EMBEDDING_UNAVAILABLE", "The embedding service is not available")
    return SearchOut(
        query=body.query,
        threshold=threshold,
        results=[ChunkOut(**c.__dict__) for c in chunks],
    )


@router.post("/ask", response_model=AskOut, summary="Ask a question about the documents")
def ask(body: AskRequest, db: Session = Depends(get_db), user: User = Depends(ask_rate_limit)):
    result = rag_service.answer(db, body.question)
    return AskOut(answer=result.message, found=result.found, mode=result.mode, sources=result.sources)