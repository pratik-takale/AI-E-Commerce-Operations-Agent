
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.payment import PaymentOut


class RefundRequest(BaseModel):
    reason: str = Field(
        min_length=10,
        max_length=500,
        
    )

    model_config = ConfigDict(
        extra="forbid"
    )
    ticket_id: int | None = Field(default=None, gt=0)
    product_received: bool = False

class ReturnRefundRequest(RefundRequest):
    ticket_id: int = Field(gt=0)

    product_received: bool

    restock: bool = False


class RefundOut(BaseModel):
    order_id: int

    payment: PaymentOut

    message: str
class ReturnCompleteRequest(BaseModel):
    product_received: bool
    restock: bool = False

    model_config = ConfigDict(extra="forbid")