import logging
import math
import uuid

from redis.exceptions import RedisError
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Conversation, Message, User
from app.repositories import conversation_repository
from app.schemas.chat import ConversationListOut, ConversationOut, MessageOut, MessagesOut
from app.services import pending_action_service, session_service
from app.utils.conversation_memory import make_title
from app.utils.errors import fail

logger = logging.getLogger(__name__)


def create_conversation(db: Session, user: User) -> Conversation:
    if conversation_repository.count_for_user(db, user.id) >= settings.MAX_CONVERSATIONS_PER_USER:
        fail(400, "TOO_MANY_CONVERSATIONS",
             "You have reached the conversation limit. Please delete an old conversation first.")
    session_id = uuid.uuid4().hex
    session_service.create_session(user.id, session_id)     # Redis first: a failure leaves no empty DB row
    conversation = Conversation(user_id=user.id, session_id=session_id, context={})
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return conversation


def _restore_short_term_memory(db: Session, conversation: Conversation) -> None:
    rows, _ = conversation_repository.messages_page(
        db, conversation.id, settings.SESSION_MAX_MESSAGES, None
    )
    messages = [
        {"role": r.role, "content": r.content, "agent": r.agent_used, "timestamp": r.created_at.isoformat()}
        for r in rows
    ]
    session_service.restore_session(
        conversation.session_id, conversation.user_id, messages, conversation.context or {}
    )


def open_conversation(db: Session, user: User, session_id: str | None) -> Conversation:
    """Create a conversation or continue an existing one (ownership and size checks included)."""
    if session_id is None:
        return create_conversation(db, user)

    conversation = conversation_repository.get_by_session(db, session_id, user.id)
    if conversation is None:
        fail(404, "CONVERSATION_NOT_FOUND", "Conversation not found")
    if conversation.message_count >= settings.MAX_MESSAGES_PER_CONVERSATION:
        fail(400, "CONVERSATION_FULL", "This conversation is full. Please start a new chat.")

    # Redis memory expired (or was lost): rebuild it from the database
    if not session_service.session_exists(session_id, user.id):
        _restore_short_term_memory(db, conversation)
    return conversation


def save_turn(
    db: Session, conversation_id: int, session_id: str,
    user_text: str, reply: str, agent_used: str,
) -> bool:
    """Save the user message and the reply in one transaction. Returns False on failure."""
    try:
        conversation = conversation_repository.get_for_update(db, conversation_id)
        if conversation is None:
            return False
        db.add(Message(conversation_id=conversation.id, role="user", content=user_text))
        db.add(Message(conversation_id=conversation.id, role="assistant", content=reply,
                       agent_used=agent_used[:30]))
        if not conversation.title:
            conversation.title = make_title(user_text)
        conversation.message_count = conversation.message_count + 2
        try:
            # A new dict object, so SQLAlchemy notices the change
            conversation.context = session_service.get_context(session_id)
        except RedisError:
            logger.warning("Redis unavailable, memory snapshot not updated")
        db.commit()
        return True
    except Exception:
        db.rollback()
        logger.exception("Could not save the chat turn")
        return False


def list_conversations(db: Session, user: User, page: int, page_size: int) -> ConversationListOut:
    items, total = conversation_repository.list_for_user(db, user.id, page, page_size)
    return ConversationListOut(
        items=[ConversationOut.model_validate(c) for c in items],
        total=total, page=page, page_size=page_size,
        total_pages=math.ceil(total / page_size) if total else 0,
    )


def get_messages(
    db: Session, user: User, session_id: str, limit: int, before_id: int | None
) -> MessagesOut:
    conversation = conversation_repository.get_by_session(db, session_id, user.id)
    if conversation is None:
        fail(404, "CONVERSATION_NOT_FOUND", "Conversation not found")
    rows, has_more = conversation_repository.messages_page(db, conversation.id, limit, before_id)
    return MessagesOut(
        session_id=session_id,
        title=conversation.title,
        messages=[MessageOut.model_validate(r) for r in rows],
        has_more=has_more,
        next_before_id=rows[0].id if has_more and rows else None,
    )


def delete_conversation(db: Session, user: User, session_id: str) -> None:
    conversation = conversation_repository.get_by_session(db, session_id, user.id)
    if conversation is None:
        fail(404, "CONVERSATION_NOT_FOUND", "Conversation not found")
    conversation_repository.delete(db, conversation)
    try:
        session_service.end_session(session_id)
        pending_action_service.clear(session_id, user.id)
    except RedisError:
        logger.warning("Redis unavailable, short-term memory will expire by itself")