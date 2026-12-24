import logging

from fastapi import (
    APIRouter,
    Depends,
    Path,
    Query,
    Request,
    Response,
    status,
    BackgroundTasks,
)
from redis.exceptions import RedisError
from sqlalchemy.orm import Session
import uuid
import time
from app.agents import orchestrator
from app.api.deps import get_current_user, rate_limit_user
from app.config import settings
from app.database import get_db
from app.models import User
from app.schemas.chat import (
    SESSION_ID_PATTERN,
    ChatReply,
    ChatRequest,
    ConversationListOut,
    ConversationOut,
    MessagesOut,
    StepOut,
)

from app.services import response_language_service as response_language
from app.services import agent_log_service, conversation_service, session_service
from app.utils.conversation_memory import build_window
from app.utils.agent_log_rows import build_rows, failure_row
logger = logging.getLogger(__name__)
router = APIRouter()


def _update_redis_memory(
    session_id: str,
    user_text: str,
    reply: str,
    agent: str,
) -> None:
    """Update short-term conversation memory."""

    try:
        session_service.add_message(
            session_id, "user", user_text
        )

        session_service.add_message(
            session_id, "assistant", reply, agent=agent
        )

    except RedisError:
        logger.warning(
            "Redis unavailable, short-term memory not updated"
        )

@router.post("/message", response_model=ChatReply, summary="Send a chat message to the agents")
def send_message(
    body: ChatRequest,
    background: BackgroundTasks,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(rate_limit_user("chat", settings.CHAT_RATE_LIMIT_PER_MINUTE)),
):
    # Create or continue a conversation (ownership, size limit, restore after Redis expiry)
    conversation = conversation_service.open_conversation(db, user, body.session_id)
    conversation_id, session_id = conversation.id, conversation.session_id

    # Short-term memory, cut to the message and token limits
    history = build_window(
        session_service.get_history(session_id),
        settings.CONTEXT_MAX_MESSAGES,
        settings.CONTEXT_MAX_TOKENS,
        settings.CONTEXT_MAX_MESSAGE_CHARS,
    )

    request_id = (
    getattr(request.state, "request_id", None)
    or uuid.uuid4().hex
)
    started = time.perf_counter()
    try:
        result = orchestrator.handle_message(db, user, session_id, body.message, history)
    except Exception as exc:
        # Log the crash right away (background tasks do not run for error responses), then re-raise
        agent_log_service.write_rows(
            [failure_row(request_id, user.id, session_id, exc, int((time.perf_counter() - started) * 1000))]
        )
        raise

    # Detect customer language and remember it.
    try:
        previous_language = (
            session_service.get_context_value(
                session_id,
                "language",
            ) or "en"
        )
    except RedisError:
        previous_language = "en"

    language = response_language.detect_language(
        body.message,
        previous_language,
    )

    try:
        session_service.set_context(
            session_id,
            language=language,
        )
    except RedisError:
        logger.warning("Language preference could not be saved")

    # Financial information uses deterministic translation.
    if not result.requires_confirmation:
        financial = response_language.FINANCIAL_INTENTS

        if any(
            intent in financial
            for intent in result.intents
        ):
            for step in result.steps:
                if step.intent in financial:
                    step.message = (
                        response_language.localize_financial_reply(
                            step.message,
                            language,
                        )
                    )

            if result.steps:
                result.reply = "\n\n".join(
                    step.message
                    for step in result.steps
                )

        else:
            result.reply = response_language.localize_reply(
                reply=result.reply,
                language=language,
                intents=result.intents,
                steps_data=[
                    step.data
                    for step in result.steps
                ],
                requires_confirmation=False,
            )

    total_ms = int((time.perf_counter() - started) * 1000)

    # Written after the response is sent, so it adds no waiting time for the customer
    background.add_task(
        agent_log_service.write_rows,
        build_rows(request_id, user.id, session_id, result.steps, result.intents, result.agent_used, total_ms),
    )

    notes = list(result.notes)
    saved = conversation_service.save_turn(
        db, conversation_id, session_id, body.message, result.reply, result.agent_used
    )
    if not saved:
        notes.append("This message could not be saved to your chat history.")
    _update_redis_memory(session_id, body.message, result.reply, result.agent_used)

    return ChatReply(
        session_id=session_id,
        reply=result.reply,
        agent_used=result.agent_used,
        intents=result.intents,
        steps=[
            StepOut(
                agent=s.agent, intent=s.intent, status=s.status.value,
                message=s.message, data=s.data, latency_ms=s.latency_ms,
            )
            for s in result.steps
        ],
        requires_confirmation=result.requires_confirmation,
        notes=notes,
        context_messages=len(history),
        expires_in_seconds=settings.SESSION_TTL_SECONDS,
    )


@router.post(
    "/conversations",
    response_model=ConversationOut,
    status_code=201,
    summary="Create an empty conversation",
)
def create_conversation(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return conversation_service.create_conversation(
        db, user
    )


@router.get(
    "/conversations",
    response_model=ConversationListOut,
    summary="My conversations",
)
def list_conversations(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return conversation_service.list_conversations(
        db, user, page, page_size
    )


@router.get(
    "/conversations/{session_id}/messages",
    response_model=MessagesOut,
    summary="Chat history of one conversation",
)
def get_messages(
    session_id: str = Path(pattern=SESSION_ID_PATTERN),
    limit: int = Query(50, ge=1, le=100),
    before_id: int | None = Query(
        None,
        ge=1,
        description="Load messages older than this message id",
    ),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return conversation_service.get_messages(
        db,
        user,
        session_id,
        limit,
        before_id,
    )


@router.delete(
    "/conversations/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a conversation and its messages",
)
def delete_conversation(
    session_id: str = Path(pattern=SESSION_ID_PATTERN),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    conversation_service.delete_conversation(
        db, user, session_id
    )

    return Response(
        status_code=status.HTTP_204_NO_CONTENT
    )