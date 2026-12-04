"""Understand follow-up phrases such as 'which one is cheapest', 'the second one' and 'it'."""
import re

CHEAPEST_RE = re.compile(
    r"\b(?:cheapest|least expensive|lowest[- ]priced?|most affordable)\b"
)
PRICIEST_RE = re.compile(
    r"\b(?:most expensive|priciest|costliest|highest[- ]priced?)\b"
)

ORDINALS = {
    "first": 0, "1st": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2,
    "fourth": 3, "4th": 3, "fifth": 4, "5th": 4, "last": -1,
}
_WORDS = "|".join(ORDINALS)
ORDINAL_RE = re.compile(
    rf"\b(?:the\s+)?({_WORDS})\s+(?:one|option|product|item|choice)\b|\bthe\s+({_WORDS})\b"
)

PRONOUN_RE = re.compile(r"\b(?:it|its|this one|that one|this product|that product|the same one)\b")

# ("cheapest", None) | ("priciest", None) | ("ordinal", index)
Selection = tuple[str, int | None]


def detect_selection(text: str) -> Selection | None:
    t = text.lower()
    if CHEAPEST_RE.search(t):
        return ("cheapest", None)
    if PRICIEST_RE.search(t):
        return ("priciest", None)
    match = ORDINAL_RE.search(t)
    if match:
        return ("ordinal", ORDINALS[match.group(1) or match.group(2)])
    return None


def has_pronoun(text: str) -> bool:
    return PRONOUN_RE.search(text.lower()) is not None


def pick(selection: Selection, candidates: list[dict]) -> dict | None:
    """Choose one product dict (needs id, name, price) from the candidates."""
    if not candidates:
        return None
    kind, index = selection
    if kind == "cheapest":
        return min(candidates, key=lambda c: (c["price"], c["id"]))
    if kind == "priciest":
        return max(candidates, key=lambda c: (c["price"], -c["id"]))
    try:
        return candidates[index]
    except IndexError:
        return None


def _price(value) -> str:
    text = f"{float(value):,.2f}"
    return "₹" + (text[:-3] if text.endswith(".00") else text)


def describe(selection: Selection, product: dict) -> str:
    """One sentence that tells the user which product was chosen and why."""
    kind, index = selection
    name, price = product["name"], _price(product["price"])
    if kind == "cheapest":
        return f"Among the products we just looked at, {name} is the cheapest at {price}."
    if kind == "priciest":
        return f"Among the products we just looked at, {name} is the most expensive at {price}."
    if index == -1:
        return f"The last option we looked at is {name} at {price}."
    return f"Option {index + 1} from the list we just looked at is {name} at {price}."