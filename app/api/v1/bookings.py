"""Bookings API routes for trip management."""
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from app.api.deps import get_current_user
from app.database import fetch_one
from app.services.booking_service import booking_service
from app.services.fare_service import fare_service
from app.services.tracking_service import tracking_service
from app.models.booking import (
    BookingCreate,
    BookingResponse,
    BookingListResponse,
    BookingStatus,
    FareEstimateRequest,
)
from app.models.rating import (
    RatingCreate,
    DisputeCreate,
)
from app.models.tracking import TripEvent


router = APIRouter(prefix="/bookings", tags=["Bookings"])


class CancelRequest(BaseModel):
    """Request body for cancelling a booking."""
    reason: str = Field(default="", max_length=50)


class RescheduleRequest(BaseModel):
    """Request body for rescheduling a booking."""
    pickup_lat: Decimal = Field(..., ge=-90, le=90)
    pickup_lon: Decimal = Field(..., ge=-180, le=180)
    drop_lat: Decimal = Field(..., ge=-90, le=90)
    drop_lon: Decimal = Field(..., ge=-180, le=180)


async def _get_booking_for_user(booking_id: str, user: dict) -> BookingResponse:
    """Return a booking if the user may access it (rider, assigned driver, admin)."""
    booking = await booking_service.get_booking(booking_id)
    if not booking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found",
        )
    if user["role"] in ("admin", "dept_admin"):
        return booking
    if booking.rider_id == user["id"]:
        return booking
    if booking.driver_id:
        driver = await fetch_one(
            "SELECT user_id FROM drivers WHERE id = %s",
            (booking.driver_id,),
        )
        if driver and driver["user_id"] == user["id"]:
            return booking
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Insufficient permissions",
    )


@router.post("", response_model=BookingResponse, status_code=status.HTTP_201_CREATED)
async def create_booking(
    request: FareEstimateRequest,
    user: dict = Depends(get_current_user),
):
    """Estimate the fare and create a new booking request for the current rider."""
    estimate = await fare_service.estimate_fare(request)
    if not estimate:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to estimate fare for this category and route",
        )

    booking_create = BookingCreate(
        item_category_id=request.item_category_id,
        pickup_location_lat=request.pickup_location_lat,
        pickup_location_lon=request.pickup_location_lon,
        drop_off_location_lat=request.drop_off_location_lat,
        drop_off_location_lon=request.drop_off_location_lon,
        distance_km=estimate.breakdown.distance_km,
        base_fare=estimate.breakdown.base_fare,
        per_km_rate=estimate.breakdown.per_km_rate,
        fare_estimate=estimate.fare_estimate,
    )

    booking = await booking_service.create_booking(user["id"], booking_create)
    if not booking:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to create booking",
        )

    if booking.driver_id:
        await tracking_service.send_trip_event(
            TripEvent(
                event_type="driver_assigned",
                booking_id=booking.id,
                data={"driver_id": booking.driver_id},
            )
        )
    return booking


@router.get("", response_model=BookingListResponse)
async def list_bookings(
    user: dict = Depends(get_current_user),
    status_filter: Optional[BookingStatus] = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
):
    """List bookings for the current rider."""
    return await booking_service.list_rider_bookings(
        rider_id=user["id"], page=page, limit=limit, status=status_filter
    )


@router.get("/{booking_id}", response_model=BookingResponse)
async def get_booking(
    booking_id: str,
    user: dict = Depends(get_current_user),
):
    """Get booking details."""
    return await _get_booking_for_user(booking_id, user)


@router.post("/{booking_id}/cancel", response_model=BookingResponse)
async def cancel_booking(
    booking_id: str,
    request: CancelRequest,
    user: dict = Depends(get_current_user),
):
    """Cancel a booking within the 5-minute cancellation window."""
    result = await booking_service.cancel_booking(booking_id, user["id"], request.reason)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot cancel booking",
        )
    return result


@router.post("/{booking_id}/reschedule", response_model=BookingResponse)
async def reschedule_booking(
    booking_id: str,
    request: RescheduleRequest,
    user: dict = Depends(get_current_user),
):
    """Reschedule a booking (up to 2 hours before pickup)."""
    result = await booking_service.reschedule_booking(
        booking_id,
        user["id"],
        request.pickup_lat,
        request.pickup_lon,
        request.drop_lat,
        request.drop_lon,
    )
    if not result:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot reschedule booking",
        )
    return result


@router.post("/{booking_id}/rate-driver")
async def rate_driver(
    booking_id: str,
    request: RatingCreate,
    user: dict = Depends(get_current_user),
):
    """Rate the driver after a completed trip."""
    result = await booking_service.rate_driver(
        booking_id, user["id"], request.rating, request.review
    )
    if not result:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot rate this booking",
        )
    return {
        "success": True,
        "rating": {
            "id": result["id"],
            "booking_id": result["booking_id"],
            "driver_id": result["driver_id"],
            "rating": result["rating"],
            "review": result["review"],
            "created_at": result["created_at"],
        },
    }


@router.post("/{booking_id}/report-issue")
async def report_issue(
    booking_id: str,
    request: DisputeCreate,
    user: dict = Depends(get_current_user),
):
    """Report a post-trip issue within 48 hours of trip end."""
    result = await booking_service.report_issue(
        booking_id, user["id"], request.issue_type, request.description
    )
    if not result:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot report an issue for this booking",
        )
    return {
        "success": True,
        "dispute": {
            "id": result["id"],
            "booking_id": result["booking_id"],
            "issue_type": result["issue_type"],
            "description": result["description"],
            "status": result["status"],
            "created_at": result["created_at"],
        },
    }
