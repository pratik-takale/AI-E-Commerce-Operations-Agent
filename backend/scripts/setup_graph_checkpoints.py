from app.graph.checkpoint import get_checkpointer


def main():
    with get_checkpointer() as checkpointer:
        checkpointer.setup()

    print("LangGraph checkpoint tables created successfully")


if __name__ == "__main__":
    main()