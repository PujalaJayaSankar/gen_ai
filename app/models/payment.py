"""Payment-related Pydantic models."""
from typing import Optional, Literal
from datetime import datetime
from decimal import Decimal
from enum import Enum
from pydantic import BaseModel, Field, ConfigDict


class PaymentStatus(str, Enum):
    """Payment status enum."""
    PENDING = "pending"
    PROCESSING = "processing"
    PAID = "paid"
    FAILED = "failed"
    REFUNDED = "refunded"
    PARTIALLY_REFUNDED = "partially_refunded"


class PaymentMethod(str, Enum):
    """Payment method enum."""
    UPI = "upi"
    CARD = "card"
    NETBANKING = "netbanking"
    WALLET = "wallet"


class PaymentBase(BaseModel):
    """Base payment model."""
    booking_id: str = Field(..., description="Associated booking ID")
    amount: Decimal = Field(..., gt=0, decimal_places=2)
    currency: str = Field(default="INR", description="Currency code")
    payment_method: Optional[PaymentMethod] = None
    status: PaymentStatus = PaymentStatus.PENDING


class PaymentCreate(PaymentBase):
    """Model for creating a payment."""
    razorpay_order_id: Optional[str] = None

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "booking_id": "550e8400-e29b-41d4-a716-446655440002",
            "amount": "26.25",
            "currency": "INR",
            "payment_method": "upi",
            "razorpay_order_id": "order_ABC123"
        }
    })


class PaymentResponse(PaymentBase):
    """Payment response model."""
    id: str = Field(..., description="Payment UUID")
    razorpay_order_id: Optional[str] = None
    razorpay_payment_id: Optional[str] = None
    razorpay_signature: Optional[str] = None
    paid_at: Optional[datetime] = None
    refunded_at: Optional[datetime] = None
    refund_amount: Optional[Decimal] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": "550e8400-e29b-41d4-a716-446655440005",
                "booking_id": "550e8400-e29b-41d4-a716-446655440002",
                "amount": "26.25",
                "currency": "INR",
                "payment_method": "upi",
                "status": "paid",
                "razorpay_order_id": "order_ABC123",
                "razorpay_payment_id": "pay_XYZ789",
                "razorpay_signature": "signature123",
                "paid_at": "2026-12-18T11:00:00Z",
                "refunded_at": None,
                "refund_amount": None,
                "created_at": "2026-12-18T10:30:00Z",
                "updated_at": "2026-12-18T11:00:00Z"
            }
        }
    )


class RazorpayOrderResponse(BaseModel):
    """Razorpay order creation response."""
    order_id: str = Field(..., description="Razorpay order ID")
    currency: str = Field(default="INR", description="Currency code")
    amount: int = Field(..., description="Amount in paise")
    key: str = Field(..., description="Razorpay key ID")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "order_id": "order_ABC123",
            "currency": "INR",
            "amount": 2625,
            "key": "rzp_test_ABC123"
        }
    })


class RazorpayWebhookPayload(BaseModel):
    """Razorpay webhook payload."""
    event: str = Field(..., description="Event type")
    payload: dict = Field(..., description="Event payload")
    created_at: int = Field(..., description="Unix timestamp")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "event": "payment.authorized",
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_XYZ789",
                        "order_id": "order_ABC123",
                        "amount": 2625,
                        "currency": "INR",
                        "status": "authorized"
                    }
                }
            },
            "created_at": 1702890000
        }
    })