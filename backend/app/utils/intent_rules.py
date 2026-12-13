"""Rule-based intent detection for the orchestrator. Pure Python: no database, no Redis."""
import re
from dataclasses import dataclass
from enum import Enum
from app.utils.semantic_query import COMPARE_RE
from app.utils import support_rules
from app.utils.specification_rules import (
    extract_specifications,
    has_specification_filters,
)

class Intent(str, Enum):
    PRODUCT_SEARCH = "product_search"
    PRODUCT_COMPARE = "product_compare"
    STOCK_CHECK = "stock_check"
    ORDER_CREATE = "order_create"
    ORDER_TRACK = "order_track"
    ORDER_CANCEL = "order_cancel"
    COMPLAINT = "complaint"
    RETURN_REQUEST = "return_request"
    TICKET_STATUS = "ticket_status"
    FAQ = "faq"
    CONFIRM = "confirm"
    DECLINE = "decline"
    UNKNOWN = "unknown"
    PAYMENT_STATUS = "payment_status"
    PAYMENT_METHOD = "payment_method"
    REFUND_STATUS = "refund_status"
    RETURN_STATUS = "return_status"


# Which agent handles which intent (CONFIRM is routed by the pending action type)
AGENT_FOR_INTENT: dict[Intent, str] = {
    Intent.PRODUCT_SEARCH: "product",
    Intent.STOCK_CHECK: "inventory",
    Intent.ORDER_CREATE: "order",
    Intent.ORDER_TRACK: "order",
    Intent.ORDER_CANCEL: "support",
    Intent.COMPLAINT: "support",
    Intent.RETURN_REQUEST: "support",
    Intent.TICKET_STATUS: "support",
    Intent.FAQ: "support",
    Intent.PRODUCT_COMPARE: "product",
    Intent.PAYMENT_STATUS: "payment",
    Intent.PAYMENT_METHOD: "payment",
    Intent.REFUND_STATUS: "payment",
    Intent.RETURN_STATUS: "payment",
}

# Actions that only a customer account may perform through chat
CUSTOMER_ONLY_INTENTS = {
    Intent.ORDER_CREATE, Intent.ORDER_CANCEL, Intent.COMPLAINT,
    Intent.RETURN_REQUEST, Intent.CONFIRM,
}
# Intents that need a resolved product
PRODUCT_INTENTS = {Intent.PRODUCT_SEARCH, Intent.STOCK_CHECK, Intent.ORDER_CREATE}
# Sensitive steps are skipped when an earlier step failed
SENSITIVE_INTENTS = {Intent.ORDER_CREATE, Intent.ORDER_CANCEL, Intent.CONFIRM}
# Steps that change data (used for the timeout message)
WRITE_INTENTS = {Intent.CONFIRM, Intent.COMPLAINT, Intent.RETURN_REQUEST}


def is_allowed(role: str, intent: Intent) -> bool:
    """Permission check that runs before any agent is executed."""
    if intent in CUSTOMER_ONLY_INTENTS:
        return role == "customer"
    return role in ("customer", "admin")


# ---------- Patterns ----------
RECENT_ORDER_RE = re.compile(
    r"\b(?:last|latest|recent|previous|past|most recent)"
    r"\s+(?:(?:\d{1,3}|one|two|three|four|five|six|"
    r"seven|eight|nine|ten)\s+)?orders?\b"
)
TRACK_RE = re.compile(
    r"\btrack(?:ing)?\b"
    r"|\bwhere(?:'s| is| are)?\s+(?:my\s+|the\s+)?(?:order|orders|package|parcel|delivery)\b"
    r"|\border status\b|\bstatus of (?:my |the )?order\b|\bdelivery status\b|\bmy orders\b"
    r"|\bwhen will (?:my|the) (?:order|package|parcel)\b"
    r"|\b(?:check|show|view|see|find|list|get)\s+(?:me\s+)?(?:my\s+|the\s+)?(?:recent\s+|latest\s+|previous\s+|past\s+)?orders?\b"
    r"|\b(?:my\s+)?(?:order history|purchase history|recent purchases|past purchases)\b"
    r"|\bwhat did i (?:buy|purchase|order)(?: recently)?\b"
    r"|\b(?:has|have)\s+my\s+(?:order|package|parcel)\s+(?:arrived|shipped|been shipped|been delivered)\b"
    r"|\b(?:how is|what happened to)\s+my\s+(?:order|package|parcel)\b"
)

CREATE_RE = re.compile(
    r"\b(?:place|create|make|buy|purchase|book)\b"
    r"|\border\s+(?:me\s+)?(?:a|an|the|some|\d+|one|two|three|four|five)\b"
    r"|\b(?:want|would like|wish) to order\b"
    r"|^order\s+(?!status\b|#|number\b|id\b|no\b)\w"
)

STOCK_RE = re.compile(
    r"\b(?:in stock|out of stock|available|availability|stock|do you have|have you got|any left|remaining)\b"
)

SEARCH_RE = re.compile(
    r"\b(?:show|find|search|looking for|look for|list|browse|recommend|suggest|compare|"
    r"price|prices|cost|how much|under|below|above|less than|more than|upto|up to|cheaper|"
    r"cheapest|budget|details|specs?|specifications?|tell me about|do you sell|products?|"
    r"smartphones?|phones?|mobiles?|laptops?|notebooks?|headphones?|earphones?|earbuds?|"
    r"smart ?watch(?:es)?|wristwatch(?:es)?|wearables?|tablets?|chargers?|cables?|power ?banks?|"
    r"mouse|keyboards?|backpacks?|pen ?drives?|speakers?|accessor(?:y|ies))\b"
)
# Questions that start with these words are informational, never an order request
INFO_WORDS = {"how", "what", "why", "when", "which", "who"}

CLAUSE_SPLIT_RE = re.compile(
    r"[.;!?]+(?:\s+|$)|\s+(?:and then|and also|then|also|and)\s+|\n+", re.IGNORECASE
)

CONFIRM_PHRASES = {
    "yes", "y", "yep", "yeah", "confirm", "confirmed", "yes confirm", "yes please",
    "confirm order", "please confirm", "go ahead", "proceed", "place it",
}
DECLINE_PHRASES = {
    "no", "n", "nope", "no thanks", "no thank you", "stop", "never mind", "nevermind",
    "dont", "don't", "do not", "abort", "cancel", "cancel it", "not now",
}


@dataclass
class PlannedStep:
    intent: Intent
    text: str


@dataclass
class ParsedMessage:
    text: str                       # message without the delivery address part
    plan: list[PlannedStep]
    truncated: bool                 # more intents were found than MAX_PLAN_STEPS
    order_id: int | None
    quantity: int | None
    shipping_address: str | None
    category: str | None
    min_price: float | None
    max_price: float | None


# ---------- Intent classification ----------

# Standalone social messages are handled by the orchestrator, not an agent.
# Full matching prevents greetings from swallowing a real shopping request.
_SOCIAL_REPLIES = {
    "hello": "Hello! Welcome to TechNest.\n\n" "I can help you find products, compare electronics, check stock and track your orders. How can I help you today?",
    "how are you": "I'm ready to help you shop! What can I help you with today?",
    "thanks": "You're welcome! Let me know if you need any more help.",
    "bye": "Thanks for visiting AI Commerce. Have a great day!",
}
_SOCIAL_ALIASES = {
    **dict.fromkeys(("hi", "hello", "hey", "hi there", "hello there", "hey there", "good morning", "good afternoon", "good evening", "namaste", "नमस्ते", "नमस्कार"), "hello"),
    **dict.fromkeys(("how are you", "how are you doing"), "how are you"),
    **dict.fromkeys(("thanks", "thank you", "thanks a lot", "thank you so much", "धन्यवाद"), "thanks"),
    **dict.fromkeys(("bye", "goodbye", "see you"), "bye"),
}


def social_reply(text: str) -> str | None:
    """Return a friendly response only for a standalone social message."""
    normalized = " ".join(text.casefold().strip().rstrip(".!?,").split())
    key = _SOCIAL_ALIASES.get(normalized)
    return _SOCIAL_REPLIES.get(key) if key else None


REFUND_STATUS_RE = re.compile(
    r"\b(?:refund status|track refund|track my refund|"
    r"where is my refund|where's my refund|"
    r"refund update|status of my refund|"
    r"when will i get my refund|"
    r"has my refund been processed|"
    r"refund received|money back status)\b"
)

PAYMENT_STATUS_RE = re.compile(
    r"\b(?:payment status|track payment|"
    r"check payment|payment successful|"
    r"payment completed|payment failed|"
    r"status of my payment|"
    r"has my payment been confirmed|"
    r"did my payment succeed|"
    r"have i paid|how much did i pay)\b"
)

PAYMENT_METHOD_RE = re.compile(
    r"\b(?:payment method|payment mode|"
    r"how did i pay|which payment method)\b"
)

RETURN_STATUS_RE = re.compile(
    r"\b(?:return status|track return|"
    r"track my return|return update|"
    r"status of my return|"
    r"where is my return|"
    r"has my return been approved)\b"
)

RECOMMENDATION_RE = re.compile(
    r"\b(?:best|top|recommend|suggest|ideal|"
    r"cheapest|lowest[- ]priced?|"
    r"highest[- ]priced?|highest[- ]rated|"
    r"top[- ]rated|most expensive|"
    r"most affordable|least expensive|"
    r"minimum price|maximum price|"
    r"costliest|priciest)\b"
)

SHOPPING_LIST_RE = re.compile(
    r"\b(?:show|list|find|browse|search|"
    r"looking for|look for)\b"
)

EXPLICIT_PURCHASE_RE = re.compile(
    r"\b(?:place an order|place my order|"
    r"create an order|buy it|order it|"
    r"purchase it|i want to buy|"
    r"i want to order|i would like to buy)\b"
)


def classify_clause(clause: str) -> Intent:

    raw = clause.casefold().strip()

    multilingual_patterns = {
        Intent.REFUND_STATUS: (
            "रिफंड स्टेटस",
            "रिफंड की स्थिति",
            "रिफंड कब मिलेगा",
            "माझे पैसे परत आले का",
            "माझा रिफंड कधी मिळेल",
            "refund kab milega",
            "refund kadhi milel",
        ),
        Intent.ORDER_TRACK: (
            "माझी शेवटची ऑर्डर",
            "माझ्या शेवटच्या ऑर्डर",
            "माझ्या ऑर्डर दाखवा",
            "मेरी पिछली ऑर्डर",
            "मेरा आखिरी ऑर्डर",
            "मेरे ऑर्डर दिखाओ",
            "mera last order",
            "meri last order",
            "maza last order",
),
        Intent.RETURN_STATUS: (
            "रिटर्न स्टेटस",
            "रिटर्न की स्थिति",
            "मेरा रिटर्न स्टेटस",
            "माझा रिटर्न स्टेटस",
            "return ka status",
        ),
        Intent.PAYMENT_METHOD: (
            "पेमेंट मेथड",
            "भुगतान का तरीका",
            "payment kaise kiya",
        ),
        Intent.PAYMENT_STATUS: (
            "पेमेंट स्टेटस",
            "भुगतान की स्थिति",
            "पेमेंट झाले का",
            "पेमेंट हुआ क्या",
            "payment hua kya",
            "payment zale ka",
            "payment zala ka",
        ),
    }

    for intent, phrases in multilingual_patterns.items():
        if any(phrase in raw for phrase in phrases):
            return intent

    t = support_rules.normalize(clause)
    if not t:
        return Intent.UNKNOWN
        # Read-only financial and return tracking intents
    if REFUND_STATUS_RE.search(t):
        return Intent.REFUND_STATUS

    if RETURN_STATUS_RE.search(t):
        return Intent.RETURN_STATUS

    if PAYMENT_METHOD_RE.search(t):
        return Intent.PAYMENT_METHOD

    if PAYMENT_STATUS_RE.search(t):
        return Intent.PAYMENT_STATUS

    # Support rules first: complaints, returns, ticket status and cancellations
    support_intent = support_rules.classify_intent(t)
    S = support_rules.Intent
    if support_intent == S.COMPLAINT:
        return Intent.COMPLAINT
    if support_intent == S.RETURN_PRODUCT:
        return Intent.RETURN_REQUEST
    if support_intent == S.TICKET_STATUS:
        return Intent.TICKET_STATUS
    if support_intent == S.CANCEL_ORDER:
        return Intent.ORDER_CANCEL
    # Comparisons must be detected before the generic search words ("compare" is one of them)
    if COMPARE_RE.search(t):
        return Intent.PRODUCT_COMPARE
    # Order tracking must win over the generic "track order" FAQ
    if TRACK_RE.search(t) or RECENT_ORDER_RE.search(t):
        return Intent.ORDER_TRACK
    if support_intent == S.FAQ:
        return Intent.FAQ

    
    is_question = t.split()[0] in INFO_WORDS

    # Product advice must not accidentally create orders.
    if RECOMMENDATION_RE.search(t):
        return Intent.PRODUCT_SEARCH

    if SHOPPING_LIST_RE.search(t):
        return Intent.PRODUCT_SEARCH

    if EXPLICIT_PURCHASE_RE.search(t) and not is_question:
        return Intent.ORDER_CREATE

    if CREATE_RE.search(t) and not is_question:
        return Intent.ORDER_CREATE

    if STOCK_RE.search(t):
        return Intent.STOCK_CHECK

    if SEARCH_RE.search(t):
        return Intent.PRODUCT_SEARCH
    if has_specification_filters(
        extract_specifications(t)
    ):
        return Intent.PRODUCT_SEARCH

    return Intent.UNKNOWN


def split_clauses(text: str) -> list[str]:
    # "compare A and B" must stay in one piece, so it is not split on "and"
    if COMPARE_RE.search(text):
        return [text.strip()]
    parts = CLAUSE_SPLIT_RE.split(text)
    return [p.strip(" ,") for p in parts if p and p.strip(" ,")]


def plan_intents(text: str, max_steps: int = 3) -> tuple[list[PlannedStep], bool]:
    """Split a message into clauses, classify each, and merge clauses with the same intent.
    Returns (steps in message order, truncated)."""
    merged: dict[Intent, list[str]] = {}
    for clause in split_clauses(text):
        intent = classify_clause(clause)
        if intent != Intent.UNKNOWN:
            merged.setdefault(intent, []).append(clause)
    steps = [PlannedStep(intent, ". ".join(parts)) for intent, parts in merged.items()]
    return steps[:max_steps], len(steps) > max_steps


def detect_confirmation(text: str, has_pending: bool) -> str | None:
    """Return 'confirm', 'decline' or None. Only exact short answers count, so a
    sentence such as 'yes but change the quantity' is treated as a new request."""
    t = re.sub(r"[^a-z' ]", " ", text.lower())
    t = " ".join(t.split())
    if t in CONFIRM_PHRASES:
        return "confirm"
    if t in DECLINE_PHRASES:
        # A bare "cancel" without anything pending is the start of a cancel-order request
        if has_pending or t not in {"cancel", "cancel it"}:
            return "decline"
    return None


# ---------- Entity extraction ----------

QTY_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}
QTY_EXPLICIT_RE = re.compile(r"\b(?:quantity|qty)\s*(?:of|is|:)?\s*(\d{1,3})\b")
QTY_UNIT_RE = re.compile(r"\b(\d{1,3})\s*(?:x|units?|pcs|pieces?)\b|\bx\s*(\d{1,3})\b")
QTY_VERB_RE = re.compile(
    r"\b(?:order|buy|purchase|get|want|need|book)\s+(?:me\s+)?(?:for\s+|of\s+)?"
    r"(\d{1,3}|one|two|three|four|five|six|seven|eight|nine|ten)\b"
    r"(?!\s*(?:gb|tb|inch|mah|hours?|days?))"
)


def extract_quantity(text: str) -> int | None:
    """Only explicit cues count ('order 2 iphones', 'x2', 'quantity 3'),
    so the number in 'iPhone 16' is never read as a quantity."""
    t = support_rules.normalize(text)
    match = QTY_EXPLICIT_RE.search(t)
    if match:
        return int(match.group(1))
    match = QTY_UNIT_RE.search(t)
    if match:
        return int(match.group(1) or match.group(2))
    match = QTY_VERB_RE.search(t)
    if match:
        value = match.group(1)
        return int(value) if value.isdigit() else QTY_WORDS[value]
    return None


ADDRESS_RE = re.compile(
    r"\b(?:ship(?:ping)?|deliver(?:y)?|send)\s+(?:it\s+)?to\s*[:\-]?\s*(?P<addr>.+)$"
    r"|\baddress\s*(?:is|:)\s*(?P<addr2>.+)$",
    re.IGNORECASE | re.DOTALL,
)


def split_address(text: str) -> tuple[str, str | None]:
    """Cut a delivery address ('ship to ...') off the message. Returns (rest, address)."""
    match = ADDRESS_RE.search(text)
    if not match:
        return text, None
    address = (match.group("addr") or match.group("addr2") or "").strip(" .,;")
    if len(address) < 10:
        return text, None
    before = text[: match.start()].rstrip(" ,;")
    before = re.sub(r"\s+(?:and|then)$", "", before, flags=re.IGNORECASE)
    return before, address[:300]


# Category names match the demo catalog. Extend this map when new categories are added.
CATEGORY_PATTERNS = (
    ("Accessories", re.compile(
        r"\b(?:chargers?|cables?|power ?banks?|mouse|mice|keyboards?|backpacks?|bags?|"
        r"pen ?drives?|flash drives?|memory cards?|screen guards?|accessor(?:y|ies))\b")),
    ("Tablets", re.compile(r"\b(?:tablets?|ipads?)\b")),
    ("Smartphones", re.compile(r"\b(?:smartphones?|phones?|mobiles?)\b")),
    ("Laptops", re.compile(r"\b(?:laptops?|notebooks?)\b")),
    ("Audio", re.compile(r"\b(?:headphones?|earphones?|earbuds?|speakers?|audio)\b")),
    ("Wearables", re.compile(
    r"\b(?:smart ?watch(?:es)?|wearables?|wristwatch(?:es)?|fitness bands?)\b"
)),
)


def extract_category(text: str) -> str | None:
    t = text.lower()
    for name, pattern in CATEGORY_PATTERNS:
        if pattern.search(t):
            return name
    return None


_PRICE = r"(?:rs\.?|inr|₹)?\s*(\d[\d,]*(?:\.\d+)?)(?:\s*(k|thousand|lakhs?)\b)?"
MAX_PRICE_RE = re.compile(
    r"\b(?:under|below|less than|upto|up to|within|"
    r"cheaper than|maximum|max|budget(?:\s+is|\s+of)?|"
    r"not more than|no more than|at most)\s*" + _PRICE
)
MIN_PRICE_RE = re.compile(r"\b(?:above|more than|at least|minimum|min)\s*" + _PRICE)


def _amount(match: re.Match) -> float:
    value = float(match.group(1).replace(",", ""))
    unit = match.group(2) or ""
    if unit in ("k", "thousand"):
        value *= 1000
    elif unit.startswith("lakh"):
        value *= 100000
    return value


def extract_price_range(text: str) -> tuple[float | None, float | None]:
    """Return (min_price, max_price)."""
    t = text.lower()
    low = MIN_PRICE_RE.search(t)
    high = MAX_PRICE_RE.search(t)
    return (_amount(low) if low else None, _amount(high) if high else None)


def parse_message(text: str, max_steps: int = 3) -> ParsedMessage:
    body, address = split_address(text)
    plan, truncated = plan_intents(body, max_steps)
    min_price, max_price = extract_price_range(body)
    return ParsedMessage(
        text=body,
        plan=plan,
        truncated=truncated,
        order_id=support_rules.extract_order_id(body),
        quantity=extract_quantity(body),
        shipping_address=address,
        category=extract_category(body),
        min_price=min_price,
        max_price=max_price,
    )
def extract_order_limit(text: str) -> int:
    """Extract requested order count, capped at 10."""
    t = " ".join(text.casefold().split())

    match = re.search(
        r"\b(?:last|latest|recent|previous|past)"
        r"\s+(\d{1,3}|one|two|three|four|five|"
        r"six|seven|eight|nine|ten)\s+orders?\b",
        t,
    )

    if match:
        value = match.group(1)
        count = int(value) if value.isdigit() else QTY_WORDS[value]
        return max(1, min(count, 10))

    if re.search(
        r"\b(?:last|latest|recent|previous|most recent)"
        r"\s+order\b",
        t,
    ):
        return 1

    if any(phrase in t for phrase in (
        "माझी शेवटची ऑर्डर",
        "मेरी पिछली ऑर्डर",
        "मेरा आखिरी ऑर्डर",
    )):
        return 1

    return 5