
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from app.services.recommendation_service import (
    match_use_case,
    recommend_products,
    recommendation_reason,
)
from app.utils.recommendation_rules import (
    extract_recommendation,
)


def make_product(
    product_id=1,
    category="Laptops",
    ram="16 GB",
    storage="512 GB SSD",
    graphics="Integrated graphics",
    weight="1.4 kg",
    camera="50 MP",
    price=45000,
    rating=4.5,
    quantity=10,
):
    return SimpleNamespace(
        id=product_id,
        name=f"Test Product {product_id}",
        category=category,
        price=price,
        rating=rating,
        rating_count=100,
        quantity=quantity,
        specs={
            "RAM": ram,
            "Storage": storage,
            "Graphics": graphics,
            "Weight": weight,
            "Rear camera": camera,
        },
    )


@pytest.mark.parametrize(
    "use_case, overrides, expected",
    [
        ("coding", {}, True),
        ("coding", {"ram": "4 GB"}, False),
        ("coding", {"storage": "128 GB SSD"}, False),
        ("coding", {"storage": "1 TB SSD"}, True),
        ("gaming", {}, False),
        (
            "gaming",
            {"graphics": "8 GB dedicated graphics"},
            True,
        ),
        (
            "gaming",
            {"graphics": "No dedicated graphics"},
            False,
        ),
        ("office", {"ram": "8 GB"}, True),
        ("student", {"ram": "8 GB"}, True),
        ("travel", {"weight": "1.2 kg"}, True),
        ("travel", {"weight": "2.3 kg"}, False),
        ("travel", {"weight": ""}, False),
        (
            "photography",
            {"category": "Smartphones"},
            True,
        ),
        (
            "photography",
            {
                "category": "Smartphones",
                "camera": "13 MP",
            },
            False,
        ),
    ],
)
def test_use_case_matching(
    use_case,
    overrides,
    expected,
):
    product = make_product(**overrides)

    matched, _ = match_use_case(
        product,
        use_case,
    )

    assert matched is expected


@pytest.mark.parametrize(
    "query, expected_sort, expected_limit",
    [
        ("Best laptop", "rating", 1),
        ("Top 3 laptops", "rating", 3),
        ("Cheapest laptop", "price_asc", 1),
        ("Most expensive laptop", "price_desc", 1),
        ("Highest rated laptop", "rating", 1),
    ],
)
def test_database_sorting(
    query,
    expected_sort,
    expected_limit,
):
    with patch(
        "app.services.recommendation_service."
        "product_service.list_products"
    ) as mock_list:

        mock_list.return_value = SimpleNamespace(
            items=[make_product()],
            total=1,
        )

        recommend_products(
            None,
            query,
            category="Laptops",
            brand="Nova",
            max_price=50000,
        )

        kwargs = mock_list.call_args.kwargs

        assert kwargs["sort"] == expected_sort
        assert kwargs["page_size"] == expected_limit
        assert kwargs["category"] == "Laptops"
        assert kwargs["brand"] == "Nova"
        assert kwargs["max_price"] == 50000
        assert kwargs["in_stock"] is True


def test_gaming_recommendation():
    normal = make_product(product_id=1)

    gaming = make_product(
        product_id=2,
        graphics="8 GB dedicated graphics",
    )

    with patch(
        "app.services.recommendation_service."
        "product_service.list_products"
    ) as mock_list:

        mock_list.return_value = SimpleNamespace(
            items=[normal, gaming],
            total=2,
            total_pages=1,
        )

        result = recommend_products(
            None,
            "Best gaming laptop",
            category="Laptops",
        )

        assert result.total == 1
        assert result.items[0].id == 2


def test_use_case_checks_all_pages():
    with patch(
        "app.services.recommendation_service."
        "product_service.list_products"
    ) as mock_list:

        mock_list.side_effect = [
            SimpleNamespace(
                items=[make_product(ram="4 GB")],
                total_pages=2,
            ),
            SimpleNamespace(
                items=[make_product(product_id=2)],
                total_pages=2,
            ),
        ]

        result = recommend_products(
            None,
            "Best laptop for coding",
        )

        assert result.total == 1
        assert result.items[0].id == 2
        assert mock_list.call_count == 2


def test_invalid_price_range():
    result = recommend_products(
        None,
        "Best laptop",
        min_price=60000,
        max_price=30000,
    )

    assert result.items == []
    assert result.total == 0


def test_recommendation_explanation():
    product = make_product()

    preferences = extract_recommendation(
        "Best laptop for coding"
    )

    reason = recommendation_reason(
        product,
        preferences,
    )

    assert "16 GB RAM" in reason
    assert "4.5/5" in reason
    assert "Currently in stock" in reason
