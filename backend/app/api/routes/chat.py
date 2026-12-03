from fastapi import APIRouter, Depends, Path, Response, status
from sqlalchemy.orm import Session

from app.agents import orchestrator
from app.api.deps import get_current_user, rate_limit_user
from app.config import settings
from app.database import get_db
from app.models import User
from app.schemas.chat import SESSION_ID_PATTERN, ChatReply, ChatRequest, HistoryOut, StepOut
from app.services import session_service

router = APIRouter()


@router.post("/message", response_model=ChatReply, summary="Send a chat message to the agents")
def send_message(
    body: ChatRequest,
    db: Session = Depends(get_db),
    user: User = Depends(rate_limit_user("chat", settings.CHAT_RATE_LIMIT_PER_MINUTE)),
):
    if body.session_id is None:
        session_id = session_service.create_session(user.id)
    else:
        session_id = body.session_id
        session_service.require_session(session_id, user.id)

    session_service.add_message(session_id, "user", body.message)

    result = orchestrator.handle_message(db, user, session_id, body.message)

    session_service.add_message(session_id, "assistant", result.reply, agent=result.agent_used)

    return ChatReply(
        session_id=session_id,
        reply=result.reply,
        agent_used=result.agent_used,
        intents=result.intents,
        steps=[
            StepOut(
                agent=s.agent,
                intent=s.intent,
                status=s.status.value,
                message=s.message,
                data=s.data,
                latency_ms=s.latency_ms,
            )
            for s in result.steps
        ],
        requires_confirmation=result.requires_confirmation,
        notes=result.notes,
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