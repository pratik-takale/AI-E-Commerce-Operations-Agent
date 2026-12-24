
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.config import settings
from app.models import Payment, Order
from app.repositories import (
    order_repository,
    payment_repository,
)
from app.services import order_service
from app.utils.payment_status import (
    PaymentMethod,
    PaymentStatus,
)
from app.utils.order_status import OrderStatus


logger = logging.getLogger(__name__)


def recover_expired_payments(
    db: Session,
    limit: int = 100,
) -> dict:

    cutoff = datetime.now(timezone.utc) - timedelta(
        seconds=settings.PAYMENT_RESERVATION_TTL_SECONDS
    )

    candidates = (
        db.query(Payment.id, Payment.order_id)
        .join(Order, Order.id == Payment.order_id)
        .filter(
            Payment.payment_method
            == PaymentMethod.RAZORPAY.value,

            Payment.payment_status
            == PaymentStatus.PENDING.value,

            Payment.created_at <= cutoff,

            Payment.razorpay_order_id.is_(None),

            Payment.gateway_creation_state.is_(None),

            Order.status == OrderStatus.PENDING.value,
        )
        .order_by(Payment.id)
        .limit(limit)
        .all()
    )

    candidates = [
        (row.id, row.order_id)
        for row in candidates
    ]

    db.rollback()

    recovered = 0
    skipped = 0
    failed = 0

    for payment_id, order_id in candidates:

        try:
            order = order_repository.get_for_update(
                db, order_id
            )

            if order is None:
                skipped += 1
                db.rollback()
                continue

            db.refresh(order)

            payment = payment_repository.get_for_update(
                db, payment_id
            )

            if payment is None:
                skipped += 1
                db.rollback()
                continue

            db.refresh(payment)

            # Revalidate after acquiring locks
            if (
                payment.order_id != order.id
                or payment.payment_method
                != PaymentMethod.RAZORPAY.value
                or payment.payment_status
                != PaymentStatus.PENDING.value
                or payment.razorpay_order_id is not None
                or payment.razorpay_payment_id is not None
                or payment.gateway_creation_state is not None
                or payment.created_at > cutoff
                or order.status != OrderStatus.PENDING.value
            ):
                skipped += 1
                db.rollback()
                continue

            # Reuse existing protected cancellation workflow
            order_service.update_status(
                db,
                order.id,
                OrderStatus.CANCELLED,
            )

            recovered += 1

        except Exception:
            db.rollback()

            failed += 1

            logger.exception(
                "Payment recovery failed for payment %s",
                payment_id,
            )

    return {
        "checked": len(candidates),
        "recovered": recovered,
        "skipped": skipped,
        "failed": failed,
    }
def recover_stale_gateway_creations(
    db: Session,
    limit: int = 100,
) -> dict:

    if not 1 <= limit <= 1000:
        raise ValueError("Invalid recovery batch size")

    cutoff = datetime.now(timezone.utc) - timedelta(
        seconds=settings.GATEWAY_CREATION_STALE_SECONDS
    )

    try:
        payments = (
            db.query(Payment)
            .filter(
                Payment.payment_method
                == PaymentMethod.RAZORPAY.value,

                Payment.payment_status
                == PaymentStatus.PENDING.value,

                Payment.gateway_creation_state
                == "creating",

                Payment.gateway_creation_started_at.is_not(None),

                Payment.gateway_creation_started_at <= cutoff,

                Payment.razorpay_order_id.is_(None),

                Payment.razorpay_payment_id.is_(None),
            )
            .order_by(Payment.id)
            .limit(limit)
            .populate_existing()
            .with_for_update(skip_locked=True)
            .all()
        )

        marked_unknown = 0

        for payment in payments:
            payment.gateway_creation_state = "unknown"

            payment.failure_reason = (
                "Gateway creation exceeded the recovery timeout. "
                "Manual reconciliation required."
            )

            marked_unknown += 1

        db.commit()

        logger.info(
            "Stale gateway recovery completed: marked_unknown=%s",
            marked_unknown,
        )

        return {
            "checked": len(payments),
            "marked_unknown": marked_unknown,
        }

    except Exception:
        db.rollback()

        logger.exception(
            "Stale gateway recovery failed"
        )

        raise