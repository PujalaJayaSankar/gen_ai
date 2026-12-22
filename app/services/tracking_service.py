"""Tracking service for real-time location updates and ETA calculation."""
from typing import Optional, Dict, Any
from datetime import datetime
from decimal import Decimal

from app.database import db_manager, execute, fetch_one
from app.services.fare_service import fare_service
from app.services.notification_service import notification_service
from app.models.tracking import LocationUpdate, TrackingResponse, TripEvent
from app.models.booking import BookingStatus


class TrackingService:
    """Handles real-time tracking, ETA calculation, and location updates."""

    def __init__(self):
        self.update_interval_seconds = 15

    async def update_driver_location(self, update: LocationUpdate) -> bool:
        """Update driver location from tracking update."""
        # Get booking to find driver
        booking = await fetch_one(
            "SELECT driver_id FROM bookings WHERE id = %s AND status IN ('accepted', 'en_route')",
            (update.booking_id,)
        )

        if not booking or not booking["driver_id"]:
            return False

        driver_id = booking["driver_id"]

        # Update driver location
        from app.services.driver_service import driver_service
        await driver_service.update_location(driver_id, update.latitude, update.longitude)

        # Also update vehicle location if exists
        vehicle = await fetch_one("SELECT id FROM vehicles WHERE driver_id = %s", (driver_id,))
        if vehicle:
            await driver_service.update_vehicle_location(vehicle["id"], update.latitude, update.longitude)

        # Calculate and update ETA
        await self._update_eta(update.booking_id, driver_id)

        return True

    async def _update_eta(self, booking_id: str, driver_id: str) -> Optional[int]:
        """Calculate and update ETA for a booking."""
        # Get booking drop-off location
        booking = await fetch_one(
            "SELECT drop_off_location_lat, drop_off_location_lon FROM bookings WHERE id = %s",
            (booking_id,)
        )

        # Get driver current location
        driver = await fetch_one(
            "SELECT current_location_lat, current_location_lon FROM drivers WHERE id = %s",
            (driver_id,)
        )

        if not booking or not driver:
            return None

        if not driver["current_location_lat"] or not driver["current_location_lon"]:
            return None

        # Calculate ETA using Google Maps
        route = await fare_service.calculate_distance_and_eta(
            float(driver["current_location_lat"]),
            float(driver["current_location_lon"]),
            float(booking["drop_off_location_lat"]),
            float(booking["drop_off_location_lon"])
        )

        if route:
            eta_minutes = int(route["duration_minutes"])

            # Store ETA in cache (Valkey) for quick retrieval
            from app.utils.cache import cache
            cache.set(
                f"booking:eta:{booking_id}",
                str(eta_minutes),
                expire=300  # 5 minutes
            )

            return eta_minutes

        return None

    async def get_tracking_info(self, booking_id: str) -> Optional[TrackingResponse]:
        """Get current tracking info for a booking."""
        booking = await fetch_one(
            """
            SELECT b.*, d.id as driver_id, d.current_location_lat, d.current_location_lon
            FROM bookings b
            JOIN drivers d ON b.driver_id = d.id
            WHERE b.id = %s
            """,
            (booking_id,)
        )

        if not booking:
            return None

        # Get cached ETA
        from app.utils.cache import cache
        eta_cached = cache.get(f"booking:eta:{booking_id}")
        eta_minutes = int(eta_cached) if eta_cached else None

        return TrackingResponse(
            booking_id=booking["id"],
            driver_id=booking["driver_id"],
            driver_latitude=booking["current_location_lat"] or Decimal("0"),
            driver_longitude=booking["current_location_lon"] or Decimal("0"),
            eta_minutes=eta_minutes,
            status=booking["status"],
            last_update=datetime.utcnow()
        )

    async def start_tracking(self, booking_id: str) -> bool:
        """Start tracking for a booking (when driver accepts)."""
        # Initialize tracking session
        from app.utils.cache import cache
        cache.set(
            f"booking:tracking:{booking_id}",
            "active",
            expire=86400  # 24 hours
        )
        return True

    async def stop_tracking(self, booking_id: str) -> bool:
        """Stop tracking for a booking (when trip completes/cancels)."""
        from app.utils.cache import cache
        cache.delete(f"booking:tracking:{booking_id}")
        cache.delete(f"booking:eta:{booking_id}")
        return True

    async def send_trip_event(self, event: TripEvent) -> None:
        """Send trip event to relevant parties via FCM."""
        booking = await fetch_one("SELECT rider_id, driver_id FROM bookings WHERE id = %s", (event.booking_id,))
        if not booking:
            return

        # Send to rider
        await notification_service.send_trip_update(
            booking["rider_id"],
            event.booking_id,
            event.event_type,
            event.data
        )

        # Also send to driver for certain events
        driver_events = ["trip_cancelled"]
        if event.event_type in driver_events:
            driver = await fetch_one("SELECT user_id FROM drivers WHERE id = %s", (booking["driver_id"],))
            if driver:
                await notification_service.send_trip_update(
                    driver["user_id"],
                    event.booking_id,
                    event.event_type,
                    event.data
                )


# Global instance
tracking_service = TrackingService()