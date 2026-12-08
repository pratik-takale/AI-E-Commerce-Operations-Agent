"""The text that is turned into a vector for each product."""
MAX_CHARS = 1500   # embedding models read about 512 tokens


def product_text(product) -> str:
    parts = [f"{product.name}."]
    if product.brand:
        parts.append(f"Brand: {product.brand}.")
    category = product.category
    if product.subcategory and product.subcategory != product.category:
        category = f"{category} - {product.subcategory}"
    parts.append(f"Category: {category}.")
    parts.append(product.description or "")
    if product.highlights:
        parts.append("Highlights: " + "; ".join(product.highlights) + ".")
    if product.specs:
        parts.append("Specifications: " + "; ".join(f"{k}: {v}" for k, v in product.specs.items()) + ".")
    return " ".join(p for p in parts if p)[:MAX_CHARS]