"""Fare estimation API routes."""
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from app.api.deps import get_current_user
from app.services.fare_service import fare_service
from app.models.booking import FareEstimateRequest, FareEstimateResponse


router = APIRouter(prefix="/fare", tags=["Fare Estimation"])


class SplitFareRequest(FareEstimateRequest):
    """Fare estimate request with a rider count for split fare."""
    riders: int = Field(..., ge=2, le=10, description="Number of riders sharing the trip")


@router.get("/estimate", response_model=FareEstimateResponse)
async def estimate_fare(
    item_category_id: str = Query(..., description="Category ID"),
    pickup_lat: Decimal = Query(..., ge=-90, le=90),
    pickup_lon: Decimal = Query(..., ge=-180, le=180),
    drop_lat: Decimal = Query(..., ge=-90, le=90),
    drop_lon: Decimal = Query(..., ge=-180, le=180),
    _user: dict = Depends(get_current_user),
):
    """Get a fare estimate for a route."""
    request = FareEstimateRequest(
        item_category_id=item_category_id,
        pickup_location_lat=pickup_lat,
        pickup_location_lon=pickup_lon,
        drop_off_location_lat=drop_lat,
        drop_off_location_lon=drop_lon,
    )
    result = await fare_service.estimate_fare(request)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unable to estimate fare for this category and route",
        )
    return result


@router.post("/split")
async def split_fare(
    request: SplitFareRequest,
    _user: dict = Depends(get_current_user),
):
    """Calculate the split fare for multiple riders."""
    result = await fare_service.estimate_split_fare(request, request.riders)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unable to calculate split fare",
        )
    return result
