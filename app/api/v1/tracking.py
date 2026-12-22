"""Tracking API routes: REST polling, location updates, and WebSocket stream."""
import asyncio
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, status

from app.api.deps import get_current_user
from app.database import fetch_one
from app.models.tracking import LocationUpdate, TrackingResponse, TripEvent
from app.services.auth_service import auth_service
from app.services.tracking_service import tracking_service


# REST endpoints under /api/v1/tracking
router = APIRouter(prefix="/tracking", tags=["Tracking"])

# Rider endpoint mounted at /api/v1/bookings/{booking_id}/tracking
bookings_tracking_router = APIRouter(prefix="/bookings", tags=["Tracking"])


async def _get_booking_or_404(booking_id: str) -> dict:
    booking = await fetch_one(
        "SELECT id, rider_id, driver_id, status FROM bookings WHERE id = %s",
        (booking_id,),
    )
    if not booking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found",
        )
    return booking


async def _authorize_booking(booking_id: str, user: dict) -> dict:
    """Allow the rider, the assigned driver, or an admin to read tracking data."""
    booking = await _get_booking_or_404(booking_id)
    if user["role"] in ("admin", "dept_admin"):
        return booking
    if booking["rider_id"] == user["id"]:
        return booking
    if booking["driver_id"]:
        driver = await fetch_one(
            "SELECT user_id FROM drivers WHERE id = %s",
            (booking["driver_id"],),
        )
        if driver and driver["user_id"] == user["id"]:
            return booking
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Insufficient permissions",
    )


@router.post("/location")
async def update_location(
    update: LocationUpdate,
    user: dict = Depends(get_current_user),
):
    """Driver sends a GPS location update for an active booking."""
    booking = await _authorize_booking(update.booking_id, user)
    if booking["status"] not in ("accepted", "en_route"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Tracking is not active for this booking",
        )

    success = await tracking_service.update_driver_location(update)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to update location",
        )

    await tracking_service.send_trip_event(
        TripEvent(
            event_type="location_update",
            booking_id=update.booking_id,
            data={
                "lat": str(update.latitude),
                "lon": str(update.longitude),
            },
        )
    )
    return {"success": True, "message": "Location updated"}


@router.get("/{booking_id}", response_model=TrackingResponse)
async def get_tracking(
    booking_id: str,
    user: dict = Depends(get_current_user),
):
    """Get the current driver location and ETA for a booking."""
    await _authorize_booking(booking_id, user)
    info = await tracking_service.get_tracking_info(booking_id)
    if not info:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tracking information not available",
        )
    return info


@bookings_tracking_router.get("/{booking_id}/tracking", response_model=TrackingResponse)
async def get_booking_tracking(
    booking_id: str,
    user: dict = Depends(get_current_user),
):
    """Live tracking snapshot for a booking (rider view)."""
    return await get_tracking(booking_id, user)


async def tracking_websocket(websocket: WebSocket, booking_id: str):
    """WebSocket stream that sends the driver location and ETA every 15 seconds."""
    token: Optional[str] = websocket.query_params.get("token")
    payload = auth_service.verify_token(token) if token else None
    if not payload or payload.get("type") != "access":
        await websocket.close(code=4401)
        return

    await websocket.accept()
    try:
        while True:
            info = await tracking_service.get_tracking_info(booking_id)
            if info:
                await websocket.send_json(info.model_dump(mode="json"))
            else:
                await websocket.send_json(
                    {"type": "error", "message": "Booking not found or not tracked"}
                )
            await asyncio.sleep(15)
    except WebSocketDisconnect:
        return
    except Exception:
        return
