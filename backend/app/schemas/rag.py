from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class DocumentSource(str, Enum):
    POLICY = "policy"
    FAQ = "faq"
    MANUAL = "manual"
    PRODUCT = "product"


class UploadResult(BaseModel):
    doc_id: str
    title: str
    filename: str
    source: str
    pages: int | None
    chunks: int
    embedding_model: str
    message: str


class DocumentOut(BaseModel):
    doc_id: str
    title: str
    filename: str | None
    source: str
    chunks: int
    embedded_chunks: int
    embedding_model: str | None
    created_at: datetime


class DocumentListOut(BaseModel):
    items: list[DocumentOut]
    total: int


class SearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=500)
    top_k: int = Field(default=4, ge=1, le=10)
    source: DocumentSource | None = None
    min_similarity: float | None = Field(default=None, ge=0, le=1, description="0 shows every score (for tuning)")


class ChunkOut(BaseModel):
    doc_id: str
    title: str
    filename: str | None
    source: str
    page_number: int | None
    chunk_index: int
    similarity: float
    text: str


class SearchOut(BaseModel):
    query: str
    threshold: float
    results: list[ChunkOut]


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)


class SourceOut(BaseModel):
    ref: int
    doc_id: str
    title: str
    filename: str | None
    source: str
    page: int | None
    chunk_index: int
    similarity: float
    snippet: str


class AskOut(BaseModel):
    answer: str
    found: bool
    mode: str            # llm | extractive | not_found | unavailable | disabled
    sources: list[SourceOut]