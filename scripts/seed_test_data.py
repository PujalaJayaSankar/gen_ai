"""Seed test data for the pilot (TRD section 7.6).

Creates:
  - the 4 default categories (if missing)
  - 1 admin, 6 riders, 6 drivers (3 per vehicle type)
  - 1 vehicle per driver
  - 2 sample bookings with calculated fares

Run from the gen_ai folder:
    .venv/Scripts/python -m scripts.seed_test_data
"""
import asyncio
from datetime import datetime
from decimal import Decimal
import uuid

from app.database import init_db, close_db, execute, fetch_one
from app.services.category_service import category_service
from app.services.fare_service import fare_service
from app.models.category import VehicleType


CATEGORIES = [
    ("cat-furniture", "furniture", "3-wheeler"),
    ("cat-general", "general", "3-wheeler"),
    ("cat-appliance", "appliance", "4-wheeler"),
    ("cat-bulk", "bulk", "4-wheeler"),
]


def new_id() -> str:
    return str(uuid.uuid4())


async def seed_user(phone: str, name: str, role: str) -> str:
    row = await fetch_one("SELECT id FROM users WHERE phone = %s", (phone,))
    if row:
        return row["id"]
    user_id = new_id()
    await execute(
        "INSERT INTO users (id, phone, full_name, role, is_active, is_verified, created_at) "
        "VALUES (%s, %s, %s, %s, TRUE, TRUE, %s)",
        (user_id, phone, name, role, datetime.utcnow()),
    )
    return user_id


async def seed_driver(user_id: str, index: int, vehicle_type: str) -> str:
    row = await fetch_one("SELECT id FROM drivers WHERE user_id = %s", (user_id,))
    if row:
        return row["id"]

    driver_id = new_id()
    await execute(
        "INSERT INTO drivers (id, user_id, license_number, vehicle_number, vehicle_type, "
        "capacity_kg, rating, is_online, current_location_lat, current_location_lon, "
        "background_check_status, vehicle_inspection_status, created_at, updated_at) "
        "VALUES (%s, %s, %s, %s, %s, %s, 4.50, TRUE, 28.6139, 77.2090, 'verified', 'passed', %s, %s)",
        (
            driver_id, user_id, f"DL-TEST-{index:04d}", f"DL01T{index:04d}",
            vehicle_type, Decimal("500.00"), datetime.utcnow(), datetime.utcnow(),
        ),
    )
    await execute(
        "INSERT INTO vehicles (id, driver_id, vehicle_type, capacity_kg, fuel_type, status, created_at) "
        "VALUES (%s, %s, %s, %s, 'petrol', 'available', %s)",
        (new_id(), driver_id, vehicle_type, Decimal("500.00"), datetime.utcnow()),
    )
    return driver_id


async def seed_booking(rider_id: str, category_id: str) -> str:
    request = {
        "item_category_id": category_id,
        "pickup_location_lat": Decimal("28.613900"),
        "pickup_location_lon": Decimal("77.209000"),
        "drop_off_location_lat": Decimal("28.704100"),
        "drop_off_location_lon": Decimal("77.102500"),
    }
    from app.models.booking import FareEstimateRequest

    estimate = await fare_service.estimate_fare(FareEstimateRequest(**request))
    booking_id = new_id()
    now = datetime.utcnow()
    await execute(
        """
        INSERT INTO bookings (
            id, rider_id, item_category_id,
            pickup_location_lat, pickup_location_lon,
            drop_off_location_lat, drop_off_location_lon,
            distance_km, base_fare, per_km_rate, waiting_charge, fare_estimate,
            status, requested_at, created_at, updated_at
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 0.00, %s, 'requested', %s, %s, %s)
        """,
        (
            booking_id, rider_id, category_id,
            request["pickup_location_lat"], request["pickup_location_lon"],
            request["drop_off_location_lat"], request["drop_off_location_lon"],
            estimate.breakdown.distance_km, estimate.breakdown.base_fare,
            estimate.breakdown.per_km_rate, estimate.fare_estimate,
            now, now, now,
        ),
    )
    return booking_id


async def main() -> None:
    await init_db()
    try:
        await category_service.seed_default_categories()
        admin_id = await seed_user("+910000000001", "Test Admin", "admin")
        print(f"Admin user: {admin_id} (phone +910000000001, login with OTP)")

        # 6 drivers: 3 three-wheelers, 3 four-wheelers
        drivers = []
        driver_types = ["3-wheeler"] * 3 + ["4-wheeler"] * 3
        for i, vtype in enumerate(driver_types, start=1):
            uid = await seed_user(f"+9100000001{i:02d}", f"Test Driver {i}", "driver")
            did = await seed_driver(uid, i, vtype)
            drivers.append(did)

        riders = []
        for i in range(1, 7):
            uid = await seed_user(f"+9100000002{i:02d}", f"Test Rider {i}", "rider")
            riders.append(uid)

        booking1 = await seed_booking(riders[0], "cat-furniture")
        booking2 = await seed_booking(riders[1], "cat-appliance")

        print(f"Drivers created: {len(drivers)}")
        print(f"Riders created: {len(riders)}")
        print(f"Sample bookings: {booking1}, {booking2}")
        print("Seed complete.")
    finally:
        await close_db()


if __name__ == "__main__":
    import sys
    from app.config import settings

    if sys.platform == "win32" and settings.DATABASE_SSL:
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
