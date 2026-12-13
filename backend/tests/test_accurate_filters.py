
import pytest

from app.utils.query_normalizer import (
    normalize_shopping_query,
)
from app.utils.recommendation_rules import (
    extract_recommendation,
)


@pytest.mark.parametrize(
    "query, mode, count",
    [
        ("chepaest one laptop", "cheapest", 1),
        ("chepest laptop", "cheapest", 1),
        ("cheapest one laptop", "cheapest", 1),
        ("cheapest 3 laptops", "cheapest", 3),
        ("cheapest five laptops", "cheapest", 5),
        ("best one laptop", "best", 1),
        ("top 3 smartphones", "best", 3),
        ("show me one laptop", "default", 1),
        ("show me 2 headphones", "default", 2),
        ("highest rated laptop", "rating", 1),
        ("most expensive laptop", "expensive", 1),
    ],
)
def test_accurate_preferences(query, mode, count):
    result = extract_recommendation(query)

    assert result.mode == mode
    assert result.limit == count


def test_typo_normalization():
    assert normalize_shopping_query(
        "chepaest one laptop"
    ) == "cheapest one laptop"


def test_preserve_brand():
    assert normalize_shopping_query(
        "Nova Zenix HP Dell"
    ) == "Nova Zenix HP Dell"


def test_preserve_specifications():
    assert normalize_shopping_query(
        "16 GB RAM 512 GB SSD"
    ) == "16 GB RAM 512 GB SSD"


def test_cheapest_requires_stock():
    result = extract_recommendation(
        "chepaest one laptop"
    )

    assert result.in_stock is True
