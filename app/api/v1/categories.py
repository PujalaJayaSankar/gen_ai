"""Categories API routes for item category management."""
from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_current_admin, get_current_user
from app.services.category_service import category_service
from app.models.category import (
    CategoryCreate,
    CategoryUpdate,
    CategoryResponse,
    CategoryListResponse,
)


router = APIRouter(prefix="/categories", tags=["Categories"])


@router.get("", response_model=CategoryListResponse)
async def list_categories(
    active_only: bool = True,
    _user: dict = Depends(get_current_user),
):
    """List all active categories."""
    categories = await category_service.list_categories(active_only=active_only)
    return {"categories": categories, "total": len(categories)}


@router.post("", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
async def create_category(
    category: CategoryCreate,
    _admin: dict = Depends(get_current_admin),
):
    """Create a new category (admin only)."""
    result = await category_service.create_category(category)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to create category",
        )
    return result


@router.get("/{category_id}", response_model=CategoryResponse)
async def get_category(
    category_id: str,
    _user: dict = Depends(get_current_user),
):
    """Get category by ID."""
    result = await category_service.get_category(category_id)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found",
        )
    return result


@router.put("/{category_id}", response_model=CategoryResponse)
async def update_category(
    category_id: str,
    category: CategoryUpdate,
    _admin: dict = Depends(get_current_admin),
):
    """Update category details (admin only)."""
    result = await category_service.update_category(category_id, category)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found",
        )
    return result


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_category(
    category_id: str,
    _admin: dict = Depends(get_current_admin),
):
    """Delete category (soft delete, admin only)."""
    success = await category_service.delete_category(category_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found",
        )
