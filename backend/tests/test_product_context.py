
from unittest.mock import patch

from app.agents.base import Entities
from app.services.product_context import (
    apply_context,
    is_product_followup,
    remember_search,
)

MEMORY = {
    "last_product_category": "Laptops",
    "last_product_brand": "Nova",
    "last_min_price": "",
    "last_max_price": "60000",
    "last_recommended_price": "49999",
    "last_product_use_case": "coding",
}

def test_cheaper_followup():
    entities = Entities()

    with patch(
        "app.services.product_context."
        "session_service.get_context",
        return_value=MEMORY,
    ):
        query = apply_context(
            "test-session",
            "Show me cheaper ones",
            entities,
        )

    assert entities.category == "Laptops"
    assert entities.brand == "Nova"
    assert entities.max_price == 49998.99
    assert "cheapest 5" in query
    assert "coding" in query

def test_updated_budget():
    entities = Entities(max_price=40000)

    with patch(
        "app.services.product_context."
        "session_service.get_context",
        return_value=MEMORY,
    ):
        query = apply_context(
            "test-session",
            "Same brand under 40000",
            entities,
        )

    assert entities.category == "Laptops"
    assert entities.brand == "Nova"
    assert entities.max_price == 40000
    assert query is not None

def test_no_previous_context():
    with patch(
        "app.services.product_context."
        "session_service.get_context",
        return_value={},
    ):
        result = apply_context(
            "test-session",
            "Show me cheaper ones",
            Entities(),
        )

    assert result is None

def test_unrelated_requests():
    assert not is_product_followup(
        "Track my last order"
    )
    assert not is_product_followup(
        "Check payment status"
    )
    assert not is_product_followup(
        "Cancel my order"
    )

def test_remember_search():
    entities = Entities(
        category="Laptops",
        brand="Nova",
        max_price=60000,
    )

    items = [
        {
            "id": 1,
            "category": "Laptops",
            "brand": "Nova",
            "price": 49999,
        }
    ]

    with patch(
        "app.services.product_context."
        "session_service.set_context"
    ) as mock_context:

        remember_search(
            "test-session",
            entities,
            "Best laptop for coding",
            items,
        )

        kwargs = mock_context.call_args.kwargs

        assert kwargs["last_product_category"] == "Laptops"
        assert kwargs["last_product_brand"] == "Nova"
        assert kwargs["last_recommended_price"] == 49999
        assert kwargs["last_product_use_case"] == "coding"