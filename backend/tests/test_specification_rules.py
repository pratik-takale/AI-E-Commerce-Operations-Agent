
import pytest

from app.utils.specification_rules import (
    extract_specifications,
    has_specification_filters,
)


@pytest.mark.parametrize(
    "query, expected",
    [
        ("Laptop with 8GB RAM", 8),
        ("Laptop with 16GB RAM", 16),
        ("Laptop with 32 GB RAM", 32),
    ],
)
def test_ram(query, expected):
    result = extract_specifications(query)
    assert result.ram_gb == expected


@pytest.mark.parametrize(
    "query, expected",
    [
        ("Laptop with 256GB SSD", 256),
        ("Laptop with 512GB SSD", 512),
        ("Laptop with 1TB SSD", 1024),
        ("Laptop with 2TB SSD", 2048),
    ],
)
def test_storage(query, expected):
    result = extract_specifications(query)
    assert result.storage_gb == expected


@pytest.mark.parametrize(
    "query, expected",
    [
        ("Intel Core i3 laptop", "i3"),
        ("Core i5 laptop", "i5"),
        ("i7 laptop", "i7"),
        ("Ryzen 7 laptop", "ryzen 7"),
    ],
)
def test_processor(query, expected):
    result = extract_specifications(query)
    assert result.processor == expected


def test_multiple_filters():
    result = extract_specifications(
        "Cheapest i7 laptop with 16GB RAM and 1TB SSD"
    )

    assert result.processor == "i7"
    assert result.ram_gb == 16
    assert result.storage_gb == 1024
    assert result.storage_type == "ssd"


def test_minimum_ram():
    result = extract_specifications(
        "Laptop with at least 16GB RAM"
    )

    assert result.ram_gb == 16
    assert result.ram_minimum is True


def test_dedicated_graphics():
    result = extract_specifications(
        "Laptop with dedicated graphics"
    )

    assert result.dedicated_graphics is True


def test_earbuds():
    result = extract_specifications(
        "Wireless earbuds under 2000"
    )

    assert result.subcategory == "Earbuds"


def test_no_specifications():
    result = extract_specifications(
        "Show me laptops"
    )

    assert not has_specification_filters(result)
