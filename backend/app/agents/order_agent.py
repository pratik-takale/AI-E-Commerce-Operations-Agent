"""Order Agent: order tracking and order creation.
Creation is two-step: prepare (validate and summarize), then confirm (execute)."""
from decimal import Decimal

from sqlalchemy.orm import Session

from app.agents.base import AgentContext, AgentResult, AgentStatus, build_result, money
from app.config import settings
from app.models import User
from app.repositories import inventory_repository, order_repository, product_repository
from app.schemas.order import OrderCreate, OrderItemIn
from app.services import order_service
from app.utils.intent_rules import Intent

AGENT = "order"

STATUS_HINTS = {
    "pending": "We have received your order and will confirm it soon.",
    "confirmed": "Your order is confirmed.",
    "processing": "Your order is being prepared.",
    "shipped": "Your order is on its way.",
    "delivered": "Your order has been delivered.",
    "cancelled": "This order was cancelled.",
}


def run(db: Session, user: User, ctx: AgentContext) -> AgentResult:
    if ctx.intent == Intent.ORDER_TRACK:
        return _track(db, user, ctx)
    if ctx.intent == Intent.ORDER_CREATE:
        return _prepare_create(db, user, ctx)
    if ctx.intent == Intent.CONFIRM:
        return _confirm_create(db, user, ctx)
    return build_result(AGENT, ctx, AgentStatus.REJECTED, "The Order Agent cannot handle this request.")


# ---------- Tracking ----------

def _track(db: Session, user: User, ctx: AgentContext) -> AgentResult:
    order_id = ctx.entities.order_id

    if order_id is not None:
        # Ownership is enforced here: a foreign order raises 404 "Order not found"
        order = order_service.get_order_for_user(db, order_id, user)
        items = ", ".join(f"{i.quantity} x {i.product_name}" for i in order.items)
        message = (
            f"Order #{order.id} is {order.status}. {STATUS_HINTS.get(order.status, '')} "
            f"Total: {money(order.total_amount)}. Items: {items}. "
            f"Placed on {order.created_at.strftime('%d %b %Y')}."
        )
        data = {
            "order_id": order.id,
            "status": order.status,
            "total_amount": order.total_amount,
            "user_id": order.user_id,
        }
        return build_result(AGENT, ctx, AgentStatus.SUCCESS, message, data=data)

    recent = order_service.list_user_orders(db, user.id, None, 1, 5)
    if recent.total == 0:
        return build_result(AGENT, ctx, AgentStatus.SUCCESS, "You have no orders yet.", data={"orders": []})

    lines = [
        f"- #{o.id}: {o.status}, {money(o.total_amount)} ({o.item_count} items)" for o in recent.items
    ]
    message = (
        f"Your latest orders:\n" + "\n".join(lines)
        + "\nAsk 'track order #<number>' for details."
    )
    data = {"orders": [{"order_id": o.id, "status": o.status} for o in recent.items]}
    return build_result(AGENT, ctx, AgentStatus.SUCCESS, message, data=data)


# ---------- Creation ----------

def _check_item(db: Session, product_id: int, quantity: int):
    """Business rules for one item. Returns (product, total, problem)."""
    products = product_repository.get_active_by_ids(db, [product_id])
    if not products:
        return None, None, "This product is no longer available."
    product = products[0]
    stock = inventory_repository.get_by_product_id(db, product_id)
    available = stock.quantity if stock else 0
    if available <= 0:
        return product, None, f"Sorry, {product.name} is out of stock right now."
    if available < quantity:
        return product, None, (
            f"Sorry, only {available} of {product.name} are in stock and you asked for {quantity}."
        )
    return product, Decimal(str(product.price)) * quantity, None


def _prepare_create(db: Session, user: User, ctx: AgentContext) -> AgentResult:
    e = ctx.entities

    if not e.products:
        return build_result(
            AGENT, ctx, AgentStatus.NEEDS_INFO,
            "Which product would you like to order? For example: order 1 iPhone 16",
            needs_info=["product"],
        )
    if len(e.products) > 1:
        names = ", ".join(p["name"] for p in e.products)
        return build_result(
            AGENT, ctx, AgentStatus.NEEDS_INFO,
            f"I found more than one match: {names}. Please name one, for example: order 1 {e.products[0]['name']}",
            needs_info=["product"],
        )

    quantity = e.quantity if e.quantity is not None else 1
    if quantity < 1:
        return build_result(
            AGENT, ctx, AgentStatus.NEEDS_INFO, "The quantity must be at least 1.", needs_info=["quantity"]
        )
    if quantity > settings.MAX_CHAT_ORDER_QUANTITY:
        return build_result(
            AGENT, ctx, AgentStatus.NEEDS_INFO,
            f"For safety I can order at most {settings.MAX_CHAT_ORDER_QUANTITY} units of one product in chat. "
            "How many would you like?",
            needs_info=["quantity"],
        )

    address = e.shipping_address or order_repository.latest_shipping_address(db, user.id)
    if not address or len(address) < 10:
        return build_result(
            AGENT, ctx, AgentStatus.NEEDS_INFO,
            "Where should I deliver it? Send your request again with an address, for example: "
            f"order {quantity} {e.products[0]['name']}, ship to <full address>",
            needs_info=["shipping_address"],
        )

    # Validate stock and price BEFORE asking for confirmation
    product, total, problem = _check_item(db, e.products[0]["id"], quantity)
    if problem:
        return build_result(AGENT, ctx, AgentStatus.REJECTED, problem)

    minutes = max(settings.PENDING_ACTION_TTL_SECONDS // 60, 1)
    note = " (the product we were just talking about)" if e.product_from_context else ""
    message = (
        f"Order summary: {quantity} x {product.name}{note} = {money(total)}. "
        f"Delivery address: {address}. "
        f"Reply 'confirm' to place this order or 'no' to cancel. "
        f"This confirmation expires in {minutes} minutes."
    )
    pending = {
        "type": "create_order",
        "items": [{"product_id": product.id, "quantity": quantity}],
        "shipping_address": address,
        "total": float(total),
    }
    data = {
        "product_id": product.id,
        "product_name": product.name,
        "quantity": quantity,
        "total_amount": float(total),
    }
    return build_result(
        AGENT, ctx, AgentStatus.NEEDS_CONFIRMATION, message, data=data, pending_action=pending
    )


def _confirm_create(db: Session, user: User, ctx: AgentContext) -> AgentResult:
    pending = ctx.pending or {}
    items = pending.get("items") or []
    address = pending.get("shipping_address")
    if len(items) != 1 or not address:
        return build_result(
            AGENT, ctx, AgentStatus.REJECTED,
            "This confirmation is no longer valid. Please place your order again.",
        )
    item = items[0]

    # Validate again: stock and price may have changed since the summary was shown
    product, total, problem = _check_item(db, item["product_id"], item["quantity"])
    if problem:
        return build_result(AGENT, ctx, AgentStatus.REJECTED, problem)

    if abs(float(total) - float(pending.get("total", 0))) > 0.005:
        new_pending = {**pending, "total": float(total)}
        message = (
            f"The price changed since your summary. New total: {money(total)} for "
            f"{item['quantity']} x {product.name}. Reply 'confirm' to place the order or 'no' to cancel."
        )
        return build_result(
            AGENT, ctx, AgentStatus.NEEDS_CONFIRMATION, message,
            data={"total_amount": float(total)}, pending_action=new_pending,
        )

    # user_id comes from the authenticated user, never from the message
    order = order_service.create_order(
        db,
        OrderCreate(
            shipping_address=address,
            items=[OrderItemIn(product_id=item["product_id"], quantity=item["quantity"])],
        ),
        user.id,
    )
    message = (
        f"Your order #{order.id} has been placed. Total: {money(order.total_amount)}. "
        f"Status: {order.status}. Ask 'track order #{order.id}' any time."
    )
    data = {
        "order_id": order.id,
        "status": order.status,
        "total_amount": order.total_amount,
        "user_id": order.user_id,
        "action": "order_created",
    }
    return build_result(AGENT, ctx, AgentStatus.SUCCESS, message, data=data)