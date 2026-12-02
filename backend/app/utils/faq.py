from dataclasses import dataclass


@dataclass(frozen=True)
class FaqEntry:
    id: str
    answer: str
    keywords: tuple[str, ...]


# DEMO policies for this project. Replace with real store policies before real use.
FAQ_ENTRIES: tuple[FaqEntry, ...] = (
    FaqEntry(
        id="return_policy",
        answer=(
            "Delivered items can be returned within 7 days if they are unused (demo policy). "
            "To start a return, send your order number, for example: return order #12."
        ),
        keywords=("return policy", "return an item", "return a product", "return my",
                  "how to return", "return window", "return period", "return"),
    ),
    FaqEntry(
        id="cancellation_policy",
        answer=(
            "Orders can be cancelled right away before processing starts. Once an order is processing "
            "or shipped, a cancellation request goes to our team for approval. Delivered orders cannot "
            "be cancelled, but you can request a return. To cancel, send: cancel order #<number>."
        ),
        keywords=("cancellation policy", "cancel an order", "cancel my order", "cancel order",
                  "how to cancel", "cancel"),
    ),
    FaqEntry(
        id="refund_time",
        answer="Approved refunds are sent to the original payment method within 5 to 7 business days (demo policy).",
        keywords=("refund take", "refund time", "get my refund", "refund status", "how long refund"),
    ),
    FaqEntry(
        id="delivery_time",
        answer="Standard delivery takes 3 to 7 business days (demo information).",
        keywords=("delivery time", "delivery take", "shipping time", "how long",
                  "when will my order", "when will it arrive", "how many days"),
    ),
    FaqEntry(
        id="track_order",
        answer="You can see the status of every order on the My Orders page using your order number.",
        keywords=("track my order", "track order", "where is my order", "order status"),
    ),
    FaqEntry(
        id="warranty",
        answer="Laptops and smartphones include a 1-year manufacturer warranty (demo information).",
        keywords=("warranty", "guarantee"),
    ),
    FaqEntry(
        id="contact_support",
        answer="Just describe your problem here and I will create a support ticket for you.",
        keywords=("contact", "customer care", "customer service", "talk to", "human agent", "phone number"),
    ),
)


def match_faq(text: str) -> FaqEntry | None:
    """Return the best matching entry. The score is the total length of matched keywords,
    so a specific phrase beats a generic one."""
    t = text.lower()
    best: FaqEntry | None = None
    best_score = 0
    for entry in FAQ_ENTRIES:
        score = sum(len(k) for k in entry.keywords if k in t)
        if score > best_score:
            best, best_score = entry, score
    return best