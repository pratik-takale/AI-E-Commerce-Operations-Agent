"""Validate what an agent returned before it is shown to the user."""
import json

from app.agents.base import AgentResult, AgentStatus

MAX_MESSAGE_LENGTH = 2000


def validate_result(result: object, user_id: int, is_admin: bool, expected_agent: str) -> list[str]:
    """Return a list of problems. An empty list means the result is safe to return."""
    if not isinstance(result, AgentResult):
        return ["agent returned an unexpected type"]

    problems: list[str] = []
    if result.agent != expected_agent:
        problems.append(f"result came from '{result.agent}', expected '{expected_agent}'")
    if not isinstance(result.status, AgentStatus):
        problems.append("invalid status")
    if not isinstance(result.message, str) or not result.message.strip():
        problems.append("empty message")
    elif len(result.message) > MAX_MESSAGE_LENGTH:
        problems.append("message too long")

    # Defense in depth: a customer must never receive data that belongs to someone else
    owner = result.data.get("user_id") if isinstance(result.data, dict) else None
    if owner is not None and not is_admin and owner != user_id:
        problems.append("result contains data of another user")

    try:
        json.dumps(result.data)
    except (TypeError, ValueError):
        problems.append("data is not JSON serializable")

    needs_confirmation = result.status == AgentStatus.NEEDS_CONFIRMATION
    if needs_confirmation and not result.pending_action:
        problems.append("confirmation requested without a pending action")
    if result.pending_action and not needs_confirmation:
        problems.append("pending action without confirmation status")
    return problems