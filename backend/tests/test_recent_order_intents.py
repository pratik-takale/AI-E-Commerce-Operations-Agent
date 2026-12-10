import pytest

from app.utils.intent_rules import (
    Intent,
    AGENT_FOR_INTENT,
    classify_clause,
    extract_order_limit,
)


@pytest.mark.parametrize(
    "message, expected_count",
    [
        ("show me only one last order", 1),
        ("show my last order", 1),
        ("show my latest order", 1),
        ("show my last 1 order", 1),
        ("show my last 3 orders", 3),
        ("show my last three orders", 3),
        ("show my last 5 orders", 5),
        ("show my last 100 orders", 10),
        ("show my orders", 5),
        ("माझी शेवटची ऑर्डर दाखवा", 1),
        ("मेरी पिछली ऑर्डर दिखाओ", 1),
    ],
)
def test_recent_order_requests(message, expected_count):
    intent = classify_clause(message)

    assert intent == Intent.ORDER_TRACK
    assert AGENT_FOR_INTENT[intent] == "order"
    assert extract_order_limit(message) == expected_count


@pytest.mark.parametrize(
    "message, expected_intent",
    [
        ("show smartphones under 20000", Intent.PRODUCT_SEARCH),
        ("is iPhone 16 in stock", Intent.STOCK_CHECK),
        ("buy one laptop", Intent.ORDER_CREATE),
        ("track order #53", Intent.ORDER_TRACK),
        ("payment status for order #53", Intent.PAYMENT_STATUS),
        ("refund status for order #53", Intent.REFUND_STATUS),
        ("return status for order #53", Intent.RETURN_STATUS),
        ("payment method for order #53", Intent.PAYMENT_METHOD),
    ],
)
def test_existing_agent_routing(message, expected_intent):
    assert classify_clause(message) == expected_intent