
"""Detect requested brands that are missing from the catalog."""

import re


POPULAR_BRANDS = (
    "Apple",
    "MacBook",
    "Samsung",
    "HP",
    "Dell",
    "Lenovo",
    "Asus",
    "Acer",
    "MSI",
    "Microsoft",
    "Google",
    "OnePlus",
    "Xiaomi",
    "Redmi",
    "Realme",
    "Vivo",
    "Oppo",
    "Motorola",
    "Nothing",
    "Sony",
    "JBL",
    "Boat",
    "Noise",
    "Fire-Boltt",
    "Logitech",
    "Razer",
    "Huawei",
    "Honor",
    "LG",
    "Toshiba",
)

BRAND_ALIASES = {
    "macbook": "Apple",
    "iphone": "Apple",
    "ipad": "Apple",
    "airpods": "Apple",
}


def contains_name(text: str, name: str) -> bool:
    return bool(
        re.search(
            rf"(?<!\w){re.escape(name)}(?!\w)",
            text,
            re.IGNORECASE,
        )
    )


def find_requested_brand(
    text: str,
    catalog_brands: list[str],
) -> str | None:

    for alias, brand in BRAND_ALIASES.items():
        if contains_name(text, alias):
            return brand

    candidates = sorted(
        set(POPULAR_BRANDS) | set(catalog_brands),
        key=len,
        reverse=True,
    )

    for brand in candidates:
        if contains_name(text, brand):
            return brand

    return None


def unavailable_brand(
    text: str,
    catalog_brands: list[str],
) -> str | None:

    requested = find_requested_brand(
        text,
        catalog_brands,
    )

    if not requested:
        return None

    available = {
        brand.casefold()
        for brand in catalog_brands
    }

    if requested.casefold() not in available:
        return requested

    return None
