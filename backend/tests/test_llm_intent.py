from app.utils.llm_intent import parse_interpretation
from app.utils.product_compare import build_comparison

BRANDS = ["Nova", "Zenix"]
CATS = ["Laptops", "Smartphones"]


def parse(raw):
    return parse_interpretation(raw, BRANDS, CATS)


def test_valid_json_with_surrounding_text():
    result = parse('Sure! {"intent": "product_search", "brand": "nova", "category": "laptops", '
                   '"max_price": 50000, "query": "laptop for students"} done')
    assert result.intent == "product_search" and result.brand == "Nova" and result.category == "Laptops"
    assert result.max_price == 50000 and result.query == "laptop for students"


def test_write_intents_are_rejected():
    for intent in ("order_create", "order_cancel", "complaint", "return_request", "confirm"):
        assert parse('{"intent": "%s"}' % intent) is None


def test_unknown_brand_and_bad_numbers_are_dropped():
    result = parse('{"intent": "product_search", "brand": "Acme", "category": "Cars", '
                   '"min_price": -5, "max_price": "abc"}')
    assert result.brand is None and result.category is None
    assert result.min_price is None and result.max_price is None


def test_swapped_price_range_is_dropped():
    result = parse('{"intent": "product_search", "min_price": 900, "max_price": 100}')
    assert result.min_price is None and result.max_price is None


def test_garbage_is_rejected():
    assert parse("no json here") is None
    assert parse("[1, 2]") is None
    assert parse('{"intent": ') is None


def test_compare_list_is_limited():
    result = parse('{"intent": "product_compare", "compare": ["a", "b", "c", "d"]}')
    assert result.compare == ["a", "b", "c"]


def test_comparison_text():
    text = build_comparison([
        {"name": "A", "price": 1000, "rating": 4.0, "stock_status": "In Stock", "specs": {"RAM": "8 GB"}},
        {"name": "B", "price": 900, "rating": None, "stock_status": "Out of Stock", "specs": {"RAM": "6 GB", "OS": "X"}},
    ])
    assert "Lowest price: B (₹900)." in text and "Highest rated: A (4.0/5)." in text
    assert "- RAM: 8 GB | 6 GB" in text and "- OS: - | X" in text