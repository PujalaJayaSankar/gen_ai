"""Drivers API routes (TRD section 3.3.3: /api/v1/driver/...)."""
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from app.api.deps import get_current_driver, get_current_user
from app.database import fetch_one
from app.services.booking_service import booking_service
from app.services.driver_service import driver_service
from app.models.booking import BookingResponse
from app.models.driver import (
    DriverCreate,
    DriverRegister,
    DriverResponse,
    DriverStatusUpdate,
    DriverAvailability,
    VehicleType,
)
from app.models.vehicle import VehicleCreate, VehicleResponse


router = APIRouter(prefix="/driver", tags=["Drivers"])


class DriverLocationRequest(BaseModel):
    """Driver GPS location update."""
    latitude: Decimal = Field(..., ge=-90, le=90)
    longitude: Decimal = Field(..., ge=-180, le=180)


@router.post("/register", response_model=DriverResponse, status_code=status.HTTP_201_CREATED)
async def register_driver(
    request: DriverRegister,
    user: dict = Depends(get_current_user),
):
    """Register the current user as a driver."""
    driver_create = DriverCreate(
        user_id=user["id"],
        license_number=request.license_number,
        vehicle_number=request.vehicle_number,
        vehicle_type=request.vehicle_type,
        capacity_kg=request.capacity_kg,
    )
    result = await driver_service.register_driver(user["id"], driver_create)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to register driver",
        )
    return result


@router.get("/me", response_model=DriverResponse)
async def get_my_driver_profile(
    driver: dict = Depends(get_current_driver),
):
    """Get the current driver profile."""
    result = await driver_service.get_driver(driver["id"])
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Driver not found",
        )
    return result


@router.get("/available", response_model=dict)
async def check_availability(
    driver: dict = Depends(get_current_driver),
):
    """Check the current driver's availability."""
    row = await fetch_one(
        "SELECT id, license_number, vehicle_type, is_online, "
        "current_location_lat, current_location_lon FROM drivers WHERE id = %s",
        (driver["id"],),
    )
    active_trip = await fetch_one(
        "SELECT id FROM bookings WHERE driver_id = %s AND status IN ('accepted', 'en_route') LIMIT 1",
        (driver["id"],),
    )
    return {
        "id": row["id"],
        "is_online": bool(row["is_online"]),
        "has_active_trip": bool(active_trip),
        "available": bool(row["is_online"]) and not active_trip,
        "vehicle_type": row["vehicle_type"],
        "current_location_lat": row["current_location_lat"],
        "current_location_lon": row["current_location_lon"],
    }


@router.post("/status", response_model=DriverResponse)
async def update_status(
    update: DriverStatusUpdate,
    driver: dict = Depends(get_current_driver),
):
    """Toggle the current driver's online/offline status."""
    result = await driver_service.set_online_status(driver["id"], update.is_online)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Driver not found",
        )
    return result


@router.post("/location")
async def update_my_location(
    request: DriverLocationRequest,
    driver: dict = Depends(get_current_driver),
):
    """Update the current driver's GPS location."""
    success = await driver_service.update_location(
        driver["id"], request.latitude, request.longitude
    )
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Driver not found",
        )
    return {"success": True, "message": "Location updated successfully"}


async def _get_driver_booking(booking_id: str, driver_id: str) -> BookingResponse:
    booking = await booking_service.get_booking(booking_id)
    if not booking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found",
        )
    if booking.driver_id != driver_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions",
        )
    return booking


@router.get("/trips", response_model=list[BookingResponse])
async def list_trips(
    driver: dict = Depends(get_current_driver),
    active_only: bool = Query(default=True, description="Only active trips"),
):
    """List bookings assigned to the current driver."""
    return await booking_service.list_driver_bookings(driver["id"], active_only)


@router.get("/trips/{booking_id}", response_model=BookingResponse)
async def get_trip(
    booking_id: str,
    driver: dict = Depends(get_current_driver),
):
    """Get details of a trip assigned to the current driver."""
    return await _get_driver_booking(booking_id, driver["id"])


@router.post("/trips/{booking_id}/accept", response_model=BookingResponse)
async def accept_trip(
    booking_id: str,
    driver: dict = Depends(get_current_driver),
):
    """Accept an assigned booking request."""
    result = await booking_service.driver_accept_booking(booking_id, driver["id"])
    if not result:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot accept booking",
        )
    return result


@router.post("/trips/{booking_id}/reject", response_model=BookingResponse)
async def reject_trip(
    booking_id: str,
    driver: dict = Depends(get_current_driver),
):
    """Reject an assigned booking request."""
    result = await booking_service.driver_reject_booking(booking_id, driver["id"])
    if not result:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot reject booking",
        )
    return result


@router.post("/trips/{booking_id}/en-route", response_model=BookingResponse)
async def mark_en_route(
    booking_id: str,
    driver: dict = Depends(get_current_driver),
):
    """Mark an accepted trip as en route."""
    result = await booking_service.driver_start_trip(booking_id, driver["id"])
    if not result:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot mark trip as en route",
        )
    return result


@router.post("/trips/{booking_id}/complete", response_model=BookingResponse)
async def complete_trip(
    booking_id: str,
    driver: dict = Depends(get_current_driver),
):
    """Complete an en-route trip."""
    result = await booking_service.driver_complete_trip(booking_id, driver["id"])
    if not result:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot complete trip",
        )
    return result


@router.get("/earnings")
async def get_earnings(
    driver: dict = Depends(get_current_driver),
    start_date: Optional[str] = Query(default=None, description="ISO date/time"),
):
    """Get the driver's earnings summary."""
    from datetime import datetime

    parsed_date = None
    if start_date:
        try:
            parsed_date = datetime.fromisoformat(start_date)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid start_date format",
            )
    return await driver_service.get_driver_earnings(driver["id"], parsed_date)


@router.get("/ratings")
async def get_ratings(
    driver: dict = Depends(get_current_driver),
    limit: int = Query(default=20, ge=1, le=100),
):
    """Get the current driver's ratings."""
    return await driver_service.get_driver_ratings(driver["id"], limit)


@router.post("/vehicle", response_model=VehicleResponse, status_code=status.HTTP_201_CREATED)
async def create_vehicle(
    vehicle: VehicleCreate,
    driver: dict = Depends(get_current_driver),
):
    """Create a vehicle for the current driver."""
    vehicle = vehicle.model_copy(update={"driver_id": driver["id"]})
    result = await driver_service.create_vehicle(vehicle)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to create vehicle",
        )
    return result


@router.get("/vehicle", response_model=VehicleResponse)
async def get_my_vehicle(
    driver: dict = Depends(get_current_driver),
):
    """Get the current driver's vehicle."""
    result = await driver_service.get_driver_vehicle(driver["id"])
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vehicle not found",
        )
    return result
