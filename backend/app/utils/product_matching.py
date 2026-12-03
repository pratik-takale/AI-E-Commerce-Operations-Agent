"""Match product names against free text. Pure Python so it is easy to test."""
import re

TOKEN_RE = re.compile(r"[a-z0-9]+")
FULL_MATCH_BONUS = 50
MAX_MATCHES = 5


def _stem(token: str) -> str:
    # headphones -> headphone, laptops -> laptop
    return token[:-1] if len(token) > 3 and token.endswith("s") else token


def _tokens(text: str) -> set[str]:
    return {_stem(t) for t in TOKEN_RE.findall(text.lower())}


def rank_products(catalog: list[dict], text: str) -> list[dict]:
    """Return every product that ties for the best score (empty when nothing matches).
    A product needs at least one matching word; numbers alone never match.
    'exact' is true when all words of the product name (ignoring numbers) were found."""
    message_tokens = _tokens(text)
    scored = []
    for item in catalog:
        name_tokens = _tokens(item["name"])
        matched = name_tokens & message_tokens
        alpha_name = {t for t in name_tokens if not t.isdigit()}
        alpha_matched = {t for t in matched if not t.isdigit()}
        if not alpha_matched:
            continue
        score = sum(len(t) for t in matched)
        if matched == name_tokens:
            score += FULL_MATCH_BONUS
        scored.append((score, item, alpha_matched == alpha_name))

    if not scored:
        return []
    best = max(score for score, _, _ in scored)
    return [{**item, "exact": exact} for score, item, exact in scored if score == best][:MAX_MATCHES]