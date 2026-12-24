"""Secure pending actions with durable LangGraph approval."""

import json
import logging
from uuid import uuid4

from redis.exceptions import WatchError

from app.config import settings
from app.redis_client import get_redis
from app.services import approval_service


logger = logging.getLogger(__name__)


def _key(session_id: str, user_id: int) -> str:
    return f"pending:v2:{user_id}:{session_id}"


def _load(raw: str | bytes | None, user_id: int) -> dict | None:
    if not raw:
        return None

    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        return None

    if not isinstance(data, dict):
        return None

    if data.get("user_id") != user_id:
        return None

    return data


def _discard_checkpoint(action: dict | None) -> None:
    if action and action.get("native_approval"):
        approval_service.discard_approval(
            action["user_id"],
            action["action_id"],
        )


def save(session_id: str, user_id: int, action: dict) -> None:
    action_id = uuid4().hex

    native_approval = (
        settings.ORCHESTRATOR_ENGINE == "langgraph"
    )

    payload = {
        **action,
        "user_id": user_id,
        "action_id": action_id,
        "native_approval": native_approval,
    }

    try:
        if native_approval:
            approval_service.start_approval(
                user_id,
                action_id,
            )

        previous = get_redis().set(
            _key(session_id, user_id),
            json.dumps(payload),
            ex=settings.PENDING_ACTION_TTL_SECONDS,
            get=True,
        )

    except Exception:
        _discard_checkpoint(payload)
        raise

    _discard_checkpoint(_load(previous, user_id))


def peek(session_id: str, user_id: int) -> dict | None:
    return _load(
        get_redis().get(_key(session_id, user_id)),
        user_id,
    )


def _claim(
    session_id: str,
    user_id: int,
    expected_action_id: str | None = None,
) -> dict | None:

    key = _key(session_id, user_id)
    redis = get_redis()

    if expected_action_id is None:
        return _load(redis.getdel(key), user_id)

    with redis.pipeline() as pipe:
        try:
            pipe.watch(key)

            action = _load(pipe.get(key), user_id)

            if action is None:
                return None

            if action.get("action_id") != expected_action_id:
                return None

            pipe.multi()
            pipe.delete(key)
            deleted = pipe.execute()

            return action if deleted[0] == 1 else None

        except WatchError:
            return None


def consume(
    session_id: str,
    user_id: int,
    expected_action_id: str | None = None,
) -> dict | None:

    action = _claim(
        session_id,
        user_id,
        expected_action_id,
    )

    if action is None:
        return None

    if not action.get("native_approval"):
        return action

    try:
        approved = approval_service.resume_approval(
            user_id,
            action["action_id"],
            "confirm",
        )

        return action if approved else None

    except Exception:
        logger.exception("Approval resume failed")
        return None

    finally:
        _discard_checkpoint(action)


def decline(
    session_id: str,
    user_id: int,
    expected_action_id: str,
) -> bool:

    if not expected_action_id:
        return False

    action = _claim(
        session_id,
        user_id,
        expected_action_id,
    )

    if action is None:
        return False

    try:
        if action.get("native_approval"):
            approval_service.resume_approval(
                user_id,
                action["action_id"],
                "decline",
            )

    except Exception:
        logger.exception("Approval decline resume failed")

    finally:
        _discard_checkpoint(action)

    return True


def clear(session_id: str, user_id: int) -> None:
    action = _claim(session_id, user_id)
    _discard_checkpoint(action)