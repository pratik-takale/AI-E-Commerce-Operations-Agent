"""Support Agent: understands a customer message and creates tickets, cancels orders,
reports ticket status or answers FAQs. Rule-based for now; an LLM classifier can replace
classify_intent() later without changing the rest."""

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Order, User
from app.schemas.order import CancelRequest
from app.schemas.support import SupportReply, TicketOut
from app.services import order_service, support_service
from app.utils.faq import match_faq
from app.utils.support_rules import (
    Intent, classify_intent, classify_priority, extract_order_id, extract_ticket_id,
)
from app.agents.base import AgentContext, AgentResult, AgentStatus, build_result
from app.repositories import order_repository, ticket_repository
from app.utils.intent_rules import Intent as ChatIntent
from app.utils.order_status import CancellationDecision, OrderStatus, cancellation_decision
from app.services import rag_service
from app.utils.support_rules import is_hypothetical_question
from app.services.payment_guard import ensure_order_can_cancel
UNKNOWN_MESSAGE = (
    "I'm here to help you!\n\n"
    "I can assist you with:\n\n"
    "- Order cancellations\n"
    "- Product returns\n"
    "- Damaged or incorrect products\n"
    "- Refund-related questions\n"
    "- Support ticket tracking\n"
    "- Store policies\n\n"
    "Could you tell me a little more "
    "about what you need?"
)

def _complaint_acknowledgement(message: str) -> str:

    text = message.casefold()

    if any(word in text for word in (
        "damaged", "broken", "defective",
        "cracked", "not working",
    )):
        return (
            "I'm sorry to hear that your product "
            "is damaged or not working properly."
        )

    if any(word in text for word in (
        "wrong product", "wrong item",
        "wrong size", "wrong color",
    )):
        return (
            "I'm sorry you received the wrong item. "
            "I understand how frustrating that can be."
        )

    if any(word in text for word in (
        "not delivered", "not received",
        "not arrived", "late", "delayed",
    )):
        return (
            "I'm sorry you're experiencing "
            "a delivery issue."
        )

    if any(word in text for word in (
        "charged twice", "double charged",
        "overcharged", "payment",
    )):
        return (
            "I'm sorry you're experiencing "
            "a payment-related issue."
        )

    return (
        "I'm sorry you've had this experience. "
        "I'm here to help."
    )

def _error_message(exc: HTTPException) -> str:
    detail = exc.detail
    if isinstance(detail, dict):
        return str(detail.get("message", "Something went wrong"))
    return str(detail)


def handle_message(db: Session, user: User, message: str, order_id: int | None = None) -> SupportReply:
    intent = classify_intent(message)

    if order_id is None:
        order_id = extract_order_id(message)

    try:
        if intent == Intent.COMPLAINT:
            return _handle_ticket(db, user, "complaint", intent, message, order_id)

        if intent == Intent.RETURN_PRODUCT:
            return _handle_ticket(db, user, "return", intent, message, order_id)

        if intent == Intent.CANCEL_ORDER:
            return _handle_cancel(db, user, intent, message, order_id)

        if intent == Intent.TICKET_STATUS:
            return _handle_status(db, user, intent, message)

        if intent == Intent.FAQ:
            return _handle_faq(intent, message)

    except HTTPException as exc:
        # Business errors become a friendly reply. Real server errors still surface.
        if exc.status_code >= 500:
            raise

        return SupportReply(
            intent=intent.value,
            message=_error_message(exc),
            order_id=order_id,
            ok=False,
        )

    return SupportReply(
        intent=Intent.UNKNOWN.value,
        message=UNKNOWN_MESSAGE,
        needs_info=["details"],
    )


def _handle_ticket(
    db: Session,
    user: User,
    ticket_type: str,
    intent: Intent,
    message: str,
    order_id: int | None,
) -> SupportReply:

    if ticket_type == "return" and order_id is None:

        return SupportReply(
            intent=intent.value,
            ticket_type="return",
            message=(
                "I'd be happy to help with your return.\n\n"
                "Please share your order ID so I can "
                "check the available return options."
            ),
            needs_info=["order_id"],
        )

    ticket, created = support_service.create_ticket(
        db,
        user,
        ticket_type,
        message,
        order_id,
    )

    if ticket_type == "complaint":

        introduction = _complaint_acknowledgement(
            message
        )

    else:

        introduction = (
            "I can help you with your return request."
        )

    if created:

        response = (
            f"{introduction}\n\n"
            "Your support request has been "
            "successfully registered."
        )

    else:

        response = (
            f"{introduction}\n\n"
            "There is already an existing support "
            "request for this issue."
        )

    response += (
        f"\n\nTicket ID: #{ticket.id}\n"
        f"Type: {ticket.ticket_type.title()}\n"
        f"Status: "
        f"{ticket.status.replace('_', ' ').title()}\n"
        f"Priority: {ticket.priority.title()}"
    )

    if ticket.order_id is not None:

        response += (
            f"\nOrder ID: #{ticket.order_id}"
        )

    next_step = (
        "\n\nYou can check your request anytime "
        f"by asking 'status of ticket #{ticket.id}'."
    )

    if (
        ticket.order_id is None
        and ticket_type == "complaint"
    ):

        next_step += (
            "\n\nIf this issue relates to an order, "
            "please include its order ID when "
            "contacting our support team."
        )

    return SupportReply(
        intent=intent.value,
        message=response,
        next_step=next_step,
        ticket_id=ticket.id,
        ticket_type=ticket.ticket_type,
        priority=ticket.priority,
        status=ticket.status,
        order_id=ticket.order_id,
    )



def _handle_cancel(
    db: Session, user: User, intent: Intent, message: str, order_id: int | None
) -> SupportReply:

    if order_id is None:
        return SupportReply(
            intent=intent.value,
            message="Which order would you like to cancel? Please send the order number, "
                    "for example: cancel order #12",
            needs_info=["order_id"],
        )

    # All cancellation rules (delivered, shipped, duplicates, ownership) live in order_service
    result = order_service.cancel_order(db, order_id, CancelRequest(reason=message[:500]), user)

    if result.result == "cancelled":
        return SupportReply(
            intent=intent.value,
            message=result.message,
            next_step=f"Order #{order_id} is cancelled and the items are back in stock.",
            order_id=order_id,
            action_result="cancelled",
        )

    # Needs approval: a cancellation ticket was created, so classify its priority
    ticket = ticket_repository.get_by_id(db, result.ticket_id) if result.ticket_id else None

    if ticket:
        order = db.get(Order, order_id)

        ticket.priority = classify_priority(
            message, "cancellation", float(order.total_amount) if order else None
        )

        db.commit()
        db.refresh(ticket)

    return SupportReply(
        intent=intent.value,
        message=result.message,
        next_step=f"Your ticket number is #{result.ticket_id}. You can check its status any time.",
        ticket_id=result.ticket_id,
        ticket_type="cancellation",
        priority=ticket.priority if ticket else "medium",
        status="pending_approval",
        order_id=order_id,
        action_result="pending_approval",
    )

def _handle_status(
    db: Session,
    user: User,
    intent: Intent,
    message: str,
) -> SupportReply:

    ticket_id = extract_ticket_id(message)

    # Specific ticket status
    if ticket_id is not None:
        ticket = support_service.get_ticket_for_user(
            db, ticket_id, user
        )

        text = (
            f"Support Ticket #{ticket.id}\n\n"
            f"Type: {ticket.ticket_type.title()}\n"
            f"Status: {ticket.status.replace('_', ' ').title()}\n"
            f"Priority: {ticket.priority.title()}\n"
        )

        if ticket.order_id is not None:
            text += f"Order: #{ticket.order_id}\n"

        if ticket.admin_reply:
            text += (
                f"\nLatest reply from support: "
                f"{ticket.admin_reply}"
            )

        return SupportReply(
            intent=intent.value,
            message=text,
            ticket_id=ticket.id,
            ticket_type=ticket.ticket_type,
            priority=ticket.priority,
            status=ticket.status,
            order_id=ticket.order_id,
            tickets=[TicketOut.model_validate(ticket)],
        )

    # Retrieve authenticated customer's recent tickets
    recent = support_service.list_user_tickets(
        db, user, None, 1, 5
    )

    if not recent.items:
        return SupportReply(
            intent=intent.value,
            message=(
    "You don't have any support tickets yet.\n\n"
    "If you're experiencing an issue with "
    "a product, order or payment, please "
    "let me know. I'd be happy to help."
),
        )

    lines = []

    for ticket in recent.items:
        status = ticket.status.replace("_", " ").title()

        order_text = (
            f"#{ticket.order_id}"
            if ticket.order_id is not None
            else "Not linked"
        )

        lines.append(
            f"Ticket #{ticket.id}\n"
            f"Type: {ticket.ticket_type.title()}\n"
            f"Status: {status}\n"
            f"Priority: {ticket.priority.title()}\n"
            f"Order: {order_text}"
        )

    response = (
        f"You have {recent.total} support ticket(s).\n\n"
        f"Here are your latest {len(recent.items)} tickets:\n\n"
        + "\n\n".join(lines)
    )

    return SupportReply(
        intent=intent.value,
        message=response,
        next_step=(
            f"Ask 'status of ticket #{recent.items[0].id}' "
            "for more details."
        ),
        tickets=recent.items,
    )

def _handle_faq(intent: Intent, message: str) -> SupportReply:
    entry = match_faq(message)

    if entry is None:
        return SupportReply(
            intent=Intent.UNKNOWN.value,
            message=UNKNOWN_MESSAGE,
            needs_info=["details"],
        )

    return SupportReply(
        intent=intent.value,
        message=entry.answer,
    )
# ---------- Orchestrator entry point ----------

AGENT = "support"

def run(
    db: Session,
    user: User,
    ctx: AgentContext,
) -> AgentResult:
    """Entry point used by the orchestrator."""

    if ctx.intent == ChatIntent.CONFIRM:
        return _confirm_cancel(db, user, ctx)

    # Prevent hypothetical support questions from
    # triggering ticket creation or cancellation.
    if (
        ctx.intent in (
            ChatIntent.COMPLAINT,
            ChatIntent.RETURN_REQUEST,
            ChatIntent.ORDER_CANCEL,
        )
        and is_hypothetical_question(ctx.text)
    ):
        return _answer_faq(db, ctx)

    if ctx.intent == ChatIntent.ORDER_CANCEL:
        return _prepare_cancel(db, user, ctx)

    if ctx.intent == ChatIntent.FAQ:
        return _answer_faq(db, ctx)

    reply = handle_message(
        db,
        user,
        ctx.text,
        ctx.entities.order_id,
    )

    return _to_result(ctx, reply)

def _to_result(ctx: AgentContext, reply: SupportReply) -> AgentResult:
    if not reply.ok:
        status = AgentStatus.REJECTED
    elif reply.needs_info:
        status = AgentStatus.NEEDS_INFO
    else:
        status = AgentStatus.SUCCESS
    message = reply.message

    if reply.next_step:
        message += "\n\n" + reply.next_step.strip()
    data = reply.model_dump(mode="json", exclude_none=True, exclude={"message", "next_step", "ok", "intent"})
    data["support_intent"] = reply.intent
    return build_result(AGENT, ctx, status, message, data=data, needs_info=list(reply.needs_info))


def _prepare_cancel(
    db: Session,
    user: User,
    ctx: AgentContext,
) -> AgentResult:
    """
    Validate ownership, order status and payment
    before requesting cancellation confirmation.
    """

    order_id = ctx.entities.order_id

    if order_id is None:
        return build_result(
            AGENT,
            ctx,
            AgentStatus.NEEDS_INFO,
            "Which order would you like to cancel? "
            "Please send the order number, "
            "for example: cancel order #12",
            needs_info=["order_id"],
        )

    try:
        # Validate order ownership
        order = order_service.get_order_for_user(
            db,
            order_id,
            user,
        )

        current = OrderStatus(order.status)

        # Already cancelled
        if current == OrderStatus.CANCELLED:
            return build_result(
                AGENT,
                ctx,
                AgentStatus.REJECTED,
                f"Order #{order_id} is already cancelled.",
            )

        decision = cancellation_decision(current)

        # Delivered orders require return workflow
        if decision == CancellationDecision.NOT_ALLOWED:
            return build_result(
                AGENT,
                ctx,
                AgentStatus.REJECTED,
                f"Order #{order_id} is already delivered, "
                "so it cannot be cancelled. "
                f"You can request a return: return order #{order_id}",
            )

        # Check payment protection for direct cancellation
        if decision == CancellationDecision.DIRECT:

            locked_order = order_repository.get_for_update(
                db,
                order_id,
            )

            if locked_order is None:
                return build_result(
                    AGENT,
                    ctx,
                    AgentStatus.REJECTED,
                    "Order not found.",
                )

            db.refresh(locked_order)

            if (
                user.role != "admin"
                and locked_order.user_id != user.id
            ):
                return build_result(
                    AGENT,
                    ctx,
                    AgentStatus.REJECTED,
                    "Order not found.",
                )

            if locked_order.status != current.value:
                return build_result(
                    AGENT,
                    ctx,
                    AgentStatus.REJECTED,
                    "Order status has changed. Please try again.",
                )

            ensure_order_can_cancel(db, order_id)

        # Orders requiring admin approval
        if decision == CancellationDecision.NEEDS_APPROVAL:

            if order_repository.find_pending_cancellation(
                db,
                order_id,
            ):
                return build_result(
                    AGENT,
                    ctx,
                    AgentStatus.REJECTED,
                    f"A cancellation request for order #{order_id} "
                    "is already waiting for approval.",
                )

            message = (
                f"Order #{order_id} is {current.value}, "
                "so it cannot be cancelled immediately. "
                "I can send a cancellation request to our team "
                "for approval. "
                "Reply 'confirm' to send the request "
                "or 'no' to keep the order."
            )

        else:
            message = (
                f"Order #{order_id} is {current.value} "
                "and is currently eligible for cancellation. "
                "Reply 'confirm' to cancel it "
                "or 'no' to keep the order."
            )

        pending = {
            "type": "cancel_order",
            "order_id": order_id,
            "message": ctx.text[:500],
        }

        data = {
            "order_id": order_id,
            "order_status": current.value,
            "user_id": order.user_id,
        }

        return build_result(
            AGENT,
            ctx,
            AgentStatus.NEEDS_CONFIRMATION,
            message,
            data=data,
            pending_action=pending,
        )

    except HTTPException as exc:

        if exc.status_code >= 500:
            raise

        return build_result(
            AGENT,
            ctx,
            AgentStatus.REJECTED,
            _error_message(exc),
        )


def _confirm_cancel(db: Session, user: User, ctx: AgentContext) -> AgentResult:
    pending = ctx.pending or {}
    order_id = pending.get("order_id")
    if not isinstance(order_id, int):
        return build_result(
            AGENT, ctx, AgentStatus.REJECTED, "This confirmation is no longer valid. Please ask again."
        )
    try:
        # order_service.cancel_order checks ownership and status again inside a transaction
        reply = _handle_cancel(db, user, Intent.CANCEL_ORDER, pending.get("message") or "cancel", order_id)
    except HTTPException as exc:
        if exc.status_code >= 500:
            raise
        return build_result(AGENT, ctx, AgentStatus.REJECTED, _error_message(exc))
    return _to_result(ctx, reply)

def _answer_faq(
    db: Session,
    ctx: AgentContext,
) -> AgentResult:

    # Prefer uploaded policy documents.
    answer = rag_service.answer(db, ctx.text)

    if answer.found:

        return build_result(
            AGENT,
            ctx,
            AgentStatus.SUCCESS,
            answer.message,
            data={
                "sources": answer.sources,
                "mode": answer.mode,
            },
        )

    # Built-in FAQ fallback.
    entry = match_faq(ctx.text)

    if entry:

        message = (
            entry.answer
            + "\n\nSource: Built-in store FAQ."
        )

        return build_result(
            AGENT,
            ctx,
            AgentStatus.SUCCESS,
            message,
            data={
                "sources": [],
                "mode": "builtin_faq",
            },
        )

    # Never invent missing policy information.
    return build_result(
        AGENT,
        ctx,
        AgentStatus.SUCCESS,
        answer.message,
        data={
            "sources": [],
            "mode": answer.mode,
        },
    )
