
"""Understand conversational shopping requests."""

import re

from app.utils.recommendation_rules import (
    extract_recommendation,
)

from app.utils.specification_rules import (
    extract_specifications,
    has_specification_filters,
)


ADVICE_RE = re.compile(
    r"^(?:"
    r"which one (?:should i )?buy|"
    r"which (?:one|product) is better|"
    r"what should i buy|"
    r"help me choose|"
    r"help me decide|"
    r"i am confused|"
    r"i'm confused|"
    r"suggest me something|"
    r"recommend me something"
    r")$",
    re.IGNORECASE,
)


def detect_customer_intent(
    text: str,
    *,
    category: str | None = None,
    brand: str | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
) -> str | None:

    t = " ".join(
        text.casefold().strip().rstrip("?.!").split()
    )

    preferences = extract_recommendation(t)

    specifications = extract_specifications(t)

    # Never interrupt a specific filtered search.
    if (
        min_price is not None
        or max_price is not None
        or preferences.use_case
        or has_specification_filters(specifications)
    ):
        return None

    # Customer entered only a brand name.
    if brand and t == brand.casefold():
        return "brand_guidance"

    # Customer needs help choosing a product.
    if ADVICE_RE.fullmatch(t):
        return "purchase_advice"

    # Broad laptop recommendations.
    if category and category.casefold() == "laptops":

        if re.fullmatch(
            r"(?:how best laptop|"
            r"buy (?:a )?laptops?|"
            r"purchase (?:a )?laptops?|"
            r"i want to buy (?:a )?laptop|"
            r"(?:which|what) laptop is best|"
            r"(?:show me )?best laptops?|"
            r"recommend (?:me )?(?:a )?laptop|"
            r"suggest (?:me )?(?:a )?laptop)",
            t,
        ):
            return "laptop_guidance"

    return None
