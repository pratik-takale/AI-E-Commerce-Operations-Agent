
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.repositories import (
    payment_repository,
    order_repository,
)
from app.schemas.payment import PaymentOut
from app.services import razorpay_service
from app.utils.payment_status import (
    PaymentMethod,
    PaymentStatus,
)
from app.utils.order_status import OrderStatus

def _fail(status_code: int, code: str, message: str):
    raise HTTPException(
        status_code=status_code,
        detail={
            "code": code,
            "message": message,
        },
    )

def reconcile_gateway_order(
    db: Session,
    payment_id: int,
    razorpay_order_id: str,
) -> PaymentOut:

    # Fetch gateway information before acquiring locks
    gateway_order = razorpay_service.fetch_gateway_order(
        razorpay_order_id
    )

    try:
        payment = payment_repository.get_by_id(
            db, payment_id
        )

        if not payment:
            _fail(
                404,
                "PAYMENT_NOT_FOUND",
                "Payment not found.",
            )

        order = order_repository.get_for_update(
            db, payment.order_id
        )

        if not order:
            _fail(
                404,
                "ORDER_NOT_FOUND",
                "Order not found.",
            )

        db.refresh(order)

        payment = payment_repository.get_for_update(
            db, payment_id
        )

        if not payment:
            _fail(
                404,
                "PAYMENT_NOT_FOUND",
                "Payment not found.",
            )

        db.refresh(payment)

        if payment.order_id != order.id:
            _fail(
                409,
                "ORDER_MISMATCH",
                "Payment order mismatch.",
            )

        if payment.payment_method != PaymentMethod.RAZORPAY.value:
            _fail(
                400,
                "INVALID_PAYMENT_METHOD",
                "Razorpay payment required.",
            )

        if payment.gateway_creation_state != "unknown":
            _fail(
                409,
                "INVALID_GATEWAY_STATE",
                "Payment is not ready for manual reconciliation.",
            )

        if (
            order.status != OrderStatus.PENDING.value
            or payment.payment_status != PaymentStatus.PENDING.value
        ):
            _fail(
                409,
                "INVALID_PAYMENT_STATE",
                "Order or payment is not pending.",
            )

        expected_receipt = f"tn_{order.id}_{payment.id}"

        if gateway_order.get("id") != razorpay_order_id:
            _fail(
                400,
                "GATEWAY_ID_MISMATCH",
                "Gateway order ID mismatch.",
            )

        if gateway_order.get("receipt") != expected_receipt:
            _fail(
                400,
                "RECEIPT_MISMATCH",
                "Gateway receipt mismatch.",
            )

        notes = gateway_order.get("notes") or {}

        if (
            str(notes.get("internal_order_id")) != str(order.id)
            or str(notes.get("internal_payment_id")) != str(payment.id)
        ):
            _fail(
                400,
                "GATEWAY_NOTES_MISMATCH",
                "Gateway order ownership mismatch.",
            )

        if Decimal(str(payment.amount)) != Decimal(
            str(order.total_amount)
        ):
            _fail(
                409,
                "ORDER_AMOUNT_MISMATCH",
                "Internal order amount mismatch.",
            )

        expected_amount = razorpay_service.to_paise(
            Decimal(str(payment.amount))
        )

        if gateway_order.get("amount") != expected_amount:
            _fail(
                400,
                "AMOUNT_MISMATCH",
                "Gateway amount mismatch.",
            )

        if gateway_order.get("currency") != "INR":
            _fail(
                400,
                "CURRENCY_MISMATCH",
                "Gateway currency mismatch.",
            )

        if (
            gateway_order.get("status") != "created"
            or gateway_order.get("amount_paid") != 0
            or gateway_order.get("attempts") != 0
        ):
            _fail(
                409,
                "PAYMENT_REVIEW_REQUIRED",
                "Gateway payment requires further review.",
            )

        if (
            payment.razorpay_order_id
            and payment.razorpay_order_id != razorpay_order_id
        ):
            _fail(
                409,
                "GATEWAY_ORDER_CONFLICT",
                "Another gateway order is already linked.",
            )

        payment.razorpay_order_id = razorpay_order_id
        payment.gateway_creation_state = "created"
        payment.failure_reason = None

        db.flush()

        response = PaymentOut.model_validate(payment)

        db.commit()

        return response

    except Exception:
        db.rollback()
        raise