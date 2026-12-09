from typing import Literal

from fastapi import APIRouter, Depends, Query,UploadFile, File
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.database import get_db
from app.schemas.admin import AdminOrderListOut, CustomerListOut, InventoryListOut, StatsOut
from app.services import admin_service
from app.utils.order_status import OrderStatus
from app.config import settings
from app.services import image_service

from app.services import product_index_service 
from app.services.embedding_service import EmbeddingError
from app.utils.errors import fail
# Every endpoint in this router is admin only
router = APIRouter(dependencies=[Depends(require_admin)])


@router.get("/stats", response_model=StatsOut, summary="Dashboard statistics")
def stats(db: Session = Depends(get_db)):
    return admin_service.get_stats(db)


@router.get("/orders", response_model=AdminOrderListOut, summary="All orders")
def orders(
    status: OrderStatus | None = Query(None),
    q: str | None = Query(None, max_length=100, description="Order number, customer name or email"),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return admin_service.list_orders(db, status, q, page, page_size)


@router.get("/customers", response_model=CustomerListOut, summary="Customers")
def customers(
    q: str | None = Query(None, max_length=100),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return admin_service.list_customers(db, q, page, page_size)


@router.get("/inventory", response_model=InventoryListOut, summary="Stock levels of all products")
def inventory(
    q: str | None = Query(None, max_length=100),
    stock: Literal["low", "out", "ok"] | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return admin_service.list_inventory(db, q, stock, page, page_size)


@router.get("/categories", response_model=list[str], summary="Product categories")
def categories(db: Session = Depends(get_db)):
    return admin_service.list_categories(db)

@router.post("/reindex-products", summary="Rebuild product embeddings")
def reindex_products(force: bool = Query(False), db: Session = Depends(get_db)):
    try:
        return product_index_service.index_products(db, force=force)
    except EmbeddingError:
        fail(503, "EMBEDDING_UNAVAILABLE", "The embedding service is not available")
@router.post("/uploads/product-image", summary="Upload a product image")
def upload_product_image(file: UploadFile = File(...)):
    # Read at most limit + 1 bytes, so an oversized file is detected without loading all of it
    data = file.file.read(settings.MAX_IMAGE_BYTES + 1)
    return {"url": image_service.save_product_image(data)}