import logging
from typing import Literal

from langgraph.types import Command

from app.graph.approval_graph import build_approval_graph
from app.graph.checkpoint import get_checkpointer


logger = logging.getLogger(__name__)


def thread_id(user_id: int, action_id: str) -> str:
    return f"approval:{user_id}:{action_id}"


def start_approval(user_id: int, action_id: str) -> None:
    config = {
        "configurable": {
            "thread_id": thread_id(user_id, action_id)
        }
    }

    with get_checkpointer() as checkpointer:
        graph = build_approval_graph(checkpointer)

        result = graph.invoke(
            {"approval_id": action_id},
            config,
        )

        if not result.get("__interrupt__"):
            raise RuntimeError(
                "Approval graph did not interrupt"
            )


def resume_approval(
    user_id: int,
    action_id: str,
    decision: Literal["confirm", "decline"],
) -> bool:

    config = {
        "configurable": {
            "thread_id": thread_id(user_id, action_id)
        }
    }

    with get_checkpointer() as checkpointer:
        graph = build_approval_graph(checkpointer)

        snapshot = graph.get_state(config)

        if snapshot.values.get("approval_id") != action_id:
            return False

        if snapshot.next != ("request_approval",):
            return False

        result = graph.invoke(
            Command(resume=decision),
            config,
        )

        return (
            result.get("decision") == decision
            and graph.get_state(config).next == ()
        )


def discard_approval(
    user_id: int,
    action_id: str,
) -> None:

    try:
        with get_checkpointer() as checkpointer:
            checkpointer.delete_thread(
                thread_id(user_id, action_id)
            )

    except Exception:
        logger.exception(
            "Approval checkpoint cleanup failed"
        )