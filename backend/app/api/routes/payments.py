from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool
from fastapi import Query
from app.api.deps import get_current_user, rate_limit_user, require_admin
from app.database import get_db
from app.models import User
from app.schemas.payment import (
    CheckoutOut,
    CheckoutRequest,
    MyOrderPaymentOut,
    PaymentOut,
    PaymentVerifyOut,
    PaymentVerifyRequest,
)
from fastapi import APIRouter, Depends, Request, Query
from app.schemas.refund import RefundOut, RefundRequest
from app.services import (
    gateway_checkout_service,
    payment_reconciliation_service,
    payment_recovery_service,
    payment_service,
    payment_webhook_service,
    refund_service,
)
from app.utils.payment_status import PaymentMethod, PaymentStatus
router = APIRouter()


# ==================================================
# Checkout API
# ==================================================

@router.post(
    "/checkout",
    response_model=CheckoutOut,
    status_code=201,
    summary="Create COD or Razorpay checkout",
)
def checkout(
    body: CheckoutRequest,
    db: Session = Depends(get_db),
    user: User = Depends(
        rate_limit_user("payment_checkout", 10)
    ),
):
    # Cash on Delivery
    if body.payment_method == PaymentMethod.COD:
        return payment_service.checkout(
            db,
            body,
            user,
        )

    # Razorpay Test Mode
    reservation = payment_service.prepare_online_checkout(
        db,
        body,
        user,
    )

    # Return existing completed payment
    if reservation.payment.payment_status == PaymentStatus.PAID:
        return reservation

    # Create or retrieve gateway order
    return gateway_checkout_service.create_gateway_checkout(
        db=db,
        payment_id=reservation.payment.id,
        user=user,
    )


# ==================================================
# Payment Verification API
# ==================================================

@router.post(
    "/verify",
    response_model=PaymentVerifyOut,
    summary="Verify Razorpay payment",
)
def verify_payment(
    body: PaymentVerifyRequest,
    db: Session = Depends(get_db),
    user: User = Depends(
        rate_limit_user("payment_verify", 10)
    ),
):
    return payment_service.verify_online_payment(
        db,
        body,
        user,
    )


# ==================================================
# Payment Recovery API
# ==================================================

@router.post(
    "/recover-expired",
    summary="Recover expired payment reservations",
)
def recover_expired_payments(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    return payment_recovery_service.recover_expired_payments(
        db
    )


# ==================================================
# Payment Details API
# ==================================================

@router.get(
    "/{payment_id}",
    response_model=PaymentOut,
    summary="Get payment details",
)
def get_payment(
    payment_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return payment_service.get_payment_for_user(
        db,
        payment_id,
        user,
    )


# ==================================================
# Payment Reconciliation API
# ==================================================

class ReconciliationRequest(BaseModel):
    razorpay_order_id: str = Field(
        min_length=7,
        max_length=100,
        pattern=r"^order_[A-Za-z0-9]+$",
    )


@router.post(
    "/{payment_id}/reconcile",
    response_model=PaymentOut,
    summary="Reconcile Razorpay gateway order",
)
def reconcile_payment(
    payment_id: int,
    body: ReconciliationRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    return payment_reconciliation_service.reconcile_gateway_order(
        db=db,
        payment_id=payment_id,
        razorpay_order_id=body.razorpay_order_id,
    )


# ==================================================
# Razorpay Webhook API
# ==================================================

@router.post(
    "/webhook",
    summary="Receive Razorpay webhook",
)
async def razorpay_webhook(
    request: Request,
    db: Session = Depends(get_db),
):
    raw_body = await request.body()

    signature = request.headers.get(
        "X-Razorpay-Signature",
        "",
    )

    return await run_in_threadpool(
        payment_webhook_service.handle_webhook,
        db,
        raw_body,
        signature,
    )


# ==================================================
# Refund API
# ==================================================

@router.post(
    "/{payment_id}/refund",
    response_model=RefundOut,
    summary="Initiate Razorpay refund (admin)",
)
def refund_payment(
    payment_id: int,
    body: RefundRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    return refund_service.initiate_refund(
        db,
        payment_id,
        body.reason,
        ticket_id=body.ticket_id,
        product_received=body.product_received,
    )


@router.post(
    "/{payment_id}/refund/refresh",
    response_model=RefundOut,
    summary="Verify Razorpay refund status (admin)",
)
def refresh_refund(
    payment_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    return refund_service.refresh_refund(
        db,
        payment_id,
    )


# ==================================================
# Cash on Delivery Payment API
# ==================================================

@router.post(
    "/{payment_id}/cod/confirm",
    response_model=RefundOut,
    summary="Confirm COD payment collection (admin)",
)
def confirm_cod_payment(
    payment_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    return refund_service.confirm_cod_payment(
        db,
        payment_id,
    )


@router.post(
    "/{payment_id}/cod/refund",
    response_model=RefundOut,
    summary="Confirm manual COD refund (admin)",
)
def confirm_cod_refund(
    payment_id: int,
    body: RefundRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    return refund_service.confirm_cod_refund(
        db,
        payment_id,
        body.reason,
        ticket_id=body.ticket_id,
        product_received=body.product_received,
    )


# ==================================================
# Admin Order Payments API
# ==================================================

@router.get(
    "/admin/order/{order_id}",
    response_model=list[PaymentOut],
    summary="Get payment records for an order (admin)",
)
def get_order_payments(
    order_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    return payment_service.list_order_payments_for_admin(
        db,
        order_id,
    )


# ==================================================
# Customer Order Payments API
# ==================================================

@router.get(
    "/my/order/{order_id}",
    response_model=list[MyOrderPaymentOut],
    summary="Get payment status for my order",
)
def get_my_order_payments(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return payment_service.list_my_order_payments(
        db,
        order_id,
        user,
    )
@router.post(
    "/recover-stale-gateway",
    summary="Recover stale gateway creation states (admin)",
)
def recover_stale_gateway(
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    return payment_recovery_service.recover_stale_gateway_creations(
        db=db,
        limit=limit,
    )