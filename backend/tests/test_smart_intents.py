
import pytest

from app.utils.intent_rules import (
    Intent,
    classify_clause,
)


@pytest.mark.parametrize(
    "query, expected",
    [
        (
            "Show me the best one laptop",
            Intent.PRODUCT_SEARCH,
        ),
        (
            "Best laptop to buy",
            Intent.PRODUCT_SEARCH,
        ),
        (
            "Top 3 smartphones",
            Intent.PRODUCT_SEARCH,
        ),
        (
            "Cheapest laptop",
            Intent.PRODUCT_SEARCH,
        ),
        (
            "Show me available laptops",
            Intent.PRODUCT_SEARCH,
        ),
        (
            "Recommend a gaming laptop",
            Intent.PRODUCT_SEARCH,
        ),
        (
            "Best phone under 30000",
            Intent.PRODUCT_SEARCH,
        ),
        (
            "Highest rated headphones",
            Intent.PRODUCT_SEARCH,
        ),
        (
            "Is this laptop available?",
            Intent.STOCK_CHECK,
        ),
        (
            "Check stock of Nova laptop",
            Intent.STOCK_CHECK,
        ),
        (
            "Buy it",
            Intent.ORDER_CREATE,
        ),
        (
            "I want to buy a laptop",
            Intent.ORDER_CREATE,
        ),
        (
            "Order it",
            Intent.ORDER_CREATE,
        ),
        (
            "Track my last order",
            Intent.ORDER_TRACK,
        ),
        (
            "Show my orders",
            Intent.ORDER_TRACK,
        ),
        (
            "Check payment status",
            Intent.PAYMENT_STATUS,
        ),
        (
            "Refund status",
            Intent.REFUND_STATUS,
        ),
        (
            "Return status",
            Intent.RETURN_STATUS,
        ),
        (
            "Compare Nova and Zenix laptops",
            Intent.PRODUCT_COMPARE,
        ),
    ],
)
def test_smart_intent_routing(query, expected):
    assert classify_clause(query) == expected
