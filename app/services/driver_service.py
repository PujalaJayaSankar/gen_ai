"""Driver service for managing drivers and matching."""
from typing import Optional, List
from datetime import datetime
from decimal import Decimal

from app.database import db_manager, execute, fetch_one, fetch_all
from app.models.driver import DriverCreate, DriverUpdate, DriverResponse, DriverAvailability, VehicleType
from app.models.vehicle import VehicleCreate, VehicleResponse, VehicleStatus


class DriverService:
    """Handles driver onboarding, status management, and matching."""

    def __init__(self):
        pass

    async def create_driver(self, driver: DriverCreate) -> Optional[DriverResponse]:
        """Create a new driver profile."""
        driver_id = self._generate_uuid()

        await execute(
            """
            INSERT INTO drivers (
                id, user_id, license_number, vehicle_number,
                vehicle_type, capacity_kg, rating, is_online,
                background_check_status, vehicle_inspection_status,
                created_at, updated_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                driver_id,
                driver.user_id,
                driver.license_number,
                driver.vehicle_number,
                driver.vehicle_type.value,
                driver.capacity_kg,
                Decimal("0.00"),
                False,
                driver.background_check_status.value,
                driver.vehicle_inspection_status.value,
                datetime.utcnow(),
                datetime.utcnow()
            )
        )

        return await self.get_driver(driver_id)

    async def register_driver(self, user_id: str, driver: "DriverCreate") -> Optional[DriverResponse]:
        """Create a driver profile for a user and set the user role to driver."""
        existing = await fetch_one("SELECT id FROM drivers WHERE user_id = %s", (user_id,))
        if existing:
            return await self.get_driver(existing["id"])

        driver = driver.model_copy(update={"user_id": user_id})
        created = await self.create_driver(driver)
        if created:
            await execute(
                "UPDATE users SET role = 'driver' WHERE id = %s",
                (user_id,)
            )
        return created

    async def get_driver(self, driver_id: str) -> Optional[DriverResponse]:
        """Get driver by ID."""
        row = await fetch_one("SELECT * FROM drivers WHERE id = %s", (driver_id,))
        if not row:
            return None
        return self._row_to_driver(row)

    async def get_driver_by_user(self, user_id: str) -> Optional[DriverResponse]:
        """Get driver by user ID."""
        row = await fetch_one("SELECT * FROM drivers WHERE user_id = %s", (user_id,))
        if not row:
            return None
        return self._row_to_driver(row)

    async def update_driver(self, driver_id: str, update: DriverUpdate) -> Optional[DriverResponse]:
        """Update driver details."""
        updates = []
        params = []

        if update.license_number is not None:
            updates.append("license_number = %s")
            params.append(update.license_number)
        if update.vehicle_number is not None:
            updates.append("vehicle_number = %s")
            params.append(update.vehicle_number)
        if update.vehicle_type is not None:
            updates.append("vehicle_type = %s")
            params.append(update.vehicle_type.value)
        if update.capacity_kg is not None:
            updates.append("capacity_kg = %s")
            params.append(update.capacity_kg)
        if update.rating is not None:
            updates.append("rating = %s")
            params.append(update.rating)
        if update.is_online is not None:
            updates.append("is_online = %s")
            params.append(update.is_online)
            updates.append("last_seen_at = %s")
            params.append(datetime.utcnow())
        if update.background_check_status is not None:
            updates.append("background_check_status = %s")
            params.append(update.background_check_status.value)
        if update.vehicle_inspection_status is not None:
            updates.append("vehicle_inspection_status = %s")
            params.append(update.vehicle_inspection_status.value)

        if not updates:
            return await self.get_driver(driver_id)

        updates.append("updated_at = %s")
        params.append(datetime.utcnow())
        params.append(driver_id)

        query = f"UPDATE drivers SET {', '.join(updates)} WHERE id = %s"
        await execute(query, tuple(params))
        return await self.get_driver(driver_id)

    async def set_online_status(self, driver_id: str, is_online: bool) -> Optional[DriverResponse]:
        """Toggle driver online/offline status."""
        updates = ["is_online = %s", "last_seen_at = %s", "updated_at = %s"]
        params = (is_online, datetime.utcnow(), datetime.utcnow(), driver_id)

        await execute(
            f"UPDATE drivers SET {', '.join(updates)} WHERE id = %s",
            params
        )
        return await self.get_driver(driver_id)

    async def update_location(
        self,
        driver_id: str,
        latitude: Decimal,
        longitude: Decimal
    ) -> bool:
        """Update driver's current location."""
        result = await execute(
            """
            UPDATE drivers
            SET current_location_lat = %s, current_location_lon = %s, last_seen_at = %s, updated_at = %s
            WHERE id = %s
            """,
            (latitude, longitude, datetime.utcnow(), datetime.utcnow(), driver_id)
        )
        return result > 0

    async def find_nearest_driver(
        self,
        pickup_lat: float,
        pickup_lon: float,
        vehicle_type: VehicleType,
        radius_km: float = 5.0
    ) -> Optional[dict]:
        """Find nearest available driver using MySQL spatial query (Haversine)."""
        # MySQL Haversine formula for distance
        query = """
            SELECT
                id, license_number, vehicle_type,
                current_location_lat, current_location_lon,
                (6371 * acos(
                    cos(radians(%s)) * cos(radians(current_location_lat)) *
                    cos(radians(current_location_lon) - radians(%s)) +
                    sin(radians(%s)) * sin(radians(current_location_lat))
                )) AS distance_km
            FROM drivers
            WHERE is_online = TRUE
              AND vehicle_type = %s
              AND current_location_lat IS NOT NULL
              AND current_location_lon IS NOT NULL
              AND background_check_status = 'verified'
              AND vehicle_inspection_status = 'passed'
            HAVING distance_km < %s
            ORDER BY distance_km
            LIMIT 1
        """

        row = await fetch_one(query, (pickup_lat, pickup_lon, pickup_lat, vehicle_type.value, radius_km))
        return row

    async def find_nearby_drivers(
        self,
        pickup_lat: float,
        pickup_lon: float,
        vehicle_type: VehicleType,
        radius_km: float = 10.0,
        limit: int = 10
    ) -> List[DriverAvailability]:
        """Find multiple nearby available drivers."""
        query = """
            SELECT
                id, license_number, vehicle_type,
                current_location_lat, current_location_lon,
                (6371 * acos(
                    cos(radians(%s)) * cos(radians(current_location_lat)) *
                    cos(radians(current_location_lon) - radians(%s)) +
                    sin(radians(%s)) * sin(radians(current_location_lat))
                )) AS distance_km
            FROM drivers
            WHERE is_online = TRUE
              AND vehicle_type = %s
              AND current_location_lat IS NOT NULL
              AND current_location_lon IS NOT NULL
              AND background_check_status = 'verified'
              AND vehicle_inspection_status = 'passed'
            HAVING distance_km < %s
            ORDER BY distance_km
            LIMIT %s
        """

        rows = await fetch_all(query, (pickup_lat, pickup_lon, pickup_lat, vehicle_type.value, radius_km, limit))
        return [
            DriverAvailability(
                id=row["id"],
                license_number=row["license_number"],
                vehicle_type=VehicleType(row["vehicle_type"]),
                current_location_lat=row["current_location_lat"],
                current_location_lon=row["current_location_lon"],
                distance_km=row["distance_km"]
            )
            for row in rows
        ]

    async def get_driver_earnings(self, driver_id: str, start_date: Optional[datetime] = None) -> dict:
        """Get driver earnings summary."""
        query = """
            SELECT
                COUNT(b.id) as total_trips,
                COALESCE(SUM(b.fare_estimate), 0) as total_earnings,
                COALESCE(AVG(r.rating), 0) as avg_rating
            FROM bookings b
            LEFT JOIN ratings r ON r.booking_id = b.id
            WHERE b.driver_id = %s AND b.status = 'completed'
        """
        params = [driver_id]

        if start_date:
            query += " AND b.completed_at >= %s"
            params.append(start_date)

        row = await fetch_one(query, tuple(params))
        return {
            "total_trips": row["total_trips"] or 0,
            "total_earnings": float(row["total_earnings"] or 0),
            "avg_rating": float(row["avg_rating"] or 0)
        }

    async def create_vehicle(self, vehicle: VehicleCreate) -> Optional[VehicleResponse]:
        """Create a vehicle for a driver."""
        vehicle_id = self._generate_uuid()

        await execute(
            """
            INSERT INTO vehicles (
                id, driver_id, vehicle_type, capacity_kg, fuel_type, status, created_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                vehicle_id,
                vehicle.driver_id,
                vehicle.vehicle_type.value,
                vehicle.capacity_kg,
                vehicle.fuel_type.value,
                vehicle.status.value,
                datetime.utcnow()
            )
        )

        return await self.get_vehicle(vehicle_id)

    async def get_driver_ratings(self, driver_id: str, limit: int = 20) -> dict:
        """Get recent ratings and the average for a driver."""
        rows = await fetch_all(
            """
            SELECT booking_id, rating, review, created_at
            FROM ratings WHERE driver_id = %s
            ORDER BY created_at DESC LIMIT %s
            """,
            (driver_id, limit)
        )
        avg_row = await fetch_one(
            "SELECT AVG(rating) AS avg_rating, COUNT(*) AS total FROM ratings WHERE driver_id = %s",
            (driver_id,)
        )
        return {
            "driver_id": driver_id,
            "average_rating": round(float(avg_row["avg_rating"] or 0), 2) if avg_row else 0.0,
            "total_ratings": int(avg_row["total"] or 0) if avg_row else 0,
            "ratings": rows,
        }

    async def get_vehicle(self, vehicle_id: str) -> Optional[VehicleResponse]:
        """Get vehicle by ID."""
        row = await fetch_one("SELECT * FROM vehicles WHERE id = %s", (vehicle_id,))
        if not row:
            return None
        return self._row_to_vehicle(row)

    async def get_driver_vehicle(self, driver_id: str) -> Optional[VehicleResponse]:
        """Get vehicle for a driver."""
        row = await fetch_one("SELECT * FROM vehicles WHERE driver_id = %s", (driver_id,))
        if not row:
            return None
        return self._row_to_vehicle(row)

    async def update_vehicle_location(
        self,
        vehicle_id: str,
        latitude: Decimal,
        longitude: Decimal
    ) -> bool:
        """Update vehicle's current location."""
        result = await execute(
            """
            UPDATE vehicles
            SET current_location_lat = %s, current_location_lon = %s, last_location_update = %s
            WHERE id = %s
            """,
            (latitude, longitude, datetime.utcnow(), vehicle_id)
        )
        return result > 0

    def _row_to_driver(self, row: dict) -> DriverResponse:
        """Convert database row to DriverResponse."""
        return DriverResponse(
            id=row["id"],
            user_id=row["user_id"],
            license_number=row["license_number"],
            vehicle_number=row["vehicle_number"],
            vehicle_type=VehicleType(row["vehicle_type"]),
            capacity_kg=row["capacity_kg"],
            rating=row["rating"],
            is_online=row["is_online"],
            last_seen_at=row["last_seen_at"],
            background_check_status=row["background_check_status"],
            vehicle_inspection_status=row["vehicle_inspection_status"],
            created_at=row["created_at"],
            updated_at=row["updated_at"]
        )

    def _row_to_vehicle(self, row: dict) -> VehicleResponse:
        """Convert database row to VehicleResponse."""
        from app.models.vehicle import VehicleType, FuelType, VehicleStatus
        return VehicleResponse(
            id=row["id"],
            driver_id=row["driver_id"],
            vehicle_type=VehicleType(row["vehicle_type"]),
            capacity_kg=row["capacity_kg"],
            fuel_type=FuelType(row["fuel_type"]),
            status=VehicleStatus(row["status"]),
            current_location_lat=row["current_location_lat"],
            current_location_lon=row["current_location_lon"],
            last_location_update=row["last_location_update"],
            created_at=row["created_at"]
        )

    def _generate_uuid(self) -> str:
        """Generate a UUID-like string."""
        import uuid
        return str(uuid.uuid4())


# Global instance
driver_service = DriverService()