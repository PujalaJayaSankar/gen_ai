"""Security utilities for password hashing, token generation, etc."""
import secrets
import hashlib
import hmac
from datetime import datetime, timedelta
from typing import Optional
from passlib.context import CryptContext
from jose import jwt

from app.config import settings


# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash."""
    return pwd_context.verify(plain_password, hashed_password)


def generate_token(length: int = 32) -> str:
    """Generate a secure random token."""
    return secrets.token_urlsafe(length)


def generate_api_key(prefix: str = "cargo") -> str:
    """Generate an API key with prefix."""
    return f"{prefix}_{secrets.token_urlsafe(24)}"


def create_jwt_token(
    data: dict,
    expires_delta: Optional[timedelta] = None,
    token_type: str = "access"
) -> str:
    """Create a JWT token."""
    to_encode = data.copy()
    to_encode["type"] = token_type

    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode.update({"exp": expire, "iat": datetime.utcnow()})

    return jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_jwt_token(token: str) -> Optional[dict]:
    """Decode and verify a JWT token."""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM]
        )
        return payload
    except Exception:
        return None


def hash_sha256(data: str) -> str:
    """Generate SHA-256 hash of string."""
    return hashlib.sha256(data.encode()).hexdigest()


def verify_signature(payload: bytes, signature: str, secret: str) -> bool:
    """Verify HMAC-SHA256 signature."""
    expected = hmac.new(
        secret.encode(),
        payload,
        hashlib.sha256
    ).hexdigest()
    return secrets.compare_digest(expected, signature)


class RateLimiter:
    """Simple in-memory rate limiter (use Valkey for production)."""

    def __init__(self):
        self._requests = {}

    def is_allowed(self, key: str, limit: int, window_seconds: int) -> bool:
        """Check if request is allowed under rate limit."""
        now = datetime.utcnow().timestamp()
        window_start = now - window_seconds

        if key not in self._requests:
            self._requests[key] = []

        # Clean old requests
        self._requests[key] = [ts for ts in self._requests[key] if ts > window_start]

        if len(self._requests[key]) >= limit:
            return False

        self._requests[key].append(now)
        return True

    def get_remaining(self, key: str, limit: int, window_seconds: int) -> int:
        """Get remaining requests in window."""
        now = datetime.utcnow().timestamp()
        window_start = now - window_seconds

        if key not in self._requests:
            return limit

        current = len([ts for ts in self._requests[key] if ts > window_start])
        return max(0, limit - current)


# Global rate limiter instance
rate_limiter = RateLimiter()