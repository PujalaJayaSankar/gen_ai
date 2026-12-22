"""Pydantic models for the Cargo Transportation API."""
from app.models.user import (
    UserCreate,
    UserUpdate,
    UserResponse,
    UserRole,
    OTPRequest,
    OTPVerify,
    TokenResponse,
    RefreshTokenRequest,
)
from app.models.category import (
    CategoryCreate,
    CategoryUpdate,
    CategoryResponse,
    CategoryListResponse,
)
from app.models.booking import (
    BookingCreate,
    BookingUpdate,
    BookingResponse,
    BookingListResponse,
    BookingStatus,
    FareEstimateRequest,
    FareEstimateResponse,
)
from app.models.driver import (
    DriverCreate,
    DriverUpdate,
    DriverResponse,
    DriverStatusUpdate,
    DriverAvailability,
)
from app.models.payment import (
    PaymentCreate,
    PaymentResponse,
    RazorpayOrderResponse,
    RazorpayWebhookPayload,
)
from app.models.tracking import (
    LocationUpdate,
    TrackingResponse,
    ETACalculation,
)
from app.models.vehicle import (
    VehicleCreate,
    VehicleUpdate,
    VehicleResponse,
    VehicleType,
    FuelType,
    VehicleStatus,
)
from app.models.common import (
    ErrorResponse,
    SuccessResponse,
    PaginationParams,
    PaginatedResponse,
)

__all__ = [
    # User
    "UserCreate",
    "UserUpdate",
    "UserResponse",
    "UserRole",
    "OTPRequest",
    "OTPVerify",
    "TokenResponse",
    "RefreshTokenRequest",
    # Category
    "CategoryCreate",
    "CategoryUpdate",
    "CategoryResponse",
    "CategoryListResponse",
    # Booking
    "BookingCreate",
    "BookingUpdate",
    "BookingResponse",
    "BookingListResponse",
    "BookingStatus",
    "FareEstimateRequest",
    "FareEstimateResponse",
    # Driver
    "DriverCreate",
    "DriverUpdate",
    "DriverResponse",
    "DriverStatusUpdate",
    "DriverAvailability",
    # Payment
    "PaymentCreate",
    "PaymentResponse",
    "RazorpayOrderResponse",
    "RazorpayWebhookPayload",
    # Tracking
    "LocationUpdate",
    "TrackingResponse",
    "ETACalculation",
    # Vehicle
    "VehicleCreate",
    "VehicleUpdate",
    "VehicleResponse",
    "VehicleType",
    "FuelType",
    "VehicleStatus",
    # Common
    "ErrorResponse",
    "SuccessResponse",
    "PaginationParams",
    "PaginatedResponse",
]