"""Driver-related Pydantic models."""
from typing import Optional, Literal
from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, Field, ConfigDict
from enum import Enum


class VehicleType(str, Enum):
    """Vehicle types."""
    THREE_WHEELER = "3-wheeler"
    FOUR_WHEELER = "4-wheeler"


class BackgroundCheckStatus(str, Enum):
    """Background check status."""
    PENDING = "pending"
    VERIFIED = "verified"
    REJECTED = "rejected"


class VehicleInspectionStatus(str, Enum):
    """Vehicle inspection status."""
    PENDING = "pending"
    PASSED = "passed"
    FAILED = "failed"


class DriverBase(BaseModel):
    """Base driver model."""
    user_id: str = Field(..., description="Associated user ID")
    license_number: str = Field(..., min_length=1, max_length=50)
    vehicle_number: str = Field(..., min_length=1, max_length=20)
    vehicle_type: VehicleType
    capacity_kg: Decimal = Field(..., gt=0, decimal_places=2)


class DriverCreate(DriverBase):
    """Model for creating a new driver."""
    background_check_status: BackgroundCheckStatus = BackgroundCheckStatus.PENDING
    vehicle_inspection_status: VehicleInspectionStatus = VehicleInspectionStatus.PENDING

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "user_id": "550e8400-e29b-41d4-a716-446655440000",
            "license_number": "DL1234567890",
            "vehicle_number": "DL01AB1234",
            "vehicle_type": "3-wheeler",
            "capacity_kg": "500.00"
        }
    })


class DriverRegister(BaseModel):
    """Model for driver self-registration (user_id comes from the access token)."""
    license_number: str = Field(..., min_length=1, max_length=50)
    vehicle_number: str = Field(..., min_length=1, max_length=20)
    vehicle_type: VehicleType
    capacity_kg: Decimal = Field(..., gt=0, decimal_places=2)


class DriverUpdate(BaseModel):
    """Model for updating driver details."""
    license_number: Optional[str] = Field(default=None, min_length=1, max_length=50)
    vehicle_number: Optional[str] = Field(default=None, min_length=1, max_length=20)
    vehicle_type: Optional[VehicleType] = None
    capacity_kg: Optional[Decimal] = Field(default=None, gt=0, decimal_places=2)
    rating: Optional[Decimal] = Field(default=None, ge=0, le=5, decimal_places=2)
    is_online: Optional[bool] = None
    background_check_status: Optional[BackgroundCheckStatus] = None
    vehicle_inspection_status: Optional[VehicleInspectionStatus] = None


class DriverResponse(DriverBase):
    """Driver response model."""
    id: str = Field(..., description="Driver UUID")
    rating: Decimal = Field(default=Decimal("0.00"), decimal_places=2)
    is_online: bool = False
    last_seen_at: Optional[datetime] = None
    background_check_status: BackgroundCheckStatus
    vehicle_inspection_status: VehicleInspectionStatus
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": "550e8400-e29b-41d4-a716-446655440003",
                "user_id": "550e8400-e29b-41d4-a716-446655440000",
                "license_number": "DL1234567890",
                "vehicle_number": "DL01AB1234",
                "vehicle_type": "3-wheeler",
                "capacity_kg": "500.00",
                "rating": "4.50",
                "is_online": True,
                "last_seen_at": "2026-12-18T10:30:00Z",
                "background_check_status": "verified",
                "vehicle_inspection_status": "passed",
                "created_at": "2026-12-18T10:30:00Z",
                "updated_at": "2026-12-18T10:30:00Z"
            }
        }
    )


class DriverStatusUpdate(BaseModel):
    """Driver online/offline status update."""
    is_online: bool = Field(..., description="Driver availability status")

    model_config = ConfigDict(json_schema_extra={
        "example": {"is_online": True}
    })


class DriverAvailability(BaseModel):
    """Driver availability for matching."""
    id: str
    license_number: str
    vehicle_type: VehicleType
    current_location_lat: Optional[Decimal] = None
    current_location_lon: Optional[Decimal] = None
    distance_km: Optional[Decimal] = None