
import math

from sqlalchemy.orm import Session

from app.models import Order, Payment, SupportTicket, User
from app.utils.payment_status import PaymentStatus
from app.repositories import ticket_repository, order_repository
from app.schemas.support import (
    AdminTicketUpdate,
    TicketListOut,
    TicketOut,
)
from app.utils.errors import fail
from app.utils.support_rules import classify_priority
from app.utils.ticket_workflow import (
    ACTIVE_STATUSES,
    ALLOWED_TRANSITIONS,
    RETURN_TRANSITIONS,
    TicketStatus,
    can_transition,
    can_return_transition,
)


CREATED_MESSAGE = "Support ticket created successfully"
DUPLICATE_MESSAGE = "You already have an open ticket for this order"


# ==================================================
# Create Support Ticket
# ==================================================

def create_ticket(
    db: Session,
    user: User,
    ticket_type: str,
    issue: str,
    order_id: int | None,
) -> tuple[SupportTicket, bool]:

    order: Order | None = None

    if order_id is not None:

        order = order_repository.get_for_update(
    db,
    order_id,
)

    if order is not None:
        db.refresh(order)

        # Validate customer ownership
        if order is None or order.user_id != user.id:
            fail(
                404,
                "ORDER_NOT_FOUND",
                "Order not found",
            )

    # Validate return request
    if ticket_type == "return":

        if order is None:
            fail(
                400,
                "ORDER_REQUIRED",
                "Please provide the order number for a return request",
            )

        if order.status != "delivered":

            message = (
                "Only delivered orders can be returned. "
                f"This order is currently {order.status}."
            )

            if order.status != "cancelled":
                message += (
                    " If you no longer want it, "
                    "you can request a cancellation instead."
                )

            fail(
                400,
                "RETURN_NOT_ALLOWED",
                message,
            )

    # Prevent another return after a completed return.
    if ticket_type == "return" and order is not None:

        completed_return = (
            db.query(SupportTicket)
            .filter(
                SupportTicket.order_id == order.id,
                SupportTicket.ticket_type == "return",
                SupportTicket.status.in_(
                    ["resolved", "closed"]
                ),
            )
            .first()
        )

        if completed_return is not None:
            fail(
                409,
                "RETURN_ALREADY_COMPLETED",
                "A return has already been completed for this order.",
            )

    # Prevent duplicate active tickets
    if order is not None:

        existing = ticket_repository.find_active_duplicate(
            db,
            user.id,
            order.id,
            ticket_type,
        )

        if existing:
            return existing, False

    order_total = (
        float(order.total_amount)
        if order
        else None
    )

    priority = classify_priority(
        issue,
        ticket_type,
        order_total,
    )

    ticket = ticket_repository.create(
        db,
        user.id,
        order.id if order else None,
        ticket_type,
        issue,
        priority,
    )

    return ticket, True


# ==================================================
# Get Ticket Details
# ==================================================

def get_ticket_for_user(
    db: Session,
    ticket_id: int,
    user: User,
) -> SupportTicket:

    ticket = ticket_repository.get_by_id(
        db,
        ticket_id,
    )

    if ticket is None or (
        user.role != "admin"
        and ticket.user_id != user.id
    ):
        fail(
            404,
            "TICKET_NOT_FOUND",
            "Ticket not found",
        )

    return ticket


# ==================================================
# Ticket Pagination
# ==================================================

def _to_list(
    items: list[SupportTicket],
    total: int,
    page: int,
    page_size: int,
) -> TicketListOut:

    return TicketListOut(
        items=[
            TicketOut.model_validate(ticket)
            for ticket in items
        ],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=(
            math.ceil(total / page_size)
            if total
            else 0
        ),
    )


# ==================================================
# Customer Ticket List
# ==================================================

def list_user_tickets(
    db: Session,
    user: User,
    status: TicketStatus | None,
    page: int,
    page_size: int,
) -> TicketListOut:

    items, total = ticket_repository.list_by_user(
        db,
        user.id,
        status.value if status else None,
        page,
        page_size,
    )

    return _to_list(
        items,
        total,
        page,
        page_size,
    )


# ==================================================
# Admin Ticket List
# ==================================================

def admin_list_tickets(
    db: Session,
    status: TicketStatus | None,
    priority: str | None,
    ticket_type: str | None,
    page: int,
    page_size: int,
) -> TicketListOut:

    items, total = ticket_repository.list_all(
        db,
        status.value if status else None,
        priority,
        ticket_type,
        page,
        page_size,
    )

    return _to_list(
        items,
        total,
        page,
        page_size,
    )


# ==================================================
# Admin Update Ticket
# ==================================================

def admin_update_ticket(
    db: Session,
    ticket_id: int,
    body: AdminTicketUpdate,
) -> SupportTicket:

    if (
        body.status is None
        and body.priority is None
        and body.admin_reply is None
    ):
        fail(
            400,
            "NOTHING_TO_UPDATE",
            "Send status, priority or admin_reply",
        )

    try:

        # Lock the order before locking a return ticket.
        initial_ticket = ticket_repository.get_by_id(
            db, ticket_id
        )

        if (
            initial_ticket is not None
            and initial_ticket.ticket_type == "return"
            and initial_ticket.order_id is not None
        ):
            locked_order = order_repository.get_for_update(
                db, initial_ticket.order_id
            )

            if locked_order is None:
                fail(
                    404,
                    "ORDER_NOT_FOUND",
                    "Order not found.",
                )

        # Lock ticket to prevent concurrent updates
        ticket = ticket_repository.get_for_update(
            db,
            ticket_id,
        )

        if ticket is None:
            fail(
                404,
                "TICKET_NOT_FOUND",
                "Ticket not found",
            )

        db.refresh(ticket)

        current = TicketStatus(ticket.status)

        # ------------------------------------------
        # Update Admin Reply
        # ------------------------------------------

        if body.admin_reply is not None:
            ticket.admin_reply = body.admin_reply

        # ------------------------------------------
        # Update Ticket Priority
        # ------------------------------------------

        if body.priority is not None:

            if ticket.status not in ACTIVE_STATUSES:
                fail(
                    400,
                    "TICKET_FINISHED",
                    "The priority of a finished ticket cannot be changed",
                )

            ticket.priority = body.priority.value

        # ------------------------------------------
        # Update Ticket Status
        # ------------------------------------------

        if body.status is not None:

            new = body.status

            # Do not reject a return after refund initiation.
            if (
                ticket.ticket_type == "return"
                and new == TicketStatus.REJECTED
                and ticket.order_id is not None
            ):
                refund_exists = (
                    db.query(Payment)
                    .filter(
                        Payment.order_id == ticket.order_id,
                        Payment.payment_status.in_(
                            [
                                PaymentStatus.REFUND_PENDING.value,
                                PaymentStatus.REFUNDED.value,
                            ]
                        ),
                    )
                    .first()
                )

                if refund_exists is not None:
                    fail(
                        409,
                        "RETURN_REFUND_IN_PROGRESS",
                        "Cannot reject a return after "
                        "refund initiation.",
                    )

            if (
                ticket.ticket_type == "return"
                and new == TicketStatus.RESOLVED
            ):
                fail(
                    409,
                    "RETURN_COMPLETION_REQUIRED",
                    "Use the complete-return API after refund.",
                )

            if new == current:
                fail(
                    400,
                    "STATUS_UNCHANGED",
                    f"Ticket is already {current.value}",
                )

            # Identify return ticket
            is_return = ticket.ticket_type == "return"

            # Select the correct workflow
            transitions = (
                RETURN_TRANSITIONS
                if is_return
                else ALLOWED_TRANSITIONS
            )

            # Validate status transition
            allowed_transition = (
                can_return_transition(current, new)
                if is_return
                else can_transition(current, new)
            )

            if not allowed_transition:

                if (
                    is_return
                    and new == TicketStatus.RESOLVED
                ):
                    message = (
                        "Return tickets must be completed "
                        "through the dedicated return and "
                        "refund process."
                    )

                elif (
                    ticket.ticket_type == "cancellation"
                    and current == TicketStatus.PENDING_APPROVAL
                    and new == TicketStatus.APPROVED
                ):
                    message = (
                        "To approve a cancellation, set "
                        "the order status to cancelled "
                        "(PATCH /api/v1/orders/{id}/status). "
                        "The ticket is then approved automatically."
                    )

                else:
                    message = (
                        f"Cannot change ticket status "
                        f"from {current.value} "
                        f"to {new.value}."
                    )

                allowed = sorted(
                    status.value
                    for status in transitions[current]
                )

                fail(
                    400,
                    "INVALID_TICKET_TRANSITION",
                    message,
                    allowed_next=allowed,
                )

            # Require admin reply before rejection or resolution
            if new in (
                TicketStatus.RESOLVED,
                TicketStatus.REJECTED,
            ):

                if not (
                    ticket.admin_reply
                    and ticket.admin_reply.strip()
                ):
                    fail(
                        400,
                        "REPLY_REQUIRED",
                        "Add an admin_reply before resolving or rejecting a ticket",
                    )

            ticket.status = new.value

        db.commit()

    except Exception:
        db.rollback()
        raise

    db.refresh(ticket)

    return ticket
