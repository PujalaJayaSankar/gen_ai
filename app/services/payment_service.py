"""Payment service for Razorpay integration."""
import os
import hmac
import hashlib
from typing import Optional, Dict, Any
from datetime import datetime
from decimal import Decimal

import razorpay

from app.config import settings
from app.database import db_manager, execute, fetch_one
from app.models.payment import PaymentCreate, PaymentResponse, PaymentStatus, RazorpayOrderResponse


class PaymentService:
    """Handles payment processing with Razorpay."""

    def __init__(self):
        self.client = None
        if settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET:
            self.client = razorpay.Client(
                auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET)
            )
        self.webhook_secret = settings.RAZORPAY_WEBHOOK_SECRET

    async def create_order(
        self,
        booking_id: str,
        amount: Decimal,
        currency: str = "INR"
    ) -> Optional[RazorpayOrderResponse]:
        """Create a Razorpay order for a booking."""
        if not self.client:
            return None

        try:
            amount_paise = int(amount * 100)  # Convert to paise

            order = self.client.order.create({
                "amount": amount_paise,
                "currency": currency,
                "receipt": f"booking_{booking_id}",
                "payment_capture": "1"  # Auto-capture
            })

            # Store payment record
            payment_id = self._generate_uuid()
            await execute(
                """
                INSERT INTO payments (id, booking_id, amount, currency, status, razorpay_order_id, created_at, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    payment_id,
                    booking_id,
                    amount,
                    currency,
                    PaymentStatus.PENDING.value,
                    order["id"],
                    datetime.utcnow(),
                    datetime.utcnow()
                )
            )

            return RazorpayOrderResponse(
                order_id=order["id"],
                currency=order["currency"],
                amount=order["amount"],
                key=settings.RAZORPAY_KEY_ID
            )
        except razorpay.errors.RazorpayError as e:
            print(f"Razorpay order creation error: {e}")
            return None

    async def verify_payment(
        self,
        booking_id: str,
        razorpay_order_id: str,
        razorpay_payment_id: str,
        razorpay_signature: str
    ) -> Optional[PaymentResponse]:
        """Verify Razorpay payment signature and update status."""
        if not self.client:
            return None

        try:
            # Verify signature
            params = {
                "razorpay_order_id": razorpay_order_id,
                "razorpay_payment_id": razorpay_payment_id,
                "razorpay_signature": razorpay_signature
            }
            self.client.utility.verify_payment_signature(params)

            # Update payment record
            await execute(
                """
                UPDATE payments
                SET status = %s, razorpay_payment_id = %s, razorpay_signature = %s,
                    paid_at = %s, updated_at = %s
                WHERE booking_id = %s AND razorpay_order_id = %s
                """,
                (
                    PaymentStatus.PAID.value,
                    razorpay_payment_id,
                    razorpay_signature,
                    datetime.utcnow(),
                    datetime.utcnow(),
                    booking_id,
                    razorpay_order_id
                )
            )

            # Update booking status
            await execute(
                "UPDATE bookings SET status = 'completed', completed_at = %s, updated_at = %s WHERE id = %s",
                (datetime.utcnow(), datetime.utcnow(), booking_id)
            )

            return await self.get_payment_by_booking(booking_id)
        except razorpay.errors.RazorpayError as e:
            print(f"Payment verification error: {e}")
            return None

    async def process_webhook(self, payload: bytes, signature: Optional[str]) -> bool:
        """Process Razorpay webhook."""
        if not self.webhook_secret or not signature:
            return False

        # Verify webhook signature
        expected_signature = hmac.new(
            self.webhook_secret.encode(),
            payload,
            hashlib.sha256
        ).hexdigest()

        if not hmac.compare_digest(expected_signature, signature):
            return False

        import json
        event = json.loads(payload)

        if event.get("event") == "payment.authorized":
            payment = event["payload"]["payment"]["entity"]
            order_id = payment["order_id"]
            payment_id = payment["id"]

            # Find payment record by order_id
            payment_record = await fetch_one(
                "SELECT id, booking_id FROM payments WHERE razorpay_order_id = %s",
                (order_id,)
            )

            if payment_record:
                now = datetime.utcnow()
                await execute(
                    """
                    UPDATE payments
                    SET status = %s, razorpay_payment_id = %s, paid_at = %s, updated_at = %s
                    WHERE id = %s
                    """,
                    (PaymentStatus.PAID.value, payment_id, now, now, payment_record["id"])
                )
                await execute(
                    "UPDATE bookings SET status = 'completed', completed_at = %s, updated_at = %s WHERE id = %s",
                    (now, now, payment_record["booking_id"])
                )

        return True

    async def refund_payment(
        self,
        booking_id: str,
        amount: Optional[Decimal] = None
    ) -> Optional[PaymentResponse]:
        """Process refund for a payment."""
        if not self.client:
            return None

        payment = await self.get_payment_by_booking(booking_id)
        if not payment or payment.status != PaymentStatus.PAID:
            return None

        try:
            refund_amount = int((amount or payment.amount) * 100)

            refund = self.client.payment.refund(payment.razorpay_payment_id, {
                "amount": refund_amount,
                "speed": "normal"
            })

            # Update payment record
            await execute(
                """
                UPDATE payments
                SET status = %s, refunded_at = %s, refund_amount = %s, updated_at = %s
                WHERE id = %s
                """,
                (
                    PaymentStatus.REFUNDED.value if amount is None or amount >= payment.amount
                    else PaymentStatus.PARTIALLY_REFUNDED.value,
                    datetime.utcnow(),
                    amount or payment.amount,
                    datetime.utcnow(),
                    payment.id
                )
            )

            return await self.get_payment(payment.id)
        except razorpay.errors.RazorpayError as e:
            print(f"Refund error: {e}")
            return None

    async def get_payment(self, payment_id: str) -> Optional[PaymentResponse]:
        """Get payment by ID."""
        row = await fetch_one("SELECT * FROM payments WHERE id = %s", (payment_id,))
        if not row:
            return None
        return self._row_to_payment(row)

    async def get_payment_by_booking(self, booking_id: str) -> Optional[PaymentResponse]:
        """Get payment by booking ID."""
        row = await fetch_one("SELECT * FROM payments WHERE booking_id = %s", (booking_id,))
        if not row:
            return None
        return self._row_to_payment(row)

    def _row_to_payment(self, row: dict) -> PaymentResponse:
        """Convert database row to PaymentResponse."""
        return PaymentResponse(
            id=row["id"],
            booking_id=row["booking_id"],
            amount=row["amount"],
            currency=row["currency"],
            payment_method=row["payment_method"],
            status=PaymentStatus(row["status"]),
            razorpay_order_id=row["razorpay_order_id"],
            razorpay_payment_id=row["razorpay_payment_id"],
            razorpay_signature=row["razorpay_signature"],
            paid_at=row["paid_at"],
            refunded_at=row["refunded_at"],
            refund_amount=row["refund_amount"],
            created_at=row["created_at"],
            updated_at=row["updated_at"]
        )

    def _generate_uuid(self) -> str:
        """Generate a UUID-like string."""
        import uuid
        return str(uuid.uuid4())


# Global instance
payment_service = PaymentService()