from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Conversation, Message


def get_by_session(db: Session, session_id: str, user_id: int) -> Conversation | None:
    """Ownership is part of the query: another user's conversation looks like a missing one."""
    return (
        db.query(Conversation)
        .filter(Conversation.session_id == session_id, Conversation.user_id == user_id)
        .first()
    )


def get_for_update(db: Session, conversation_id: int) -> Conversation | None:
    return db.query(Conversation).filter(Conversation.id == conversation_id).with_for_update().first()


def count_for_user(db: Session, user_id: int) -> int:
    return db.query(func.count(Conversation.id)).filter(Conversation.user_id == user_id).scalar() or 0


def list_for_user(db: Session, user_id: int, page: int, page_size: int):
    query = db.query(Conversation).filter(Conversation.user_id == user_id)
    total = query.count()
    items = (
        query.order_by(Conversation.updated_at.desc(), Conversation.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return items, total


def messages_page(db: Session, conversation_id: int, limit: int, before_id: int | None):
    """The newest `limit` messages (older than before_id when given), oldest first.
    Returns (messages, has_more). Messages are ordered by id: both messages of one turn
    share a timestamp, so the id is the reliable order."""
    query = db.query(Message).filter(Message.conversation_id == conversation_id)
    if before_id is not None:
        query = query.filter(Message.id < before_id)
    rows = query.order_by(Message.id.desc()).limit(limit + 1).all()
    has_more = len(rows) > limit
    rows = rows[:limit]
    rows.reverse()
    return rows, has_more


def delete(db: Session, conversation: Conversation) -> None:
    db.query(Message).filter(Message.conversation_id == conversation.id).delete(synchronize_session=False)
    db.delete(conversation)
    db.commit()
    