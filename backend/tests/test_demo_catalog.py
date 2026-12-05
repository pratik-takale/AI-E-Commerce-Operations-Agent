from collections import Counter

from app.utils.demo_catalog import build_catalog


def test_catalog_has_150_unique_products():
    items = build_catalog()
    assert len(items) == 150
    assert len({item["name"] for item in items}) == 150


def test_category_counts():
    counts = Counter(item["category"] for item in build_catalog())
    assert counts == {
        "Smartphones": 40, "Laptops": 25, "Tablets": 15,
        "Audio": 20, "Wearables": 15, "Accessories": 35,
    }


def test_prices_ratings_and_specs_are_valid():
    for item in build_catalog():
        assert 0 < item["price"] < item["mrp"]
        assert 3.6 <= item["rating"] <= 4.7
        assert item["stock"] >= 0
        assert item["specs"] and item["highlights"]
        assert len(item["name"]) <= 200


def test_names_are_safe_for_the_chat_parser():
    for item in build_catalog():
        lowered = item["name"].lower()
        assert " and " not in lowered
        assert ". " not in lowered


def test_catalog_is_deterministic():
    assert build_catalog() == build_catalog()