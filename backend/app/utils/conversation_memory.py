"""Context window and title helpers. Pure Python: no database, no Redis."""
import math

MESSAGE_OVERHEAD_TOKENS = 4   # role and formatting cost of one message


def estimate_tokens(text: str) -> int:
    """Rough estimate: about 4 characters per token. Good enough for budgeting."""
    return max(1, math.ceil(len(text) / 4))


def truncate(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    return text[: max(max_chars - 3, 0)].rstrip() + "..."


def build_window(
    messages: list[dict], max_messages: int, max_tokens: int, max_message_chars: int
) -> list[dict]:
    """Return the newest messages that fit the limits, oldest first.
    The newest message is always included, even if it alone is over the token budget."""
    window: list[dict] = []
    used = 0
    for message in reversed(messages[-max_messages:]):
        content = truncate(message["content"], max_message_chars)
        cost = estimate_tokens(content) + MESSAGE_OVERHEAD_TOKENS
        if window and used + cost > max_tokens:
            break
        window.append({"role": message["role"], "content": content})
        used += cost
    window.reverse()
    return window


def make_title(text: str, limit: int = 60) -> str:
    """Conversation title from the first user message."""
    collapsed = " ".join(text.split())
    if not collapsed:
        return "New chat"
    if len(collapsed) <= limit:
        return collapsed
    return collapsed[: limit - 3].rstrip() + "..."