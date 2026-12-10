import math
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Inventory, Order, OrderItem, User
from app.repositories import inventory_repository, order_repository, product_repository
from app.schemas.order import (
    CancelOut, CancelRequest, OrderCreate, OrderItemOut, OrderListOut,
    OrderOut, OrderSummary,
)
from app.services import cache_service
from app.utils.order_status import (
    ALLOWED_TRANSITIONS, CancellationDecision, OrderStatus,
    can_transition, cancellation_decision,
)
from app.services.payment_guard import (
    ensure_order_can_progress,
    ensure_order_can_cancel,
    mark_order_payments_cancelled,
)


def _fail(status_code: int, code: str, message: str, **extra):
    """Raise a business error in one shape: {"detail": {"code": ..., "message": ...}}"""
    raise HTTPException(status_code=status_code, detail={"code": code, "message": message, **extra})


def _to_out(order: Order) -> OrderOut:
    items = [
        OrderItemOut(
            product_id=i.product_id,
            product_name=i.product.name,
            quantity=i.quantity,
            unit_price=float(i.unit_price),
            line_total=float(i.unit_price * i.quantity),
        )
        for i in order.items
    ]
    return OrderOut(
        id=order.id,
        user_id=order.user_id,
        status=order.status,
        total_amount=float(order.total_amount),
        shipping_address=order.shipping_address,
        is_demo=order.is_demo,
        created_at=order.created_at,
        items=items,
    )


def _restore_stock(db: Session, order: Order) -> list[int]:
    """Put the items of a cancelled order back into stock. Returns the product ids."""
    product_ids = sorted({i.product_id for i in order.items})
    stocks = inventory_repository.get_many_for_update(db, product_ids)
    for item in order.items:
        inv = stocks.get(item.product_id)
        if inv:
            inv.quantity += item.quantity
        else:
            db.add(Inventory(product_id=item.product_id, quantity=item.quantity))
    return product_ids


# ---------- Create ----------
# ---------- Create ----------

def create_order_in_transaction(
    db: Session,
    body: OrderCreate,
    user_id: int,
) -> tuple[Order, list[int]]:
    """
    Create order and reserve inventory without committing.

    The calling service is responsible for commit,
    rollback and cache invalidation.
    """

    if not db.get(User, user_id):
        _fail(404, "USER_NOT_FOUND", "User not found")

    # Combine duplicate product quantities
    wanted: dict[int, int] = {}

    for item in body.items:
        wanted[item.product_id] = (
            wanted.get(item.product_id, 0) + item.quantity
        )

    ids = sorted(wanted)

    # Validate active products
    products = {
        p.id: p
        for p in product_repository.get_active_by_ids(db, ids)
    }

    missing = [pid for pid in ids if pid not in products]

    if missing:
        _fail(
            404,
            "PRODUCT_NOT_FOUND",
            f"Products not found: {missing}",
        )

    # Lock inventory rows
    stocks = inventory_repository.get_many_for_update(db, ids)

    problems = []

    for pid in ids:
        available = stocks[pid].quantity if pid in stocks else 0

        if available < wanted[pid]:
            problems.append(
                f"{products[pid].name}: "
                f"requested {wanted[pid]}, "
                f"available {available}"
            )

    if problems:
        _fail(
            400,
            "INSUFFICIENT_STOCK",
            "Not enough stock",
            items=problems,
        )

    # Create order
    order = Order(
        user_id=user_id,
        total_amount=Decimal("0"),
        status=OrderStatus.PENDING.value,
        shipping_address=body.shipping_address,
    )

    db.add(order)
    db.flush()

    total = Decimal("0")

    # Calculate price and reserve inventory
    for pid in ids:
        price = Decimal(str(products[pid].price))
        qty = wanted[pid]

        total += price * qty

        db.add(
            OrderItem(
                order_id=order.id,
                product_id=pid,
                quantity=qty,
                unit_price=price,
            )
        )

        stocks[pid].quantity -= qty

    order.total_amount = total

    db.flush()

    return order, ids


def create_order(
    db: Session,
    body: OrderCreate,
    user_id: int,
) -> OrderOut:
    """
    Existing order creation entry point.

    Preserves compatibility with existing APIs
    and AI agents.
    """

    try:
        order, ids = create_order_in_transaction(
            db=db,
            body=body,
            user_id=user_id,
        )

        order_id = order.id

        db.commit()

    except Exception:
        db.rollback()
        raise

    cache_service.invalidate_products(ids)

    return get_order(db, order_id)


# ---------- Read ----------

def get_order(db: Session, order_id: int) -> OrderOut:
    order = order_repository.get_by_id(db, order_id)
    if not order:
        _fail(404, "ORDER_NOT_FOUND", "Order not found")
    return _to_out(order)


def get_order_for_user(db: Session, order_id: int, user: User) -> OrderOut:
    """Customers can read only their own orders. Admins can read any order.
    A foreign order returns 404 so its existence is not revealed."""
    order = get_order(db, order_id)
    if user.role != "admin" and order.user_id != user.id:
        _fail(404, "ORDER_NOT_FOUND", "Order not found")
    return order


def list_user_orders(
    db: Session, user_id: int, status: OrderStatus | None, page: int, page_size: int
) -> OrderListOut:
    if not db.get(User, user_id):
        _fail(404, "USER_NOT_FOUND", "User not found")

    items, total = order_repository.list_by_user(
        db, user_id, status.value if status else None, page, page_size
    )
    return OrderListOut(
        items=[
            OrderSummary(
                id=o.id,
                status=o.status,
                total_amount=float(o.total_amount),
                item_count=sum(i.quantity for i in o.items),
                is_demo=o.is_demo,
                created_at=o.created_at,
            )
            for o in items
        ],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=math.ceil(total / page_size) if total else 0,
    )


# ---------- Status update (admin only, enforced in the route) ----------


def update_status(
    db: Session,
    order_id: int,
    new_status: OrderStatus,
) -> OrderOut:

    restored_ids: list[int] = []

    try:
        order = order_repository.get_for_update(db, order_id)

        if not order:
            _fail(
                404,
                "ORDER_NOT_FOUND",
                "Order not found",
            )

        db.refresh(order)

        current = OrderStatus(order.status)

        if current == new_status:
            _fail(
                400,
                "STATUS_UNCHANGED",
                f"Order is already {current.value}",
            )

        # Validate order status transition
        if not can_transition(current, new_status):

            allowed = sorted(
                s.value for s in ALLOWED_TRANSITIONS[current]
            )

            if current == OrderStatus.DELIVERED:
                msg = (
                    "Delivered orders are final. "
                    "Use the return/refund process instead."
                )

            elif current == OrderStatus.CANCELLED:
                msg = "Cancelled orders are final."

            else:
                msg = (
                    f"Cannot change status from "
                    f"{current.value} to {new_status.value}."
                )

            _fail(
                400,
                "INVALID_STATUS_TRANSITION",
                msg,
                allowed_next=allowed,
            )

        # Prevent fulfillment of unpaid online orders
        if new_status in {
            OrderStatus.CONFIRMED,
            OrderStatus.PROCESSING,
            OrderStatus.SHIPPED,
            OrderStatus.DELIVERED,
        }:
            ensure_order_can_progress(db, order.id)

        # Secure order cancellation
        if new_status == OrderStatus.CANCELLED:

            # Validate payment before cancellation
            ensure_order_can_cancel(db, order.id)

            # Restore reserved inventory
            restored_ids = _restore_stock(db, order)

            # Synchronize payment cancellation
            mark_order_payments_cancelled(db, order.id)

            # Close pending cancellation tickets
            order_repository.close_pending_cancellations(
                db,
                order.id,
                "approved",
            )

        # Update order status
        order.status = new_status.value

        # Commit order, payment and inventory together
        db.commit()

    except Exception:
        db.rollback()
        raise

    # Invalidate product cache
    cache_service.invalidate_products(restored_ids)

    return get_order(db, order_id)

# ---------- Cancellation ----------

def cancel_order(
    db: Session,
    order_id: int,
    body: CancelRequest,
    user: User,
) -> CancelOut:

    restored_ids: list[int] = []

    try:
        order = order_repository.get_for_update(
            db,
            order_id,
        )

        if not order:
            _fail(
                404,
                "ORDER_NOT_FOUND",
                "Order not found",
            )

        db.refresh(order)

        # Only the owner or admin can cancel
        if user.role != "admin" and order.user_id != user.id:
            _fail(
                404,
                "ORDER_NOT_FOUND",
                "Order not found",
            )

        current = OrderStatus(order.status)

        if current == OrderStatus.CANCELLED:
            _fail(
                400,
                "ALREADY_CANCELLED",
                "This order is already cancelled.",
            )

        decision = cancellation_decision(current)

        # Delivered orders cannot be cancelled
        if decision == CancellationDecision.NOT_ALLOWED:
            _fail(
                400,
                "CANCEL_NOT_ALLOWED",
                "Delivered orders cannot be cancelled. "
                "Please raise a return or refund request instead.",
            )

        # Direct cancellation
        if decision == CancellationDecision.DIRECT:

            # Validate payment before cancellation
            ensure_order_can_cancel(db, order.id)

            # Restore reserved inventory
            restored_ids = _restore_stock(db, order)

            # Synchronize payment cancellation
            mark_order_payments_cancelled(db, order.id)

            # Update order status
            order.status = OrderStatus.CANCELLED.value

            # Close existing cancellation requests
            order_repository.close_pending_cancellations(
                db,
                order.id,
                "approved",
            )

            response = CancelOut(
                order_id=order.id,
                result="cancelled",
                order_status=OrderStatus.CANCELLED.value,
                message="Order cancelled and stock restored.",
            )

            # Save order, payment and inventory together
            db.commit()

            # Cache failure must not undo committed cancellation
            try:
                cache_service.invalidate_products(restored_ids)

            except Exception:
                import logging

                logging.getLogger(__name__).exception(
                    "Product cache invalidation failed "
                    "after order cancellation."
                )

            return response

        # NEEDS_APPROVAL:
        # Create cancellation request without changing order status

        if order_repository.find_pending_cancellation(
            db,
            order.id,
        ):
            _fail(
                400,
                "CANCELLATION_ALREADY_REQUESTED",
                "A cancellation request for this order "
                "is already waiting for admin approval.",
            )

        ticket = order_repository.create_cancellation_ticket(
            db,
            order,
            body.reason,
        )

        response = CancelOut(
            order_id=order.id,
            result="pending_approval",
            order_status=current.value,
            message="Cancellation request sent to admin for approval.",
            ticket_id=ticket.id,
        )

        db.commit()

        return response

    except Exception:
        db.rollback()
        raise
