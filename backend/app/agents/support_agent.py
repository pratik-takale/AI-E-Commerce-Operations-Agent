"""Support Agent: understands a customer message and creates tickets, cancels orders,
reports ticket status or answers FAQs. Rule-based for now; an LLM classifier can replace
classify_intent() later without changing the rest."""
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Order, User
from app.repositories import ticket_repository
from app.schemas.order import CancelRequest
from app.schemas.support import SupportReply, TicketOut
from app.services import order_service, support_service
from app.utils.faq import match_faq
from app.utils.support_rules import (
    Intent, classify_intent, classify_priority, extract_order_id, extract_ticket_id,
)

UNKNOWN_MESSAGE = (
    "I can help with complaints, returns, cancellations, ticket status and common questions. "
    "Could you tell me a bit more about what you need?"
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
        return SupportReply(intent=intent.value, message=_error_message(exc), order_id=order_id)

    return SupportReply(intent=Intent.UNKNOWN.value, message=UNKNOWN_MESSAGE, needs_info=["details"])


def _handle_ticket(
    db: Session, user: User, ticket_type: str, intent: Intent, message: str, order_id: int | None
) -> SupportReply:
    if ticket_type == "return" and order_id is None:
        return SupportReply(
            intent=intent.value,
            ticket_type="return",
            message="Which order would you like to return? Please send the order number, "
                    "for example: return order #12",
            needs_info=["order_id"],
        )

    ticket, created = support_service.create_ticket(db, user, ticket_type, message, order_id)

    next_step = f"Your ticket number is #{ticket.id}. Our team will review it and update the status."
    if ticket.order_id is None and ticket_type == "complaint":
        next_step += " Tip: include your order number next time so we can investigate faster."

    return SupportReply(
        intent=intent.value,
        message=support_service.CREATED_MESSAGE if created else support_service.DUPLICATE_MESSAGE,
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


def _handle_status(db: Session, user: User, intent: Intent, message: str) -> SupportReply:
    ticket_id = extract_ticket_id(message)

    if ticket_id is not None:
        ticket = support_service.get_ticket_for_user(db, ticket_id, user)
        text = (
            f"Ticket #{ticket.id} ({ticket.ticket_type}) is {ticket.status.replace('_', ' ')}. "
            f"Priority: {ticket.priority}."
        )
        if ticket.admin_reply:
            text += f" Latest reply from support: {ticket.admin_reply}"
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

    recent = support_service.list_user_tickets(db, user, None, 1, 5)
    if recent.total == 0:
        return SupportReply(intent=intent.value, message="You have no support tickets yet.")
    return SupportReply(
        intent=intent.value,
        message=f"You have {recent.total} ticket(s). Here are the latest {len(recent.items)}.",
        next_step="Send 'status of ticket <number>' for details.",
        tickets=recent.items,
    )


def _handle_faq(intent: Intent, message: str) -> SupportReply:
    entry = match_faq(message)
    if entry is None:
        return SupportReply(intent=Intent.UNKNOWN.value, message=UNKNOWN_MESSAGE, needs_info=["details"])
    return SupportReply(intent=intent.value, message=entry.answer)