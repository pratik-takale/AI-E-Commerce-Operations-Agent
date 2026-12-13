
"""Strict matching of requested catalog specifications."""

import re

from app.utils.specification_rules import SpecificationFilters


SUBCATEGORY_CATEGORIES = {
    "Earbuds": "Audio",
    "Headphones": "Audio",
    "Neckbands": "Audio",
    "Speakers": "Audio",
    "Smart Watches": "Wearables",
    "Fitness Bands": "Wearables",
    "Power Banks": "Accessories",
    "Chargers": "Accessories",
    "Cables": "Accessories",
    "Bags": "Accessories",
    "Mouse and Keyboards": "Accessories",
}


def _capacity_gb(value) -> float | None:
    text = str(value or "").casefold()

    match = re.search(
        r"(\d+(?:\.\d+)?)\s*(gb|tb)\b",
        text,
    )

    if not match:
        return None

    amount = float(match.group(1))

    if match.group(2) == "tb":
        amount *= 1024

    return amount


def _capacity_matches(
    actual,
    requested,
    minimum=False,
) -> bool:

    if requested is None:
        return True

    if actual is None:
        return False

    if minimum:
        return actual >= requested

    return actual == requested


def match_specifications(
    product,
    filters: SpecificationFilters,
) -> bool:

    specs = {
        str(key).strip().casefold():
        str(value).strip().casefold()
        for key, value in (product.specs or {}).items()
    }

    # Subcategory
    if filters.subcategory:
        actual = (
            getattr(product, "subcategory", None) or ""
        ).casefold()

        if actual != filters.subcategory.casefold():
            return False

    # RAM
    if filters.ram_gb is not None:
        ram = _capacity_gb(specs.get("ram"))

        if not _capacity_matches(
            ram,
            filters.ram_gb,
            filters.ram_minimum,
        ):
            return False

    # Storage
    if filters.storage_gb is not None:
        storage_text = specs.get(
            "storage",
            specs.get("rom", ""),
        )

        storage = _capacity_gb(storage_text)

        if not _capacity_matches(
            storage,
            filters.storage_gb,
            filters.storage_minimum,
        ):
            return False

        if filters.storage_type:
            if not re.search(
                rf"\b{re.escape(filters.storage_type)}\b",
                storage_text,
            ):
                return False

    # Processor
    if filters.processor:
        processor = specs.get(
            "processor",
            specs.get("cpu", specs.get("chipset", "")),
        )

        pattern = re.escape(filters.processor)

        if not re.search(
            rf"\b{pattern}\b",
            processor,
        ):
            return False

    # Dedicated graphics
    if filters.dedicated_graphics:
        graphics = specs.get(
            "graphics",
            specs.get("gpu", ""),
        )

        if any(
            word in graphics
            for word in (
                "integrated",
                "no dedicated",
                "without dedicated",
            )
        ):
            return False

        if not any(
            word in graphics
            for word in (
                "dedicated",
                "rtx",
                "gtx",
                "radeon rx",
            )
        ):
            return False

    return True
