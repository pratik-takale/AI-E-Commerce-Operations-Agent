import hashlib
import hmac
import logging
from decimal import Decimal

import razorpay
from fastapi import HTTPException

from app.config import settings


logger = logging.getLogger(__name__)


def _fail(status_code: int, code: str, message: str):
    raise HTTPException(
        status_code=status_code,
        detail={
            "code": code,
            "message": message,
        },
    )


def get_client():
    """Create an authenticated Razorpay test-mode client."""

    if not settings.RAZORPAY_ENABLED:
        _fail(
            503,
            "PAYMENT_DISABLED",
            "Online payment is currently unavailable.",
        )

    if not settings.RAZORPAY_KEY_ID or not settings.RAZORPAY_KEY_SECRET:
        _fail(
            503,
            "PAYMENT_NOT_CONFIGURED",
            "Payment gateway is not configured.",
        )

    # Prevent accidental real-money transactions
    if not settings.RAZORPAY_KEY_ID.startswith("rzp_test_"):
        _fail(
            503,
            "TEST_MODE_REQUIRED",
            "Only test-mode payments are supported.",
        )

    return razorpay.Client(
        auth=(
            settings.RAZORPAY_KEY_ID,
            settings.RAZORPAY_KEY_SECRET,
        )
    )


def to_paise(amount: Decimal) -> int:
    """Convert INR amount to integer paise."""

    amount = Decimal(str(amount))

    if not amount.is_finite() or amount <= 0:
        _fail(
            400,
            "INVALID_PAYMENT_AMOUNT",
            "Payment amount must be positive.",
        )

    paise = amount * Decimal("100")

    if paise != paise.to_integral_value():
        _fail(
            400,
            "INVALID_PAYMENT_PRECISION",
            "Invalid payment amount precision.",
        )

    return int(paise)


def create_gateway_order(
    amount: Decimal,
    order_id: int,
    payment_id: int,
) -> dict:
    """Create a Razorpay order using the backend amount."""

    client = get_client()

    payload = {
        "amount": to_paise(amount),
        "currency": "INR",
        "receipt": f"tn_{order_id}_{payment_id}",
        "partial_payment": False,
        "notes": {
            "internal_order_id": str(order_id),
            "internal_payment_id": str(payment_id),
        },
    }

    try:
        return client.order.create(data=payload)

    except Exception as exc:
        logger.warning(
            "Razorpay order creation failed: %s",
            type(exc).__name__,
        )

        _fail(
            502,
            "GATEWAY_ORDER_FAILED",
            "Unable to confirm gateway order creation.",
        )


def verify_payment_signature(
    expected_order_id: str,
    razorpay_payment_id: str,
    razorpay_signature: str,
) -> bool:
    """Verify signature using the stored gateway order ID."""

    secret = settings.RAZORPAY_KEY_SECRET

    if not secret:
        _fail(
            503,
            "PAYMENT_NOT_CONFIGURED",
            "Payment gateway is not configured.",
        )

    message = (
        f"{expected_order_id}|{razorpay_payment_id}"
    )

    expected_signature = hmac.new(
        secret.encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    return hmac.compare_digest(
        expected_signature,
        razorpay_signature,
    )


def fetch_payment(razorpay_payment_id: str) -> dict:
    """Fetch payment details directly from Razorpay."""

    client = get_client()

    try:
        return client.payment.fetch(
            razorpay_payment_id
        )

    except Exception as exc:
        logger.warning(
            "Razorpay payment fetch failed: %s",
            type(exc).__name__,
        )

        _fail(
            502,
            "PAYMENT_FETCH_FAILED",
            "Unable to verify payment with the gateway.",
        )


def verify_captured_payment(
    expected_order_id: str,
    razorpay_payment_id: str,
    expected_amount: Decimal,
) -> dict:
    """Verify gateway payment details before marking paid."""

    payment = fetch_payment(razorpay_payment_id)

    if payment.get("id") != razorpay_payment_id:
        _fail(
            400,
            "PAYMENT_ID_MISMATCH",
            "Payment ID does not match.",
        )

    if payment.get("order_id") != expected_order_id:
        _fail(
            400,
            "PAYMENT_ORDER_MISMATCH",
            "Payment does not belong to this order.",
        )

    if payment.get("amount") != to_paise(expected_amount):
        _fail(
            400,
            "PAYMENT_AMOUNT_MISMATCH",
            "Payment amount does not match.",
        )

    if payment.get("currency") != "INR":
        _fail(
            400,
            "PAYMENT_CURRENCY_MISMATCH",
            "Payment currency does not match.",
        )

    if (
        payment.get("status") != "captured"
        or payment.get("captured") is not True
    ):
        _fail(
            409,
            "PAYMENT_NOT_CAPTURED",
            "Payment has not been captured yet.",
        )

    if payment.get("amount_refunded", 0) != 0:
        _fail(
            409,
            "PAYMENT_ALREADY_REFUNDED",
            "Payment has already been refunded.",
        )

    return payment


def verify_webhook_signature(
    raw_body: bytes,
    signature: str,
) -> bool:
    """Verify Razorpay webhook using its separate secret."""

    secret = settings.RAZORPAY_WEBHOOK_SECRET

    if not secret or not signature:
        return False

    expected_signature = hmac.new(
        secret.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()

    return hmac.compare_digest(
        expected_signature,
        signature,
    )

def fetch_gateway_order(razorpay_order_id: str) -> dict:
    """Fetch an existing Razorpay order for reconciliation."""

    client = get_client()

    try:
        return client.order.fetch(razorpay_order_id)

    except Exception as exc:
        logger.warning(
            "Gateway order fetch failed: %s",
            type(exc).__name__,
        )

        _fail(
            502,
            "GATEWAY_ORDER_FETCH_FAILED",
            "Unable to retrieve gateway order.",
        )

def create_refund(
    razorpay_payment_id: str,
    amount: Decimal,
    payment_id: int,
) -> dict:
    """Request a full refund in Razorpay Test Mode."""

    client = get_client()

    payload = {
        "amount": to_paise(amount),
        "speed": "normal",
        "receipt": f"refund_{payment_id}",
        "notes": {
            "internal_payment_id": str(payment_id),
        },
    }

    try:
        return client.payment.refund(
            razorpay_payment_id,
            payload,
        )

    except Exception as exc:
        logger.warning(
            "Refund request requires reconciliation: %s",
            type(exc).__name__,
        )

        _fail(
            502,
            "REFUND_REQUEST_UNKNOWN",
            "Refund could not be confirmed. "
            "Check Razorpay before retrying.",
        )


def fetch_refund(razorpay_refund_id: str) -> dict:
    """Retrieve refund status directly from Razorpay."""

    client = get_client()

    try:
        return client.refund.fetch(razorpay_refund_id)

    except Exception as exc:
        logger.warning(
            "Refund fetch failed: %s",
            type(exc).__name__,
        )

        _fail(
            502,
            "REFUND_FETCH_FAILED",
            "Unable to verify refund status.",
        )
