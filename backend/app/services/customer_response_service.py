
"""Customer-friendly shopping assistant responses."""


def unavailable_brand_reply(
    brand: str,
    category: str | None = None,
) -> str:

    product_type = (
        category.lower()
        if category
        else "products"
    )

    return (
        f"Sorry, {brand} {product_type} are not "
        "currently listed in our store.\n\n"
        "I'd be happy to help you find suitable "
        "alternatives from our available brands.\n\n"
        "What is your preferred budget?"
    )


def no_products_reply() -> str:
    return (
        "Sorry, I couldn't find any products "
        "matching all your requirements right now.\n\n"
        "Would you like to try another brand, "
        "adjust your budget or explore similar products?"
    )


def no_orders_reply() -> str:
    return (
        "It looks like you haven't placed "
        "an order yet.\n\n"
        "Once you place an order, you can track "
        "its status right here.\n\n"
        "Would you like help finding your first product?"
    )


def laptop_guidance_reply() -> str:
    return (
        "I'd be happy to help you choose "
        "the right laptop!\n\n"
        "What will you mainly use it for?\n\n"
        "- Studying and online classes\n"
        "- Programming and development\n"
        "- Office and everyday work\n"
        "- Gaming\n"
        "- Video editing and designing\n\n"
        "Tell me your purpose and budget, "
        "and I'll find suitable available options."
    )


def brand_guidance_reply(brand: str) -> str:
    return (
        f"Interested in {brand} products?\n\n"
        "Which type of product are you looking for?\n\n"
        "Tell me the product category and your budget, "
        "and I'll help you explore suitable options."
    )


def no_stock_reply(product_name: str) -> str:
    return (
        f"Sorry, {product_name} is currently "
        "out of stock.\n\n"
        "Would you like to explore similar "
        "products that are available right now?"
    )


def unknown_reply() -> str:
    return (
        "I'm here to help make your shopping easier!\n\n"
        "You can ask me to:\n\n"
        "- Find products within your budget\n"
        "- Recommend or compare products\n"
        "- Check product availability\n"
        "- Place or track an order\n"
        "- Check payments and refunds\n"
        "- Get help with returns and store policies\n\n"
        "What would you like help with today?"
    )


def faq_not_found_reply() -> str:
    return (
        "I'm sorry, I couldn't find a confirmed "
        "answer in our store policies.\n\n"
        "You can ask another question or raise "
        "a support ticket for further assistance."
    )


def temporary_error_reply() -> str:
    return (
        "Sorry, I'm having trouble completing "
        "your request right now.\n\n"
        "Please try again in a moment."
    )

def purchase_advice_reply(
    products: list[dict],
) -> str:

    if not products:
        return (
            "Of course! I'd be happy to help "
            "you find the right product.\n\n"
            "What are you looking for, and "
            "what is your preferred budget?"
        )

    if len(products) == 1:
        product = products[0]

        return (
            f"You're considering {product['name']}.\n\n"
            f"Current price: "
            f"₹{product['price']:,.2f}\n\n"
            "Before you decide, let's make sure "
            "it suits your requirements.\n\n"
            "What matters most to you: price, "
            "performance, features or everyday use?"
        )

    lines = [
        "I'd be happy to help you choose "
        "between these products!",
        "",
    ]

    for index, product in enumerate(
        products[:5],
        start=1,
    ):
        lines.append(
            f"{index}. {product['name']} "
            f"- ₹{product['price']:,.2f}"
        )

    lines.extend([
        "",
        "What matters most to you?",
        "",
        "- Best value for money",
        "- Better performance",
        "- Lowest price",
        "- Premium features",
        "",
        "Tell me your preference, and I'll "
        "help you narrow down your choices.",
    ])

    return "\n".join(lines)
