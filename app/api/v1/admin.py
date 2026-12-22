"""Admin API routes: categories, bookings, dashboard, rates, users."""
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from app.api.deps import get_current_admin
from app.services.admin_service import admin_service
from app.services.category_service import category_service
from app.models.category import (
    CategoryCreate,
    CategoryUpdate,
    CategoryResponse,
    CategoryListResponse,
)


router = APIRouter(prefix="/admin", tags=["Admin"])


class RateUpdateRequest(BaseModel):
    """Request body to configure base fares, per-km rates, and waiting charge."""
    category_id: Optional[str] = None
    category_name: Optional[str] = None
    base_fare: Optional[Decimal] = Field(default=None, gt=0, decimal_places=2)
    per_km_rate: Optional[Decimal] = Field(default=None, gt=0, decimal_places=2)
    waiting_charge_per_min: Optional[Decimal] = Field(default=None, ge=0, decimal_places=2)


@router.get("/categories", response_model=CategoryListResponse)
async def admin_list_categories(
    active_only: bool = False,
    _admin: dict = Depends(get_current_admin),
):
    """List all categories (including inactive)."""
    categories = await category_service.list_categories(active_only=active_only)
    return {"categories": categories, "total": len(categories)}


@router.post("/categories", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
async def admin_create_category(
    category: CategoryCreate,
    admin: dict = Depends(get_current_admin),
):
    """Create a new item category."""
    result = await category_service.create_category(category)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to create category",
        )
    await admin_service.log_audit(
        admin["id"], "create_category", "category", result.id,
        new_values=result.model_dump(mode="json"),
    )
    return result


@router.put("/categories/{category_id}", response_model=CategoryResponse)
async def admin_update_category(
    category_id: str,
    category: CategoryUpdate,
    admin: dict = Depends(get_current_admin),
):
    """Update category fares and details."""
    old = await category_service.get_category(category_id)
    if not old:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found",
        )
    result = await category_service.update_category(category_id, category)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found",
        )
    await admin_service.log_audit(
        admin["id"], "update_category", "category", category_id,
        old_values=old.model_dump(mode="json"),
        new_values=result.model_dump(mode="json"),
    )
    return result


@router.get("/bookings")
async def admin_list_bookings(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    _admin: dict = Depends(get_current_admin),
):
    """List all bookings with optional status filter."""
    return await admin_service.list_bookings(status_filter, page, limit)


@router.get("/dashboard")
async def admin_dashboard(
    _admin: dict = Depends(get_current_admin),
):
    """System analytics dashboard."""
    return await admin_service.get_dashboard()


@router.post("/rates")
async def admin_update_rates(
    request: RateUpdateRequest,
    admin: dict = Depends(get_current_admin),
):
    """Configure base fares, per-km rates, and waiting charge."""
    if not any([
        request.category_id,
        request.category_name,
        request.base_fare is not None,
        request.per_km_rate is not None,
        request.waiting_charge_per_min is not None,
    ]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No rate changes provided",
        )

    if (request.base_fare is not None or request.per_km_rate is not None) and not (
        request.category_id or request.category_name
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="category_id or category_name is required to update category rates",
        )

    result = await admin_service.update_rates(
        actor_id=admin["id"],
        category_id=request.category_id,
        category_name=request.category_name,
        base_fare=request.base_fare,
        per_km_rate=request.per_km_rate,
        waiting_charge_per_min=request.waiting_charge_per_min,
    )
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found",
        )
    return {"success": True, **result}


@router.get("/users")
async def admin_list_users(
    role: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    _admin: dict = Depends(get_current_admin),
):
    """List users with optional role filter."""
    return await admin_service.list_users(role, page, limit)
