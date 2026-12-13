
from types import SimpleNamespace

import pytest

from app.services.specification_service import (
    match_specifications,
)
from app.utils.specification_rules import (
    extract_specifications,
)


def make_laptop():
    return SimpleNamespace(
        id=1,
        category="Laptops",
        subcategory="Laptops",
        specs={
            "RAM": "16 GB",
            "Storage": "1 TB SSD",
            "Processor": "Intel Core i7",
            "Graphics": "8 GB dedicated",
        },
    )


@pytest.mark.parametrize(
    "query, expected",
    [
        ("16GB RAM laptop", True),
        ("8GB RAM laptop", False),
        ("32GB RAM laptop", False),
        ("At least 8GB RAM laptop", True),
        ("At least 32GB RAM laptop", False),
        ("Laptop with 1TB SSD", True),
        ("Laptop with 1024GB SSD", True),
        ("Laptop with 512GB SSD", False),
        ("Laptop with 1TB HDD", False),
        ("Laptop with i7 processor", True),
        ("Laptop with i5 processor", False),
        ("Ryzen 7 laptop", False),
        ("Laptop with dedicated graphics", True),
        ("i7 laptop with 16GB RAM and 1TB SSD", True),
        ("i5 laptop with 16GB RAM and 1TB SSD", False),
    ],
)
def test_specification_matching(query, expected):

    product = make_laptop()
    filters = extract_specifications(query)

    assert match_specifications(
        product,
        filters,
    ) == expected


def test_missing_ram():
    product = make_laptop()
    del product.specs["RAM"]

    assert not match_specifications(
        product,
        extract_specifications("16GB RAM laptop"),
    )


def test_integrated_graphics():
    product = make_laptop()
    product.specs["Graphics"] = "Integrated"

    assert not match_specifications(
        product,
        extract_specifications(
            "Laptop with dedicated graphics"
        ),
    )


def test_earbuds_subcategory():
    product = SimpleNamespace(
        category="Audio",
        subcategory="Earbuds",
        specs={},
    )

    assert match_specifications(
        product,
        extract_specifications("Wireless earbuds"),
    )

    assert not match_specifications(
        product,
        extract_specifications("Headphones"),
    )


def test_smart_watch_subcategory():
    product = SimpleNamespace(
        category="Wearables",
        subcategory="Smart Watches",
        specs={},
    )

    assert match_specifications(
        product,
        extract_specifications("Smartwatch"),
    )
