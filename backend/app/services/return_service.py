
import logging

from sqlalchemy.orm import Session

from app.models import Payment, SupportTicket
from app.repositories import order_repository
from app.services import order_service, cache_service
from app.utils.errors import fail
from app.utils.payment_status import PaymentStatus


logger = logging.getLogger(__name__)


def complete_return(
    db: Session,
    ticket_id: int,
    product_received: bool,
    restock: bool,
) -> SupportTicket:

    restored_ids: list[int] = []

    if not product_received:
        fail(
            400,
            "PRODUCT_NOT_RECEIVED",
            "Confirm that the returned product has been received.",
        )

    try:
        ticket = db.get(SupportTicket, ticket_id)

        if not ticket or ticket.ticket_type != "return":
            fail(
                404,
                "RETURN_NOT_FOUND",
                "Return ticket not found.",
            )

        if not ticket.order_id:
            fail(
                400,
                "ORDER_REQUIRED",
                "Return ticket has no associated order.",
            )

        # Lock order first
        order = order_repository.get_for_update(
            db, ticket.order_id
        )

        if not order:
            fail(404, "ORDER_NOT_FOUND", "Order not found.")

        db.refresh(order)

        # Lock ticket
        ticket = (
            db.query(SupportTicket)
            .filter(SupportTicket.id == ticket_id)
            .with_for_update()
            .populate_existing()
            .first()
        )

        if (
            not ticket
            or ticket.ticket_type != "return"
            or ticket.order_id != order.id
            or ticket.user_id != order.user_id
        ):
            fail(
                409,
                "RETURN_MISMATCH",
                "Return ticket does not match the order.",
            )

        # Safe retry
        if ticket.status in {"resolved", "closed"}:
            db.commit()
            return ticket

        if ticket.status != "in_progress":
            fail(
                409,
                "RETURN_NOT_ACCEPTED",
                "Admin must accept the return first.",
            )

        if order.status != "delivered":
            fail(
                409,
                "RETURN_NOT_ALLOWED",
                "Only delivered orders can be returned.",
            )

        # Prevent another return for the same order
        previous = (
            db.query(SupportTicket)
            .filter(
                SupportTicket.order_id == order.id,
                SupportTicket.ticket_type == "return",
                SupportTicket.id != ticket.id,
                SupportTicket.status.in_(
                    ["resolved", "closed"]
                ),
            )
            .first()
        )

        if previous:
            fail(
                409,
                "RETURN_ALREADY_COMPLETED",
                "This order has already been returned.",
            )

        payments = (
            db.query(Payment)
            .filter(Payment.order_id == order.id)
            .order_by(Payment.id)
            .with_for_update()
            .populate_existing()
            .all()
        )

        if not payments:
            fail(
                409,
                "PAYMENT_RECORD_REQUIRED",
                "Payment record requires manual review.",
            )

        if not any(
            p.payment_status == PaymentStatus.REFUNDED.value
            for p in payments
        ):
            fail(
                409,
                "REFUND_REQUIRED",
                "Complete the refund before resolving the return.",
            )

        if any(
            p.payment_status not in {
                PaymentStatus.REFUNDED.value,
                PaymentStatus.CANCELLED.value,
            }
            for p in payments
        ):
            fail(
                409,
                "PAYMENT_RECONCILIATION_REQUIRED",
                "All payment records must be reconciled.",
            )

        # Restore only inspected, resellable products
        if restock:
            restored_ids = order_service._restore_stock(
                db, order
            )

        ticket.status = "resolved"

        ticket.admin_reply = (
            "Return received and refund completed. "
            + (
                "Products restored to inventory."
                if restock
                else "Products were not restored to inventory."
            )
        )

        # Stock restoration and ticket resolution
        # happen in the same transaction.
        db.commit()

    except Exception:
        db.rollback()
        raise

    if restored_ids:
        try:
            cache_service.invalidate_products(restored_ids)
        except Exception:
            logger.exception(
                "Return completed but cache invalidation failed."
            )

    db.refresh(ticket)

    return ticket
