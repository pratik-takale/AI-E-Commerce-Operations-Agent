
import pytest

from app.utils.search_scope import (
    is_catalog_ranking,
    is_previous_list_selection,
)
from app.utils.recommendation_rules import (
    extract_recommendation,
)
from app.utils.intent_rules import (
    classify_clause,
    Intent,
)


@pytest.mark.parametrize(
    "query",
    [
        "Cheapest laptop",
        "Most expensive laptop",
        "Lowest-priced matching product",
        "Highest-priced matching product",
        "Highest rated laptop",
        "Best laptop",
        "Chepaest one laptop",
    ],
)
def test_catalog_ranking(query):
    assert is_catalog_ranking(query)


@pytest.mark.parametrize(
    "query",
    [
        "Which of these is cheapest?",
        "Which one is cheapest?",
        "Cheapest from the previous list",
        "Most expensive among these",
    ],
)
def test_previous_list_selection(query):
    assert is_previous_list_selection(query)
    assert not is_catalog_ranking(query)


@pytest.mark.parametrize(
    "query, mode",
    [
        ("Lowest-priced matching product", "cheapest"),
        ("Highest-priced matching product", "expensive"),
        ("Cheapest laptop", "cheapest"),
        ("Most expensive laptop", "expensive"),
    ],
)
def test_ranking_preferences(query, mode):
    preferences = extract_recommendation(query)

    assert preferences.mode == mode
    assert preferences.limit == 1


@pytest.mark.parametrize(
    "query",
    [
        "Lowest-priced matching product",
        "Highest-priced matching product",
    ],
)
def test_ranking_intent(query):
    assert classify_clause(query) == Intent.PRODUCT_SEARCH
