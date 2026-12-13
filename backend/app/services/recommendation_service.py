
"""Database-grounded product recommendations."""

import re
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.schemas.product import ProductOut
from app.services import product_service
from app.utils.recommendation_rules import (
    RecommendationPreferences,
    extract_recommendation,
)
from app.services.specification_service import (
    match_specifications,
    SUBCATEGORY_CATEGORIES,
)

from app.utils.specification_rules import (
    extract_specifications,
    has_specification_filters,
)

@dataclass
class RecommendationResult:
    items: list[ProductOut]
    total: int
    preferences: RecommendationPreferences
    reason: str


SORT_MODES = {
    "default": "relevance",
    "best": "rating",
    "rating": "rating",
    "cheapest": "price_asc",
    "expensive": "price_desc",
}

PAGE_SIZE = 100


def _spec_number(value) -> float:
    """Extract numeric values from catalog specifications."""
    match = re.search(
        r"\d+(?:\.\d+)?",
        str(value or ""),
    )
    return float(match.group()) if match else 0.0


def _specs(product: ProductOut) -> dict:
    return {
        str(key).casefold(): str(value).casefold()
        for key, value in (product.specs or {}).items()
    }


def _storage_gb(value: str) -> float:
    amount = _spec_number(value)

    if "tb" in value.casefold():
        amount *= 1024

    return amount


def _has_dedicated_graphics(value: str) -> bool:
    value = value.casefold()

    if any(word in value for word in (
        "integrated",
        "no dedicated",
        "without dedicated",
    )):
        return False

    return any(word in value for word in (
        "dedicated", "rtx", "gtx", "radeon rx",
    ))


def match_use_case(
    product: ProductOut,
    use_case: str | None,
) -> tuple[bool, str]:

    if not use_case:
        return True, ""

    specs = _specs(product)
    category = product.category.casefold()

    ram = _spec_number(specs.get("ram"))
    storage = _storage_gb(specs.get("storage", ""))
    graphics = specs.get("graphics", "")
    weight = _spec_number(specs.get("weight"))
    camera = _spec_number(specs.get("rear camera"))

    if use_case == "gaming":
        if category == "laptops":
            matched = (
                ram >= 16
                and _has_dedicated_graphics(graphics)
            )
            return matched, (
                f"{ram:g} GB RAM and dedicated graphics"
            )

        if category == "smartphones":
            return ram >= 8, (
                f"{ram:g} GB RAM for mobile gaming"
            )

    if use_case == "coding":
        matched = (
            category == "laptops"
            and ram >= 16
            and storage >= 256
        )
        return matched, (
            f"{ram:g} GB RAM and {storage:g} GB storage"
        )

    if use_case == "editing":
        matched = (
            category == "laptops"
            and ram >= 16
            and _has_dedicated_graphics(graphics)
        )
        return matched, (
            f"{ram:g} GB RAM and dedicated graphics"
        )

    if use_case in ("office", "student"):
        matched = (
            category == "laptops"
            and ram >= 8
            and storage >= 256
        )
        return matched, (
            f"{ram:g} GB RAM and {storage:g} GB storage"
        )

    if use_case == "travel":
        matched = (
            category == "laptops"
            and 0 < weight <= 1.5
        )
        return matched, (
            f"Lightweight design: {weight:g} kg"
        )

    if use_case == "photography":
        matched = (
            category == "smartphones"
            and camera >= 50
        )
        return matched, (
            f"{camera:g} MP rear camera"
        )

    return False, ""


def recommendation_reason(
    product: ProductOut,
    preferences: RecommendationPreferences,
) -> str:

    reasons = []

    if preferences.use_case:
        matched, reason = match_use_case(
            product,
            preferences.use_case,
        )

        if matched and reason:
            reasons.append(reason)

    if preferences.mode == "cheapest":
        reasons.append(
            "Among the lowest-priced matching products"
        )

    elif preferences.mode == "expensive":
        reasons.append(
            "Among the highest-priced matching products"
        )

    if product.rating is not None:
        reasons.append(
            f"Rated {product.rating:.1f}/5 "
            f"from {product.rating_count or 0} ratings"
        )

    if product.quantity > 0:
        reasons.append("Currently in stock")

    return "; ".join(reasons) or "Matches your filters"



def recommend_products(
    db: Session,
    text: str,
    *,
    category: str | None = None,
    brand: str | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    subcategory: str | None = None,
    product_ids: set[int] | None = None,
) -> RecommendationResult:

    preferences = extract_recommendation(text)
    specifications = extract_specifications(text)

    strict_specs = has_specification_filters(
        specifications
    )

    sort = SORT_MODES.get(
        preferences.mode,
        "relevance",
    )

    if preferences.use_case and sort == "relevance":
        sort = "rating"

    if (
        min_price is not None
        and max_price is not None
        and min_price > max_price
    ):
        return RecommendationResult(
            items=[],
            total=0,
            preferences=preferences,
            reason="Minimum price exceeds maximum price.",
        )

    # Resolve the actual catalog subcategory.
    if specifications.subcategory:
        if (
            subcategory
            and subcategory.casefold()
            != specifications.subcategory.casefold()
        ):
            return RecommendationResult(
                items=[],
                total=0,
                preferences=preferences,
                reason="Conflicting subcategory filters.",
            )

        subcategory = specifications.subcategory

    # Infer category only when it is missing.
    if not category:

        if subcategory:
            category = SUBCATEGORY_CATEGORIES.get(
                subcategory
            )

        if not category:
            if preferences.use_case in (
                "coding",
                "editing",
                "office",
                "student",
                "travel",
            ):
                category = "Laptops"

            elif preferences.use_case == "photography":
                category = "Smartphones"

    filters = {
        "category": category,
        "q": None,
        "min_price": min_price,
        "max_price": max_price,
        "in_stock": (
            preferences.in_stock
            or bool(preferences.use_case)
        ),
        "brand": brand,
        "subcategory": subcategory,
        "min_rating": preferences.min_rating,
        "sort": sort,
    }

    requires_spec_matching = (
        strict_specs
        or bool(preferences.use_case)
        or product_ids is not None
    )

    # Fast database-level filtering for simple requests.
    if not requires_spec_matching:
        result = product_service.list_products(
            db,
            page=1,
            page_size=preferences.limit,
            **filters,
        )

        return RecommendationResult(
            items=result.items,
            total=result.total,
            preferences=preferences,
            reason="Ranked using matching catalog data.",
        )

    # Apply every specification before limiting results.
    matched_products = []
    page = 1

    while True:

        result = product_service.list_products(
            db,
            page=page,
            page_size=PAGE_SIZE,
            **filters,
        )

        for product in result.items:

            if (
                product_ids is not None
                and product.id not in product_ids
            ):
                continue

            if not match_specifications(
                product,
                specifications,
            ):
                continue

            matched, _ = match_use_case(
                product,
                preferences.use_case,
            )

            if not matched:
                continue

            matched_products.append(product)

        if (
            not result.items
            or page >= result.total_pages
        ):
            break

        page += 1

    return RecommendationResult(
        items=matched_products[:preferences.limit],
        total=len(matched_products),
        preferences=preferences,
        reason=(
            "Products matched all requested "
            "catalog specifications and filters."
        ),
    )
