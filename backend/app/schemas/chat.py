from pydantic import BaseModel, ConfigDict, Field, field_validator
from typing import Any
SESSION_ID_PATTERN = r"^[a-f0-9]{32}$"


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
    expires_in_seconds: int

class HistoryMessage(BaseModel):
    role: str
    content: str
    agent: str | None = None
    timestamp: str


class HistoryOut(BaseModel):
    session_id: str
    messages: list[HistoryMessage]