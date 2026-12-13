
"""Distinguish catalog searches from previous-list selections."""

import re

from app.utils.recommendation_rules import (
    extract_recommendation,
)


PREVIOUS_LIST_RE = re.compile(
    r"\b(?:among these|among those|"
    r"of these|of those|"
    r"from these|from those|"
    r"which one|which of them|"
    r"among the previous|"
    r"from the previous|"
    r"from the last list|"
    r"among the products we just|"
    r"from the products you showed)\b",
    re.IGNORECASE,
)


def is_previous_list_selection(text: str) -> bool:
    return bool(PREVIOUS_LIST_RE.search(text))


def is_catalog_ranking(text: str) -> bool:
    preferences = extract_recommendation(text)

    if is_previous_list_selection(text):
        return False

    return preferences.mode in {
        "cheapest",
        "expensive",
        "rating",
        "best",
    }
