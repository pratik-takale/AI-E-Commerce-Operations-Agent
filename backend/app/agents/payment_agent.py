
"""Customer-friendly read-only payment,
refund and return tracking agent."""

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


METHOD_NAMES = {
    "cod": "Cash on Delivery",
    "razorpay": "Razorpay Online Payment",
}


PAYMENT_HINTS = {
    "pending": (
        "Your payment has not been confirmed yet. "
        "If you have already paid, please check "
        "your payment account before paying again."
    ),

    "authorized": (
        "Your payment has been authorized "
        "but final confirmation is still pending."
    ),

    "paid": (
        "Good news! Your payment has been "
        "successfully recorded."
    ),

    "failed": (
        "Sorry, your payment was unsuccessful. "
        "Please check whether any amount was "
        "deducted before attempting another payment."
    ),

    "cancelled": (
        "Your payment has been cancelled."
    ),

    "refund_pending": (
        "Your refund is awaiting confirmation. "
        "It has not yet been marked as completed."
    ),

    "refunded": (
        "Your refund has been recorded "
        "as completed."
    ),
}


RETURN_HINTS = {
    "open": (
        "We've received your return request. "
        "Our support team will review it."
    ),

    "in_progress": (
        "Your return request is currently "
        "being processed by our team."
    ),

    "pending_approval": (
        "Your return request is awaiting approval."
    ),

    "approved": (
        "Good news! Your return request "
        "has been approved."
    ),

    "rejected": (
        "Sorry, your return request was not approved. "
        "Please check the support team's response "
        "for more information."
    ),

    "resolved": (
        "Your return request has been marked "
        "as resolved."
    ),

    "closed": (
        "Your return support ticket is now closed."
    ),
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
            (
                "I can help you check payment, "
                "refund and return information."
            ),
        )

    # Strict customer identity validation.
    if ctx.user_id != user.id:

        return build_result(
            AGENT,
            ctx,
            AgentStatus.REJECTED,
            "Access denied.",
        )

    order_id = ctx.entities.order_id

    # Use latest order only when no order ID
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
                (
                    "You haven't placed any orders yet.\n\n"
                    "Once you place an order, I can "
                    "help you track its payment, "
                    "refund and return status.\n\n"
                    "Would you like help finding "
                    "a product?"
                ),
                data={"orders": []},
            )

        order_id = latest_order.id

    # Always verify order ownership.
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
            (
                "Sorry, I couldn't find that order "
                "in your account.\n\n"
                "Please check your order ID "
                "on the My Orders page."
            ),
        )

    session_service.set_context(
        ctx.session_id,
        last_order_id=order.id,
        awaiting_order_id="false",
    )

    if ctx.intent == Intent.RETURN_STATUS:

        return _return_status(
            db, user, ctx, order
        )

    return _payment_status(
        db, ctx, order
    )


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
            "You haven't placed any orders yet.",
        )

    lines = [
        f"- Order #{order.id}: "
        f"{money(order.total_amount)} "
        f"({order.status.title()})"
        for order in orders
    ]

    return build_result(
        AGENT,
        ctx,
        AgentStatus.NEEDS_INFO,
        (
            "I'd be happy to help!\n\n"
            "Here are your recent orders:\n\n"
            + "\n".join(lines)
            + "\n\nWhich order would you "
            "like me to check?"
        ),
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
            (
                f"I checked Order #{order.id}, "
                "but no payment record is "
                "currently available.\n\n"
                "If you have already paid, "
                "please contact our support team "
                "before making another payment."
            ),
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

        label = status.replace(
            "_", " "
        ).title()

        amount = money(payment.amount)

        records.append({
            "payment_id": payment.id,
            "payment_method": payment.payment_method,
            "payment_status": status,
            "amount": float(payment.amount),
            "currency": payment.currency,
        })

        # Payment method query.
        if ctx.intent == Intent.PAYMENT_METHOD:

            response = (
                f"Payment method: {method}\n"
                f"Amount: {amount}\n"
                f"Payment status: {label}"
            )

            if (
                payment.payment_method == "cod"
                and status == "pending"
            ):

                response += (
                    "\n\nCash on Delivery is selected, "
                    "and payment has not yet been "
                    "recorded as collected."
                )

            lines.append(response)

        # Refund status query.
        elif ctx.intent == Intent.REFUND_STATUS:

            if status == "refunded":

                response = (
                    "Good news! Your refund has "
                    "been recorded as completed.\n\n"
                    f"Refund amount: {amount}\n"
                    f"Payment method: {method}\n"
                    "Refund status: Completed\n\n"
                    "Please check your payment "
                    "account or contact support "
                    "for receipt confirmation."
                )

            elif status == "refund_pending":

                response = (
                    "Your refund is currently "
                    "awaiting confirmation.\n\n"
                    f"Payment amount: {amount}\n"
                    "Refund status: Pending\n\n"
                    "The refund has not yet been "
                    "confirmed as completed."
                )

            else:

                response = (
                    "I checked your payment record. "
                    "There is no completed refund "
                    "recorded at the moment.\n\n"
                    f"Payment method: {method}\n"
                    f"Payment status: {label}\n\n"
                    "If you have requested a refund, "
                    "I can help you check your "
                    "return or support ticket status."
                )

            lines.append(response)

        # General payment status query.
        else:

            hint = PAYMENT_HINTS.get(
                status,
                "Please contact support for details.",
            )

            # COD pending is not a failed payment.
            if (
                payment.payment_method == "cod"
                and status == "pending"
            ):

                hint = (
                    "You've selected Cash on Delivery. "
                    "Payment has not yet been recorded "
                    "as collected."
                )

            response = (
                f"Payment method: {method}\n"
                f"Amount: {amount}\n"
                f"Payment status: {label}\n\n"
                f"{hint}"
            )

            lines.append(response)

    heading = {
        Intent.PAYMENT_STATUS: "Payment details",
        Intent.PAYMENT_METHOD: "Payment method",
        Intent.REFUND_STATUS: "Refund update",
    }.get(ctx.intent, "Payment details")

    message = (
        f"Here is your {heading.lower()} "
        f"for Order #{order.id}.\n\n"
        + "\n\n---\n\n".join(lines)
        + "\n\nIs there anything else "
        "I can help you with?"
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

        message = (
            f"I couldn't find an existing return "
            f"request for Order #{order.id}.\n\n"
            f"Current order status: "
            f"{order.status.title()}."
        )

        if order.status == "delivered":

            message += (
                "\n\nIf you'd like to request a return, "
                f"you can ask: Return order #{order.id}."
            )

        else:

            message += (
                "\n\nReturn requests are available "
                "for delivered orders, subject "
                "to applicable eligibility rules."
            )

        return build_result(
            AGENT,
            ctx,
            AgentStatus.SUCCESS,
            message,
            data={"order_id": order.id},
        )

    status = ticket.status

    message = (
        f"Here is your return update "
        f"for Order #{order.id}.\n\n"
        f"Ticket ID: #{ticket.id}\n"
        f"Return status: "
        f"{status.replace('_', ' ').title()}\n\n"
        f"{RETURN_HINTS.get(status, 'Please contact support for details.')}"
    )

    if ticket.admin_reply:

        message += (
            "\n\nLatest update from our support team:\n"
            f"{ticket.admin_reply}"
        )

    message += (
        "\n\nYou can also ask me to check "
        "your refund status."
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
