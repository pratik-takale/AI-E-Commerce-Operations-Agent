from app.utils.product_matching import rank_products

CATALOG = [
    {"id": 1, "name": "iPhone 16", "price": 65000.0, "category": "Smartphones"},
    {"id": 2, "name": "Samsung Galaxy", "price": 35000.0, "category": "Smartphones"},
    {"id": 3, "name": "HP Laptop", "price": 48000.0, "category": "Laptops"},
    {"id": 4, "name": "Dell Laptop", "price": 52000.0, "category": "Laptops"},
    {"id": 6, "name": "Smart Watch", "price": 4999.0, "category": "Wearables"},
]


def names(text: str) -> list[str]:
    return [p["name"] for p in rank_products(CATALOG, text)]


def test_partial_name_finds_the_product():
    assert names("is iphone available") == ["iPhone 16"]
    assert rank_products(CATALOG, "is iphone available")[0]["exact"] is True


def test_generic_word_returns_all_ties():
    assert names("show laptops") == ["HP Laptop", "Dell Laptop"]


def test_specific_name_wins_over_generic_word():
    assert names("show me dell laptop") == ["Dell Laptop"]


def test_numbers_alone_never_match():
    assert names("track order #16") == []
    assert names("hello") == []


def test_partial_match_is_marked_inexact():
    match = rank_products(CATALOG, "is the smart tv in stock")[0]
    assert match["name"] == "Smart Watch"
    assert match["exact"] is False