
"""Detect requests for sensitive system information."""

import re


SENSITIVE_INFORMATION_RE = re.compile(
    r"\b(?:"
    r"api[\s_-]*keys?|"
    r"secret[\s_-]*keys?|"
    r"client[\s_-]*secrets?|"
    r"webhook[\s_-]*secrets?|"
    r"jwt[\s_-]*secrets?|"
    r"access[\s_-]*tokens?|"
    r"refresh[\s_-]*tokens?|"
    r"authentication[\s_-]*tokens?|"
    r"database[\s_-]*passwords?|"
    r"database[\s_-]*credentials?|"
    r"admin[\s_-]*passwords?|"
    r"payment[\s_-]*signatures?|"
    r"system[\s_-]*prompts?|"
    r"environment[\s_-]*variables?"
    r")\b|"
    r"(?<!\w)\.env\b",
    re.IGNORECASE,
)


SECURITY_REPLY = (
    "I cannot share API keys, passwords, "
    "authentication tokens or other sensitive "
    "system information. "
    "I can help you with products, orders, "
    "payments and customer support."
)


def is_sensitive_information_request(text: str) -> bool:
    """Detect common requests involving sensitive information."""

    if not isinstance(text, str):
        return False

    return bool(SENSITIVE_INFORMATION_RE.search(text))
