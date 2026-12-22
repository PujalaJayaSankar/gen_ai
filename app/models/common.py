"""Common Pydantic models used across the API."""
from typing import Any, Generic, Optional, TypeVar
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class ErrorResponse(BaseModel):
    """Standard error response format."""
    success: bool = False
    error: str
    detail: Optional[str] = None
    path: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "success": False,
            "error": "Validation failed",
            "detail": "Field 'phone' is required",
            "path": "/api/v1/auth/request-otp",
            "timestamp": "2026-12-18T10:30:00Z"
        }
    })


class SuccessResponse(BaseModel):
    """Standard success response format."""
    success: bool = True
    message: str
    data: Optional[Any] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "success": True,
            "message": "OTP sent successfully",
            "data": {"expires_in": 300},
            "timestamp": "2026-12-18T10:30:00Z"
        }
    })


class PaginationParams(BaseModel):
    """Pagination query parameters."""
    page: int = Field(default=1, ge=1, description="Page number")
    limit: int = Field(default=20, ge=1, le=100, description="Items per page")

    model_config = ConfigDict(json_schema_extra={
        "example": {"page": 1, "limit": 20}
    })


T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    """Paginated response wrapper."""
    success: bool = True
    data: list[T]
    pagination: dict
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    @classmethod
    def create(cls, items: list[T], page: int, limit: int, total: int) -> "PaginatedResponse[T]":
        """Create a paginated response."""
        total_pages = (total + limit - 1) // limit
        return cls(
            data=items,
            pagination={
                "page": page,
                "limit": limit,
                "total": total,
                "total_pages": total_pages,
                "has_next": page < total_pages,
                "has_prev": page > 1,
            }
        )