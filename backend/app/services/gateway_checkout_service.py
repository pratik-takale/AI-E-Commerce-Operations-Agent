
import logging
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import User
from app.repositories import (
    payment_repository,
    order_repository,
)
from app.schemas.payment import CheckoutOut
from app.services import (
    payment_service,
    razorpay_service,
)
from app.utils.payment_status import (
    PaymentMethod,
    PaymentStatus,
)
from app.utils.order_status import OrderStatus


logger = logging.getLogger(__name__)


def _fail(status_code: int, code: str, message: str):
    raise HTTPException(
        status_code=status_code,
        detail={
            "code": code,
            "message": message,
        },
    )


def _lock_payment(
    db: Session,
    payment_id: int,
    user_id: int,
):
    payment = payment_repository.get_for_user(
        db,
        payment_id,
        user_id,
    )

    if not payment:
        _fail(
            404,
            "PAYMENT_NOT_FOUND",
            "Payment not found.",
        )

    order = order_repository.get_for_update(
        db,
        payment.order_id,
    )

    if not order:
        _fail(
            404,
            "ORDER_NOT_FOUND",
            "Order not found.",
        )

    db.refresh(order)

    payment = payment_repository.get_for_update(
        db,
        payment_id,
    )

    if not payment:
        _fail(
            404,
            "PAYMENT_NOT_FOUND",
            "Payment not found.",
        )

    db.refresh(payment)

    if (
        order.user_id != user_id
        or payment.order_id != order.id
    ):
        _fail(
            404,
            "PAYMENT_NOT_FOUND",
            "Payment not found.",
        )

    return order, payment


def create_gateway_checkout(
    db: Session,
    payment_id: int,
    user: User,
) -> CheckoutOut:

    if user.role != "customer":
        _fail(
            403,
            "CUSTOMER_REQUIRED",
            "Customer access required.",
        )

    razorpay_service.get_client()

    user_id = user.id

    try:
        order, payment = _lock_payment(
            db,
            payment_id,
            user_id,
        )

        if (
            payment.payment_method
            != PaymentMethod.RAZORPAY.value
        ):
            _fail(
                400,
                "INVALID_PAYMENT_METHOD",
                "Razorpay payment is required.",
            )

        if order.status != OrderStatus.PENDING.value:
            _fail(
                409,
                "INVALID_ORDER_STATUS",
                "Order is not awaiting payment.",
            )

        if payment.payment_status != PaymentStatus.PENDING.value:
            _fail(
                409,
                "INVALID_PAYMENT_STATUS",
                "Payment is not pending.",
            )

        if Decimal(str(payment.amount)) != Decimal(
            str(order.total_amount)
        ):
            _fail(
                409,
                "AMOUNT_MISMATCH",
                "Payment amount does not match order amount.",
            )

        # Return existing gateway order
        if payment.razorpay_order_id:
            response = payment_service._checkout_response(
                payment
            )

            db.commit()

            return response

        # Prevent duplicate gateway requests
        if payment.gateway_creation_state is not None:
            _fail(
                409,
                "GATEWAY_RECONCILIATION_REQUIRED",
                "Gateway order creation requires reconciliation.",
            )

        order_id = order.id
        amount = Decimal(str(payment.amount))

        payment.gateway_creation_state = "creating"
        payment.gateway_creation_started_at = datetime.now(
            timezone.utc
        )

        db.commit()

    except Exception:
        db.rollback()
        raise

    # Call external gateway outside database transaction
    try:
        gateway_order = razorpay_service.create_gateway_order(
            amount=amount,
            order_id=order_id,
            payment_id=payment_id,
        )

        gateway_order_id = gateway_order.get("id")

        if (
            not isinstance(gateway_order_id, str)
            or not gateway_order_id.startswith("order_")
            or len(gateway_order_id) > 100
        ):
            raise ValueError("Invalid gateway order ID")

        if (
            gateway_order.get("amount")
            != razorpay_service.to_paise(amount)
        ):
            raise ValueError("Gateway amount mismatch")

        if gateway_order.get("currency") != "INR":
            raise ValueError("Gateway currency mismatch")

    except Exception as exc:
        logger.warning(
            "Gateway creation requires reconciliation: %s",
            type(exc).__name__,
        )

        try:
            order, payment = _lock_payment(
                db,
                payment_id,
                user_id,
            )

            if (
                payment.gateway_creation_state == "creating"
                and payment.razorpay_order_id is None
                and payment.razorpay_payment_id is None
                and payment.payment_status == PaymentStatus.PENDING.value
            ):
                payment.gateway_creation_state = "unknown"

                payment.failure_reason = (
                                    "Gateway order creation could not be confirmed."
    )

            db.commit()

        except Exception:
            db.rollback()
            raise

        _fail(
            502,
            "GATEWAY_CREATION_UNKNOWN",
            "Gateway response could not be confirmed. "
            "Contact support before retrying.",
        )

    # Persist gateway order ID
    try:
        order, payment = _lock_payment(
            db,
            payment_id,
            user_id,
        )

        # Protect an existing reconciled gateway order
        if payment.razorpay_order_id:
            if payment.razorpay_order_id != gateway_order_id:
                logger.warning(
                    "Conflicting gateway result for payment %s",
                    payment_id,
                )

                _fail(
                    409,
                    "GATEWAY_ORDER_CONFLICT",
                    "Another gateway order is already linked. "
                    "Contact support.",
                )

            if (
                payment.gateway_creation_state != "created"
                or order.status != OrderStatus.PENDING.value
                or payment.payment_status != PaymentStatus.PENDING.value
                or payment.razorpay_payment_id is not None
                or Decimal(str(payment.amount)) != amount
                or Decimal(str(order.total_amount)) != amount
            ):
                _fail(
                    409,
                    "INVALID_PAYMENT_STATE",
                    "Payment requires further review.",
                )

            response = payment_service._checkout_response(
                payment
            )

            db.commit()

            return response

        # Validate gateway creation state
        if (
            payment.gateway_creation_state not in ("creating", "unknown")
            or payment.razorpay_payment_id is not None
        ):
            _fail(
                409,
                "INVALID_GATEWAY_STATE",
                "Gateway creation requires reconciliation.",
            )

        # Save the gateway order ID
        payment.razorpay_order_id = gateway_order_id
        payment.gateway_creation_state = "created"
        payment.failure_reason = None

        db.flush()

        # Revalidate order and payment state
        if (
            order.status != OrderStatus.PENDING.value
            or payment.payment_status != PaymentStatus.PENDING.value
            or Decimal(str(payment.amount)) != amount
            or Decimal(str(order.total_amount)) != amount
        ):
            payment.failure_reason = (
                "Order or payment changed during gateway creation. "
                "Manual reconciliation required."
            )

            db.commit()

            _fail(
                409,
                "ORDER_STATE_CHANGED",
                "Order or payment changed. Contact support.",
            )

        response = payment_service._checkout_response(
            payment
        )

        db.commit()

        return response

    except Exception:
        db.rollback()
        raise