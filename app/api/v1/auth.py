"""Authentication API routes for OTP and JWT management."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials

from app.api.deps import bearer_scheme, get_current_user
from app.services.auth_service import auth_service
from app.models.user import OTPRequest, OTPVerify, TokenResponse, RefreshTokenRequest


router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/request-otp", response_model=dict)
async def request_otp(request: OTPRequest):
    """Request OTP for phone number."""
    result = await auth_service.request_otp(request.phone)
    if not result.get("success"):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=result.get("message", "OTP request failed"),
        )
    return result


@router.post("/verify-otp", response_model=TokenResponse)
async def verify_otp(request: OTPVerify):
    """Verify OTP and return JWT tokens."""
    tokens = await auth_service.verify_otp_and_login(request.phone, request.otp)
    if not tokens:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired OTP",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return tokens


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(request: RefreshTokenRequest):
    """Refresh JWT access token."""
    result = await auth_service.refresh_access_token(request.refresh_token)
    if not result:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )
    return result


@router.post("/logout")
async def logout(
    request: Optional[RefreshTokenRequest] = None,
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    _user: dict = Depends(get_current_user),
):
    """Logout and invalidate the current access token and optional refresh token."""
    if credentials and credentials.credentials:
        payload = auth_service.decode_token(credentials.credentials)
        if payload:
            auth_service.revoke_token(payload)
    if request and request.refresh_token:
        payload = auth_service.verify_token(request.refresh_token)
        if payload:
            auth_service.revoke_token(payload)
    return {"success": True, "message": "Logged out successfully"}
