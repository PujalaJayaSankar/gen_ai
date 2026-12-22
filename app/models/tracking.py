"""Tracking-related Pydantic models."""
from typing import Optional, Literal
from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, Field, ConfigDict


class LocationUpdate(BaseModel):
    """Driver location update payload."""
    booking_id: str = Field(..., description="Booking ID")
    latitude: Decimal = Field(..., decimal_places=6, ge=-90, le=90)
    longitude: Decimal = Field(..., decimal_places=6, ge=-180, le=180)
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    speed_kmh: Optional[float] = Field(default=None, ge=0, description="Speed in km/h")
    heading: Optional[float] = Field(default=None, ge=0, le=360, description="Heading in degrees")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "booking_id": "550e8400-e29b-41d4-a716-446655440002",
            "latitude": "28.6139",
            "longitude": "77.2090",
            "timestamp": "2026-12-18T10:30:00Z",
            "speed_kmh": 25.5,
            "heading": 45.0
        }
    })


class TrackingResponse(BaseModel):
    """Real-time tracking response."""
    booking_id: str
    driver_id: str
    driver_latitude: Decimal = Field(..., decimal_places=6)
    driver_longitude: Decimal = Field(..., decimal_places=6)
    driver_speed_kmh: Optional[float] = None
    driver_heading: Optional[float] = None
    eta_minutes: Optional[int] = Field(default=None, ge=0, description="Estimated time of arrival in minutes")
    distance_remaining_km: Optional[Decimal] = Field(default=None, decimal_places=2)
    status: Literal["requested", "accepted", "en_route", "arrived", "completed", "cancelled"]
    last_update: datetime

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "booking_id": "550e8400-e29b-41d4-a716-446655440002",
            "driver_id": "550e8400-e29b-41d4-a716-446655440003",
            "driver_latitude": "28.6139",
            "driver_longitude": "77.2090",
            "driver_speed_kmh": 25.5,
            "driver_heading": 45.0,
            "eta_minutes": 15,
            "distance_remaining_km": "5.2",
            "status": "en_route",
            "last_update": "2026-12-18T10:30:00Z"
        }
    })


class ETACalculation(BaseModel):
    """ETA calculation request/response."""
    origin_lat: Decimal = Field(..., decimal_places=6, ge=-90, le=90)
    origin_lon: Decimal = Field(..., decimal_places=6, ge=-180, le=180)
    destination_lat: Decimal = Field(..., decimal_places=6, ge=-90, le=90)
    destination_lon: Decimal = Field(..., decimal_places=6, ge=-180, le=180)
    distance_km: Optional[Decimal] = Field(default=None, decimal_places=2)
    duration_minutes: Optional[int] = Field(default=None, ge=0)
    traffic_conditions: Optional[str] = None

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "origin_lat": "28.6139",
            "origin_lon": "77.2090",
            "destination_lat": "28.7041",
            "destination_lon": "77.1025",
            "distance_km": "15.50",
            "duration_minutes": 35,
            "traffic_conditions": "moderate"
        }
    })


class TripEvent(BaseModel):
    """Trip status event for WebSocket/SSE."""
    event_type: Literal[
        "booking_created",
        "driver_assigned",
        "driver_accepted",
        "driver_en_route",
        "driver_arrived",
        "trip_started",
        "trip_completed",
        "trip_cancelled",
        "location_update",
        "eta_update"
    ]
    booking_id: str
    data: dict
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "event_type": "driver_accepted",
            "booking_id": "550e8400-e29b-41d4-a716-446655440002",
            "data": {
                "driver_id": "550e8400-e29b-41d4-a716-446655440003",
                "driver_name": "Rajesh Kumar",
                "vehicle_number": "DL01AB1234"
            },
            "timestamp": "2026-12-18T10:30:00Z"
        }
    })