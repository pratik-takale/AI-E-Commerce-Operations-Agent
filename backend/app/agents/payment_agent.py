
"""Read-only payment, refund and return tracking agent."""

from sqlalchemy.orm import Session

from app.agents.base import (
    AgentContext,
    AgentResult,
    AgentStatus,
    build_result,
    money,
)
from app.models import Order, User, SupportTicket
from app.repositories import payment_repository
from app.services import session_service
from app.utils.intent_rules import Intent


AGENT = "payment"


PAYMENT_HINTS = {
    "pending": "Payment has not been confirmed yet.",
    "authorized": "Payment is authorized but not yet captured.",
    "paid": "Payment has been successfully recorded.",
    "failed": "Payment was unsuccessful.",
    "cancelled": "Payment was cancelled.",
    "refund_pending": "Refund requires gateway confirmation.",
    "refunded": "Refund has been recorded as completed.",
}


METHOD_NAMES = {
    "cod": "Cash on Delivery",
    "razorpay": "Razorpay Online Payment",
}


RETURN_HINTS = {
    "open": "Your return request is awaiting review.",
    "in_progress": "Your return request is being processed.",
    "pending_approval": "Your return is awaiting approval.",
    "approved": "Your return request has been approved.",
    "rejected": "Your return request was rejected.",
    "resolved": "Your return process has been completed.",
    "closed": "Your return ticket is closed.",
}


def run(
    db: Session,
    user: User,
    ctx: AgentContext,
) -> AgentResult:

    supported = {
        Intent.PAYMENT_STATUS,
        Intent.PAYMENT_METHOD,
        Intent.REFUND_STATUS,
        Intent.RETURN_STATUS,
    }

    if ctx.intent not in supported:
        return build_result(
            AGENT,
            ctx,
            AgentStatus.REJECTED,
            "The Payment Agent cannot handle this request.",
        )

    if ctx.user_id != user.id:
        return build_result(
            AGENT,
            ctx,
            AgentStatus.REJECTED,
            "Access denied.",
        )

    order_id = ctx.entities.order_id

# Use the latest customer order when no order ID
# or contextual order ID is available.
    if order_id is None:

        latest_order = (
        db.query(Order)
        .filter(Order.user_id == user.id)
        .order_by(
            Order.created_at.desc(),
            Order.id.desc(),
        )
        .first()
    )

    if latest_order is None:
        return build_result(
            AGENT,
            ctx,
            AgentStatus.SUCCESS,
            "You have no orders yet.",
            data={"orders": []},
        )

    order_id = latest_order.id

    # Strict ownership validation.
    order = (
        db.query(Order)
        .filter(
            Order.id == order_id,
            Order.user_id == user.id,
        )
        .first()
    )

    if order is None:
        return build_result(
            AGENT,
            ctx,
            AgentStatus.REJECTED,
            "Order not found in your account.",
        )

    session_service.set_context(
        ctx.session_id,
        last_order_id=order.id,
        awaiting_order_id="false",
    )

    if ctx.intent == Intent.RETURN_STATUS:
        return _return_status(db, user, ctx, order)

    return _payment_status(db, ctx, order)


def _ask_order(
    db: Session,
    user: User,
    ctx: AgentContext,
) -> AgentResult:

    orders = (
        db.query(Order)
        .filter(Order.user_id == user.id)
        .order_by(Order.id.desc())
        .limit(5)
        .all()
    )

    if not orders:
        return build_result(
            AGENT,
            ctx,
            AgentStatus.SUCCESS,
            "You have no orders yet.",
        )

    lines = [
        f"- Order #{o.id}: {money(o.total_amount)} "
        f"({o.status})"
        for o in orders
    ]

    examples = {
        Intent.PAYMENT_STATUS: "payment status",
        Intent.PAYMENT_METHOD: "payment method",
        Intent.REFUND_STATUS: "refund status",
        Intent.RETURN_STATUS: "return status",
    }

    example = examples[ctx.intent]

    return build_result(
        AGENT,
        ctx,
        AgentStatus.NEEDS_INFO,
        "Here are your recent orders:\n\n"
        + "\n".join(lines)
        + f"\n\nPlease ask: '{example} for order #{orders[0].id}'.",
        needs_info=["order_id"],
    )


def _payment_status(
    db: Session,
    ctx: AgentContext,
    order: Order,
) -> AgentResult:

    payments = payment_repository.list_by_order(
        db, order.id
    )

    if not payments:
        return build_result(
            AGENT,
            ctx,
            AgentStatus.SUCCESS,
            f"No payment record is available for Order #{order.id}. "
            "Please contact customer support if you have already paid.",
            data={"order_id": order.id},
        )

    records = []
    lines = []

    for payment in payments:

        method = METHOD_NAMES.get(
            payment.payment_method,
            payment.payment_method,
        )

        status = payment.payment_status
        label = status.replace("_", " ").title()

        record = {
            "payment_id": payment.id,
            "payment_method": payment.payment_method,
            "payment_status": status,
            "amount": float(payment.amount),
            "currency": payment.currency,
        }

        records.append(record)

        if ctx.intent == Intent.PAYMENT_METHOD:
            lines.append(f"Payment method: {method}")

        elif ctx.intent == Intent.REFUND_STATUS:

            if status == "refunded":
                lines.append(
                    f"Refund completed: {money(payment.amount)}.\n"
                    "Your refund is recorded as completed. "
                    "Check your original payment account "
                    "or contact support for receipt confirmation."
                )

            elif status == "refund_pending":
                lines.append(
                    "Your refund is pending confirmation."
                )

            else:
                lines.append(
                    f"No completed refund is recorded. "
                    f"Payment status: {label}."
                )

        else:
            lines.append(
                f"Method: {method}\n"
                f"Amount: {money(payment.amount)}\n"
                f"Payment status: {label}\n"
                f"{PAYMENT_HINTS.get(status, 'Contact support for details.')}"
            )

    message = (
        f"Order #{order.id}\n\n"
        + "\n\n".join(lines)
    )

    return build_result(
        AGENT,
        ctx,
        AgentStatus.SUCCESS,
        message,
        data={
            "order_id": order.id,
            "order_status": order.status,
            "payments": records,
        },
    )


def _return_status(
    db: Session,
    user: User,
    ctx: AgentContext,
    order: Order,
) -> AgentResult:

    ticket = (
        db.query(SupportTicket)
        .filter(
            SupportTicket.order_id == order.id,
            SupportTicket.user_id == user.id,
            SupportTicket.ticket_type == "return",
        )
        .order_by(SupportTicket.id.desc())
        .first()
    )

    if ticket is None:
        return build_result(
            AGENT,
            ctx,
            AgentStatus.SUCCESS,
            f"No return request found for Order #{order.id}.",
            data={"order_id": order.id},
        )

    status = ticket.status

    message = (
        f"Return status for Order #{order.id}\n\n"
        f"Ticket ID: #{ticket.id}\n"
        f"Status: {status.replace('_', ' ').title()}\n"
        f"{RETURN_HINTS.get(status, 'Contact support for details.')}"
    )

    return build_result(
        AGENT,
        ctx,
        AgentStatus.SUCCESS,
        message,
        data={
            "order_id": order.id,
            "ticket_id": ticket.id,
            "return_status": status,
        },
    )
