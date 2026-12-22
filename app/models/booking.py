"""Booking-related Pydantic models."""
from typing import Optional, Literal
from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, Field, ConfigDict
from enum import Enum


class BookingStatus(str, Enum):
    """Booking status enum."""
    REQUESTED = "requested"
    ACCEPTED = "accepted"
    EN_ROUTE = "en_route"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    IN_REVIEW = "in_review"


class BookingBase(BaseModel):
    """Base booking model with common fields."""
    rider_id: str = Field(..., description="Rider user ID")
    item_category_id: str = Field(..., description="Category ID")
    pickup_location_lat: Decimal = Field(..., decimal_places=6, ge=-90, le=90)
    pickup_location_lon: Decimal = Field(..., decimal_places=6, ge=-180, le=180)
    drop_off_location_lat: Decimal = Field(..., decimal_places=6, ge=-90, le=90)
    drop_off_location_lon: Decimal = Field(..., decimal_places=6, ge=-180, le=180)
    distance_km: Decimal = Field(..., gt=0, decimal_places=2, description="Distance in kilometers")
    base_fare: Decimal = Field(..., gt=0, decimal_places=2)
    per_km_rate: Decimal = Field(..., gt=0, decimal_places=2)
    waiting_charge: Decimal = Field(default=Decimal("0.00"), decimal_places=2)
    fare_estimate: Decimal = Field(..., gt=0, decimal_places=2)
    status: BookingStatus = Field(default=BookingStatus.REQUESTED)


class BookingCreate(BaseModel):
    """Model for creating a new booking."""
    item_category_id: str = Field(..., description="Category ID")
    pickup_location_lat: Decimal = Field(..., decimal_places=6, ge=-90, le=90)
    pickup_location_lon: Decimal = Field(..., decimal_places=6, ge=-180, le=180)
    drop_off_location_lat: Decimal = Field(..., decimal_places=6, ge=-90, le=90)
    drop_off_location_lon: Decimal = Field(..., decimal_places=6, ge=-180, le=180)
    distance_km: Decimal = Field(..., gt=0, decimal_places=2)
    base_fare: Decimal = Field(..., gt=0, decimal_places=2)
    per_km_rate: Decimal = Field(..., gt=0, decimal_places=2)
    fare_estimate: Decimal = Field(..., gt=0, decimal_places=2)

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "item_category_id": "550e8400-e29b-41d4-a716-446655440001",
            "pickup_location_lat": "28.6139",
            "pickup_location_lon": "77.2090",
            "drop_off_location_lat": "28.7041",
            "drop_off_location_lon": "77.1025",
            "distance_km": "15.50",
            "base_fare": "3.00",
            "per_km_rate": "1.50",
            "fare_estimate": "26.25"
        }
    })


class BookingUpdate(BaseModel):
    """Model for updating a booking."""
    driver_id: Optional[str] = None
    vehicle_id: Optional[str] = None
    status: Optional[BookingStatus] = None
    waiting_charge: Optional[Decimal] = Field(default=None, decimal_places=2)
    cancellation_reason: Optional[str] = Field(default=None, max_length=50)
    refund_amount: Optional[Decimal] = Field(default=None, decimal_places=2)


class BookingResponse(BookingBase):
    """Booking response model."""
    id: str = Field(..., description="Booking UUID")
    driver_id: Optional[str] = None
    vehicle_id: Optional[str] = None
    requested_at: Optional[datetime] = None
    cancellation_reason: Optional[str] = None
    refund_amount: Optional[Decimal] = None
    accepted_at: Optional[datetime] = None
    en_route_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    cancelled_at: Optional[datetime] = None
    trip_hash: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": "550e8400-e29b-41d4-a716-446655440002",
                "rider_id": "550e8400-e29b-41d4-a716-446655440000",
                "driver_id": "550e8400-e29b-41d4-a716-446655440003",
                "vehicle_id": "550e8400-e29b-41d4-a716-446655440004",
                "item_category_id": "550e8400-e29b-41d4-a716-446655440001",
                "pickup_location_lat": "28.6139",
                "pickup_location_lon": "77.2090",
                "drop_off_location_lat": "28.7041",
                "drop_off_location_lon": "77.1025",
                "distance_km": "15.50",
                "base_fare": "3.00",
                "per_km_rate": "1.50",
                "waiting_charge": "0.00",
                "fare_estimate": "26.25",
                "status": "requested",
                "requested_at": "2026-12-18T10:30:00Z",
                "accepted_at": None,
                "en_route_at": None,
                "completed_at": None,
                "cancelled_at": None,
                "trip_hash": None,
                "created_at": "2026-12-18T10:30:00Z",
                "updated_at": "2026-12-18T10:30:00Z"
            }
        }
    )


class BookingListResponse(BaseModel):
    """Paginated booking list response."""
    bookings: list[BookingResponse]
    total: int


class FareEstimateRequest(BaseModel):
    """Fare estimation request."""
    item_category_id: str = Field(..., description="Category ID")
    pickup_location_lat: Decimal = Field(..., decimal_places=6, ge=-90, le=90)
    pickup_location_lon: Decimal = Field(..., decimal_places=6, ge=-180, le=180)
    drop_off_location_lat: Decimal = Field(..., decimal_places=6, ge=-90, le=90)
    drop_off_location_lon: Decimal = Field(..., decimal_places=6, ge=-180, le=180)

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "item_category_id": "550e8400-e29b-41d4-a716-446655440001",
            "pickup_location_lat": "28.6139",
            "pickup_location_lon": "77.2090",
            "drop_off_location_lat": "28.7041",
            "drop_off_location_lon": "77.1025"
        }
    })


class FareBreakdown(BaseModel):
    """Fare breakdown details."""
    base_fare: Decimal
    distance_km: Decimal
    per_km_rate: Decimal
    distance_cost: Decimal
    waiting_charge: Decimal
    total: Decimal


class FareEstimateResponse(BaseModel):
    """Fare estimation response."""
    fare_estimate: Decimal = Field(..., gt=0, decimal_places=2)
    breakdown: FareBreakdown
    valid_until: datetime
    expires_in_minutes: int = Field(..., ge=1, le=60)
    vehicle_recommendation: Literal["3-wheeler", "4-wheeler"]
    item_category: Literal["furniture", "appliance", "bulk", "general"]

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "fare_estimate": "26.25",
            "breakdown": {
                "base_fare": "3.00",
                "distance_km": "15.50",
                "per_km_rate": "1.50",
                "distance_cost": "23.25",
                "waiting_charge": "0.00",
                "total": "26.25"
            },
            "valid_until": "2026-12-18T10:35:00+05:30",
            "expires_in_minutes": 5,
            "vehicle_recommendation": "3-wheeler",
            "item_category": "furniture"
        }
    })