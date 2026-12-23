
import logging
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Payment, User, Order
from app.schemas.payment import MyOrderPaymentOut

from app.repositories import (
    payment_repository,
    order_repository,
)

from app.schemas.payment import (
    CheckoutRequest,
    CheckoutOut,
    PaymentOut,
    PaymentVerifyRequest,
    PaymentVerifyOut,
)

from app.services import (
    order_service,
    cache_service,
    razorpay_service,
)

from app.utils.payment_status import (
    PaymentMethod,
    PaymentStatus,
)

from app.utils.order_status import OrderStatus


logger = logging.getLogger(__name__)


# ==================================================
# Error Handler
# ==================================================

def _fail(status_code: int, code: str, message: str):
    raise HTTPException(
        status_code=status_code,
        detail={
            "code": code,
            "message": message,
        },
    )


# ==================================================
# Checkout Response
# ==================================================

def _checkout_response(payment: Payment) -> CheckoutOut:

    is_online = (
        payment.payment_method
        == PaymentMethod.RAZORPAY.value
    )

    gateway_ready = bool(
        is_online and payment.razorpay_order_id
    )

    if gateway_ready:
        message = "Online payment checkout created."
    elif is_online:
        message = "Online checkout reserved. Gateway setup pending."
    else:
        message = "Cash on Delivery order placed successfully."

    return CheckoutOut(
        order_id=payment.order_id,
        payment=PaymentOut.model_validate(payment),
        razorpay_key_id=(
            settings.RAZORPAY_KEY_ID
            if gateway_ready else None
        ),
        amount_paise=razorpay_service.to_paise(
            Decimal(str(payment.amount))
        ),
        message=message,
    )


# ==================================================
# Idempotency Validation
# ==================================================

def _validate_existing_checkout(
    payment: Payment,
    body: CheckoutRequest,
):
    requested_items = {}

    for item in body.items:
        requested_items[item.product_id] = (
            requested_items.get(item.product_id, 0)
            + item.quantity
        )

    existing_items = {}

    for item in payment.order.items:
        existing_items[item.product_id] = (
            existing_items.get(item.product_id, 0)
            + item.quantity
        )

    if (
        payment.payment_method != body.payment_method.value
        or payment.order.shipping_address != body.shipping_address
        or requested_items != existing_items
    ):
        _fail(
            409,
            "IDEMPOTENCY_CONFLICT",
            "Checkout key was already used for a different request.",
        )

    if payment.order.status == OrderStatus.CANCELLED.value:
        _fail(
            409,
            "ORDER_CANCELLED",
            "This checkout order has already been cancelled.",
        )


# ==================================================
# COD Checkout
# ==================================================

def checkout(
    db: Session,
    body: CheckoutRequest,
    user: User,
) -> CheckoutOut:

    if user.role != "customer":
        _fail(
            403,
            "CUSTOMER_REQUIRED",
            "Only customers can place checkout orders.",
        )

    if body.payment_method != PaymentMethod.COD:
        _fail(
            503,
            "ONLINE_CHECKOUT_NOT_READY",
            "Online checkout is not available yet.",
        )

    user_id = user.id

    existing = payment_repository.get_by_idempotency_key(
        db,
        body.idempotency_key,
        user_id,
    )

    if existing:
        _validate_existing_checkout(existing, body)
        return _checkout_response(existing)

    try:
        order, product_ids = (
            order_service.create_order_in_transaction(
                db=db,
                body=body,
                user_id=user_id,
            )
        )

        amount = Decimal(str(order.total_amount))

        razorpay_service.to_paise(amount)

        payment = payment_repository.create(
            db=db,
            order_id=order.id,
            payment_method=PaymentMethod.COD,
            amount=amount,
            idempotency_key=body.idempotency_key,
        )

        order.status = OrderStatus.CONFIRMED.value
        payment.payment_status = PaymentStatus.PENDING.value

        db.flush()

        payment_id = payment.id

        db.commit()

    except IntegrityError:
        db.rollback()

        existing = payment_repository.get_by_idempotency_key(
            db,
            body.idempotency_key,
            user_id,
        )

        if existing:
            _validate_existing_checkout(existing, body)
            return _checkout_response(existing)

        _fail(
            409,
            "CHECKOUT_CONFLICT",
            "Checkout could not be completed. Please try again.",
        )

    except Exception:
        db.rollback()
        raise

    try:
        cache_service.invalidate_products(product_ids)

    except Exception as exc:
        logger.warning(
            "Checkout cache invalidation failed: %s",
            type(exc).__name__,
        )

    payment = payment_repository.get_by_id(
        db,
        payment_id,
    )

    return _checkout_response(payment)


# ==================================================
# Get Payment Details
# ==================================================

def get_payment_for_user(
    db: Session,
    payment_id: int,
    user: User,
) -> PaymentOut:

    if user.role == "admin":
        payment = payment_repository.get_by_id(
            db,
            payment_id,
        )
    else:
        payment = payment_repository.get_for_user(
            db,
            payment_id,
            user.id,
        )

    if not payment:
        _fail(
            404,
            "PAYMENT_NOT_FOUND",
            "Payment not found.",
        )

    return PaymentOut.model_validate(payment)


# ==================================================
# Prepare Razorpay Online Checkout
# ==================================================

def prepare_online_checkout(
    db: Session,
    body: CheckoutRequest,
    user: User,
) -> CheckoutOut:

    if user.role != "customer":
        _fail(
            403,
            "CUSTOMER_REQUIRED",
            "Only customers can place orders.",
        )

    if body.payment_method != PaymentMethod.RAZORPAY:
        _fail(
            400,
            "INVALID_PAYMENT_METHOD",
            "Razorpay payment method is required.",
        )

    razorpay_service.get_client()

    user_id = user.id

    existing = payment_repository.get_by_idempotency_key(
        db,
        body.idempotency_key,
        user_id,
    )

    if existing:
        _validate_existing_checkout(existing, body)
        return _checkout_response(existing)

    try:
        order, product_ids = (
            order_service.create_order_in_transaction(
                db=db,
                body=body,
                user_id=user_id,
            )
        )

        amount = Decimal(str(order.total_amount))

        razorpay_service.to_paise(amount)

        payment = payment_repository.create(
            db=db,
            order_id=order.id,
            payment_method=PaymentMethod.RAZORPAY,
            amount=amount,
            idempotency_key=body.idempotency_key,
        )

        order.status = OrderStatus.PENDING.value
        payment.payment_status = PaymentStatus.PENDING.value

        db.flush()

        payment_id = payment.id

        db.commit()

    except IntegrityError:
        db.rollback()

        existing = payment_repository.get_by_idempotency_key(
            db,
            body.idempotency_key,
            user_id,
        )

        if existing:
            _validate_existing_checkout(existing, body)
            return _checkout_response(existing)

        _fail(
            409,
            "CHECKOUT_CONFLICT",
            "Checkout could not be completed.",
        )

    except Exception:
        db.rollback()
        raise

    try:
        cache_service.invalidate_products(product_ids)

    except Exception as exc:
        logger.warning(
            "Payment cache invalidation failed: %s",
            type(exc).__name__,
        )

    payment = payment_repository.get_by_id(
        db,
        payment_id,
    )

    return _checkout_response(payment)


# ==================================================
# Secure Razorpay Payment Verification
# ==================================================

def verify_online_payment(
    db: Session,
    body: PaymentVerifyRequest,
    user: User,
) -> PaymentVerifyOut:

    if user.role != "customer":
        _fail(
            403,
            "CUSTOMER_REQUIRED",
            "Customer access required.",
        )

    try:
        payment = payment_repository.get_for_user(
            db,
            body.payment_id,
            user.id,
        )

        if not payment:
            _fail(
                404,
                "PAYMENT_NOT_FOUND",
                "Payment not found.",
            )

        # Lock order first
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

        # Lock payment second
        payment = payment_repository.get_for_update(
            db,
            body.payment_id,
        )

        if not payment:
            _fail(
                404,
                "PAYMENT_NOT_FOUND",
                "Payment not found.",
            )

        db.refresh(payment)

        if (
            order.user_id != user.id
            or payment.order_id != order.id
        ):
            _fail(
                404,
                "PAYMENT_NOT_FOUND",
                "Payment not found.",
            )

        if (
            payment.payment_method
            != PaymentMethod.RAZORPAY.value
        ):
            _fail(
                400,
                "INVALID_PAYMENT_METHOD",
                "This is not an online payment.",
            )

        if order.status == OrderStatus.CANCELLED.value:
            _fail(
                409,
                "ORDER_CANCELLED",
                "This order is cancelled. Contact support.",
            )

        if (
            not payment.razorpay_order_id
            or payment.razorpay_order_id != body.razorpay_order_id
        ):
            _fail(
                400,
                "GATEWAY_ORDER_MISMATCH",
                "Gateway order does not match.",
            )

        valid_signature = (
            razorpay_service.verify_payment_signature(
                expected_order_id=payment.razorpay_order_id,
                razorpay_payment_id=body.razorpay_payment_id,
                razorpay_signature=body.razorpay_signature,
            )
        )

        if not valid_signature:
            _fail(
                400,
                "INVALID_PAYMENT_SIGNATURE",
                "Payment signature verification failed.",
            )

        # Prevent duplicate payment verification
        if payment.payment_status == PaymentStatus.PAID.value:

            if (
                payment.razorpay_payment_id
                != body.razorpay_payment_id
            ):
                _fail(
                    409,
                    "PAYMENT_CONFLICT",
                    "Order already has a verified payment.",
                )

            response = PaymentVerifyOut(
                order_id=order.id,
                payment=PaymentOut.model_validate(payment),
                message="Payment already verified.",
            )

            db.commit()

            return response

        if payment.payment_status not in {
            PaymentStatus.PENDING.value,
            PaymentStatus.AUTHORIZED.value,
        }:
            _fail(
                409,
                "INVALID_PAYMENT_STATUS",
                "Payment cannot be verified in its current state.",
            )

        # Verify order and payment amounts
        if Decimal(str(payment.amount)) != Decimal(
            str(order.total_amount)
        ):
            _fail(
                409,
                "ORDER_AMOUNT_MISMATCH",
                "Order and payment amounts do not match.",
            )

        if order.status != OrderStatus.PENDING.value:
            _fail(
                409,
                "INVALID_ORDER_STATUS",
                "Order is not awaiting payment.",
            )

        # Verify captured payment directly with Razorpay
        razorpay_service.verify_captured_payment(
            expected_order_id=payment.razorpay_order_id,
            razorpay_payment_id=body.razorpay_payment_id,
            expected_amount=Decimal(str(payment.amount)),
        )

        # Update payment details
        payment.razorpay_payment_id = body.razorpay_payment_id
        payment.payment_status = PaymentStatus.PAID.value
        payment.paid_at = datetime.now(timezone.utc)

        # Confirm order after successful verification
        order.status = OrderStatus.CONFIRMED.value

        db.flush()

        response = PaymentVerifyOut(
            order_id=order.id,
            payment=PaymentOut.model_validate(payment),
            message="Payment verified successfully.",
        )

        db.commit()

        return response

    except IntegrityError:
        db.rollback()

        _fail(
            409,
            "PAYMENT_CONFLICT",
            "Payment has already been registered.",
        )

    except Exception:
        db.rollback()
        raise
def list_order_payments_for_admin(db: Session, order_id: int) -> list[PaymentOut]:
    if db.get(Order, order_id) is None:
        _fail(404, "ORDER_NOT_FOUND", "Order not found.")

    payments = (
        db.query(Payment)
        .filter(Payment.order_id == order_id)
        .order_by(Payment.id.desc())
        .all()
    )
    return [PaymentOut.model_validate(p) for p in payments]


def list_my_order_payments(
    db: Session, order_id: int, user: User
) -> list[MyOrderPaymentOut]:
    order = db.get(Order, order_id)
    # Same 404 for "missing" and "not yours" so existence is not revealed
    if order is None or order.user_id != user.id:
        _fail(404, "ORDER_NOT_FOUND", "Order not found.")

    payments = (
        db.query(Payment)
        .filter(Payment.order_id == order.id)
        .order_by(Payment.id.desc())
        .all()
    )
    return [
        MyOrderPaymentOut(
            payment_id=p.id,
            order_id=p.order_id,
            payment_method=p.payment_method,
            payment_status=p.payment_status,
            amount=float(p.amount),
            currency=p.currency,
            paid_at=p.paid_at,
            refunded_at=p.refunded_at,
        )
        for p in payments
    ]