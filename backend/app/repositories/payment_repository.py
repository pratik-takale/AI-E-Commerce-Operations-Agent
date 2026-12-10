from decimal import Decimal

from sqlalchemy.orm import Session

from app.models import Order, Payment
from app.utils.payment_status import PaymentMethod, PaymentStatus

def create(
    db: Session,
    order_id: int,
    payment_method: PaymentMethod,
    amount: Decimal,
    idempotency_key: str,
) -> Payment:

    payment = Payment(
        order_id=order_id,
        payment_method=payment_method.value,
        payment_status=PaymentStatus.PENDING.value,
        amount=amount,
        currency="INR",
        idempotency_key=idempotency_key,
    )

    db.add(payment)
    db.flush()

    return payment

def get_by_id(
    db: Session,
    payment_id: int,
) -> Payment | None:

    return (
        db.query(Payment)
        .filter(Payment.id == payment_id)
        .first()
    )

def get_for_update(
    db: Session,
    payment_id: int,
) -> Payment | None:

    return (
        db.query(Payment)
        .filter(Payment.id == payment_id)
        .with_for_update()
        .first()
    )

def get_by_idempotency_key(
    db: Session,
    idempotency_key: str,
    user_id: int,
) -> Payment | None:

    return (
        db.query(Payment)
        .join(Order, Order.id == Payment.order_id)
        .filter(
            Payment.idempotency_key == idempotency_key,
            Order.user_id == user_id,
        )
        .first()
    )

def get_by_razorpay_order_id(
    db: Session,
    razorpay_order_id: str,
) -> Payment | None:

    return (
        db.query(Payment)
        .filter(
            Payment.razorpay_order_id == razorpay_order_id
        )
        .first()
    )

def get_by_razorpay_payment_id(
    db: Session,
    razorpay_payment_id: str,
) -> Payment | None:

    return (
        db.query(Payment)
        .filter(
            Payment.razorpay_payment_id == razorpay_payment_id
        )
        .first()
    )

def list_by_order(
    db: Session,
    order_id: int,
) -> list[Payment]:

    return (
        db.query(Payment)
        .filter(Payment.order_id == order_id)
        .order_by(Payment.id.desc())
        .all()
    )

def get_latest_by_order(
    db: Session,
    order_id: int,
) -> Payment | None:

    return (
        db.query(Payment)
        .filter(Payment.order_id == order_id)
        .order_by(Payment.id.desc())
        .first()
    )

def get_for_user(
    db: Session,
    payment_id: int,
    user_id: int,
) -> Payment | None:

    return (
        db.query(Payment)
        .join(Order, Order.id == Payment.order_id)
        .filter(
            Payment.id == payment_id,
            Order.user_id == user_id,
        )
        .first()
    )