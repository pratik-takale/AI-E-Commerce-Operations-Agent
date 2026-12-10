
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Payment, SupportTicket
from app.repositories import order_repository
from app.schemas.payment import PaymentOut
from app.schemas.refund import RefundOut
from app.services import razorpay_service
from app.utils.payment_status import PaymentMethod, PaymentStatus


def _fail(code: str, message: str):
    raise HTTPException(
        status_code=409,
        detail={"code": code, "message": message},
    )


def _lock_payment(db: Session, payment_id: int):
    payment = db.get(Payment, payment_id)

    if payment is None:
        _fail("PAYMENT_NOT_FOUND", "Payment not found.")

    order = order_repository.get_for_update(
        db, payment.order_id
    )

    if order is None:
        _fail("ORDER_NOT_FOUND", "Order not found.")

    db.refresh(order)

    payment = (
        db.query(Payment)
        .filter(Payment.id == payment_id)
        .with_for_update()
        .populate_existing()
        .first()
    )

    if payment is None or payment.order_id != order.id:
        _fail("PAYMENT_NOT_FOUND", "Payment not found.")

    return order, payment


def _response(payment: Payment, message: str):
    return RefundOut(
        order_id=payment.order_id,
        payment=PaymentOut.model_validate(payment),
        message=message,
    )

def initiate_refund(
    db: Session,
    payment_id: int,
    reason: str,
    ticket_id: int | None = None,
    product_received: bool = False,
) -> RefundOut:
    reason = reason.strip()

    if len(reason) < 10:
        _fail(
            "INVALID_REASON",
            "Refund reason must contain at least 10 characters.",
        )

    try:
        order, payment = _lock_payment(db, payment_id)

        if payment.payment_status == PaymentStatus.REFUNDED.value:
            result = _response(
                payment, "Payment already refunded."
            )
            db.commit()
            return result

        if payment.payment_status == PaymentStatus.REFUND_PENDING.value:
            _fail(
                "REFUND_ALREADY_PENDING",
                "Refund is pending. Verify its status before retrying.",
            )

        # Cancellation refund only.
        # Delivered orders require the dedicated return workflow.
        
        if order.status == "delivered":
            if not product_received:
                _fail(
                    "PRODUCT_NOT_RECEIVED",
                    "Confirm product receipt before refund.",
                )

            if ticket_id is None:
                _fail(
                    "RETURN_TICKET_REQUIRED",
                    "Provide the return ticket ID.",
                )

            return_ticket = (
                db.query(SupportTicket)
                .filter(
                    SupportTicket.order_id == order.id,
                    SupportTicket.user_id == order.user_id,
                    SupportTicket.ticket_type == "return",
                    SupportTicket.status == "in_progress",
                    SupportTicket.id == ticket_id,
                )
                .with_for_update()
                .populate_existing()
                .first()
            )

            if not return_ticket:
                _fail(
                    "RETURN_NOT_ACCEPTED",
                    "Admin must accept the return before refund.",
                )

        elif order.status not in {"pending", "confirmed"}:
            _fail(
                "REFUND_NOT_ALLOWED",
                "Refund is not allowed in the current order state.",
            )


        if payment.payment_method != PaymentMethod.RAZORPAY.value:
            _fail(
                "INVALID_PAYMENT_METHOD",
                "This endpoint supports Razorpay refunds only.",
            )

        if payment.payment_status != PaymentStatus.PAID.value:
            _fail(
                "PAYMENT_NOT_PAID",
                "Only paid payments can be refunded.",
            )

        if not payment.razorpay_payment_id:
            _fail(
                "GATEWAY_PAYMENT_MISSING",
                "Razorpay payment ID is missing.",
            )

        if payment.razorpay_refund_id:
            _fail(
                "REFUND_EXISTS",
                "An existing refund requires verification.",
            )

        razorpay_service.get_client()

        amount = Decimal(str(payment.amount))
        gateway_payment_id = payment.razorpay_payment_id

        if amount != Decimal(str(order.total_amount)):
            _fail("AMOUNT_MISMATCH", "Payment amount mismatch.")

        # Persist before making an external refund request.
        payment.payment_status = PaymentStatus.REFUND_PENDING.value
        payment.failure_reason = f"Refund requested: {reason}"

        db.commit()

    except Exception:
        db.rollback()
        raise

    # Never automatically retry an uncertain gateway request.
    refund = razorpay_service.create_refund(
        razorpay_payment_id=gateway_payment_id,
        amount=amount,
        payment_id=payment_id,
    )

    try:
        order, payment = _lock_payment(db, payment_id)

        refund_id = refund.get("id")

        if (
            not isinstance(refund_id, str)
            or not refund_id.startswith("rfnd_")
            or len(refund_id) > 100
            or refund.get("payment_id") != gateway_payment_id
            or refund.get("amount") != razorpay_service.to_paise(amount)
        ):
            _fail(
                "REFUND_RESPONSE_MISMATCH",
                "Refund requires manual reconciliation.",
            )

        payment.razorpay_refund_id = refund_id

        if refund.get("status") == "processed":
            payment.payment_status = PaymentStatus.REFUNDED.value
            payment.refunded_at = datetime.now(timezone.utc)
            payment.failure_reason = None
            message = "Refund processed successfully."
        else:
            message = "Refund submitted. Gateway confirmation pending."

        db.flush()

        result = _response(payment, message)

        db.commit()

        return result

    except Exception:
        db.rollback()
        raise


def refresh_refund(
    db: Session,
    payment_id: int,
) -> RefundOut:

    try:
        order, payment = _lock_payment(db, payment_id)

        if payment.payment_status == PaymentStatus.REFUNDED.value:
            result = _response(
                payment, "Payment already refunded."
            )
            db.commit()
            return result

        if (
            payment.payment_status != PaymentStatus.REFUND_PENDING.value
            or not payment.razorpay_refund_id
        ):
            _fail(
                "REFUND_RECONCILIATION_REQUIRED",
                "No confirmed refund ID is available.",
            )

        refund = razorpay_service.fetch_refund(
            payment.razorpay_refund_id
        )

        if (
            refund.get("id") != payment.razorpay_refund_id
            or refund.get("payment_id") != payment.razorpay_payment_id
            or refund.get("amount") != razorpay_service.to_paise(
                Decimal(str(payment.amount))
            )
        ):
            _fail(
                "REFUND_RESPONSE_MISMATCH",
                "Refund details do not match.",
            )

        if refund.get("status") == "processed":
            payment.payment_status = PaymentStatus.REFUNDED.value
            payment.refunded_at = datetime.now(timezone.utc)
            payment.failure_reason = None
            message = "Refund verified successfully."

        elif refund.get("status") == "failed":
            payment.failure_reason = "Gateway refund failed. Manual review required."
            message = payment.failure_reason

        else:
            message = "Refund is still pending."

        db.flush()

        result = _response(payment, message)

        db.commit()

        return result

    except Exception:
        db.rollback()
        raise

def confirm_cod_payment(
    db: Session,
    payment_id: int,
) -> RefundOut:

    try:
        order, payment = _lock_payment(db, payment_id)

        if payment.payment_method != PaymentMethod.COD.value:
            _fail(
                "INVALID_PAYMENT_METHOD",
                "Only COD payments are supported.",
            )

        if order.status != "delivered":
            _fail(
                "ORDER_NOT_DELIVERED",
                "Order must be delivered before confirming collection.",
            )

        if payment.payment_status == PaymentStatus.PAID.value:
            result = _response(payment, "COD payment already confirmed.")
            db.commit()
            return result

        if payment.payment_status != PaymentStatus.PENDING.value:
            _fail(
                "INVALID_PAYMENT_STATUS",
                "Payment cannot be confirmed.",
            )

        if Decimal(str(payment.amount)) != Decimal(str(order.total_amount)):
            _fail("AMOUNT_MISMATCH", "Payment amount mismatch.")

        payment.payment_status = PaymentStatus.PAID.value
        payment.paid_at = datetime.now(timezone.utc)

        db.flush()
        result = _response(payment, "COD payment confirmed successfully.")
        db.commit()

        return result

    except Exception:
        db.rollback()
        raise

def confirm_cod_refund(
    db: Session,
    payment_id: int,
    reason: str,
    ticket_id: int | None = None,
    product_received: bool = False,
) -> RefundOut:
    try:
        order, payment = _lock_payment(db, payment_id)

        if payment.payment_method != PaymentMethod.COD.value:
            _fail(
                "INVALID_PAYMENT_METHOD",
                "Only COD refunds are supported.",
            )

        if payment.payment_status == PaymentStatus.REFUNDED.value:
            result = _response(payment, "COD payment already refunded.")
            db.commit()
            return result

        if payment.payment_status != PaymentStatus.PAID.value:
            _fail(
                "PAYMENT_NOT_PAID",
                "Only collected payments can be refunded.",
            )

        if order.status != "delivered":
            _fail(
                "RETURN_NOT_ALLOWED",
                "Order must be delivered.",
            )

        if Decimal(str(payment.amount)) != Decimal(str(order.total_amount)):
            _fail("AMOUNT_MISMATCH", "Payment amount mismatch.")
        if not product_received:
            _fail(
                "PRODUCT_NOT_RECEIVED",
                "Confirm product receipt before refund.",
            )

        if ticket_id is None:
            _fail(
                "RETURN_TICKET_REQUIRED",
                "Provide the return ticket ID.",
            )

        return_ticket = (
            db.query(SupportTicket)
            .filter(
                SupportTicket.order_id == order.id,
                SupportTicket.user_id == order.user_id,
                SupportTicket.ticket_type == "return",
                SupportTicket.status == "in_progress",
                SupportTicket.id == ticket_id,
            )
            .with_for_update()
            .populate_existing()
            .first()
        )

        if not return_ticket:
            _fail(
                "RETURN_NOT_ACCEPTED",
                "Admin must accept the return first.",
            )

        if len(reason.strip()) < 10:
            _fail("INVALID_REASON", "Provide a valid refund reason.")

        payment.payment_status = PaymentStatus.REFUNDED.value
        payment.refunded_at = datetime.now(timezone.utc)
        payment.failure_reason = None

        return_ticket.admin_reply = (
            f"Manual COD refund confirmed: {reason.strip()}"
        )

        db.flush()
        result = _response(payment, "Manual COD refund recorded.")
        db.commit()

        return result

    except Exception:
        db.rollback()
        raise
