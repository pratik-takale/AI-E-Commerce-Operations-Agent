
"""Context-aware product search follow-ups."""

import re

from app.services import session_service
from app.utils.recommendation_rules import extract_recommendation


FOLLOWUP_RE = re.compile(
    r"\b(?:cheaper ones?|cheaper options?|"
    r"something cheaper|show me cheaper|"
    r"same brand|same category|"
    r"more affordable ones?|"
    r"show me something cheaper)\b"
)

BUDGET_FOLLOWUP_RE = re.compile(
    r"^(?:what about\s+|how about\s+)?"
    r"(?:under|below|within|up to|"
    r"budget|less than|above|at least)\b"
)

CHEAPER_RE = re.compile(
    r"\b(?:cheaper|more affordable)\b"
)


def _number(value):
    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def is_product_followup(text: str) -> bool:
    text = " ".join(text.lower().split())

    return bool(
        FOLLOWUP_RE.search(text)
        or BUDGET_FOLLOWUP_RE.search(text)
    )


def apply_context(
    session_id: str,
    text: str,
    entities,
) -> str | None:
    """Expand a shopping follow-up using stored filters."""

    if not is_product_followup(text):
        return None

    context = session_service.get_context(session_id)

    category = context.get("last_product_category")

    if not category:
        return None

    t = text.lower()

    if not entities.category:
        entities.category = category

    if not entities.brand:
        entities.brand = (
            context.get("last_product_brand") or None
        )

    if entities.min_price is None:
        entities.min_price = _number(
            context.get("last_min_price")
        )

    if entities.max_price is None:
        entities.max_price = _number(
            context.get("last_max_price")
        )

    if "same brand" in t and not entities.brand:
        return None

    if CHEAPER_RE.search(t):
        previous_price = _number(
            context.get("last_recommended_price")
        )

        if previous_price is None:
            return None

        cheaper_limit = round(previous_price - 0.01, 2)

        if cheaper_limit < 0:
            return None

        if entities.max_price is None:
            entities.max_price = cheaper_limit
        else:
            entities.max_price = min(
                entities.max_price,
                cheaper_limit,
            )

        # A previous minimum budget should not prevent
        # a customer from finding cheaper alternatives.
        entities.min_price = None

    parts = ["Show me"]

    if CHEAPER_RE.search(t):
        parts.append("cheapest 5")

    parts.append(entities.category)

    if entities.brand:
        parts.append(f"from {entities.brand}")

    if entities.max_price is not None:
        parts.append(
            f"under {entities.max_price}"
        )

    if entities.min_price is not None:
        parts.append(
            f"above {entities.min_price}"
        )

    use_case = context.get("last_product_use_case")

    if use_case:
        parts.append(f"for {use_case}")

    entities.products = []

    entities.context_note = (
        "Based on your previous product search:"
    )

    return " ".join(parts)


def remember_search(
    session_id: str,
    entities,
    text: str,
    items: list[dict],
) -> None:
    """Remember filters and the products actually shown."""

    if not items:
        return

    categories = {
        item.get("category")
        for item in items
        if item.get("category")
    }

    category = entities.category

    if not category and len(categories) == 1:
        category = next(iter(categories))

    brands = {
        item.get("brand")
        for item in items
        if item.get("brand")
    }

    brand = entities.brand

    if not brand and len(brands) == 1:
        brand = next(iter(brands))

    prices = [
        float(item["price"])
        for item in items
        if item.get("price") is not None
    ]

    preferences = extract_recommendation(text)

    session_service.set_context(
        session_id,
        last_product_category=category or "",
        last_product_brand=brand or "",
        last_min_price=(
            entities.min_price
            if entities.min_price is not None
            else ""
        ),
        last_max_price=(
            entities.max_price
            if entities.max_price is not None
            else ""
        ),
        last_recommended_price=(
            min(prices) if prices else ""
        ),
        last_product_use_case=(
            preferences.use_case or ""
        ),
    )
