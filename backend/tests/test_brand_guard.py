
import pytest

from app.utils.brand_guard import unavailable_brand


CATALOG_BRANDS = [
    "Nova",
    "Zenix",
    "Orbit",
    "Vertex",
    "Aurora",
    "Pixelon",
]


@pytest.mark.parametrize(
    "query, expected",
    [
        ("Apple laptop purchase", "Apple"),
        ("Apple laptop is available", "Apple"),
        ("Show me MacBook", "Apple"),
        ("Buy iPhone 16", "Apple"),
        ("Samsung mobile", "Samsung"),
        ("Sony headphones", "Sony"),
        ("Nova laptop", None),
        ("Orbit gaming laptop", None),
        ("Best laptop under 50000", None),
        ("Where is my order", None),
    ],
)
def test_brand_validation(query, expected):

    assert unavailable_brand(
        query,
        CATALOG_BRANDS,
    ) == expected


def test_available_apple_brand():

    assert unavailable_brand(
        "Apple laptop",
        ["Apple", "Nova"],
    ) is None
