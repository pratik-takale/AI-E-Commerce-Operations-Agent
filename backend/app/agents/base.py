"""Shared types for all agents: context in, structured result out."""
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from app.utils.intent_rules import Intent


class AgentStatus(str, Enum):
    SUCCESS = "success"
    NEEDS_INFO = "needs_info"                    # the agent needs more details from the user
    NEEDS_CONFIRMATION = "needs_confirmation"    # waiting for the user to confirm an action
    REJECTED = "rejected"                        # not allowed: permission, business rule or not found
    ERROR = "error"                              # unexpected failure
    TIMEOUT = "timeout"
    SKIPPED = "skipped"


@dataclass
class Entities:
    order_id: int | None = None
    quantity: int | None = None
    shipping_address: str | None = None
    category: str | None = None
    min_price: float | None = None
    max_price: float | None = None
    products: list[dict] = field(default_factory=list)   # best matching products
    product_from_context: bool = False                    # product came from the session, not the message
    context_note: str | None =None                      
    brand: str | None = None
    compare_names: list[str] = field(default_factory=list)


@dataclass
class AgentContext:
    user_id: int
    session_id: str
    intent: Intent
    text: str                                # the part of the message meant for this step
    entities: Entities
    pending: dict | None = None              # confirmed pending action (CONFIRM only)


@dataclass
class AgentResult:
    agent: str
    intent: str
    status: AgentStatus
    message: str
    data: dict[str, Any] = field(default_factory=dict)
    needs_info: list[str] = field(default_factory=list)
    pending_action: dict | None = None       # set only with NEEDS_CONFIRMATION
    latency_ms: int = 0
    error: str | None = None                 # error type or code, used for monitoring only


def build_result(agent: str, ctx: AgentContext, status: AgentStatus, message: str, **kwargs) -> AgentResult:
    return AgentResult(agent=agent, intent=ctx.intent.value, status=status, message=message, **kwargs)


def money(value) -> str:
    text = f"{float(value):,.2f}"
    if text.endswith(".00"):
        text = text[:-3]
    return f"₹{text}"