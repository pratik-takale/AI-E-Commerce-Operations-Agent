"""Inventory Agent: stock availability. Uses the live stock check, never the cache."""
from sqlalchemy.orm import Session

from app.agents.base import AgentContext, AgentResult, AgentStatus, build_result
from app.models import User
from app.services import inventory_service

AGENT = "inventory"


def run(db: Session, user: User, ctx: AgentContext) -> AgentResult:
    e = ctx.entities
    if not e.products:
        return build_result(
            AGENT, ctx, AgentStatus.NEEDS_INFO,
            "Which product should I check? For example: is iPhone 16 in stock?",
            needs_info=["product"],
        )

    lines: list[str] = []
    items: list[dict] = []
    for match in e.products[:5]:
        stock = inventory_service.get_inventory_status(db, match["id"])
        line = f"{stock.product_name}: {stock.status}"
        if stock.in_stock:
            line += f" ({stock.quantity} available)"
        lines.append(line)
        items.append({
            "product_id": stock.product_id,
            "name": stock.product_name,
            "status": stock.status,
            "in_stock": stock.in_stock,
            "quantity": stock.quantity,
        })

    if len(lines) == 1:
        message = lines[0] + "."
        if not e.products[0]["exact"]:
            message = "Closest match to your request - " + message
        if e.product_from_context:
            message += " (This is the product we were just talking about.)"
    else:
        message = "Stock status:\n" + "\n".join(f"- {line}" for line in lines)
    if e.context_note:
        message = f"{e.context_note} {message}"
    return build_result(AGENT, ctx, AgentStatus.SUCCESS, message, data={"items": items})