"""Validate the JSON the LLM returns. Nothing from the LLM is trusted as is."""
import json
from dataclasses import dataclass, field

# The LLM may only choose read-only intents. Orders, cancellations, complaints and returns
# are matched by rules and still need confirmation.
ALLOWED_INTENTS = {
    "product_search",
    "product_compare",
    "stock_check",
    "order_track",
    "payment_status",
    "payment_method",
    "refund_status",
    "return_status",
    "faq",
    "unknown",
}
MAX_PRICE = 10_000_000


@dataclass
class Interpretation:
    intent: str
    brand: str | None = None
    category: str | None = None
    min_price: float | None = None
    max_price: float | None = None
    product: str | None = None
    compare: list[str] = field(default_factory=list)
    query: str | None = None


def _number(value) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if 0 <= number <= MAX_PRICE else None


def _text(value, limit: int) -> str | None:
    if not isinstance(value, str):
        return None
    value = " ".join(value.split())
    return value[:limit] if value else None


def _match(value, allowed: list[str]) -> str | None:
    """Return the canonical spelling from the real list, or None."""
    if not isinstance(value, str):
        return None
    lookup = {item.lower(): item for item in allowed}
    return lookup.get(value.strip().lower())


def parse_interpretation(raw: str, brands: list[str], categories: list[str]) -> Interpretation | None:
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        data = json.loads(raw[start:end + 1])
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None

    intent = data.get("intent")
    if not isinstance(intent, str) or intent not in ALLOWED_INTENTS:
        return None

    compare = data.get("compare")
    names = [n for n in (_text(x, 100) for x in compare[:3]) if n] if isinstance(compare, list) else []
    low, high = _number(data.get("min_price")), _number(data.get("max_price"))
    if low is not None and high is not None and low > high:
        low = high = None

    return Interpretation(
        intent=intent,
        brand=_match(data.get("brand"), brands),
        category=_match(data.get("category"), categories),
        min_price=low,
        max_price=high,
        product=_text(data.get("product"), 100),
        compare=names,
        query=_text(data.get("query"), 200),
    )