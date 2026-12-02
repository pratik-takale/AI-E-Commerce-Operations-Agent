from fastapi import APIRouter, Depends, Path, Response, status

from app.api.deps import get_current_user, rate_limit_user
from app.config import settings
from app.models import User
from app.schemas.chat import SESSION_ID_PATTERN, ChatReply, ChatRequest, HistoryOut
from app.services import session_service

router = APIRouter()

# Temporary reply until the AI agents are connected in a later phase
PLACEHOLDER_REPLY = (
    "Thanks for your message. The AI agents are not connected yet, "
    "so I cannot answer this right now."
)


@router.post("/message", response_model=ChatReply, summary="Send a chat message")
def send_message(
    body: ChatRequest,
    user: User = Depends(rate_limit_user("chat", settings.CHAT_RATE_LIMIT_PER_MINUTE)),
):
    if body.session_id is None:
        session_id = session_service.create_session(user.id)
    else:
        session_id = body.session_id
        session_service.require_session(session_id, user.id)

    session_service.add_message(session_id, "user", body.message)
    session_service.add_message(session_id, "assistant", PLACEHOLDER_REPLY, agent="none")

    return ChatReply(
        session_id=session_id,
        reply=PLACEHOLDER_REPLY,
        agent_used="none",
        expires_in_seconds=settings.SESSION_TTL_SECONDS,
    )


@router.get("/sessions/{session_id}/history", response_model=HistoryOut, summary="Session history")
def get_history(
    session_id: str = Path(pattern=SESSION_ID_PATTERN),
    user: User = Depends(get_current_user),
):
    session_service.require_session(session_id, user.id)
    return HistoryOut(session_id=session_id, messages=session_service.get_history(session_id))


@router.delete(
    "/sessions/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="End a session",
)
def end_session(
    session_id: str = Path(pattern=SESSION_ID_PATTERN),
    user: User = Depends(get_current_user),
):
    session_service.require_session(session_id, user.id)
    session_service.end_session(session_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)