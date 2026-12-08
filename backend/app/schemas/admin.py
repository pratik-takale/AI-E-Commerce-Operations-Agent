from datetime import datetime

from pydantic import BaseModel


class StatsOut(BaseModel):
    total_revenue: float            # all orders except cancelled
    orders_total: int
    orders_last_24h: int
    orders_by_status: dict[str, int]
    customers_total: int
    products_total: int
    low_stock_count: int            # in stock, but at or below the reorder level
    out_of_stock_count: int
    active_tickets: int             # open, in progress or pending approval
    high_priority_active_tickets: int
    pending_cancellations: int


class AdminOrderOut(BaseModel):
    id: int
    user_id: int
    customer_name: str
    customer_email: str
    status: str
    total_amount: float
    item_count: int
    is_demo: bool
    created_at: datetime


class AdminOrderListOut(BaseModel):
    items: list[AdminOrderOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class CustomerOut(BaseModel):
    id: int
    name: str
    email: str
    created_at: datetime
    orders_count: int
    total_spent: float


class CustomerListOut(BaseModel):
    items: list[CustomerOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class InventoryRowOut(BaseModel):
    product_id: int
    name: str
    category: str
    quantity: int
    reorder_level: int
    status: str                     # In Stock | Low Stock | Out of Stock
    updated_at: datetime | None


class InventoryListOut(BaseModel):
    items: list[InventoryRowOut]
    total: int
    page: int
    page_size: int
    total_pages: int