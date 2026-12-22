"""Rating and dispute Pydantic models."""
from typing import Optional, Literal
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class RatingCreate(BaseModel):
    """Request body for rating a driver after a trip."""
    rating: int = Field(..., ge=1, le=5, description="Star rating from 1 to 5")
    review: Optional[str] = Field(default=None, max_length=500)

    model_config = ConfigDict(json_schema_extra={
        "example": {"rating": 5, "review": "Fast and careful delivery"}
    })


class RatingResponse(BaseModel):
    """Rating record response."""
    id: str
    booking_id: str
    rider_id: str
    driver_id: str
    rating: int
    review: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DisputeCreate(BaseModel):
    """Request body for reporting a post-trip issue."""
    issue_type: Literal["fare", "damage", "delay", "driver_behaviour", "other"] = "other"
    description: str = Field(..., min_length=5, max_length=1000)

    model_config = ConfigDict(json_schema_extra={
        "example": {"issue_type": "damage", "description": "Item was damaged during transport"}
    })


class DisputeResponse(BaseModel):
    """Dispute record response."""
    id: str
    booking_id: str
    raised_by: str
    issue_type: str
    description: str
    status: str
    created_at: datetime
    resolved_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class DriverRatingItem(BaseModel):
    """Single rating shown to a driver."""
    booking_id: str
    rating: int
    review: Optional[str] = None
    created_at: datetime


class DriverRatingsResponse(BaseModel):
    """Driver ratings summary."""
    driver_id: str
    average_rating: float
    total_ratings: int
    ratings: list[DriverRatingItem]
