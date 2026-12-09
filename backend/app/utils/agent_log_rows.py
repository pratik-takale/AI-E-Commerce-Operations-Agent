"""Turn the result of one chat message into agent_logs rows. Pure Python."""
MAX_ERROR = 200


def _status(value) -> str:
    return str(getattr(value, "value", value))[:20]


def _base(request_id: str, user_id: int | None, session_id: str | None, total_ms: int) -> dict:
    return {
        "request_id": request_id,
        "user_id": user_id,
        "session_id": session_id,
        "total_ms": int(total_ms),
    }


def build_rows(
    request_id: str, user_id: int | None, session_id: str | None,
    steps: list, intents: list[str], agent_used: str, total_ms: int,
) -> list[dict]:
    """One row per agent step. A reply without agent steps (unknown intent, 'no' answer)
    becomes one row for the orchestrator itself, so such messages are visible too."""
    rows = []
    for step in steps:
        data = step.data if isinstance(getattr(step, "data", None), dict) else {}
        meta = {"mode": data["mode"]} if isinstance(data.get("mode"), str) else {}
        error = getattr(step, "error", None)
        rows.append({
            **_base(request_id, user_id, session_id, total_ms),
            "agent": str(step.agent)[:30],
            "intent": str(step.intent)[:40],
            "status": _status(step.status),
            "latency_ms": int(step.latency_ms or 0),
            "error": str(error)[:MAX_ERROR] if error else None,
            "meta": meta,
        })
    if not rows:
        rows.append({
            **_base(request_id, user_id, session_id, total_ms),
            "agent": (agent_used or "orchestrator")[:30],
            "intent": (intents[0] if intents else "unknown")[:40],
            "status": "success",
            "latency_ms": int(total_ms),
            "error": None,
            "meta": {},
        })
    return rows


def failure_row(
    request_id: str, user_id: int | None, session_id: str | None, exc: Exception, total_ms: int
) -> dict:
    """The orchestrator itself crashed. Only the error type is stored, never its message."""
    return {
        **_base(request_id, user_id, session_id, total_ms),
        "agent": "orchestrator",
        "intent": "unknown",
        "status": "error",
        "latency_ms": int(total_ms),
        "error": type(exc).__name__[:MAX_ERROR],
        "meta": {},
    }