
import json
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.repositories import (
    payment_repository,
    order_repository,
)
from app.services import razorpay_service
from app.utils.payment_status import (
    PaymentMethod,
    PaymentStatus,
)
from app.utils.order_status import OrderStatus


def _fail(status_code, code, message):
    raise HTTPException(
        status_code=status_code,
        detail={
            "code": code,
            "message": message,
        },
    )


def handle_webhook(
    db: Session,
    raw_body: bytes,
    signature: str,
) -> dict:

    # Verify webhook authenticity
    if not razorpay_service.verify_webhook_signature(
        raw_body,
        signature,
    ):
        _fail(
            400,
            "INVALID_WEBHOOK_SIGNATURE",
            "Invalid webhook signature.",
        )

    try:
        event = json.loads(raw_body)
    except (ValueError, UnicodeError):
        _fail(
            400,
            "INVALID_WEBHOOK_PAYLOAD",
            "Invalid webhook payload.",
        )

    event_type = event.get("event")

    # Failed attempts must not cancel the order:
    # customers may retry payment.
    if event_type != "payment.captured":
        return {
            "received": True,
            "processed": False,
            "event": event_type,
        }

    entity = (
        event.get("payload", {})
        .get("payment", {})
        .get("entity", {})
    )

    gateway_order_id = entity.get("order_id")
    gateway_payment_id = entity.get("id")

    if not gateway_order_id or not gateway_payment_id:
        _fail(
            400,
            "INVALID_PAYMENT_DATA",
            "Missing gateway payment information.",
        )

    try:
        payment = payment_repository.get_by_razorpay_order_id(
            db,
            gateway_order_id,
        )

        if payment is None:
            _fail(
                503,
                "PAYMENT_NOT_LINKED",
                "Payment requires reconciliation.",
            )

        order = order_repository.get_for_update(
            db,
            payment.order_id,
        )

        if order is None:
            _fail(404, "ORDER_NOT_FOUND", "Order not found.")

        db.refresh(order)

        payment = payment_repository.get_for_update(
            db,
            payment.id,
        )

        if payment is None:
            _fail(404, "PAYMENT_NOT_FOUND", "Payment not found.")

        db.refresh(payment)

        if (
            payment.order_id != order.id
            or payment.razorpay_order_id != gateway_order_id
            or payment.payment_method != PaymentMethod.RAZORPAY.value
        ):
            _fail(
                409,
                "PAYMENT_MISMATCH",
                "Payment information does not match.",
            )

        # Duplicate webhook protection
        if payment.payment_status in {
            PaymentStatus.PAID.value,
            PaymentStatus.REFUND_PENDING.value,
            PaymentStatus.REFUNDED.value,
        }:
            if payment.razorpay_payment_id != gateway_payment_id:
                _fail(
                    409,
                    "PAYMENT_CONFLICT",
                    "Payment requires manual review.",
                )

            db.commit()

            return {
                "received": True,
                "processed": True,
                "duplicate": True,
            }

        if payment.payment_status not in {
            PaymentStatus.PENDING.value,
            PaymentStatus.AUTHORIZED.value,
        }:
            _fail(
                409,
                "INVALID_PAYMENT_STATUS",
                "Payment requires manual review.",
            )

        if order.status != OrderStatus.PENDING.value:
            _fail(
                409,
                "INVALID_ORDER_STATUS",
                "Order requires manual review.",
            )

        amount = Decimal(str(payment.amount))

        if amount != Decimal(str(order.total_amount)):
            _fail(
                409,
                "AMOUNT_MISMATCH",
                "Order amount mismatch.",
            )

        # Verify payment directly with Razorpay
        razorpay_service.verify_captured_payment(
            expected_order_id=gateway_order_id,
            razorpay_payment_id=gateway_payment_id,
            expected_amount=amount,
        )

        payment.razorpay_payment_id = gateway_payment_id
        payment.payment_status = PaymentStatus.PAID.value
        payment.paid_at = datetime.now(timezone.utc)
        payment.failure_reason = None

        order.status = OrderStatus.CONFIRMED.value

        db.commit()

        return {
            "received": True,
            "processed": True,
            "duplicate": False,
        }

    except Exception:
        db.rollback()
        raise
