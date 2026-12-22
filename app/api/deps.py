"""Shared FastAPI dependencies for authentication and role checks."""
from typing import Any, Dict, Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.services.auth_service import auth_service
from app.database import fetch_one

bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorized(detail: str = "Authentication required") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> Dict[str, Any]:
    """Validate the Bearer access token and return the user row from the database."""
    if not credentials or not credentials.credentials:
        raise _unauthorized()

    payload = auth_service.verify_token(credentials.credentials)
    if not payload or payload.get("type") != "access":
        raise _unauthorized("Invalid or expired token")

    user_id = payload.get("sub")
    if not user_id:
        raise _unauthorized("Invalid token payload")

    user = await fetch_one(
        "SELECT id, phone, email, full_name, role, department_id, is_active, "
        "is_verified, created_at, last_login_at FROM users WHERE id = %s",
        (user_id,),
    )
    if not user:
        raise _unauthorized("User not found")
    if not user["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions",
        )
    return user


def require_roles(*roles: str):
    """Return a dependency that allows only the given user roles."""

    async def checker(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
        if user["role"] not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )
        return user

    return checker


get_current_admin = require_roles("admin", "dept_admin")


async def get_current_driver(
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    """Return the driver profile linked to the current user."""
    driver = await fetch_one("SELECT * FROM drivers WHERE user_id = %s", (user["id"],))
    if not driver:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Driver profile not found",
        )
    return driver
