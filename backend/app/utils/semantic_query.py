"""Helpers that understand shopping questions. Pure Python: no database, no network."""
import re

# "compare A vs B", "difference between A and B", "which is better"
COMPARE_RE = re.compile(
    r"\b(?:compare|comparison|versus|vs|difference between|which is better)\b", re.IGNORECASE
)

STOPWORDS = {
    "a", "an", "the", "i", "me", "my", "we", "you", "your", "it", "is", "are", "was", "be", "there", "any",
    "some", "of", "in", "on", "at", "to", "for", "with", "and", "or", "from", "than", "that", "this", "these",
    "those", "one", "ones", "do", "does", "have", "has", "can", "could", "would", "should", "please", "want",
    "need", "looking", "look", "show", "find", "search", "list", "browse", "recommend", "suggest", "get",
    "tell", "about", "details", "specs", "spec", "price", "prices", "cost", "how", "much", "what", "which",
    "under", "below", "above", "over", "less", "more", "upto", "up", "within", "around", "between", "max",
    "min", "maximum", "minimum", "cheap", "cheaper", "cheapest", "best", "good", "top", "budget", "available",
    "stock", "new", "latest", "rs", "inr", "k", "thousand", "lakh", "lakhs", "buy", "sell", "sale",
}

# Words that only name a category. They are handled by the category filter, not by meaning.
CATEGORY_WORDS = {
    "phone", "phones", "smartphone", "smartphones", "mobile", "mobiles", "laptop", "laptops", "notebook",
    "notebooks", "tablet", "tablets", "ipad", "headphone", "headphones", "earphone", "earphones", "earbud",
    "earbuds", "speaker", "speakers", "audio", "watch", "watches", "smartwatch", "smartwatches", "wearable",
    "wearables", "charger", "chargers", "cable", "cables", "power", "bank", "banks", "powerbank", "mouse",
    "mice", "keyboard", "keyboards", "bag", "bags", "backpack", "backpacks", "pen", "drive", "drives",
    "accessory", "accessories", "product", "products", "item", "items", "device", "devices", "electronics",
}

TOKEN_RE = re.compile(r"[a-z0-9]+")


def descriptive_terms(text: str, brands=()) -> list[str]:
    """Words that describe what the user wants (for example 'gaming', 'camera').
    Empty means a plain category, brand or price search that filters can answer."""
    brand_words = {b.lower() for b in brands if b}
    terms = []
    for token in TOKEN_RE.findall(text.lower()):
        if token in STOPWORDS or token in CATEGORY_WORDS or token in brand_words:
            continue
        if token.isdigit() or re.fullmatch(r"\d+k", token):
            continue
        terms.append(token)
    return terms


def find_brand(text: str, brands) -> str | None:
    lookup = {b.lower(): b for b in brands if b}
    for token in TOKEN_RE.findall(text.lower()):
        if token in lookup:
            return lookup[token]
    return None


_PREFIX_RE = re.compile(
    r"^\s*(?:please\s+)?(?:can you\s+)?"
    r"(?:what(?:'s| is) the difference between|difference between|which is better,?|"
    r"comparison of|compare(?: the)?)\s*",
    re.IGNORECASE,
)
_SPLIT_RE = re.compile(r"\s+(?:vs\.?|versus|v/s|and|with|or)\s+|\s*,\s*", re.IGNORECASE)


def split_compare_names(text: str, limit: int = 3) -> list[str]:
    """'Compare Nova Pro vs Zenix Pro' -> ['Nova Pro', 'Zenix Pro']"""
    cleaned = _PREFIX_RE.sub("", text.strip().rstrip("?.! "))
    return [part.strip() for part in _SPLIT_RE.split(cleaned) if part.strip()][:limit]