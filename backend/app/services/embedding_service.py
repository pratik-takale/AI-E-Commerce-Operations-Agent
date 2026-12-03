"""Turn text into vectors. Default: a local model (no API key, data stays on this machine)."""
import logging
import threading

from app.config import settings
from app.models.models import EMBEDDING_DIM

logger = logging.getLogger(__name__)

BATCH_SIZE = 32
_model = None
_model_lock = threading.Lock()


class EmbeddingError(Exception):
    pass


def current_model_id() -> str:
    """Stored on every row. Search only compares vectors made by the same model."""
    if settings.EMBEDDING_PROVIDER == "openai":
        return f"openai:{settings.OPENAI_EMBEDDING_MODEL}:{EMBEDDING_DIM}"
    return f"local:{settings.EMBEDDING_MODEL}"


def _get_local_model():
    global _model
    with _model_lock:
        if _model is None:
            from fastembed import TextEmbedding   # imported lazily: the import is slow

            _model = TextEmbedding(
                model_name=settings.EMBEDDING_MODEL, cache_dir=settings.EMBEDDING_CACHE_DIR
            )
        return _model


def _embed_local(batch: list[str]) -> list[list[float]]:
    return [vector.tolist() for vector in _get_local_model().embed(batch)]


def _embed_openai(batch: list[str]) -> list[list[float]]:
    if not settings.OPENAI_API_KEY:
        raise EmbeddingError("OPENAI_API_KEY is not set")
    from openai import OpenAI

    client = OpenAI(api_key=settings.OPENAI_API_KEY, timeout=20, max_retries=1)
    response = client.embeddings.create(
        model=settings.OPENAI_EMBEDDING_MODEL, input=batch, dimensions=EMBEDDING_DIM
    )
    return [item.embedding for item in response.data]


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed texts in batches. Raises EmbeddingError on any failure."""
    if not texts:
        return []
    vectors: list[list[float]] = []
    try:
        for start in range(0, len(texts), BATCH_SIZE):
            batch = texts[start:start + BATCH_SIZE]
            if settings.EMBEDDING_PROVIDER == "openai":
                vectors.extend(_embed_openai(batch))
            else:
                vectors.extend(_embed_local(batch))
    except EmbeddingError:
        raise
    except Exception as exc:
        raise EmbeddingError(type(exc).__name__) from exc

    for vector in vectors:
        if len(vector) != EMBEDDING_DIM:
            raise EmbeddingError(f"expected {EMBEDDING_DIM} dimensions, got {len(vector)}")
    return vectors


def warm_up() -> None:
    """Load the model at startup so the first question is not slow."""
    try:
        embed_texts(["warm up"])
        logger.info("Embedding model ready: %s", current_model_id())
    except Exception:
        logger.exception("Embedding model could not be loaded")