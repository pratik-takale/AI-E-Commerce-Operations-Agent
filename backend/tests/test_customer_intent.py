
import pytest

from app.utils.customer_intent import (
    detect_customer_intent,
)


@pytest.mark.parametrize(
    "query",
    [
        "Which one buy",
        "Which one should I buy?",
        "Help me choose",
        "Help me decide",
        "I am confused",
        "What should I buy?",
    ],
)
def test_purchase_advice(query):

    assert detect_customer_intent(
        query
    ) == "purchase_advice"


@pytest.mark.parametrize(
    "query",
    [
        "How best laptop",
        "Best laptop",
        "Which laptop is best?",
        "Recommend me a laptop",
    ],
)
def test_laptop_guidance(query):

    assert detect_customer_intent(
        query,
        category="Laptops",
    ) == "laptop_guidance"


def test_brand_guidance():

    assert detect_customer_intent(
        "Nova",
        brand="Nova",
    ) == "brand_guidance"


def test_budget_search():

    assert detect_customer_intent(
        "Best laptop under 50000",
        category="Laptops",
        max_price=50000,
    ) is None


def test_gaming_search():

    assert detect_customer_intent(
        "Best gaming laptop",
        category="Laptops",
    ) is None


def test_specification_search():

    assert detect_customer_intent(
        "Laptop with 16GB RAM",
        category="Laptops",
    ) is None


def test_order_request():

    assert detect_customer_intent(
        "Order 1 Nova Pro"
    ) is None
