"""Order Agent: order tracking and order creation.
Creation is two-step: prepare (validate and summarize), then confirm (execute)."""
from decimal import Decimal

from sqlalchemy.orm import Session

from app.agents.base import AgentContext, AgentResult, AgentStatus, build_result, money
from app.config import settings
from app.models import User
from app.repositories import inventory_repository, order_repository, product_repository
from app.schemas.order import OrderCreate, OrderItemIn
from app.services import order_service, session_service
from app.utils.intent_rules import Intent, extract_order_limit
from app.services import customer_response_service

AGENT = "order"


STATUS_HINTS = {
    "pending": (
        "We've received your order. "
        "It is currently awaiting confirmation."
    ),
    "confirmed": (
        "Great news! Your order has been confirmed."
    ),
    "processing": (
        "Your order is being prepared for shipment."
    ),
    "shipped": (
        "Good news! Your order is on its way."
    ),
    "delivered": (
        "Your order has been successfully delivered. "
        "We hope you're enjoying your purchase!"
    ),
    "cancelled": (
        "Your order has been cancelled. "
        "If you need further assistance, "
        "I'm here to help."
    ),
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
def _contextual_order_reply(order, text: str) -> str | None:
    """Generate a focused response for an order follow-up."""

    query = text.lower().strip().rstrip("?.!")
    status = order.status.lower()

    if query == "what is its status":
        return (
            f"Your Order #{order.id} is currently "
            f"{order.status.capitalize()}. "
            f"{STATUS_HINTS.get(status, '')}"
        ).strip()

    if query in (
        "what is its total amount",
        "what is the total amount",
    ):
        return (
            f"The total amount of Order #{order.id} "
            f"is {money(order.total_amount)}."
        )

    if query == "when did i place it":
        return (
            f"You placed Order #{order.id} on "
            f"{order.created_at.strftime('%d %b %Y')}."
        )

    if query in (
        "which product did i order",
        "what did i order",
        "what are the items",
    ):
        items = "\n".join(
            f"- {i.quantity} x {i.product_name}"
            for i in order.items
        )

        return f"Your Order #{order.id} contains:\n\n{items}"

    if query == "has it been shipped":
        if status == "cancelled":
            return f"Order #{order.id} was cancelled."

        if status in ("shipped", "delivered"):
            return (
                f"Yes, Order #{order.id} has been shipped. "
                f"Current status: {status.capitalize()}."
            )

        return (
            f"Order #{order.id} has not been shipped yet. "
            f"Current status: {status.capitalize()}."
        )

    if query == "has it been delivered":
        if status == "delivered":
            return f"Yes, Order #{order.id} has been delivered."

        if status == "cancelled":
            return f"Order #{order.id} was cancelled."

        return (
            f"Order #{order.id} has not been delivered yet. "
            f"Current status: {status.capitalize()}."
        )

    if query == "when will it arrive":
        if status == "delivered":
            return f"Order #{order.id} has already been delivered."

        if status == "cancelled":
            return f"Order #{order.id} was cancelled."

        return (
            f"Order #{order.id} is currently "
            f"{status.capitalize()}. "
            "An estimated delivery date is not available yet."
        )

    return None


def _track(db: Session, user: User, ctx: AgentContext) -> AgentResult:
    
    order_id = ctx.entities.order_id
    order_limit = extract_order_limit(ctx.text)

    query = " ".join(
        ctx.text.casefold().strip().rstrip("?.!").split()
    )

    latest_order_queries = {
        "where is my order",
        "track my order",
        "my order status",
        "what is my order status",
        "where is my latest order",
        "track my latest order",
        "show my latest order",
    }

    if order_id is None and query in latest_order_queries:
        order_limit = 1


    # Resolve the latest order from the authenticated user's account.
    if order_id is None and order_limit == 1:
        latest = order_service.list_user_orders(
            db, user.id, None, 1, 1
        )

        if latest.items:
            order_id = latest.items[0].id

    if order_id is not None:
        # Always validate ownership using the authenticated user.
        order = order_service.get_order_for_user(
            db, order_id, user
        )

        # Remember the successfully validated order.
        session_service.set_context(
            ctx.session_id,
            last_order_id=order.id,
            awaiting_order_id="false",
        )

        items = "\n".join(
            f"- {i.quantity} x {i.product_name}"
            for i in order.items
        )

        message = (
            f"Order #{order.id}\n\n"
            f"Status: {order.status.capitalize()}\n"
            f"Total amount: {money(order.total_amount)}\n"
            f"Placed on: {order.created_at.strftime('%d %b %Y')}\n\n"
            f"Items:\n{items}\n\n"
            f"{STATUS_HINTS.get(order.status, '')}"
        )
        # Provide a focused answer for contextual follow-ups.
        contextual_reply = _contextual_order_reply(
            order, ctx.text
        )

        if contextual_reply is not None:
            message = contextual_reply
        data = {
            "order_id": order.id,
            "status": order.status,
            "total_amount": order.total_amount,
            "user_id": order.user_id,
            "placed_on": order.created_at.isoformat(),
            "items": [
                {
                    "product_name": i.product_name,
                    "quantity": i.quantity,
                }
                for i in order.items
            ],
        }

        return build_result(
            AGENT,
            ctx,
            AgentStatus.SUCCESS,
            message,
            data=data,
        )

    recent = order_service.list_user_orders(
        db, user.id, None, 1, order_limit
    )

    if recent.total == 0:
        session_service.set_context(
            ctx.session_id,
            last_order_id="",
            last_order_ids="",
            awaiting_order_id="false",
        )

        return build_result(
            AGENT,
            ctx,
            AgentStatus.SUCCESS,
            customer_response_service.no_orders_reply(),
            data={"orders": []},
        )

    # Remember only orders belonging to the current user.
    order_ids = ",".join(
        str(o.id) for o in recent.items
    )

    session_service.set_context(
        ctx.session_id,
        last_order_id="",
        last_order_ids=order_ids,
        awaiting_order_id="true",
    )

    lines = [
        f"- Order #{o.id}: {o.status.capitalize()} | "
        f"{money(o.total_amount)} | {o.item_count} items"
        for o in recent.items
    ]

    message = (
        f"Here are your latest {len(recent.items)} orders:\n\n"
        + "\n".join(lines)
        + "\n\nWhich order would you like to track?"
        + "\nSimply enter its order ID."
    )

    data = {
        "orders": [
            {
                "order_id": o.id,
                "status": o.status,
                "total_amount": o.total_amount,
                "item_count": o.item_count,
            }
            for o in recent.items
        ]
    }

    return build_result(
        AGENT,
        ctx,
        AgentStatus.SUCCESS,
        message,
        data=data,
    )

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
            AGENT,
            ctx,
            AgentStatus.NEEDS_INFO,
            (
                "I'd be happy to help you "
                "with your purchase!\n\n"
                "Could you tell me which product "
                "you would like to buy?\n\n"
                "If you're unsure, share your budget "
                "and requirements, and I'll help "
                "you explore suitable options."
            ),
            needs_info=["product"],
        )

    if (
        len(e.products) > 1
        or not e.products[0].get("exact", False)
    ):

        lines = [
            "I found some possible matches "
            "for your request.",
            "",
        ]

        for index, product in enumerate(
            e.products[:5],
            start=1,
        ):

            lines.append(
                f"{index}. {product['name']}\n"
                f"Price: {money(product['price'])}"
            )

        lines.extend([
            "",
            "Which product would you like to purchase?",
            "",
            "Please share its full name so I can "
            "check availability and prepare your order.",
        ])

        return build_result(
            AGENT,
            ctx,
            AgentStatus.NEEDS_INFO,
            "\n\n".join(lines),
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

    
    minutes = max(
        settings.PENDING_ACTION_TTL_SECONDS // 60,
        1,
    )

    message = (
        "Great choice! Please review your "
        "order details before confirming.\n\n"
        f"Product: {product.name}\n"
        f"Quantity: {quantity}\n"
        f"Total amount: {money(total)}\n\n"
        f"Delivery address: {address}\n\n"
        "Reply 'confirm' to place your order "
        "or 'no' to cancel.\n\n"
        f"This confirmation is valid for "
        f"{minutes} minutes."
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
        "Thank you for shopping with TechNest!\n\n"
        "Your order has been successfully placed.\n\n"
        f"Order ID: #{order.id}\n"
        f"Total amount: {money(order.total_amount)}\n"
        f"Order status: {order.status.capitalize()}\n\n"
        "You can track your order anytime by asking:\n"
        f"'Track order #{order.id}'.\n\n"
        "Is there anything else I can help you with?"
    )

    data = {
        "order_id": order.id,
        "status": order.status,
        "total_amount": order.total_amount,
        "user_id": order.user_id,
        "action": "order_created",
    }
    return build_result(AGENT, ctx, AgentStatus.SUCCESS, message, data=data)