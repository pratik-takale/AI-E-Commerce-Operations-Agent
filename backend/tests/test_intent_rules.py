from app.utils.intent_rules import (
    Intent, detect_confirmation, extract_category, extract_price_range,
    extract_quantity, is_allowed, parse_message, split_address,
)


def intents(text: str) -> list[Intent]:
    return [step.intent for step in parse_message(text).plan]


def test_intent_table_from_the_task():
    assert intents("Show me laptops under 50000") == [Intent.PRODUCT_SEARCH]
    assert intents("Is iPhone 16 in stock?") == [Intent.STOCK_CHECK]
    assert intents("Place an order for 2 Samsung Galaxy") == [Intent.ORDER_CREATE]
    assert intents("Where is order #4?") == [Intent.ORDER_TRACK]
    assert intents("Track my order") == [Intent.ORDER_TRACK]
    assert intents("I received a damaged product.") == [Intent.COMPLAINT]
    assert intents("I want to cancel my order.") == [Intent.ORDER_CANCEL]


def test_task_example_uses_two_agents_in_order():
    assert intents("Check whether iPhone is available and create an order.") == [
        Intent.STOCK_CHECK, Intent.ORDER_CREATE,
    ]


def test_multi_intent_with_complaint_and_cancel():
    assert intents("My order has not arrived and I want to cancel it") == [
        Intent.COMPLAINT, Intent.ORDER_CANCEL,
    ]


def test_questions_do_not_trigger_actions():
    assert intents("How do I cancel my order?") == [Intent.FAQ]
    assert intents("What is your return policy?") == [Intent.FAQ]
    assert intents("How do I place an order?") == []


def test_unknown_message():
    assert intents("hello") == []


def test_steps_are_limited():
    parsed = parse_message("show laptops and track order #1 and is iphone in stock and I want to cancel order 2", 3)
    assert len(parsed.plan) == 3
    assert parsed.truncated is True


def test_permissions():
    assert is_allowed("customer", Intent.ORDER_CREATE)
    assert not is_allowed("admin", Intent.ORDER_CREATE)
    assert not is_allowed("admin", Intent.ORDER_CANCEL)
    assert not is_allowed("admin", Intent.CONFIRM)
    assert is_allowed("admin", Intent.STOCK_CHECK)
    assert is_allowed("admin", Intent.ORDER_TRACK)


def test_confirmation_words():
    assert detect_confirmation("Yes, confirm!", True) == "confirm"
    assert detect_confirmation("no", True) == "decline"
    assert detect_confirmation("cancel", True) == "decline"
    assert detect_confirmation("cancel", False) is None
    assert detect_confirmation("ok", True) is None
    assert detect_confirmation("yes but make it 3", True) is None


def test_quantity_extraction():
    assert extract_quantity("order 2 iphones") == 2
    assert extract_quantity("Place an order for 3 Samsung Galaxy") == 3
    assert extract_quantity("iPhone 16 x2") == 2
    assert extract_quantity("buy iPhone 16") is None
    assert extract_quantity("track order #12") is None
    assert extract_quantity("I want two laptops") == 2


def test_price_and_category():
    assert extract_price_range("laptops under 50,000") == (None, 50000.0)
    assert extract_price_range("phones above 30k") == (30000.0, None)
    assert extract_category("show me laptops") == "Laptops"
    assert extract_category("is iphone available") is None


def test_address_is_split_from_the_request():
    rest, address = split_address("Order 1 iPhone 16 and ship to Flat 4, MG Road, Pune 411001")
    assert rest == "Order 1 iPhone 16"
    assert address.startswith("Flat 4")
    assert split_address("Order 1 iPhone 16") == ("Order 1 iPhone 16", None)
def test_electronics_categories():
    assert extract_category("show me tablets") == "Tablets"
    assert extract_category("do you have a phone charger") == "Accessories"
    assert extract_category("laptop bag under 2000") == "Accessories"
    assert extract_category("show me phones under 15000") == "Smartphones"
    assert extract_category("best earbuds") == "Audio"
    assert intents("Show me chargers") == [Intent.PRODUCT_SEARCH]
    assert intents("Show me tablets under 20000") == [Intent.PRODUCT_SEARCH]
def test_compare_intent_stays_in_one_piece():
    assert intents("Compare Nova Pro vs Zenix Pro") == [Intent.PRODUCT_COMPARE]
    assert intents("compare nova pro and zenix pro") == [Intent.PRODUCT_COMPARE]
    assert intents("What is the difference between Nova Lite and Zenix Lite?") == [Intent.PRODUCT_COMPARE]