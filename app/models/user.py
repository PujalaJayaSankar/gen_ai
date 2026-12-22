"""User-related Pydantic models."""
from typing import Optional
from datetime import datetime
from pydantic import BaseModel, Field, EmailStr, ConfigDict
from enum import Enum


class UserRole(str, Enum):
    """User roles in the system."""
    RIDER = "rider"
    DRIVER = "driver"
    ADMIN = "admin"
    DEPT_ADMIN = "dept_admin"


class UserBase(BaseModel):
    """Base user model with common fields."""
    phone: str = Field(..., min_length=10, max_length=15, description="Phone number")
    email: Optional[EmailStr] = Field(default=None, description="Email address")
    full_name: str = Field(..., min_length=1, max_length=100, description="Full name")
    role: UserRole = Field(default=UserRole.RIDER, description="User role")
    department_id: Optional[str] = Field(default=None, description="Department ID for dept_admin")


class UserCreate(UserBase):
    """Model for creating a new user."""
    password: Optional[str] = Field(default=None, min_length=8, description="Password (optional for OTP-only)")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "phone": "+919876543210",
            "email": "user@example.com",
            "full_name": "John Doe",
            "role": "rider",
            "password": "securepassword123"
        }
    })


class UserUpdate(BaseModel):
    """Model for updating user details."""
    email: Optional[EmailStr] = None
    full_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    is_active: Optional[bool] = None
    is_verified: Optional[bool] = None


class UserResponse(UserBase):
    """User response model (excludes sensitive data)."""
    id: str = Field(..., description="User UUID")
    is_active: bool = True
    is_verified: bool = False
    created_at: datetime
    last_login_at: Optional[datetime] = None

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": "550e8400-e29b-41d4-a716-446655440000",
                "phone": "+919876543210",
                "email": "user@example.com",
                "full_name": "John Doe",
                "role": "rider",
                "is_active": True,
                "is_verified": True,
                "created_at": "2026-12-18T10:30:00Z",
                "last_login_at": "2026-12-18T10:30:00Z"
            }
        }
    )


class OTPRequest(BaseModel):
    """Request model for OTP."""
    phone: str = Field(..., min_length=10, max_length=15, description="Phone number")

    model_config = ConfigDict(json_schema_extra={
        "example": {"phone": "+919876543210"}
    })


class OTPVerify(BaseModel):
    """OTP verification request."""
    phone: str = Field(..., min_length=10, max_length=15)
    otp: str = Field(..., min_length=4, max_length=8, description="OTP code")

    model_config = ConfigDict(json_schema_extra={
        "example": {"phone": "+919876543210", "otp": "123456"}
    })


class TokenResponse(BaseModel):
    """JWT token response."""
    access_token: str = Field(..., description="JWT access token")
    refresh_token: str = Field(..., description="JWT refresh token")
    token_type: str = Field(default="bearer", description="Token type")
    expires_in: int = Field(..., description="Access token expiry in seconds")
    user: UserResponse = Field(..., description="User details")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
            "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
            "token_type": "bearer",
            "expires_in": 1800,
            "user": {
                "id": "550e8400-e29b-41d4-a716-446655440000",
                "phone": "+919876543210",
                "email": "user@example.com",
                "full_name": "John Doe",
                "role": "rider",
                "is_active": True,
                "is_verified": True,
                "created_at": "2026-12-18T10:30:00Z"
            }
        }
    })


class RefreshTokenRequest(BaseModel):
    """Refresh token request."""
    refresh_token: str = Field(..., description="JWT refresh token")

    model_config = ConfigDict(json_schema_extra={
        "example": {"refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."}
    })