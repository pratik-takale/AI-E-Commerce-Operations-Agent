from app.utils.support_rules import (
    Intent, classify_intent, classify_priority, extract_order_id, extract_ticket_id,
)


def test_example_messages_from_the_task():
    assert classify_intent("My order has not arrived.") == Intent.COMPLAINT
    assert classify_intent("I received a damaged product.") == Intent.COMPLAINT
    assert classify_intent("I want to return my product.") == Intent.RETURN_PRODUCT
    assert classify_intent("I want to cancel my order.") == Intent.CANCEL_ORDER


def test_questions_get_faq_answers_not_actions():
    assert classify_intent("How do I cancel my order?") == Intent.FAQ
    assert classify_intent("What is your return policy?") == Intent.FAQ
    assert classify_intent("How long does refund take?") == Intent.FAQ
    assert classify_intent("Does the laptop have warranty?") == Intent.FAQ


def test_ticket_status_and_unknown():
    assert classify_intent("What is the status of ticket 5?") == Intent.TICKET_STATUS
    assert classify_intent("Show my tickets") == Intent.TICKET_STATUS
    assert classify_intent("hello") == Intent.UNKNOWN
    assert classify_intent("   ") == Intent.UNKNOWN


def test_past_tense_cancelled_is_not_a_cancel_request():
    assert classify_intent("My order was cancelled but refund not received") == Intent.COMPLAINT


def test_extract_numbers():
    assert extract_order_id("Cancel order #12") == 12
    assert extract_order_id("my order has not arrived") is None
    assert extract_ticket_id("status of ticket 5") == 5
    assert extract_order_id("status of ticket #5") is None


def test_priority_rules():
    assert classify_priority("My order has not arrived.") == "high"
    assert classify_priority("I received a damaged product.") == "high"
    assert classify_priority("I want to return my product.", "return") == "medium"
    assert classify_priority("The delivery was late") == "medium"
    assert classify_priority("Just a suggestion about your website") == "low"
    assert classify_priority("Please cancel, this is urgent", "cancellation") == "high"
    assert classify_priority("The delivery was late", "complaint", 65000) == "high"
def test_policy_questions_are_faq_not_complaints():
    assert classify_intent("What is the refund policy?") == Intent.FAQ
    assert classify_intent("How many days do customers have to request a refund?") == Intent.FAQ
    assert classify_intent("What are the shipping charges?") == Intent.FAQ
    assert classify_intent("I want a refund") == Intent.COMPLAINT