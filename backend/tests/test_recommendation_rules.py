
import pytest

from app.utils.recommendation_rules import (
    extract_recommendation,
)


@pytest.mark.parametrize(
    "query, mode, limit",
    [
        ("Show me the best one laptop", "best", 1),
        ("Show me the best laptop", "best", 1),
        ("Top 3 smartphones", "best", 3),
        ("Top five laptops", "best", 5),
        ("Cheapest laptop", "cheapest", 1),
        ("Most expensive phone", "expensive", 1),
        ("Highest rated headphones", "rating", 1),
        ("Best phone under 30k", "best", 1),
        ("Recommend three laptops", "best", 3),
        ("Show laptops", "default", 5),
        ("Top 20 laptops", "best", 10),
        ("Show me only one laptop", "default", 1),
        ("Show me 3 laptops", "default", 3),
        ("सर्वोत्तम laptop", "best", 5),
        ("सबसे सस्ता laptop", "cheapest", 1),
    ],
)
def test_recommendation_mode(query, mode, limit):
    result = extract_recommendation(query)

    assert result.mode == mode
    assert result.limit == limit


@pytest.mark.parametrize(
    "query, expected",
    [
        ("Best laptop for gaming", "gaming"),
        ("Laptop for coding", "coding"),
        ("Laptop for office work", "office"),
        ("Laptop for college student", "student"),
        ("Laptop for video editing", "editing"),
        ("Lightweight laptop for travel", "travel"),
        ("Phone for photography", "photography"),
        ("Show me laptops", None),
    ],
)
def test_use_case(query, expected):
    result = extract_recommendation(query)

    assert result.use_case == expected


def test_stock_filter():
    result = extract_recommendation(
        "Show only available laptops"
    )

    assert result.in_stock is True


def test_best_product_in_stock():
    result = extract_recommendation(
        "Best laptop"
    )

    assert result.in_stock is True


def test_minimum_rating():
    result = extract_recommendation(
        "Laptop rated at least 4.5 stars"
    )

    assert result.min_rating == 4.5


def test_budget_not_product_count():
    result = extract_recommendation(
        "Best laptop under 50000"
    )

    assert result.limit == 1


def test_invalid_rating():
    result = extract_recommendation(
        "Laptop rated 5.9 stars"
    )

    assert result.min_rating is None


def test_normal_search():
    result = extract_recommendation(
        "Show me laptops"
    )

    assert result.mode == "default"
    assert result.limit == 5
    assert result.in_stock is False
