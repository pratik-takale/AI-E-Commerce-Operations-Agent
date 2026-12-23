from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt


class ApprovalState(TypedDict, total=False):
    approval_id: str
    decision: Literal["confirm", "decline"]


def request_approval(state: ApprovalState):
    decision = interrupt(
        {
            "type": "action_approval",
            "approval_id": state["approval_id"],
            "message": "Confirm or decline this action.",
        }
    )

    if decision not in ("confirm", "decline"):
        raise ValueError("Invalid approval decision")

    return {"decision": decision}


def build_approval_graph(checkpointer):
    builder = StateGraph(ApprovalState)

    builder.add_node(
        "request_approval",
        request_approval,
    )

    builder.add_edge(START, "request_approval")
    builder.add_edge("request_approval", END)

    return builder.compile(
        checkpointer=checkpointer
    )