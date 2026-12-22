"""Category-related Pydantic models."""
from typing import Optional
from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, Field, ConfigDict
from enum import Enum


class VehicleType(str, Enum):
    """Vehicle types for categories."""
    THREE_WHEELER = "3-wheeler"
    FOUR_WHEELER = "4-wheeler"


class CategoryBase(BaseModel):
    """Base category model."""
    name: str = Field(..., min_length=1, max_length=30, description="Category name")
    description: Optional[str] = Field(default=None, description="Category description")
    vehicle_type: VehicleType = Field(..., description="Required vehicle type")
    base_fare: Decimal = Field(..., gt=0, decimal_places=2, description="Base fare")
    per_km_rate: Decimal = Field(..., gt=0, decimal_places=2, description="Rate per kilometer")
    is_active: bool = Field(default=True, description="Whether category is active")


class CategoryCreate(CategoryBase):
    """Model for creating a new category."""

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "name": "furniture",
            "description": "Furniture items like chairs, tables, beds",
            "vehicle_type": "3-wheeler",
            "base_fare": "3.00",
            "per_km_rate": "1.50",
            "is_active": True
        }
    })


class CategoryUpdate(BaseModel):
    """Model for updating a category."""
    description: Optional[str] = None
    vehicle_type: Optional[VehicleType] = None
    base_fare: Optional[Decimal] = Field(default=None, gt=0, decimal_places=2)
    per_km_rate: Optional[Decimal] = Field(default=None, gt=0, decimal_places=2)
    is_active: Optional[bool] = None


class CategoryResponse(CategoryBase):
    """Category response model."""
    id: str = Field(..., description="Category UUID")
    created_at: datetime

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": "550e8400-e29b-41d4-a716-446655440001",
                "name": "furniture",
                "description": "Furniture items like chairs, tables, beds",
                "vehicle_type": "3-wheeler",
                "base_fare": "3.00",
                "per_km_rate": "1.50",
                "is_active": True,
                "created_at": "2026-12-18T10:30:00Z"
            }
        }
    )


class CategoryListResponse(BaseModel):
    """List of categories response."""
    categories: list[CategoryResponse]
    total: int