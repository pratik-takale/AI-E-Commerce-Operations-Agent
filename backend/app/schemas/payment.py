from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.order import OrderCreate
from app.utils.payment_status import PaymentMethod, PaymentStatus

class CheckoutRequest(OrderCreate):
    payment_method: PaymentMethod = PaymentMethod.COD

    idempotency_key: str = Field(
        min_length=16,
        max_length=100,
        pattern=r"^[A-Za-z0-9_-]+$",
    )

    model_config = ConfigDict(extra="forbid")

class PaymentVerifyRequest(BaseModel):
    payment_id: int = Field(gt=0)

    razorpay_order_id: str = Field(
        min_length=1,
        max_length=100,
    )

    razorpay_payment_id: str = Field(
        min_length=1,
        max_length=100,
    )

    razorpay_signature: str = Field(
        pattern=r"^[a-fA-F0-9]{64}$",
    )

    model_config = ConfigDict(extra="forbid")

class PaymentOut(BaseModel):
    id: int
    order_id: int
    payment_method: PaymentMethod
    payment_status: PaymentStatus
    amount: Decimal
    currency: str

    razorpay_order_id: str | None = None
    razorpay_payment_id: str | None = None
    razorpay_refund_id: str | None = None

    paid_at: datetime | None = None
    refunded_at: datetime | None = None

    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

class CheckoutOut(BaseModel):
    order_id: int
    payment: PaymentOut

    razorpay_key_id: str | None = None
    amount_paise: int = Field(ge=0)

    message: str

class PaymentVerifyOut(BaseModel):
    order_id: int
    payment: PaymentOut
    message: str
class MyOrderPaymentOut(BaseModel):
    payment_id: int
    order_id: int
    payment_method: PaymentMethod
    payment_status: PaymentStatus
    amount: float
    currency: str
    paid_at: datetime | None = None
    refunded_at: datetime | None = None