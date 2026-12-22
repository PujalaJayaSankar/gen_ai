"""Booking service for managing bookings and driver matching."""
from typing import Optional, List, Any
from datetime import datetime
from decimal import Decimal

from app.database import db_manager, execute, fetch_one, fetch_all
from app.services.fare_service import fare_service
from app.services.driver_service import driver_service
from app.services.notification_service import notification_service
from app.models.booking import (
    BookingCreate,
    BookingUpdate,
    BookingResponse,
    BookingStatus,
    BookingListResponse,
)
from app.models.category import VehicleType


class BookingService:
    """Handles booking CRUD operations, driver matching, and status transitions."""

    def __init__(self):
        self.cancel_window_minutes = 5
        self.reschedule_window_hours = 2

    async def create_booking(self, rider_id: str, booking: BookingCreate) -> Optional[BookingResponse]:
        """Create a new booking request."""
        booking_id = self._generate_uuid()

        # Verify category exists and is active
        from app.services.category_service import category_service
        category = await category_service.get_category(booking.item_category_id)
        if not category or not category.is_active:
            return None

        await execute(
            """
            INSERT INTO bookings (
                id, rider_id, item_category_id,
                pickup_location_lat, pickup_location_lon,
                drop_off_location_lat, drop_off_location_lon,
                distance_km, base_fare, per_km_rate, waiting_charge, fare_estimate,
                status, requested_at, created_at, updated_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                booking_id,
                rider_id,
                booking.item_category_id,
                booking.pickup_location_lat,
                booking.pickup_location_lon,
                booking.drop_off_location_lat,
                booking.drop_off_location_lon,
                booking.distance_km,
                booking.base_fare,
                booking.per_km_rate,
                Decimal("0.00"),
                booking.fare_estimate,
                BookingStatus.REQUESTED.value,
                datetime.utcnow(),
                datetime.utcnow(),
                datetime.utcnow()
            )
        )

        # Try to find and assign a driver
        driver = await self._find_nearest_driver(
            float(booking.pickup_location_lat),
            float(booking.pickup_location_lon),
            category.vehicle_type
        )

        if driver:
            await self._assign_driver(booking_id, driver["id"])

        return await self.get_booking(booking_id)

    async def get_booking(self, booking_id: str) -> Optional[BookingResponse]:
        """Get booking by ID."""
        row = await fetch_one("SELECT * FROM bookings WHERE id = %s", (booking_id,))
        if not row:
            return None
        return self._row_to_booking(row)

    async def list_rider_bookings(
        self,
        rider_id: str,
        page: int = 1,
        limit: int = 20,
        status: Optional[BookingStatus] = None
    ) -> BookingListResponse:
        """List bookings for a rider with pagination."""
        offset = (page - 1) * limit

        query = "SELECT * FROM bookings WHERE rider_id = %s"
        params = [rider_id]

        if status:
            query += " AND status = %s"
            params.append(status.value)

        query += " ORDER BY requested_at DESC LIMIT %s OFFSET %s"
        params.extend([limit, offset])

        rows = await fetch_all(query, tuple(params))

        # Get total count
        count_query = "SELECT COUNT(*) as total FROM bookings WHERE rider_id = %s"
        count_params = [rider_id]
        if status:
            count_query += " AND status = %s"
            count_params.append(status.value)

        total_row = await fetch_one(count_query, tuple(count_params))
        total = total_row["total"] if total_row else 0

        bookings = [self._row_to_booking(row) for row in rows]
        return BookingListResponse(bookings=bookings, total=total)

    async def update_booking(self, booking_id: str, update: BookingUpdate) -> Optional[BookingResponse]:
        """Update booking details."""
        updates = []
        params = []

        if update.driver_id is not None:
            updates.append("driver_id = %s")
            params.append(update.driver_id)
        if update.vehicle_id is not None:
            updates.append("vehicle_id = %s")
            params.append(update.vehicle_id)
        if update.status is not None:
            updates.append("status = %s")
            params.append(update.status.value)
            # Set timestamp based on status
            if update.status == BookingStatus.ACCEPTED:
                updates.append("accepted_at = %s")
                params.append(datetime.utcnow())
            elif update.status == BookingStatus.EN_ROUTE:
                updates.append("en_route_at = %s")
                params.append(datetime.utcnow())
            elif update.status == BookingStatus.COMPLETED:
                updates.append("completed_at = %s")
                params.append(datetime.utcnow())
            elif update.status == BookingStatus.CANCELLED:
                updates.append("cancelled_at = %s")
                params.append(datetime.utcnow())
        if update.waiting_charge is not None:
            updates.append("waiting_charge = %s")
            params.append(update.waiting_charge)
        if update.cancellation_reason is not None:
            updates.append("cancellation_reason = %s")
            params.append(update.cancellation_reason)
        if update.refund_amount is not None:
            updates.append("refund_amount = %s")
            params.append(update.refund_amount)

        if not updates:
            return await self.get_booking(booking_id)

        updates.append("updated_at = %s")
        params.append(datetime.utcnow())
        params.append(booking_id)

        query = f"UPDATE bookings SET {', '.join(updates)} WHERE id = %s"
        await execute(query, tuple(params))
        return await self.get_booking(booking_id)

    async def cancel_booking(self, booking_id: str, rider_id: str, reason: str) -> Optional[BookingResponse]:
        """Cancel a booking (within cancel window)."""
        booking = await self.get_booking(booking_id)
        if not booking or booking.rider_id != rider_id:
            return None

        # Check if within cancel window
        if booking.status not in [BookingStatus.REQUESTED, BookingStatus.ACCEPTED]:
            return None

        # Check time window (5 minutes from requested)
        time_diff = (datetime.utcnow() - booking.requested_at).total_seconds() / 60
        if time_diff > self.cancel_window_minutes:
            return None

        result = await self.update_booking(
            booking_id,
            BookingUpdate(status=BookingStatus.CANCELLED, cancellation_reason=reason)
        )
        from app.services.tracking_service import tracking_service
        await tracking_service.stop_tracking(booking_id)
        return result

    async def reschedule_booking(
        self,
        booking_id: str,
        rider_id: str,
        new_pickup_lat: Decimal,
        new_pickup_lon: Decimal,
        new_drop_lat: Decimal,
        new_drop_lon: Decimal
    ) -> Optional[BookingResponse]:
        """Reschedule a booking (up to 2 hours before pickup)."""
        booking = await self.get_booking(booking_id)
        if not booking or booking.rider_id != rider_id:
            return None

        if booking.status != BookingStatus.REQUESTED:
            return None

        # Recalculate fare for new route
        fare_result = await fare_service.calculate_distance_and_eta(
            float(new_pickup_lat), float(new_pickup_lon),
            float(new_drop_lat), float(new_drop_lon)
        )

        if not fare_result:
            return None

        distance_km = Decimal(str(fare_result["distance_km"]))
        fare_calc = await fare_service.calculate_fare_from_distance(
            booking.item_category_id, distance_km
        )

        if not fare_calc:
            return None

        updates = [
            "pickup_location_lat = %s",
            "pickup_location_lon = %s",
            "drop_off_location_lat = %s",
            "drop_off_location_lon = %s",
            "distance_km = %s",
            "base_fare = %s",
            "per_km_rate = %s",
            "fare_estimate = %s",
            "updated_at = %s"
        ]

        params = (
            new_pickup_lat, new_pickup_lon,
            new_drop_lat, new_drop_lon,
            distance_km,
            fare_calc["base_fare"],
            fare_calc["per_km_rate"],
            fare_calc["fare_estimate"],
            datetime.utcnow(),
            booking_id
        )

        await execute(
            f"UPDATE bookings SET {', '.join(updates)} WHERE id = %s",
            params
        )

        return await self.get_booking(booking_id)

    async def _find_nearest_driver(
        self,
        pickup_lat: float,
        pickup_lon: float,
        vehicle_type: VehicleType
    ) -> Optional[dict]:
        """Find nearest available driver using MySQL spatial query."""
        return await driver_service.find_nearest_driver(pickup_lat, pickup_lon, vehicle_type)

    async def _assign_driver(self, booking_id: str, driver_id: str) -> bool:
        """Assign driver to booking and notify."""
        # Get driver's vehicle
        from app.database import fetch_one
        vehicle = await fetch_one(
            "SELECT id FROM vehicles WHERE driver_id = %s AND status = 'available'",
            (driver_id,)
        )

        vehicle_id = vehicle["id"] if vehicle else None

        # Update booking: assign the driver but keep status 'requested' until the driver accepts
        await execute(
            """
            UPDATE bookings
            SET driver_id = %s, vehicle_id = %s, updated_at = %s
            WHERE id = %s
            """,
            (driver_id, vehicle_id, datetime.utcnow(), booking_id)
        )

        # Notify driver via FCM
        booking = await self.get_booking(booking_id)
        if booking:
            await notification_service.send_booking_notification(driver_id, booking)

        return True

    async def list_driver_bookings(
        self,
        driver_id: str,
        active_only: bool = True,
    ) -> List[BookingResponse]:
        """List bookings assigned to a driver (active trips by default)."""
        query = "SELECT * FROM bookings WHERE driver_id = %s"
        params: List[Any] = [driver_id]
        if active_only:
            query += " AND status IN ('requested', 'accepted', 'en_route')"
        query += " ORDER BY requested_at DESC LIMIT 50"
        rows = await fetch_all(query, tuple(params))
        return [self._row_to_booking(row) for row in rows]

    async def driver_accept_booking(self, booking_id: str, driver_id: str) -> Optional[BookingResponse]:
        """Driver accepts a booking request."""
        booking = await self.get_booking(booking_id)
        if not booking or booking.driver_id != driver_id:
            return None

        if booking.status != BookingStatus.REQUESTED:
            return None

        return await self.update_booking(
            booking_id,
            BookingUpdate(status=BookingStatus.ACCEPTED)
        )

    async def driver_start_trip(self, booking_id: str, driver_id: str) -> Optional[BookingResponse]:
        """Driver marks trip as en route."""
        booking = await self.get_booking(booking_id)
        if not booking or booking.driver_id != driver_id:
            return None

        if booking.status != BookingStatus.ACCEPTED:
            return None

        return await self.update_booking(
            booking_id,
            BookingUpdate(status=BookingStatus.EN_ROUTE)
        )

    async def driver_en_route(self, booking_id: str, driver_id: str) -> Optional[BookingResponse]:
        """Driver marks trip as en route (alias used by TRD driver endpoints)."""
        return await self.driver_start_trip(booking_id, driver_id)

    async def driver_reject_booking(self, booking_id: str, driver_id: str) -> Optional[BookingResponse]:
        """Driver rejects a booking request. Clear assignment and try another driver."""
        booking = await self.get_booking(booking_id)
        if not booking or booking.driver_id != driver_id:
            return None

        if booking.status != BookingStatus.REQUESTED:
            return None

        await execute(
            """
            UPDATE bookings
            SET driver_id = NULL, vehicle_id = NULL, updated_at = %s
            WHERE id = %s
            """,
            (datetime.utcnow(), booking_id)
        )

        # Try to assign the next nearest driver
        from app.services.category_service import category_service
        category = await category_service.get_category(booking.item_category_id)
        if category:
            driver = await self._find_nearest_driver(
                float(booking.pickup_location_lat),
                float(booking.pickup_location_lon),
                category.vehicle_type
            )
            if driver and driver["id"] != driver_id:
                await self._assign_driver(booking_id, driver["id"])

        return await self.get_booking(booking_id)

    async def driver_complete_trip(self, booking_id: str, driver_id: str) -> Optional[BookingResponse]:
        """Driver completes a trip."""
        booking = await self.get_booking(booking_id)
        if not booking or booking.driver_id != driver_id:
            return None

        if booking.status != BookingStatus.EN_ROUTE:
            return None

        result = await self.update_booking(
            booking_id,
            BookingUpdate(status=BookingStatus.COMPLETED)
        )
        from app.services.tracking_service import tracking_service
        await tracking_service.stop_tracking(booking_id)
        return result

    async def rate_driver(
        self,
        booking_id: str,
        rider_id: str,
        rating: int,
        review: Optional[str] = None
    ) -> Optional[dict]:
        """Rate the driver after a completed trip."""
        booking = await self.get_booking(booking_id)
        if not booking or booking.rider_id != rider_id:
            return None
        if booking.status != BookingStatus.COMPLETED or not booking.driver_id:
            return None

        existing = await fetch_one(
            "SELECT id FROM ratings WHERE booking_id = %s AND rider_id = %s",
            (booking_id, rider_id)
        )
        if existing:
            return None

        rating_id = self._generate_uuid()
        now = datetime.utcnow()
        await execute(
            """
            INSERT INTO ratings (id, booking_id, rider_id, driver_id, rating, review, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (rating_id, booking_id, rider_id, booking.driver_id, rating, review, now)
        )

        # Recalculate the driver's average rating
        avg_row = await fetch_one(
            "SELECT AVG(rating) AS avg_rating FROM ratings WHERE driver_id = %s",
            (booking.driver_id,)
        )
        if avg_row and avg_row["avg_rating"] is not None:
            await execute(
                "UPDATE drivers SET rating = %s, updated_at = %s WHERE id = %s",
                (Decimal(str(round(float(avg_row["avg_rating"]), 2))), now, booking.driver_id)
            )

        return await fetch_one("SELECT * FROM ratings WHERE id = %s", (rating_id,))

    async def report_issue(
        self,
        booking_id: str,
        raised_by: str,
        issue_type: str,
        description: str
    ) -> Optional[dict]:
        """Report a post-trip issue within the 48-hour window."""
        booking = await self.get_booking(booking_id)
        if not booking:
            return None
        if booking.status not in (BookingStatus.COMPLETED, BookingStatus.CANCELLED):
            return None

        reference_time = booking.completed_at or booking.cancelled_at or booking.updated_at
        if reference_time and (datetime.utcnow() - reference_time).total_seconds() > 48 * 3600:
            return None

        dispute_id = self._generate_uuid()
        now = datetime.utcnow()
        await execute(
            """
            INSERT INTO disputes (id, booking_id, raised_by, issue_type, description, status, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (dispute_id, booking_id, raised_by, issue_type, description, "open", now)
        )

        await self.update_booking(
            booking_id,
            BookingUpdate(status=BookingStatus.IN_REVIEW)
        )

        return await fetch_one("SELECT * FROM disputes WHERE id = %s", (dispute_id,))

    def _row_to_booking(self, row: dict) -> BookingResponse:
        """Convert database row to BookingResponse."""
        return BookingResponse(
            id=row["id"],
            rider_id=row["rider_id"],
            driver_id=row["driver_id"],
            vehicle_id=row["vehicle_id"],
            item_category_id=row["item_category_id"],
            pickup_location_lat=row["pickup_location_lat"],
            pickup_location_lon=row["pickup_location_lon"],
            drop_off_location_lat=row["drop_off_location_lat"],
            drop_off_location_lon=row["drop_off_location_lon"],
            distance_km=row["distance_km"],
            base_fare=row["base_fare"],
            per_km_rate=row["per_km_rate"],
            waiting_charge=row["waiting_charge"],
            fare_estimate=row["fare_estimate"],
            status=BookingStatus(row["status"]),
            requested_at=row["requested_at"],
            accepted_at=row["accepted_at"],
            en_route_at=row["en_route_at"],
            completed_at=row["completed_at"],
            cancelled_at=row["cancelled_at"],
            cancellation_reason=row["cancellation_reason"],
            refund_amount=row["refund_amount"],
            trip_hash=row["trip_hash"],
            created_at=row["created_at"],
            updated_at=row["updated_at"]
        )

    def _generate_uuid(self) -> str:
        """Generate a UUID-like string."""
        import uuid
        return str(uuid.uuid4())


# Global instance
booking_service = BookingService()