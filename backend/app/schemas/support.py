from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.utils.ticket_workflow import TicketPriority, TicketStatus


class SupportMessage(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    order_id: int | None = Field(default=None, gt=0, description="Optional. Overrides any order number in the text")

    @field_validator("message")
    @classmethod
    def message_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Message cannot be empty")
        return value

    model_config = ConfigDict(
        json_schema_extra={"example": {"message": "I received a damaged product.", "order_id": 2}}
    )


class TicketCreate(BaseModel):
    ticket_type: Literal["complaint", "return"]
    order_id: int | None = Field(default=None, gt=0)
    issue: str = Field(min_length=10, max_length=1000)

    @field_validator("issue")
    @classmethod
    def issue_not_blank(cls, value: str) -> str:
        return value.strip()

    model_config = ConfigDict(
        json_schema_extra={
            "example": {"ticket_type": "complaint", "order_id": 2, "issue": "The laptop arrived with a scratched lid."}
        }
    )


class TicketOut(BaseModel):
    id: int
    user_id: int
    order_id: int | None
    ticket_type: str
    issue: str
    status: str
    priority: str
    admin_reply: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TicketCreated(BaseModel):
    ticket_id: int
    ticket_type: str
    priority: str
    status: str
    order_id: int | None
    duplicate: bool
    message: str


class TicketListOut(BaseModel):
    items: list[TicketOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class AdminTicketUpdate(BaseModel):
    status: TicketStatus | None = None
    priority: TicketPriority | None = None
    admin_reply: str | None = Field(default=None, min_length=2, max_length=1000)

    @field_validator("status", "priority", mode="before")
    @classmethod
    def to_lower(cls, value):
        return value.lower() if isinstance(value, str) else value

    model_config = ConfigDict(
        json_schema_extra={"example": {"status": "resolved", "admin_reply": "A replacement has been shipped."}}
    )


class SupportReply(BaseModel):
    intent: str
    message: str
    next_step: str | None = None
    ticket_id: int | None = None
    ticket_type: str | None = None
    priority: str | None = None
    status: str | None = None
    order_id: int | None = None
    action_result: str | None = None      # "cancelled" or "pending_approval" for cancellations
    needs_info: list[str] = []            # for example ["order_id"]
    tickets: list[TicketOut] = []
    ok: bool = True                       # false when the request was refused by a rule