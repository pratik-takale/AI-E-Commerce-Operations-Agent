
"""Extract structured product specification filters."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class SpecificationFilters:
    ram_gb: int | None = None
    ram_minimum: bool = False
    storage_gb: int | None = None
    storage_minimum: bool = False
    storage_type: str | None = None
    processor: str | None = None
    dedicated_graphics: bool = False
    subcategory: str | None = None


def extract_specifications(
    text: str,
) -> SpecificationFilters:

    t = " ".join(text.lower().split())

    ram_gb = None
    ram_minimum = False
    storage_gb = None
    storage_minimum = False
    storage_type = None
    processor = None
    subcategory = None

    # RAM
    ram_match = re.search(
        r"\b(at least\s+|minimum\s+)?"
        r"(\d+)\s*gb\s*ram\b",
        t,
    )

    if ram_match:
        ram_gb = int(ram_match.group(2))
        ram_minimum = bool(ram_match.group(1))

    # Storage
    storage_match = re.search(
        r"\b(at least\s+|minimum\s+)?"
        r"(\d+)\s*(gb|tb)\s*"
        r"(ssd|hdd|storage|rom)\b",
        t,
    )

    if storage_match:
        storage_gb = int(storage_match.group(2))

        if storage_match.group(3) == "tb":
            storage_gb *= 1024

        storage_minimum = bool(
            storage_match.group(1)
        )

        if storage_match.group(4) in ("ssd", "hdd"):
            storage_type = storage_match.group(4)

    # Processor
    processor_match = re.search(
        r"\b(?:intel\s+)?(?:core\s+)?"
        r"(i[3579])\b",
        t,
    )

    if processor_match:
        processor = processor_match.group(1)

    else:
        ryzen_match = re.search(
            r"\bryzen\s*([3579])\b",
            t,
        )

        if ryzen_match:
            processor = (
                f"ryzen {ryzen_match.group(1)}"
            )

    # Graphics
    dedicated_graphics = bool(
        re.search(
            r"\b(?:dedicated graphics|"
            r"dedicated gpu|dedicated graphics card)\b",
            t,
        )
    )

    # Subcategory
    subcategories = {
        "Earbuds": r"\b(?:earbuds?|tws)\b",
        "Headphones": r"\bheadphones?\b",
        "Neckbands": r"\bneckbands?\b",
        "Speakers": r"\bspeakers?\b",
        "Smart Watches": r"\bsmart\s*watches?\b",
        "Fitness Bands": r"\bfitness\s*bands?\b",
        "Power Banks": r"\bpower\s*banks?\b",
        "Chargers": r"\bchargers?\b",
        "Cables": r"\bcables?\b",
        "Bags": r"\b(?:laptop bags?|backpacks?)\b",
        "Mouse and Keyboards": r"\b(?:mouse|mice|keyboards?)\b",
    }

    for name, pattern in subcategories.items():
        if re.search(pattern, t):
            subcategory = name
            break

    return SpecificationFilters(
        ram_gb=ram_gb,
        ram_minimum=ram_minimum,
        storage_gb=storage_gb,
        storage_minimum=storage_minimum,
        storage_type=storage_type,
        processor=processor,
        dedicated_graphics=dedicated_graphics,
        subcategory=subcategory,
    )


def has_specification_filters(
    filters: SpecificationFilters,
) -> bool:

    return any((
        filters.ram_gb is not None,
        filters.storage_gb is not None,
        filters.processor is not None,
        filters.dedicated_graphics,
        filters.subcategory is not None,
    ))
