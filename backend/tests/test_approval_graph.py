from uuid import uuid4

import pytest
from langgraph.types import Command

from app.graph.approval_graph import build_approval_graph
from app.graph.checkpoint import get_checkpointer

@pytest.mark.parametrize(
    "decision",
    ["confirm", "decline"],
)
def test_persistent_approval_workflow(decision):
    approval_id = uuid4().hex
    thread_id = f"test-approval:{approval_id}"

    config = {
        "configurable": {
            "thread_id": thread_id
        }
    }

    try:
        # First request: pause execution.
        with get_checkpointer() as checkpointer:
            graph = build_approval_graph(checkpointer)

            result = graph.invoke(
                {"approval_id": approval_id},
                config,
            )

            assert result.get("__interrupt__")

            snapshot = graph.get_state(config)

            assert snapshot.next == ("request_approval",)
            assert "decision" not in snapshot.values

        # Fresh connection: restore and resume.
        with get_checkpointer() as checkpointer:
            graph = build_approval_graph(checkpointer)

            result = graph.invoke(
                Command(resume=decision),
                config,
            )

            assert result["decision"] == decision
            assert graph.get_state(config).next == ()

    finally:
        with get_checkpointer() as checkpointer:
            checkpointer.delete_thread(thread_id)