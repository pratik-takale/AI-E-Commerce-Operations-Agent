
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import (
    get_current_user,
    rate_limit_user,
)
from app.database import get_db
from app.models import User

from app.schemas.payment import (
    CheckoutRequest,
    CheckoutOut,
    PaymentOut,
    PaymentVerifyRequest,
    PaymentVerifyOut,
)

from app.services import payment_service

from pydantic import BaseModel, Field
from app.api.deps import require_admin
from app.services import payment_reconciliation_service
from app.services import gateway_checkout_service
from app.utils.payment_status import PaymentMethod, PaymentStatus
from fastapi import Request
from app.services import payment_webhook_service
from app.services import payment_recovery_service
from app.api.deps import require_admin
from app.schemas.refund import RefundRequest, RefundOut
from app.services import refund_service
from fastapi import HTTPException
from app.models import Order, Payment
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
# Payment Details API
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

@router.post(
    "/webhook",
    summary="Receive Razorpay webhook",
)
async def razorpay_webhook(
    request: Request,
    db: Session = Depends(get_db),
):
    from starlette.concurrency import run_in_threadpool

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
    order = db.get(Order, order_id)

    if order is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "ORDER_NOT_FOUND",
                "message": "Order not found.",
            },
        )

    payments = (
        db.query(Payment)
        .filter(Payment.order_id == order_id)
        .order_by(Payment.id.desc())
        .all()
    )

    return payments
@router.get(
    "/my/order/{order_id}",
    summary="Get payment status for my order",
)
def get_my_order_payments(
    order_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    order = (
        db.query(Order)
        .filter(
            Order.id == order_id,
            Order.user_id == user.id,
        )
        .first()
    )

    if order is None:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "ORDER_NOT_FOUND",
                "message": "Order not found.",
            },
        )

    payments = (
        db.query(Payment)
        .filter(Payment.order_id == order.id)
        .order_by(Payment.id.desc())
        .all()
    )

    return [
        {
            "payment_id": payment.id,
            "order_id": payment.order_id,
            "payment_method": payment.payment_method,
            "payment_status": payment.payment_status,
            "amount": float(payment.amount),
            "currency": payment.currency,
            "paid_at": payment.paid_at,
            "refunded_at": payment.refunded_at,
        }
        for payment in payments
    ]