
"""Inventory Agent: customer-friendly live stock checks."""

from sqlalchemy.orm import Session

from app.agents.base import (
    AgentContext,
    AgentResult,
    AgentStatus,
    build_result,
    money,
)

from app.models import User
from app.repositories import product_repository
from app.services import inventory_service
from app.services import customer_response_service

AGENT = "inventory"


def run(
    db: Session,
    user: User,
    ctx: AgentContext,
) -> AgentResult:

    e = ctx.entities

    # No matching product.
    if not e.products:
        return build_result(
            AGENT,
            ctx,
            AgentStatus.NEEDS_INFO,
            (
                "I'd be happy to check availability "
                "for you!\n\n"
                "Could you share the product name "
                "or brand you're looking for?"
            ),
            needs_info=["product"],
        )

    # Prefer exact matches.
    matches = [
        product
        for product in e.products
        if product.get("exact", False)
    ]

    partial_match = not bool(matches)

    if partial_match:
        matches = e.products[:5]

    # Fetch live stock and current prices.
    items = []

    for match in matches[:5]:

        products = product_repository.get_active_by_ids(
            db,
            [match["id"]],
        )

        if not products:
            continue

        product = products[0]

        stock = inventory_service.get_inventory_status(
            db,
            product.id,
        )

        items.append({
            "product_id": stock.product_id,
            "name": stock.product_name,
            "status": stock.status,
            "in_stock": stock.in_stock,
            "quantity": stock.quantity,
            "price": float(product.price),
        })

    # Products may have been removed.
    if not items:
        return build_result(
            AGENT,
            ctx,
            AgentStatus.NEEDS_INFO,
            (
                "Sorry, I couldn't find that product "
                "in our current catalog.\n\n"
                "Would you like to explore "
                "similar products?"
            ),
            needs_info=["product"],
        )

    # Single product response.
    if len(items) == 1:

        item = items[0]

        if item["in_stock"]:

            message = (
                f"Good news! {item['name']} "
                "is currently available.\n\n"
                f"Price: {money(item['price'])}\n"
                "Availability: In Stock\n"
                f"Available units: {item['quantity']}\n\n"
                "Would you like to know more about "
                "this product or purchase it?"
            )

        else:

            message = (
                customer_response_service.no_stock_reply(
                    item["name"]
                )
            )

    # Multiple product response.
    else:

        lines = []

        for index, item in enumerate(
            items,
            start=1,
        ):

            availability = (
                f"In Stock ({item['quantity']} available)"
                if item["in_stock"]
                else "Out of Stock"
            )

            lines.append(
                f"{index}. {item['name']}\n"
                f"Price: {money(item['price'])}\n"
                f"Availability: {availability}"
            )

        if any(item["in_stock"] for item in items):

            introduction = (
                "Here is the latest availability "
                "for the matching products:"
            )

        else:

            introduction = (
                "Sorry, these matching products "
                "are currently out of stock."
            )

        message = (
            introduction
            + "\n\n"
            + "\n\n".join(lines)
            + "\n\nWould you like help choosing "
            "an available product?"
        )

    # IMPORTANT:
    # Modify message only after it has been created.

    if e.product_from_context:

        message = (
            "For the product we were discussing:\n\n"
            + message
        )

    elif partial_match:

        message = (
            "I found these possible matches "
            "in our catalog.\n\n"
            + message
        )

    if e.context_note:
        message = f"{e.context_note}\n\n{message}"

    return build_result(
        AGENT,
        ctx,
        AgentStatus.SUCCESS,
        message,
        data={"items": items},
    )
