from pydantic import BaseModel, ConfigDict, Field, field_validator
from typing import Any
SESSION_ID_PATTERN = r"^[a-f0-9]{32}$"
from datetime import datetime

class ChatRequest(BaseModel):
    session_id: str | None = Field(default=None, pattern=SESSION_ID_PATTERN)
    message: str = Field(min_length=1, max_length=1000)

    @field_validator("session_id", mode="before")
    @classmethod
    def empty_session_means_new(cls, value):
        # An empty string means "start a new session"
        return None if value == "" else value

    @field_validator("message")
    @classmethod
    def message_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Message cannot be empty")
        return value

    model_config = ConfigDict(
        json_schema_extra={"example": {"session_id": None, "message": "Track my order #1"}}
    )


class StepOut(BaseModel):
    agent: str
    intent: str
    status: str
    message: str
    data: dict[str, Any] = {}
    latency_ms: int = 0


class ChatReply(BaseModel):
    session_id: str
    reply: str
    agent_used: str
    intents: list[str] = []
    steps: list[StepOut] = []
    requires_confirmation: bool = False
    notes: list[str] = []
    context_messages: int = 0           # how many earlier messages were passed to the orchestrator
    expires_in_seconds: int

class ConversationOut(BaseModel):
    session_id: str
    title: str | None
    message_count: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ConversationListOut(BaseModel):
    items: list[ConversationOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class MessageOut(BaseModel):
    id: int
    role: str
    content: str
    agent_used: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MessagesOut(BaseModel):
    session_id: str
    title: str | None
    messages: list[MessageOut]          # oldest first
    has_more: bool
    next_before_id: int | None          # pass as before_id to load older messages