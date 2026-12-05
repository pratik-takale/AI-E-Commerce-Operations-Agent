"""Product Agent: product details and search."""
from sqlalchemy.orm import Session

from app.agents.base import AgentContext, AgentResult, AgentStatus, build_result, money
from app.models import User
from app.services import product_service

AGENT = "product"
MAX_ITEMS = 5


def run(db: Session, user: User, ctx: AgentContext) -> AgentResult:
    e = ctx.entities

    if e.products and (not e.category or len(e.products) == 1):
        # The user named a specific product: show its details
        # (cached by product_service)
        items = []

        for match in e.products[:MAX_ITEMS]:
            if e.max_price is not None and match["price"] > e.max_price:
                continue

            if e.min_price is not None and match["price"] < e.min_price:
                continue

            items.append(product_service.get_product(db, match["id"]))

        total = len(items)

    else:
        result = product_service.list_products(
            db, e.category, None, e.min_price, e.max_price, False, 1, MAX_ITEMS
        )

        items, total = result.items, result.total

    if not items:
        return build_result(
            AGENT,
            ctx,
            AgentStatus.SUCCESS,
            "I could not find matching products. Try another name, category or price range.",
            data={"items": [], "total": 0},
        )

    if len(items) == 1:
        p = items[0]
        extras = []

        if p.rating is not None:
            extras.append(f"Rated {p.rating:.1f}/5")

        if p.warranty_months:
            extras.append(f"{p.warranty_months} months warranty")

        if p.discount_percent:
            extras.append(
                f"{p.discount_percent}% off the MRP of {money(p.mrp)}"
            )

        specs = "; ".join(
            f"{k}: {v}"
            for k, v in list((p.specs or {}).items())[:4]
        )

        message = f"{p.name} - {money(p.price)} - {p.stock_status}."

        if extras:
            message += " " + ", ".join(extras) + "."

        if specs:
            message += f" Key specs: {specs}."

        message += f" {p.description}"

    else:
        lines = [
            f"{i}. {p.name} - {money(p.price)} - {p.stock_status}"
            for i, p in enumerate(items, start=1)
        ]

        message = (
            f"I found {total} matching products:\n"
            + "\n".join(lines)
        )

        if total > len(items):
            message += (
                f"\nShowing {len(items)} of {total} products."
                " Try a more specific name or price range."
            )

    if e.context_note:
        message = f"{e.context_note}\n{message}"

    data = {
        "items": [
            {
                "id": p.id,
                "name": p.name,
                "price": p.price,
                "category": p.category,
                "stock_status": p.stock_status,
            }
            for p in items
        ],
        "total": total,
    }

    return build_result(
        AGENT,
        ctx,
        AgentStatus.SUCCESS,
        message,
        data=data,
    )