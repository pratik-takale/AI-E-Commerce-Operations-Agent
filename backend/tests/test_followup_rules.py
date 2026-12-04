from app.utils.followup_rules import describe, detect_selection, has_pronoun, pick
from app.utils.intent_rules import Intent, parse_message

CANDIDATES = [
    {"id": 3, "name": "HP Laptop", "price": 48000.0},
    {"id": 4, "name": "Dell Laptop", "price": 52000.0},
    {"id": 5, "name": "Acer Laptop", "price": 39000.0},
]


def test_detect_selection():
    assert detect_selection("Which one is cheapest?") == ("cheapest", None)
    assert detect_selection("what is the most expensive one") == ("priciest", None)
    assert detect_selection("I want the second one") == ("ordinal", 1)
    assert detect_selection("the third option") == ("ordinal", 2)
    assert detect_selection("the last one") == ("ordinal", -1)
    assert detect_selection("Show me laptops") is None


def test_pick():
    assert pick(("cheapest", None), CANDIDATES)["name"] == "Acer Laptop"
    assert pick(("priciest", None), CANDIDATES)["name"] == "Dell Laptop"
    assert pick(("ordinal", 1), CANDIDATES)["id"] == 4
    assert pick(("ordinal", -1), CANDIDATES)["id"] == 5
    assert pick(("ordinal", 7), CANDIDATES) is None
    assert pick(("cheapest", None), []) is None


def test_describe():
    assert describe(("cheapest", None), CANDIDATES[0]) == (
        "Among the products we just looked at, HP Laptop is the cheapest at ₹48,000."
    )


def test_pronouns():
    assert has_pronoun("Is it available?")
    assert has_pronoun("What is its price?")
    assert not has_pronoun("Show me laptops")


def test_follow_up_messages_still_map_to_the_right_agents():
    def intents(text):
        return [step.intent for step in parse_message(text).plan]

    assert intents("Show me laptops.") == [Intent.PRODUCT_SEARCH]
    assert intents("Which one is cheapest?") == [Intent.PRODUCT_SEARCH]
    assert intents("Is it available?") == [Intent.STOCK_CHECK]
    assert intents("What is its price?") == [Intent.PRODUCT_SEARCH]