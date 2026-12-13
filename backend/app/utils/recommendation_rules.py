
"""Rule-based extraction of product recommendation preferences."""

import re
from dataclasses import dataclass
from app.utils.query_normalizer import normalize_shopping_query

@dataclass(frozen=True)
class RecommendationPreferences:
    mode: str = "default"
    limit: int = 5
    in_stock: bool = False
    use_case: str | None = None
    min_rating: float | None = None


NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}


USE_CASES = {
    "gaming": (
        "gaming", "gamer", "play games", "गेमिंग",
    ),
    "coding": (
        "coding", "programming", "developer",
        "software development", "कोडिंग",
    ),
    "office": (
        "office", "business", "work from home",
    ),
    "student": (
        "student", "college", "study", "school",
    ),
    "editing": (
        "video editing", "photo editing",
        "graphic design", "content creation",
    ),
    "travel": (
        "travel", "portable", "lightweight",
    ),
    "photography": (
        "photography", "camera quality",
        "best camera",
    ),
}


def extract_recommendation(
    text: str,
) -> RecommendationPreferences:

    t = " ".join(
    normalize_shopping_query(text)
    .casefold()
    .split()
)

    mode = "default"
    limit = 5
    in_stock = False
    use_case = None
    min_rating = None

    # Recommendation mode.
    if re.search(
        r"\b(?:cheapest|lowest[- ]priced?|"
        r"least expensive|most affordable|"
        r"minimum price|lowest cost)\b",
        t,
    ) or any(
        x in t for x in (
            "सबसे सस्ता",
            "सर्वात स्वस्त",
        )
    ):
        mode = "cheapest"
        limit = 1

    elif re.search(
        r"\b(?:most expensive|highest[- ]priced?|"
        r"maximum price|highest cost|"
        r"costliest|priciest)\b",
        t,
    ):
        mode = "expensive"
        limit = 1

    elif re.search(
        r"\b(?:highest rated|top rated|best rated|"
        r"highest-rated|top-rated)\b",
        t,
    ):
        mode = "rating"
        limit = 1

    elif re.search(
        r"\b(?:best|top|recommend|recommended|"
        r"suggest|ideal)\b",
        t,
    ) or any(
        x in t for x in (
            "सबसे अच्छा",
            "सर्वात चांगला",
            "सर्वोत्तम",
        )
    ):
        mode = "best"

        if re.search(r"\b(?:best|ideal)\b", t):
            limit = 1

    # Product count: always evaluated, regardless of mode.
    
    # Extract the requested product count.
    count_match = re.search(
        r"\b(?:top|best|cheapest|most expensive|"
        r"show(?: me)?|recommend|suggest)"
        r"\s+(?:the\s+)?"
        r"(\d{1,2}|one|two|three|four|five|six|"
        r"seven|eight|nine|ten)\b"
        r"(?!\s*(?:k\b|gb\b|tb\b|inch\b|,|\.|\d))",
        t,
    )

    # Also support "one laptop", "3 smartphones", etc.
    if count_match is None:
        count_match = re.search(
            r"\b(\d{1,2}|one|two|three|four|five|"
            r"six|seven|eight|nine|ten)"
            r"\s+(?:laptops?|smartphones?|phones?|"
            r"tablets?|headphones?|earbuds?|"
            r"products?|items?|options?|"
            r"smartwatches?)\b",
            t,
        )

    if count_match:
        value = count_match.group(1)

        count = (
            int(value)
            if value.isdecimal()
            else NUMBER_WORDS[value]
        )

        limit = max(1, min(count, 10))

    elif re.search(
        r"\b(?:only one|just one|single product)\b",
        t,
    ):
        limit = 1


    if count_match:
        value = count_match.group(1)

        count = (
            int(value)
            if value.isdecimal()
            else NUMBER_WORDS[value]
        )

        limit = max(1, min(count, 10))

    elif re.search(
        r"\b(?:only one|just one|single product)\b",
        t,
    ):
        limit = 1

    # Stock preference.
    if mode != "default":
        in_stock = True

    if re.search(
        r"\b(?:in stock|available only|"
        r"only available|ready to ship|"
        r"show(?: me)? available)\b",
        t,
    ):
        in_stock = True

    # Customer use case.
    for name, phrases in USE_CASES.items():
        if any(
            re.search(
                r"(?<!\w)"
                + re.escape(phrase)
                + r"(?!\w)",
                t,
            )
            for phrase in phrases
        ):
            use_case = name
            break

    # Minimum rating.
    rating_match = re.search(
        r"\b(?:rating|rated)\s*"
        r"(?:above|at least|minimum|>=)?\s*"
        r"([0-5](?:\.\d+)?)"
        r"(?![\d.])"
        r"(?:\s*stars?)?",
        t,
    )

    if rating_match:
        rating = float(rating_match.group(1))

        if 0 <= rating <= 5:
            min_rating = rating

    return RecommendationPreferences(
        mode=mode,
        limit=limit,
        in_stock=in_stock,
        use_case=use_case,
        min_rating=min_rating,
    )
