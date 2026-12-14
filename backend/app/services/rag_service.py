"""Retrieval-Augmented Generation: search the documents, then answer with source references."""
import logging
import re
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.config import settings
from app.repositories import document_repository
from app.services import embedding_service, llm_service
from app.services.embedding_service import EmbeddingError


logger = logging.getLogger(__name__)

NOT_FOUND_MESSAGE = (
    "I'd like to give you accurate information, "
    "but I couldn't find an answer to your question "
    "in our current policy documents.\n\n"
    "Could you share a little more detail? "
    "I can also help you contact our support team."
)

UNAVAILABLE_MESSAGE = (
    "Sorry, I'm temporarily unable to access "
    "our policy documents.\n\n"
    "Please try again in a moment."
)

# RAG response configuration
SNIPPET_CHARS = 200
EXTRACTIVE_CHARS = 500
EXTRACTIVE_PASSAGES = 2

@dataclass
class RetrievedChunk:
    doc_id: str
    title: str
    filename: str | None
    source: str
    page_number: int | None
    chunk_index: int
    similarity: float
    text: str


@dataclass
class RagAnswer:
    found: bool
    message: str          # answer text plus a Sources section
    mode: str
    sources: list[dict]


def search(
    db: Session, query: str, top_k: int | None = None,
    source: str | None = None, min_similarity: float | None = None,
) -> list[RetrievedChunk]:
    """Semantic search. Raises EmbeddingError when the query cannot be embedded."""
    query = " ".join(query.split())[:500]
    if not query:
        return []
    threshold = settings.RAG_MIN_SIMILARITY if min_similarity is None else min_similarity

    vector = embedding_service.embed_texts([query])[0]
    rows = document_repository.search_similar(
        db, vector, embedding_service.current_model_id(), top_k or settings.RAG_TOP_K, source
    )

    chunks: list[RetrievedChunk] = []
    for doc, distance in rows:
        similarity = round(1.0 - float(distance), 4)    # cosine similarity
        if similarity < threshold:
            continue
        chunks.append(RetrievedChunk(
            doc_id=doc.doc_id, title=doc.title, filename=doc.filename, source=doc.source,
            page_number=doc.page_number, chunk_index=doc.chunk_index,
            similarity=similarity, text=doc.content,
        ))
    return chunks


def _shorten(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    cut = text.rfind(" ", 0, limit)
    return text[: cut if cut > 0 else limit].rstrip(" ,;:") + "..."


def _source_dict(ref: int, chunk: RetrievedChunk) -> dict:
    return {
        "ref": ref, "doc_id": chunk.doc_id, "title": chunk.title, "filename": chunk.filename,
        "source": chunk.source, "page": chunk.page_number, "chunk_index": chunk.chunk_index,
        "similarity": chunk.similarity, "snippet": _shorten(chunk.text, SNIPPET_CHARS),
    }


def _cited_refs(text: str, count: int) -> list[int]:
    return sorted({int(n) for n in re.findall(r"\[(\d{1,2})\]", text) if 1 <= int(n) <= count})


def _build(answer: str, chunks: list[RetrievedChunk], refs: list[int], mode: str) -> RagAnswer:
    sources = [_source_dict(ref, chunks[ref - 1]) for ref in refs]
    lines = []
    for s in sources:
        where = s["filename"] or s["title"]
        if s["page"] is not None:
            where += f", page {s['page']}"
        lines.append(f"[{s['ref']}] {s['title']} ({where})")
    message = answer + "\n\nSources:\n" + "\n".join(lines)
    return RagAnswer(found=True, message=message, mode=mode, sources=sources)


def _not_found(mode: str = "not_found", message: str = NOT_FOUND_MESSAGE) -> RagAnswer:
    return RagAnswer(found=False, message=message, mode=mode, sources=[])


def answer(db: Session, question: str) -> RagAnswer:
    if not settings.RAG_ENABLED:
        return _not_found("disabled")

    try:
        chunks = search(db, question)
    except EmbeddingError:
        logger.exception("Embedding failed while answering")
        return _not_found("unavailable", UNAVAILABLE_MESSAGE)
    if not chunks:
        return _not_found()

    # Preferred: let the LLM write the answer from the retrieved passages
    if llm_service.is_enabled():
        try:
            text = llm_service.generate_answer(question, [(c.title, c.text) for c in chunks])
        except llm_service.LlmError:
            text = None     # fall through to the extractive answer
        if text is not None:
            text = re.sub(
                r"【(\d{1,2})】",
                r"[\1]",
                text,
            )
            if text.upper().startswith("NOT_FOUND"):
                return _not_found()
            refs = _cited_refs(text, len(chunks)) or list(range(1, len(chunks) + 1))
            return _build(text, chunks, refs, "llm")

    # Fallback: show the best matching passages as they are written
    top = chunks[:EXTRACTIVE_PASSAGES]
    body = " ".join(f"{_shorten(c.text, EXTRACTIVE_CHARS)} [{i}]" for i, c in enumerate(top, start=1))
    return _build("Here is what our documents say: " + body, chunks, list(range(1, len(top) + 1)), "extractive")