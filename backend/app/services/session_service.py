import json
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException

from app.config import settings
from app.redis_client import get_redis


def _meta_key(session_id: str) -> str:
    return f"session:{session_id}"


def _messages_key(session_id: str) -> str:
    return f"session:{session_id}:messages"


def create_session(user_id: int) -> str:
    """Create an empty session owned by the user. It expires automatically."""
    session_id = uuid.uuid4().hex
    key = _meta_key(session_id)
    pipe = get_redis().pipeline()
    pipe.hset(
        key,
        mapping={
            "user_id": str(user_id),
            "created_at": datetime.now(timezone.utc).isoformat(),
        },
    )
    pipe.expire(key, settings.SESSION_TTL_SECONDS)
    pipe.execute()
    return session_id


def require_session(session_id: str, user_id: int) -> None:
    """Raise 404 if the session is missing, expired, or belongs to another user."""
    owner = get_redis().hget(_meta_key(session_id), "user_id")
    if owner is None or owner != str(user_id):
        raise HTTPException(
            status_code=404,
            detail={
                "code": "SESSION_NOT_FOUND",
                "message": "Session not found or expired. Please start a new chat.",
            },
        )


def add_message(session_id: str, role: str, content: str, agent: str | None = None) -> None:
    """Append a message, keep only the latest N, and extend the expiry (sliding expiry)."""
    entry = json.dumps(
        {
            "role": role,
            "content": content,
            "agent": agent,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
    ttl = settings.SESSION_TTL_SECONDS
    pipe = get_redis().pipeline()
    pipe.rpush(_messages_key(session_id), entry)
    pipe.ltrim(_messages_key(session_id), -settings.SESSION_MAX_MESSAGES, -1)
    pipe.expire(_messages_key(session_id), ttl)
    pipe.expire(_meta_key(session_id), ttl)
    pipe.execute()


def get_history(session_id: str) -> list[dict]:
    raw = get_redis().lrange(_messages_key(session_id), 0, -1)
    return [json.loads(item) for item in raw]


def end_session(session_id: str) -> None:
    get_redis().delete(_meta_key(session_id), _messages_key(session_id))
def set_context(session_id: str, **fields) -> None:
    """Remember small facts about the conversation (for example the last product)."""
    key = _meta_key(session_id)
    pipe = get_redis().pipeline()
    pipe.hset(key, mapping={name: str(value) for name, value in fields.items()})
    pipe.expire(key, settings.SESSION_TTL_SECONDS)
    pipe.execute()


def get_context_value(session_id: str, name: str) -> str | None:
    return get_redis().hget(_meta_key(session_id), name)