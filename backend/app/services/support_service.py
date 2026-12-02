import math

from sqlalchemy.orm import Session

from app.models import Order, SupportTicket, User
from app.repositories import ticket_repository
from app.schemas.support import AdminTicketUpdate, TicketListOut, TicketOut
from app.utils.errors import fail
from app.utils.support_rules import classify_priority
from app.utils.ticket_workflow import (
    ACTIVE_STATUSES, ALLOWED_TRANSITIONS, TicketStatus, can_transition,
)

CREATED_MESSAGE = "Support ticket created successfully"
DUPLICATE_MESSAGE = "You already have an open ticket for this order"


def create_ticket(
    db: Session, user: User, ticket_type: str, issue: str, order_id: int | None
) -> tuple[SupportTicket, bool]:
    """Create a complaint or return ticket. Returns (ticket, created).
    If an active ticket of the same type already exists for the order, it is returned instead."""
    order: Order | None = None
    if order_id is not None:
        order = db.get(Order, order_id)
        # Another customer's order looks the same as a missing one
        if order is None or order.user_id != user.id:
            fail(404, "ORDER_NOT_FOUND", "Order not found")

    if ticket_type == "return":
        if order is None:
            fail(400, "ORDER_REQUIRED", "Please provide the order number for a return request")
        if order.status != "delivered":
            message = f"Only delivered orders can be returned. This order is currently {order.status}."
            if order.status != "cancelled":
                message += " If you no longer want it, you can request a cancellation instead."
            fail(400, "RETURN_NOT_ALLOWED", message)

    if order is not None:
        existing = ticket_repository.find_active_duplicate(db, user.id, order.id, ticket_type)
        if existing:
            return existing, False

    order_total = float(order.total_amount) if order else None
    priority = classify_priority(issue, ticket_type, order_total)
    ticket = ticket_repository.create(
        db, user.id, order.id if order else None, ticket_type, issue, priority
    )
    return ticket, True


def get_ticket_for_user(db: Session, ticket_id: int, user: User) -> SupportTicket:
    """Customers see only their own tickets. Admins see all. Others get 404."""
    ticket = ticket_repository.get_by_id(db, ticket_id)
    if ticket is None or (user.role != "admin" and ticket.user_id != user.id):
        fail(404, "TICKET_NOT_FOUND", "Ticket not found")
    return ticket


def _to_list(items: list[SupportTicket], total: int, page: int, page_size: int) -> TicketListOut:
    return TicketListOut(
        items=[TicketOut.model_validate(t) for t in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=math.ceil(total / page_size) if total else 0,
    )


def list_user_tickets(
    db: Session, user: User, status: TicketStatus | None, page: int, page_size: int
) -> TicketListOut:
    items, total = ticket_repository.list_by_user(
        db, user.id, status.value if status else None, page, page_size
    )
    return _to_list(items, total, page, page_size)


def admin_list_tickets(
    db: Session, status: TicketStatus | None, priority: str | None,
    ticket_type: str | None, page: int, page_size: int,
) -> TicketListOut:
    items, total = ticket_repository.list_all(
        db, status.value if status else None, priority, ticket_type, page, page_size
    )
    return _to_list(items, total, page, page_size)


def admin_update_ticket(db: Session, ticket_id: int, body: AdminTicketUpdate) -> SupportTicket:
    if body.status is None and body.priority is None and body.admin_reply is None:
        fail(400, "NOTHING_TO_UPDATE", "Send status, priority or admin_reply")

    try:
        ticket = ticket_repository.get_for_update(db, ticket_id)
        if ticket is None:
            fail(404, "TICKET_NOT_FOUND", "Ticket not found")

        current = TicketStatus(ticket.status)

        # Set the reply first, so a reply sent together with "resolved" counts
        if body.admin_reply is not None:
            ticket.admin_reply = body.admin_reply

        if body.priority is not None:
            if ticket.status not in ACTIVE_STATUSES:
                fail(400, "TICKET_FINISHED", "The priority of a finished ticket cannot be changed")
            ticket.priority = body.priority.value

        if body.status is not None:
            new = body.status
            if new == current:
                fail(400, "STATUS_UNCHANGED", f"Ticket is already {current.value}")
            if not can_transition(current, new):
                if current == TicketStatus.PENDING_APPROVAL and new == TicketStatus.APPROVED:
                    message = ("To approve a cancellation, set the order status to cancelled "
                               "(PATCH /api/v1/orders/{id}/status). The ticket is then approved automatically.")
                else:
                    message = f"Cannot change ticket status from {current.value} to {new.value}."
                allowed = sorted(s.value for s in ALLOWED_TRANSITIONS[current])
                fail(400, "INVALID_TICKET_TRANSITION", message, allowed_next=allowed)
            if new in (TicketStatus.RESOLVED, TicketStatus.REJECTED) and not ticket.admin_reply:
                fail(400, "REPLY_REQUIRED", "Add an admin_reply before resolving or rejecting a ticket")
            ticket.status = new.value

        db.commit()
    except Exception:
        db.rollback()
        raise

    db.refresh(ticket)
    return ticket