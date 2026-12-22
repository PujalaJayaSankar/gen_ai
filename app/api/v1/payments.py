"""Payments API routes for Razorpay integration."""
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.api.deps import get_current_user
from app.services.booking_service import booking_service
from app.services.payment_service import payment_service
from app.models.payment import PaymentResponse, RazorpayOrderResponse


router = APIRouter(prefix="/payments", tags=["Payments"])


@router.post("/create-order", response_model=RazorpayOrderResponse, status_code=status.HTTP_201_CREATED)
async def create_order(
    booking_id: str,
    user: dict = Depends(get_current_user),
):
    """Create a Razorpay order for a booking using the booking's fare estimate."""
    booking = await booking_service.get_booking(booking_id)
    if not booking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found",
        )
    if booking.rider_id != user["id"] and user["role"] not in ("admin", "dept_admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions",
        )
    result = await payment_service.create_order(booking_id, Decimal(booking.fare_estimate))
    if not result:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to create payment order",
        )
    return result


@router.post("/verify", response_model=PaymentResponse)
async def verify_payment(
    booking_id: str,
    razorpay_order_id: str,
    razorpay_payment_id: str,
    razorpay_signature: str,
    user: dict = Depends(get_current_user),
):
    """Verify Razorpay payment."""
    booking = await booking_service.get_booking(booking_id)
    if not booking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found",
        )
    if booking.rider_id != user["id"] and user["role"] not in ("admin", "dept_admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions",
        )
    result = await payment_service.verify_payment(
        booking_id, razorpay_order_id, razorpay_payment_id, razorpay_signature
    )
    if not result:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Payment verification failed",
        )
    return result


@router.post("/webhook", status_code=status.HTTP_200_OK)
async def razorpay_webhook(request: Request):
    """Handle Razorpay webhook callbacks (signature verified in the service)."""
    payload = await request.body()
    signature = request.headers.get("X-Razorpay-Signature")

    try:
        processed = await payment_service.process_webhook(payload, signature)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Webhook processing failed: {str(e)}",
        )
    if not processed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Webhook verification failed",
        )
    return {"status": "ok", "processed": True}


@router.get("/{booking_id}", response_model=PaymentResponse)
async def get_payment_by_booking(
    booking_id: str,
    user: dict = Depends(get_current_user),
):
    """Get payment status for a booking."""
    booking = await booking_service.get_booking(booking_id)
    if not booking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found",
        )
    if booking.rider_id != user["id"] and user["role"] not in ("admin", "dept_admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions",
        )
    result = await payment_service.get_payment_by_booking(booking_id)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment record not found",
        )
    return result


@router.post("/refund/{booking_id}", response_model=PaymentResponse)
async def refund_payment(
    booking_id: str,
    amount: Optional[float] = None,
    user: dict = Depends(get_current_user),
):
    """Process a refund for a booking payment."""
    booking = await booking_service.get_booking(booking_id)
    if not booking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found",
        )
    if booking.rider_id != user["id"] and user["role"] not in ("admin", "dept_admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions",
        )
    result = await payment_service.refund_payment(
        booking_id, Decimal(str(amount)) if amount is not None else None
    )
    if not result:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Refund failed",
        )
    return result
