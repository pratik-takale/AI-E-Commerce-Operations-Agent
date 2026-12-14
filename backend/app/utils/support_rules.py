import re
from enum import Enum

from app.utils.faq import match_faq


class Intent(str, Enum):
    COMPLAINT = "complaint"
    RETURN_PRODUCT = "return_product"
    CANCEL_ORDER = "cancel_order"
    TICKET_STATUS = "ticket_status"
    FAQ = "faq"
    UNKNOWN = "unknown"


# Complaints about expensive orders get a higher priority
HIGH_VALUE_ORDER_AMOUNT = 50000


def normalize(text: str) -> str:
    text = text.replace("\u2019", "'").lower()
    return re.sub(r"\s+", " ", text).strip()


def _phrase_regex(phrases: list[str]) -> re.Pattern:
    ordered = sorted(phrases, key=len, reverse=True)
    return re.compile(r"\b(?:" + "|".join(re.escape(p) for p in ordered) + r")\b")


# ---------- Keyword lists ----------

HIGH_KEYWORDS = [
    "damaged", "broken", "defective", "cracked", "scratched", "torn",
    "not working", "stopped working",
    "wrong item", "wrong product", "wrong size", "wrong color", "wrong colour",
    "received wrong", "missing",
    "not arrived", "not received", "never arrived", "never received", "not delivered",
    "haven't received", "have not received", "hasn't arrived", "has not arrived",
    "did not arrive", "didn't arrive",
    "fraud", "scam", "stolen", "charged twice", "double charged",
    "refund not", "not refunded", "urgent", "immediately",
]

COMPLAINT_EXTRA_KEYWORDS = [
    "complaint", "complain", "problem", "issue", "late", "delay", "delayed",
    "poor", "bad quality", "bad service", "worst", "unhappy", "disappointed",
    "not as described", "rude", "overcharged", "refund",
]

LOW_KEYWORDS = [
    "feedback", "suggestion", "just wondering", "no rush", "not urgent", "thank you", "thanks",
]

HIGH_RE = _phrase_regex(HIGH_KEYWORDS)
COMPLAINT_RE = _phrase_regex(HIGH_KEYWORDS + COMPLAINT_EXTRA_KEYWORDS)
LOW_RE = _phrase_regex(LOW_KEYWORDS)

# "cancelled" (past tense) is not a request, so only these forms count
CANCEL_RE = re.compile(r"\bcancel\b|\bcancell?ing\b|\bcancellation\b")
RETURN_RE = re.compile(r"\breturn(?:ing)?\b|\bsend (?:it |this )?back\b|\bexchange\b|\breplacement\b|\breplace\b")

ORDER_RE = re.compile(r"order\s*(?:no\.?|number|id)?\s*[:#]?\s*(\d{1,9})")
HASH_RE = re.compile(r"#\s*(\d{1,9})")
TICKET_RE = re.compile(r"ticket\s*(?:no\.?|number|id)?\s*[:#]?\s*(\d{1,9})")
TICKET_WORD_RE = re.compile(r"\btickets?\b")

STATUS_WORDS = ["status", "check", "update", "track", "progress", "resolved", "what happened", "any news"]
MY_TICKETS_PHRASES = [
    "my tickets",
    "my ticket",
    "my support tickets",
    "my support ticket",
    "my complaints",
    "my requests",
    "my complaint tickets",
    "my raised tickets",
    "my open tickets",
    "my customer support tickets",
    "my support requests",
    "ticket history",
    "support ticket history",
    "माझे सपोर्ट तिकीट",
    "माझ्या तक्रारी",
    "मेरे सपोर्ट टिकट",
    "मेरी शिकायतें",
]

# Questions about these topics are answered from the policy documents (RAG)
POLICY_QUESTION_RE = re.compile(
    r"\b(?:policy|policies|warranty|guarantee|manual|terms)\b"
    r"|\b(?:request|get|claim|ask for)\s+(?:a\s+)?refund\b"
    r"|\bshipping\s+(?:charges?|fees?|costs?)\b"
)

# Questions starting with these words are informational: answer them, never perform actions
STRONG_QUESTION_WORDS = {"how", "what", "when", "where", "why", "which", "who", "is", "are", "will", "does", "do"}
SOFT_QUESTION_WORDS = {"can", "could", "would"}


# ---------- Extraction ----------

def extract_order_id(text: str) -> int | None:
    t = normalize(text)
    match = ORDER_RE.search(t)
    if match:
        return int(match.group(1))
    # A bare "#12" is an order number unless the message is about a ticket
    if not TICKET_WORD_RE.search(t):
        match = HASH_RE.search(t)
        if match:
            return int(match.group(1))
    return None


def extract_ticket_id(text: str) -> int | None:
    match = TICKET_RE.search(normalize(text))
    return int(match.group(1)) if match else None


# ---------- Priority ----------

def has_high_priority_words(text: str) -> bool:
    cleaned = normalize(text).replace("not urgent", " ").replace("no rush", " ")
    return HIGH_RE.search(cleaned) is not None


def classify_priority(text: str, ticket_type: str = "complaint", order_total: float | None = None) -> str:
    """Return 'high', 'medium' or 'low'."""
    if has_high_priority_words(text):
        return "high"

    t = normalize(text)
    if ticket_type == "complaint":
        if LOW_RE.search(t):
            return "low"
        if order_total is not None and order_total >= HIGH_VALUE_ORDER_AMOUNT:
            return "high"
    return "medium"


# ---------- Intent ----------

def _is_informational(t: str, has_order_ref: bool) -> bool:
    words = t.split()
    first = words[0] if words else ""
    if first in STRONG_QUESTION_WORDS:
        return True
    return first in SOFT_QUESTION_WORDS and not has_order_ref

def is_hypothetical_question(text: str) -> bool:
    """Detect informational questions instead of action requests."""

    t = normalize(text)

    patterns = (
        r"^what\s+if\b",
        r"^what\s+(?:should|would|can)\s+i\s+do\b",
        r"^what\s+happens\s+if\b",
        r"^how\s+(?:do|can|should|will|would|could)\s+i\b",
        r"^how\s+long\b",
        r"^when\s+(?:will|can|should)\s+i\b",
        r"^where\s+(?:will|can|should)\s+i\b",
        r"^(?:if|suppose|assuming)\b",
        r"^is\s+it\s+possible\b",
    )

    return any(
        re.search(pattern, t)
        for pattern in patterns
    )

def classify_intent(text: str) -> Intent:
    t = normalize(text)

    if not t:
        return Intent.UNKNOWN

    # 1) Ticket status
    asks_ticket_status = (
        TICKET_RE.search(t) is not None
        or (
            TICKET_WORD_RE.search(t) is not None
            and any(w in t for w in STATUS_WORDS)
        )
        or any(p in t for p in MY_TICKETS_PHRASES)
    )

    if asks_ticket_status:
        return Intent.TICKET_STATUS

    # 2) Identify support-related topics.
    support_topic = bool(
        COMPLAINT_RE.search(t)
        or RETURN_RE.search(t)
        or CANCEL_RE.search(t)
        or POLICY_QUESTION_RE.search(t)
    )

    # 3) Hypothetical questions must not perform actions.
    if is_hypothetical_question(t) and support_topic:
        return Intent.FAQ

    # 4) Informational questions.
    has_order_ref = extract_order_id(t) is not None

    if _is_informational(t, has_order_ref):
        if POLICY_QUESTION_RE.search(t):
            return Intent.FAQ

        if not has_high_priority_words(t):
            if match_faq(t):
                return Intent.FAQ
        # Informational questions must not trigger
    # cancellation, return or complaint actions.

    first_word = t.split()[0] if t.split() else ""

    if support_topic:

        if first_word in STRONG_QUESTION_WORDS:
            return Intent.FAQ

        if (
            first_word in SOFT_QUESTION_WORDS
            and not has_order_ref
        ):
            return Intent.FAQ

        if POLICY_QUESTION_RE.search(t):
            return Intent.FAQ
    # 5) Actual customer requests.
    if CANCEL_RE.search(t):
        return Intent.CANCEL_ORDER

    if RETURN_RE.search(t):
        return Intent.RETURN_PRODUCT

    if COMPLAINT_RE.search(t):
        return Intent.COMPLAINT

    # 6) FAQ fallback.
    if match_faq(t):
        return Intent.FAQ

    return Intent.UNKNOWN