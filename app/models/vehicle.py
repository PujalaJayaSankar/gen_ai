"""Vehicle-related Pydantic models."""
from typing import Optional, Literal
from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, Field, ConfigDict
from enum import Enum


class VehicleType(str, Enum):
    """Vehicle types."""
    THREE_WHEELER = "3-wheeler"
    FOUR_WHEELER = "4-wheeler"


class FuelType(str, Enum):
    """Fuel types."""
    PETROL = "petrol"
    DIESEL = "diesel"
    ELECTRIC = "electric"


class VehicleStatus(str, Enum):
    """Vehicle status."""
    AVAILABLE = "available"
    IN_SERVICE = "in_service"
    MAINTENANCE = "maintenance"
    RETIRED = "retired"


class VehicleBase(BaseModel):
    """Base vehicle model."""
    driver_id: str = Field(..., description="Associated driver ID")
    vehicle_type: VehicleType
    capacity_kg: Decimal = Field(..., gt=0, decimal_places=2)
    fuel_type: FuelType


class VehicleCreate(VehicleBase):
    """Model for creating a new vehicle."""
    status: VehicleStatus = VehicleStatus.AVAILABLE

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "driver_id": "550e8400-e29b-41d4-a716-446655440003",
            "vehicle_type": "3-wheeler",
            "capacity_kg": "500.00",
            "fuel_type": "petrol",
            "status": "available"
        }
    })


class VehicleUpdate(BaseModel):
    """Model for updating vehicle details."""
    vehicle_type: Optional[VehicleType] = None
    capacity_kg: Optional[Decimal] = Field(default=None, gt=0, decimal_places=2)
    fuel_type: Optional[FuelType] = None
    status: Optional[VehicleStatus] = None
    current_location_lat: Optional[Decimal] = Field(default=None, decimal_places=6, ge=-90, le=90)
    current_location_lon: Optional[Decimal] = Field(default=None, decimal_places=6, ge=-180, le=180)


class VehicleResponse(VehicleBase):
    """Vehicle response model."""
    id: str = Field(..., description="Vehicle UUID")
    status: VehicleStatus
    current_location_lat: Optional[Decimal] = None
    current_location_lon: Optional[Decimal] = None
    last_location_update: Optional[datetime] = None
    created_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": "550e8400-e29b-41d4-a716-446655440004",
                "driver_id": "550e8400-e29b-41d4-a716-446655440003",
                "vehicle_type": "3-wheeler",
                "capacity_kg": "500.00",
                "fuel_type": "petrol",
                "status": "available",
                "current_location_lat": "28.6139",
                "current_location_lon": "77.2090",
                "last_location_update": "2026-12-18T10:30:00Z",
                "created_at": "2026-12-18T10:30:00Z"
            }
        }
    )