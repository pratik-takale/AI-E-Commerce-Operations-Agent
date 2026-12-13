
"""Normalize common shopping query spelling mistakes."""

import re
from difflib import get_close_matches


SHOPPING_KEYWORDS = (
    "cheapest",
    "expensive",
    "affordable",
    "recommend",
    "laptop",
    "laptops",
    "smartphone",
    "smartphones",
    "headphones",
    "earbuds",
    "tablet",
    "gaming",
    "coding",
    "available",
    "budget",
    "compare",
)

COMMON_TYPOS = {
    "chepaest": "cheapest",
    "chepest": "cheapest",
    "cheapestt": "cheapest",
    "cheepest": "cheapest",
    "cheper": "cheaper",
    "chepaer": "cheaper",
    "chapest": "cheapest",
    "chepast": "cheapest",
    "lapotp": "laptop",
    "laptpo": "laptop",
    "laptp": "laptop",
    "smarphone": "smartphone",
    "smartfone": "smartphone",
    "headfone": "headphones",
    "headphons": "headphones",
    "earbds": "earbuds",
    "recomend": "recommend",
    "recommand": "recommend",
    "gamimg": "gaming",
    "gamming": "gaming",
    "availble": "available",
    "avialable": "available",
    "buget": "budget",
    "expencive": "expensive",
    "compar": "compare",
}


def normalize_shopping_query(text: str) -> str:
    def correct(match):
        original = match.group(0)
        word = original.lower()

        if word in COMMON_TYPOS:
            return COMMON_TYPOS[word]

        return original

    return re.sub(
        r"\b[a-zA-Z]+\b",
        correct,
        text,
    )
