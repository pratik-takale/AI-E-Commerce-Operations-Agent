from typing import TypedDict
from uuid import uuid4

from langgraph.graph import StateGraph, START, END

from app.graph.checkpoint import get_checkpointer


class TestState(TypedDict):
    message: str


def process(state: TestState):
    return {
        "message": state["message"] + " processed"
    }


def build_graph(checkpointer):
    builder = StateGraph(TestState)

    builder.add_node("process", process)
    builder.add_edge(START, "process")
    builder.add_edge("process", END)

    return builder.compile(checkpointer=checkpointer)


def main():
    thread_id = f"checkpoint-test-{uuid4().hex}"

    config = {
        "configurable": {
            "thread_id": thread_id
        }
    }

    try:
        with get_checkpointer() as checkpointer:
            graph = build_graph(checkpointer)

            result = graph.invoke(
                {"message": "Hello"},
                config,
            )

            print("Execution result:", result)

        # Open a fresh database connection.
        with get_checkpointer() as checkpointer:
            graph = build_graph(checkpointer)

            saved_state = graph.get_state(config)

            print("Saved state:", saved_state.values)

            assert saved_state.values["message"] == "Hello processed"

        print("Persistent checkpoint test PASSED")

    finally:
        with get_checkpointer() as checkpointer:
            checkpointer.delete_thread(thread_id)


if __name__ == "__main__":
    main()