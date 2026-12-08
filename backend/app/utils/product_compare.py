"""Plain-text comparison of 2 or 3 products. Pure Python."""


def _money(value) -> str:
    text = f"{float(value):,.2f}"
    return "₹" + (text[:-3] if text.endswith(".00") else text)


def _short(value, limit: int = 40) -> str:
    value = str(value)
    return value if len(value) <= limit else value[: limit - 3] + "..."


def build_comparison(products: list[dict]) -> str:
    """Each product: name, price, rating (or None), stock_status, specs (dict)."""
    lines = [f"Comparing {len(products)} products:"]
    for index, p in enumerate(products, start=1):
        rating = f"{p['rating']:.1f}/5" if p.get("rating") is not None else "no rating"
        lines.append(f"{index}. {p['name']} - {_money(p['price'])} - {rating} - {p['stock_status']}")

    cheapest = min(products, key=lambda p: p["price"])
    lines.append(f"Lowest price: {cheapest['name']} ({_money(cheapest['price'])}).")
    rated = [p for p in products if p.get("rating") is not None]
    if rated:
        best = max(rated, key=lambda p: p["rating"])
        lines.append(f"Highest rated: {best['name']} ({best['rating']:.1f}/5).")

    keys: list[str] = []
    for p in products:
        for key in p.get("specs", {}):
            if key not in keys:
                keys.append(key)
    if keys[:7]:
        lines.append("Specifications (same order as above):")
        for key in keys[:7]:
            values = " | ".join(_short(p.get("specs", {}).get(key, "-")) for p in products)
            lines.append(f"- {key}: {values}")
    return "\n".join(lines)