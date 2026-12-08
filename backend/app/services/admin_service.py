"""Read-only queries for the admin dashboard."""
import math
from datetime import datetime, timedelta, timezone

from sqlalchemy import case, func, or_
from sqlalchemy.orm import Session

from app.models import Inventory, Order, OrderItem, Product, SupportTicket, User
from app.schemas.admin import (
    AdminOrderListOut, AdminOrderOut, CustomerListOut, CustomerOut,
    InventoryListOut, InventoryRowOut, StatsOut,
)
from app.utils.order_status import OrderStatus
from app.utils.ticket_workflow import ACTIVE_STATUSES

ESCAPE = "\\"


def _like(text: str) -> str:
    """Build a LIKE pattern and escape the wildcard characters typed by the user."""
    cleaned = text.replace(ESCAPE, ESCAPE * 2).replace("%", ESCAPE + "%").replace("_", ESCAPE + "_")
    return f"%{cleaned}%"


def _pages(total: int, page_size: int) -> int:
    return math.ceil(total / page_size) if total else 0


def get_stats(db: Session) -> StatsOut:
    revenue = (
        db.query(func.coalesce(func.sum(Order.total_amount), 0))
        .filter(Order.status != OrderStatus.CANCELLED.value)
        .scalar()
    )
    since = datetime.now(timezone.utc) - timedelta(hours=24)

    by_status = {s.value: 0 for s in OrderStatus}
    by_status.update(dict(db.query(Order.status, func.count(Order.id)).group_by(Order.status).all()))

    stock_base = (
        db.query(func.count(Inventory.id))
        .join(Product, Product.id == Inventory.product_id)
        .filter(Product.is_active.is_(True))
    )
    active_tickets = db.query(func.count(SupportTicket.id)).filter(SupportTicket.status.in_(ACTIVE_STATUSES))

    return StatsOut(
        total_revenue=float(revenue or 0),
        orders_total=db.query(func.count(Order.id)).scalar() or 0,
        orders_last_24h=db.query(func.count(Order.id)).filter(Order.created_at >= since).scalar() or 0,
        orders_by_status=by_status,
        customers_total=db.query(func.count(User.id)).filter(User.role == "customer").scalar() or 0,
        products_total=db.query(func.count(Product.id)).filter(Product.is_active.is_(True)).scalar() or 0,
        low_stock_count=stock_base.filter(
            Inventory.quantity > 0, Inventory.quantity <= Inventory.reorder_level
        ).scalar() or 0,
        out_of_stock_count=stock_base.filter(Inventory.quantity == 0).scalar() or 0,
        active_tickets=active_tickets.scalar() or 0,
        high_priority_active_tickets=active_tickets.filter(SupportTicket.priority == "high").scalar() or 0,
        pending_cancellations=db.query(func.count(SupportTicket.id)).filter(
            SupportTicket.ticket_type == "cancellation", SupportTicket.status == "pending_approval"
        ).scalar() or 0,
    )


def list_orders(
    db: Session, status: OrderStatus | None, q: str | None, page: int, page_size: int
) -> AdminOrderListOut:
    query = db.query(Order, User).join(User, User.id == Order.user_id)
    if status:
        query = query.filter(Order.status == status.value)
    if q:
        term = q.strip().lstrip("#")
        conditions = [User.name.ilike(_like(term), escape=ESCAPE), User.email.ilike(_like(term), escape=ESCAPE)]
        if term.isdigit() and len(term) <= 9:
            conditions.append(Order.id == int(term))
        query = query.filter(or_(*conditions))

    total = query.count()
    rows = (
        query.order_by(Order.created_at.desc(), Order.id.desc())
        .offset((page - 1) * page_size).limit(page_size).all()
    )

    ids = [order.id for order, _ in rows]
    counts = {}
    if ids:
        counts = dict(
            db.query(OrderItem.order_id, func.coalesce(func.sum(OrderItem.quantity), 0))
            .filter(OrderItem.order_id.in_(ids)).group_by(OrderItem.order_id).all()
        )

    items = [
        AdminOrderOut(
            id=o.id, user_id=o.user_id, customer_name=u.name, customer_email=u.email,
            status=o.status, total_amount=float(o.total_amount), item_count=int(counts.get(o.id, 0)),
            is_demo=o.is_demo, created_at=o.created_at,
        )
        for o, u in rows
    ]
    return AdminOrderListOut(items=items, total=total, page=page, page_size=page_size,
                             total_pages=_pages(total, page_size))


def list_customers(db: Session, q: str | None, page: int, page_size: int) -> CustomerListOut:
    totals = (
        db.query(
            Order.user_id.label("uid"),
            func.count(Order.id).label("cnt"),
            func.coalesce(func.sum(case((Order.status != "cancelled", Order.total_amount), else_=0)), 0).label("spent"),
        )
        .group_by(Order.user_id)
        .subquery()
    )
    query = (
        db.query(User, func.coalesce(totals.c.cnt, 0), func.coalesce(totals.c.spent, 0))
        .outerjoin(totals, totals.c.uid == User.id)
        .filter(User.role == "customer")
    )
    if q:
        term = q.strip()
        query = query.filter(or_(User.name.ilike(_like(term), escape=ESCAPE), User.email.ilike(_like(term), escape=ESCAPE)))

    total = query.count()
    rows = query.order_by(User.id).offset((page - 1) * page_size).limit(page_size).all()
    items = [
        CustomerOut(id=u.id, name=u.name, email=u.email, created_at=u.created_at,
                    orders_count=int(cnt), total_spent=float(spent))
        for u, cnt, spent in rows
    ]
    return CustomerListOut(items=items, total=total, page=page, page_size=page_size,
                           total_pages=_pages(total, page_size))


def list_inventory(db: Session, q: str | None, stock: str | None, page: int, page_size: int) -> InventoryListOut:
    qty = func.coalesce(Inventory.quantity, 0)
    reorder = func.coalesce(Inventory.reorder_level, 10)

    query = (
        db.query(Product.id, Product.name, Product.category, qty, reorder, Inventory.updated_at)
        .outerjoin(Inventory, Inventory.product_id == Product.id)
        .filter(Product.is_active.is_(True))
    )
    if q:
        query = query.filter(Product.name.ilike(_like(q.strip()), escape=ESCAPE))
    if stock == "out":
        query = query.filter(qty == 0)
    elif stock == "low":
        query = query.filter(qty > 0, qty <= reorder)
    elif stock == "ok":
        query = query.filter(qty > reorder)

    total = query.count()
    rows = query.order_by(Product.id).offset((page - 1) * page_size).limit(page_size).all()

    def label(quantity: int, level: int) -> str:
        if quantity == 0:
            return "Out of Stock"
        return "Low Stock" if quantity <= level else "In Stock"

    items = [
        InventoryRowOut(product_id=pid, name=name, category=category, quantity=int(quantity),
                        reorder_level=int(level), status=label(int(quantity), int(level)), updated_at=updated)
        for pid, name, category, quantity, level, updated in rows
    ]
    return InventoryListOut(items=items, total=total, page=page, page_size=page_size,
                            total_pages=_pages(total, page_size))


def list_categories(db: Session) -> list[str]:
    rows = (
        db.query(Product.category).filter(Product.is_active.is_(True))
        .distinct().order_by(Product.category).all()
    )
    return [row[0] for row in rows]