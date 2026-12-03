"""A pending action waits for the user to say 'confirm'. Stored in Redis with an expiry."""
import json

from app.config import settings
from app.redis_client import get_redis


def _key(session_id: str) -> str:
    return f"pending:{session_id}"


def _load(raw: str | None, user_id: int) -> dict | None:
    if not raw:
        return None
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    return data if data.get("user_id") == user_id else None


def save(session_id: str, user_id: int, action: dict) -> None:
    payload = {**action, "user_id": user_id}
    get_redis().set(_key(session_id), json.dumps(payload), ex=settings.PENDING_ACTION_TTL_SECONDS)


def peek(session_id: str, user_id: int) -> dict | None:
    return _load(get_redis().get(_key(session_id)), user_id)


def consume(session_id: str, user_id: int) -> dict | None:
    """Read and delete in one atomic step, so a double 'confirm' can run the action only once."""
    return _load(get_redis().getdel(_key(session_id)), user_id)


def clear(session_id: str) -> None:
    get_redis().delete(_key(session_id))