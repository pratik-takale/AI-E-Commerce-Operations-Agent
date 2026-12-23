from contextlib import contextmanager

from langgraph.checkpoint.postgres import PostgresSaver
from sqlalchemy.engine import make_url

from app.config import settings


def checkpoint_database_url() -> str:
    url = make_url(settings.DATABASE_URL)

    return url.set(
        drivername="postgresql"
    ).render_as_string(hide_password=False)


@contextmanager
def get_checkpointer():
    with PostgresSaver.from_conn_string(
        checkpoint_database_url()
    ) as checkpointer:
        yield checkpointer