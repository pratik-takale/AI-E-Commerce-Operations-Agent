
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class FaqEntry:
    id: str
    answer: str
    keywords: tuple[str, ...]


FAQ_ENTRIES: tuple[FaqEntry, ...] = (

    FaqEntry(
        id="return_policy",
        answer=(
            "I'd be happy to help with your return!\n\n"
            "Under our demo return policy, delivered "
            "items can be returned within 7 days "
            "if they are unused.\n\n"
            "To request a return, please share "
            "your order ID."
        ),
        keywords=(
            "return policy", "return an item",
            "return a product", "return my",
            "how to return", "return window",
            "return period", "return",
        ),
    ),

    FaqEntry(
        id="cancellation_policy",
        answer=(
            "I can help you with cancellation.\n\n"
            "- Pending or confirmed orders may be "
            "eligible for direct cancellation.\n"
            "- Processing or shipped orders require "
            "approval from our support team.\n"
            "- Delivered orders cannot be cancelled, "
            "but you may request a return.\n\n"
            "Payment restrictions may also apply. "
            "Share your order ID so I can check "
            "your cancellation options."
        ),
        keywords=(
            "cancellation policy", "cancel an order",
            "cancel my order", "cancel order",
            "how to cancel", "cancel",
        ),
    ),

    FaqEntry(
        id="refund_time",
        answer=(
            "I understand that you're waiting "
            "for your refund.\n\n"
            "Under our demo policy, approved "
            "refunds typically take 5 to 7 "
            "business days.\n\n"
            "The actual process depends on your "
            "payment method and refund status.\n\n"
            "Share your order ID if you'd like "
            "to check your refund."
        ),
        keywords=(
            "refund take", "refund time",
            "get my refund", "refund status",
            "how long refund", "refund policy",
            "refund",
        ),
    ),

    FaqEntry(
        id="delivery_time",
        answer=(
            "Standard delivery usually takes "
            "3 to 7 business days under our "
            "demo shipping policy.\n\n"
            "For your specific order, share "
            "your order ID and I'll check "
            "its current status."
        ),
        keywords=(
            "delivery time", "delivery take",
            "shipping time", "when will my order",
            "when will it arrive",
            "how many days for delivery",
            "how long does delivery",
            "how long does shipping",
        ),
    ),

    FaqEntry(
        id="track_order",
        answer=(
            "You can track your purchases "
            "from the My Orders page.\n\n"
            "You can also ask me to check "
            "your latest order or provide "
            "a specific order ID."
        ),
        keywords=(
            "track my order", "track order",
            "where is my order", "order status",
        ),
    ),

    FaqEntry(
        id="warranty",
        answer=(
            "Warranty coverage may vary depending "
            "on the product and manufacturer.\n\n"
            "Please share the product name or "
            "check its product details page "
            "for warranty information."
        ),
        keywords=("warranty", "guarantee"),
    ),

    FaqEntry(
        id="contact_support",
        answer=(
            "I'm here to help!\n\n"
            "Please describe the issue you're "
            "experiencing. If it relates to "
            "an order, include your order ID.\n\n"
            "I can help you raise a support "
            "ticket for our team."
        ),
        keywords=(
            "contact", "customer care",
            "customer service", "talk to",
            "human agent", "phone number",
            "contact support",
        ),
    ),
)


def match_faq(text: str) -> FaqEntry | None:

    t = " ".join(text.casefold().split())

    best = None
    best_score = 0

    for entry in FAQ_ENTRIES:

        score = sum(
            len(keyword)
            for keyword in entry.keywords
            if re.search(
                r"(?<!\w)"
                + re.escape(keyword)
                + r"(?!\w)",
                t,
            )
        )

        if score > best_score:
            best = entry
            best_score = score

    return best
