import hashlib
import hmac
from decimal import Decimal

import pytest
from fastapi import HTTPException

from app.services import razorpay_service


def test_amount_conversion():
    assert razorpay_service.to_paise(
        Decimal("65000")
    ) == 6500000


def test_decimal_amount_conversion():
    assert razorpay_service.to_paise(
        Decimal("199.99")
    ) == 19999


def test_zero_amount_rejected():
    with pytest.raises(HTTPException):
        razorpay_service.to_paise(Decimal("0"))


def test_negative_amount_rejected():
    with pytest.raises(HTTPException):
        razorpay_service.to_paise(Decimal("-100"))


def test_invalid_precision_rejected():
    with pytest.raises(HTTPException):
        razorpay_service.to_paise(Decimal("10.999"))


def test_valid_payment_signature(monkeypatch):
    secret = "test_secret"

    monkeypatch.setattr(
        razorpay_service.settings,
        "RAZORPAY_KEY_SECRET",
        secret,
    )

    message = "order_test123|pay_test123"

    signature = hmac.new(
        secret.encode(),
        message.encode(),
        hashlib.sha256,
    ).hexdigest()

    assert razorpay_service.verify_payment_signature(
        "order_test123",
        "pay_test123",
        signature,
    )


def test_invalid_payment_signature(monkeypatch):
    monkeypatch.setattr(
        razorpay_service.settings,
        "RAZORPAY_KEY_SECRET",
        "test_secret",
    )

    assert not razorpay_service.verify_payment_signature(
        "order_test123",
        "pay_test123",
        "invalid_signature",
    )


def test_valid_webhook_signature(monkeypatch):
    secret = "webhook_test_secret"
    body = b'{"event":"payment.captured"}'

    monkeypatch.setattr(
        razorpay_service.settings,
        "RAZORPAY_WEBHOOK_SECRET",
        secret,
    )

    signature = hmac.new(
        secret.encode(),
        body,
        hashlib.sha256,
    ).hexdigest()

    assert razorpay_service.verify_webhook_signature(
        body,
        signature,
    )


def test_invalid_webhook_signature(monkeypatch):
    monkeypatch.setattr(
        razorpay_service.settings,
        "RAZORPAY_WEBHOOK_SECRET",
        "webhook_test_secret",
    )

    assert not razorpay_service.verify_webhook_signature(
        b'{"event":"payment.captured"}',
        "invalid_signature",
    )


def test_captured_payment(monkeypatch):
    monkeypatch.setattr(
        razorpay_service,
        "fetch_payment",
        lambda payment_id: {
            "id": payment_id,
            "order_id": "order_test123",
            "amount": 10000,
            "currency": "INR",
            "status": "captured",
            "captured": True,
            "amount_refunded": 0,
        },
    )

    result = razorpay_service.verify_captured_payment(
        "order_test123",
        "pay_test123",
        Decimal("100"),
    )

    assert result["status"] == "captured"


def test_payment_amount_mismatch(monkeypatch):
    monkeypatch.setattr(
        razorpay_service,
        "fetch_payment",
        lambda payment_id: {
            "id": payment_id,
            "order_id": "order_test123",
            "amount": 5000,
            "currency": "INR",
            "status": "captured",
            "captured": True,
        },
    )

    with pytest.raises(HTTPException):
        razorpay_service.verify_captured_payment(
            "order_test123",
            "pay_test123",
            Decimal("100"),
        )


def test_uncaptured_payment_rejected(monkeypatch):
    monkeypatch.setattr(
        razorpay_service,
        "fetch_payment",
        lambda payment_id: {
            "id": payment_id,
            "order_id": "order_test123",
            "amount": 10000,
            "currency": "INR",
            "status": "authorized",
            "captured": False,
        },
    )

    with pytest.raises(HTTPException):
        razorpay_service.verify_captured_payment(
            "order_test123",
            "pay_test123",
            Decimal("100"),
        )