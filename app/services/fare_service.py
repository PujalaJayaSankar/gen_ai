"""Fare estimation service using Google Maps Distance Matrix."""
import os
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Optional, Dict, Any

import googlemaps

from app.config import settings
from app.database import db_manager, fetch_one
from app.services.category_service import category_service
from app.models.booking import FareEstimateRequest, FareEstimateResponse, FareBreakdown
from app.models.category import VehicleType


class FareService:
    """Handles fare estimation with Google Maps integration."""

    def __init__(self):
        self.gmaps = None
        if settings.GOOGLE_MAPS_API_KEY:
            self.gmaps = googlemaps.Client(key=settings.GOOGLE_MAPS_API_KEY)
        self.estimate_validity_minutes = 5
        self.waiting_charge_per_min = Decimal("0.50")

    async def calculate_distance_and_eta(
        self,
        origin_lat: float,
        origin_lon: float,
        dest_lat: float,
        dest_lon: float
    ) -> Optional[Dict[str, Any]]:
        """Calculate distance and ETA using Google Maps Distance Matrix."""
        if not self.gmaps:
            # Fallback: Haversine formula for straight-line distance
            return self._haversine_distance(origin_lat, origin_lon, dest_lat, dest_lon)

        try:
            result = self.gmaps.distance_matrix(
                origins=[f"{origin_lat}, {origin_lon}"],
                destinations=[f"{dest_lat}, {dest_lon}"],
                mode="driving",
                departure_time=datetime.now()
            )

            if result["rows"][0]["elements"][0]["status"] == "OK":
                element = result["rows"][0]["elements"][0]
                distance_m = element["distance"]["value"]
                distance_km = round(distance_m / 1000, 2)
                duration_sec = element["duration"]["value"]
                duration_min = round(duration_sec / 60, 1)

                return {
                    "distance_km": distance_km,
                    "distance_value": distance_m,
                    "duration_minutes": duration_min,
                    "duration_value": duration_sec
                }
        except Exception as e:
            print(f"Google Maps API error: {e}")

        # Fallback
        return self._haversine_distance(origin_lat, origin_lon, dest_lat, dest_lon)

    def _haversine_distance(
        self,
        lat1: float, lon1: float,
        lat2: float, lon2: float
    ) -> Dict[str, Any]:
        """Calculate straight-line distance using Haversine formula."""
        import math

        R = 6371  # Earth radius in km
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        a = (
            math.sin(dlat / 2) ** 2 +
            math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
            math.sin(dlon / 2) ** 2
        )
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        distance_km = round(R * c, 2)

        # Rough estimate: 30 km/h average speed in city
        duration_min = round((distance_km / 30) * 60, 1)

        return {
            "distance_km": distance_km,
            "distance_value": distance_km * 1000,
            "duration_minutes": duration_min,
            "duration_value": duration_min * 60
        }

    async def estimate_fare(self, request: FareEstimateRequest) -> Optional[FareEstimateResponse]:
        """Estimate fare for a booking request."""
        # Get category fare rates
        category = await category_service.get_category(request.item_category_id)
        if not category or not category.is_active:
            return None

        # Calculate distance and ETA
        route = await self.calculate_distance_and_eta(
            float(request.pickup_location_lat),
            float(request.pickup_location_lon),
            float(request.drop_off_location_lat),
            float(request.drop_off_location_lon)
        )

        if not route:
            return None

        distance_km = Decimal(str(route["distance_km"]))
        base_fare = category.base_fare
        per_km_rate = category.per_km_rate
        distance_cost = per_km_rate * distance_km
        total_fare = base_fare + distance_cost

        # Create breakdown
        breakdown = FareBreakdown(
            base_fare=base_fare,
            distance_km=distance_km,
            per_km_rate=per_km_rate,
            distance_cost=distance_cost,
            waiting_charge=Decimal("0.00"),
            total=total_fare
        )

        valid_until = datetime.utcnow() + timedelta(minutes=self.estimate_validity_minutes)

        return FareEstimateResponse(
            fare_estimate=total_fare,
            breakdown=breakdown,
            valid_until=valid_until,
            expires_in_minutes=self.estimate_validity_minutes,
            vehicle_recommendation=category.vehicle_type.value,
            item_category=category.name
        )

    async def calculate_fare_from_distance(
        self,
        category_id: str,
        distance_km: Decimal
    ) -> Optional[Dict[str, Any]]:
        """Calculate fare given category and distance (for booking creation)."""
        category = await category_service.get_category(category_id)
        if not category or not category.is_active:
            return None

        base_fare = category.base_fare
        per_km_rate = category.per_km_rate
        distance_cost = per_km_rate * distance_km
        total_fare = base_fare + distance_cost

        return {
            "base_fare": base_fare,
            "per_km_rate": per_km_rate,
            "distance_km": distance_km,
            "distance_cost": distance_cost,
            "fare_estimate": total_fare,
            "vehicle_recommendation": category.vehicle_type.value,
            "item_category": category.name
        }

    async def get_waiting_charge_per_min(self) -> Decimal:
        """Read the waiting charge from app_settings, with a fallback default."""
        row = await fetch_one(
            "SELECT setting_value FROM app_settings WHERE setting_key = 'waiting_charge_per_min'"
        )
        if row and row.get("setting_value"):
            try:
                return Decimal(str(row["setting_value"]))
            except Exception:
                pass
        return self.waiting_charge_per_min

    async def estimate_split_fare(
        self,
        request: FareEstimateRequest,
        riders: int
    ) -> Optional[Dict[str, Any]]:
        """Calculate total fare and equal split share for multiple riders."""
        if riders < 2:
            return None
        estimate = await self.estimate_fare(request)
        if not estimate:
            return None
        total = estimate.fare_estimate
        per_rider = (total / Decimal(riders)).quantize(Decimal("0.01"))
        return {
            "total_fare": total,
            "riders": riders,
            "per_rider": per_rider,
            "breakdown": estimate.breakdown,
            "valid_until": estimate.valid_until,
            "expires_in_minutes": estimate.expires_in_minutes,
        }

    async def recalculate_fare_with_waiting(
        self,
        booking_id: str,
        waiting_minutes: int
    ) -> Optional[Decimal]:
        """Recalculate fare including waiting charges."""
        from app.database import fetch_one

        booking = await fetch_one(
            "SELECT base_fare, per_km_rate, distance_km FROM bookings WHERE id = %s",
            (booking_id,)
        )

        if not booking:
            return None

        waiting_charge_per_min = await self.get_waiting_charge_per_min()
        waiting_charge = waiting_charge_per_min * Decimal(str(waiting_minutes))
        total = booking["base_fare"] + (booking["per_km_rate"] * booking["distance_km"]) + waiting_charge

        # Update booking with waiting charge
        from app.database import execute
        await execute(
            "UPDATE bookings SET waiting_charge = %s, fare_estimate = %s WHERE id = %s",
            (waiting_charge, total, booking_id)
        )

        return total


# Global instance
fare_service = FareService()