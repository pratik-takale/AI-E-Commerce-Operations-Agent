
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Payment
from app.utils.payment_status import (
    PaymentMethod,
    PaymentStatus,
)


def _fail(code: str, message: str):
    raise HTTPException(
        status_code=409,
        detail={
            "code": code,
            "message": message,
        },
    )


def ensure_order_can_progress(
    db: Session,
    order_id: int,
) -> None:

    payments = (
        db.query(Payment)
        .filter(Payment.order_id == order_id)
        .all()
    )

    online_payments = [
        payment
        for payment in payments
        if payment.payment_method
        == PaymentMethod.RAZORPAY.value
    ]

    # Preserve legacy and COD orders
    if not online_payments:
        return

    if not any(
        payment.payment_status == PaymentStatus.PAID.value
        for payment in online_payments
    ):
        _fail(
            "PAYMENT_REQUIRED",
            "Online payment must be completed "
            "before processing this order.",
        )


def ensure_order_can_cancel(
    db: Session,
    order_id: int,
) -> None:
    """
    Validate cancellation while the order row is locked.
    """

    payments = (
        db.query(Payment)
        .filter(Payment.order_id == order_id)
        .order_by(Payment.id)
        .with_for_update()
        .populate_existing()
        .all()
    )

    for payment in payments:

        status = payment.payment_status

        if status in {
            PaymentStatus.PAID.value,
            PaymentStatus.REFUND_PENDING.value,
        }:
            _fail(
                "REFUND_REQUIRED",
                "Payment must be refunded before cancellation.",
            )

        if status in {
            PaymentStatus.REFUNDED.value,
            PaymentStatus.CANCELLED.value,
        }:
            continue

        if payment.payment_method == PaymentMethod.COD.value:
            if status == PaymentStatus.PENDING.value:
                continue

            _fail(
                "PAYMENT_RECONCILIATION_REQUIRED",
                "COD payment requires reconciliation.",
            )

        if payment.payment_method != PaymentMethod.RAZORPAY.value:
            _fail(
                "INVALID_PAYMENT_METHOD",
                "Unsupported payment method.",
            )

        if (
            payment.gateway_creation_state is not None
            or payment.razorpay_order_id
            or payment.razorpay_payment_id
            or status == PaymentStatus.AUTHORIZED.value
        ):
            _fail(
                "PAYMENT_RECONCILIATION_REQUIRED",
                "Gateway payment must be reconciled "
                "before cancellation.",
            )

        if status not in {
            PaymentStatus.PENDING.value,
            PaymentStatus.FAILED.value,
        }:
            _fail(
                "INVALID_PAYMENT_STATUS",
                "Payment cannot be cancelled in its current state.",
            )


def mark_order_payments_cancelled(
    db: Session,
    order_id: int,
) -> None:
    """
    Update payment records in the existing order transaction.
    This function does not commit.
    """

    ensure_order_can_cancel(db, order_id)

    payments = (
        db.query(Payment)
        .filter(Payment.order_id == order_id)
        .order_by(Payment.id)
        .with_for_update()
        .all()
    )

    for payment in payments:

        if payment.payment_status in {
            PaymentStatus.PENDING.value,
            PaymentStatus.FAILED.value,
        }:
            payment.payment_status = (
                PaymentStatus.CANCELLED.value
            )

            payment.failure_reason = (
                "Order cancelled before payment collection."
            )

    db.flush()
