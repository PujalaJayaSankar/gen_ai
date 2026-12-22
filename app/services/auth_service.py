"""Authentication service for OTP and JWT management."""
import os
import secrets
import pyotp
import jwt
from datetime import datetime, timedelta
from typing import Optional, Dict, Any

from app.config import settings
from app.database import db_manager, execute, fetch_one, fetch_all
from app.models.user import UserCreate, UserResponse, UserRole, TokenResponse, OTPVerify


class AuthService:
    """Handles authentication: OTP generation/verification, JWT tokens."""

    def __init__(self):
        self.secret_key = settings.JWT_SECRET_KEY
        self.algorithm = settings.JWT_ALGORITHM
        self.access_token_expire = settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES
        self.refresh_token_expire = settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS
        self.otp_length = settings.OTP_LENGTH
        self.otp_expiry = settings.OTP_EXPIRY_MINUTES

    async def generate_otp(self, phone: str) -> str:
        """Generate a TOTP-based OTP for the given phone number."""
        # Use phone as base for TOTP secret (in production, use a proper secret per user)
        secret = pyotp.random_base32()
        totp = pyotp.TOTP(secret, digits=self.otp_length, interval=self.otp_expiry * 60)
        otp = totp.now()

        # Store OTP secret in database (with expiry)
        otp_expires = datetime.utcnow() + timedelta(minutes=self.otp_expiry)
        await execute(
            """
            INSERT INTO otp_codes (phone, secret, otp_code, expires_at, attempts)
            VALUES (%s, %s, %s, %s, 0)
            ON DUPLICATE KEY UPDATE secret=%s, otp_code=%s, expires_at=%s, attempts=0
            """,
            (phone, secret, otp, otp_expires, secret, otp, otp_expires)
        )

        # In production, send via SMS. For now, log it.
        print(f"[OTP] Phone: {phone}, OTP: {otp}, Expires: {otp_expires}")

        return otp

    async def verify_otp(self, phone: str, otp: str) -> Optional[Dict[str, Any]]:
        """Verify OTP for phone number."""
        row = await fetch_one(
            "SELECT secret, otp_code, expires_at, attempts FROM otp_codes WHERE phone = %s",
            (phone,)
        )

        if not row:
            return None

        # Check expiry
        if datetime.utcnow() > row["expires_at"]:
            await execute("DELETE FROM otp_codes WHERE phone = %s", (phone,))
            return None

        # Check attempts
        if row["attempts"] >= 3:
            await execute("DELETE FROM otp_codes WHERE phone = %s", (phone,))
            return None

        # Verify OTP
        if row["otp_code"] != otp:
            await execute(
                "UPDATE otp_codes SET attempts = attempts + 1 WHERE phone = %s",
                (phone,)
            )
            return None

        # OTP verified - clean up
        await execute("DELETE FROM otp_codes WHERE phone = %s", (phone,))

        # Get or create user
        user = await self.get_or_create_user(phone)
        return user

    async def get_or_create_user(self, phone: str) -> Dict[str, Any]:
        """Get existing user or create new one."""
        user = await fetch_one(
            "SELECT * FROM users WHERE phone = %s",
            (phone,)
        )

        if user:
            # Update last login
            await execute(
                "UPDATE users SET last_login_at = %s WHERE id = %s",
                (datetime.utcnow(), user["id"])
            )
            return user

        # Create new user (rider by default)
        user_id = self._generate_uuid()
        await execute(
            """
            INSERT INTO users (id, phone, full_name, role, is_verified, is_active, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (user_id, phone, f"User {phone[-4:]}", UserRole.RIDER.value, True, True, datetime.utcnow())
        )

        return await fetch_one("SELECT * FROM users WHERE id = %s", (user_id,))

    def create_access_token(self, user_id: str, role: str) -> str:
        """Create JWT access token."""
        expire = datetime.utcnow() + timedelta(minutes=self.access_token_expire)
        payload = {
            "sub": user_id,
            "role": role,
            "type": "access",
            "jti": self._generate_uuid(),
            "exp": expire,
            "iat": datetime.utcnow()
        }
        return jwt.encode(payload, self.secret_key, algorithm=self.algorithm)

    def create_refresh_token(self, user_id: str) -> str:
        """Create JWT refresh token."""
        expire = datetime.utcnow() + timedelta(days=self.refresh_token_expire)
        payload = {
            "sub": user_id,
            "type": "refresh",
            "jti": self._generate_uuid(),
            "exp": expire,
            "iat": datetime.utcnow()
        }
        return jwt.encode(payload, self.secret_key, algorithm=self.algorithm)

    def verify_token(self, token: str) -> Optional[Dict[str, Any]]:
        """Verify and decode JWT token. Reject revoked tokens."""
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])
        except Exception:
            # PyJWT raises DecodeError/ExpiredSignatureError, jose raises JWTError
            return None

        jti = payload.get("jti")
        if jti:
            from app.utils.cache import cache
            if cache.get(f"token:revoked:{jti}"):
                return None
        return payload

    def revoke_token(self, payload: Dict[str, Any]) -> bool:
        """Add a decoded token to the revocation list until it expires."""
        jti = payload.get("jti")
        if not jti:
            return False
        from app.utils.cache import cache
        ttl = 3600
        exp = payload.get("exp")
        if exp:
            ttl = max(1, int(exp - datetime.utcnow().timestamp()))
        return cache.set(f"token:revoked:{jti}", "1", expire=ttl)

    def decode_token(self, token: str) -> Optional[Dict[str, Any]]:
        """Decode token without verification (for refresh)."""
        try:
            return jwt.decode(token, self.secret_key, algorithms=[self.algorithm], options={"verify_exp": False})
        except Exception:
            return None

    async def refresh_access_token(self, refresh_token: str) -> Optional[TokenResponse]:
        """Create new access token from valid refresh token."""
        payload = self.verify_token(refresh_token)
        if not payload or payload.get("type") != "refresh":
            return None

        user_id = payload.get("sub")
        user = await fetch_one("SELECT * FROM users WHERE id = %s AND is_active = TRUE", (user_id,))
        if not user:
            return None

        access_token = self.create_access_token(user["id"], user["role"])
        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=self.access_token_expire * 60,
            user=self._row_to_user_response(user),
        )

    async def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Get user by ID."""
        return await fetch_one("SELECT * FROM users WHERE id = %s", (user_id,))

    async def update_user(self, user_id: str, updates: dict) -> bool:
        """Update user fields."""
        if not updates:
            return False

        set_clauses = []
        params = []
        for key, value in updates.items():
            set_clauses.append(f"{key} = %s")
            params.append(value)
        params.append(user_id)

        query = f"UPDATE users SET {', '.join(set_clauses)} WHERE id = %s"
        result = await execute(query, tuple(params))
        return result > 0

    async def request_otp(self, phone: str) -> Dict[str, Any]:
        """Request OTP for phone number (with hourly rate limiting)."""
        recent = await fetch_one(
            """
            SELECT COUNT(*) as count FROM otp_requests
            WHERE phone = %s AND requested_at > DATE_SUB(UTC_TIMESTAMP(), INTERVAL 1 HOUR)
            """,
            (phone,)
        )

        if recent and recent["count"] >= settings.OTP_RATE_LIMIT_PER_HOUR:
            return {
                "success": False,
                "message": "OTP rate limit exceeded. Try again later.",
                "expires_in": 0
            }

        await self.generate_otp(phone)
        await execute(
            "INSERT INTO otp_requests (phone, requested_at) VALUES (%s, %s)",
            (phone, datetime.utcnow())
        )

        return {
            "success": True,
            "message": "OTP sent successfully",
            "expires_in": self.otp_expiry * 60
        }

    async def verify_otp_and_login(self, phone: str, otp: str) -> Optional[TokenResponse]:
        """Verify OTP and return tokens."""
        user = await self.verify_otp(phone, otp)
        if not user:
            return None

        if not user["is_active"]:
            return None

        access_token = self.create_access_token(user["id"], user["role"])
        refresh_token = self.create_refresh_token(user["id"])

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=self.access_token_expire * 60,
            user=self._row_to_user_response(user)
        )

    def _row_to_user_response(self, user: Dict[str, Any]) -> UserResponse:
        """Convert a users table row to UserResponse."""
        return UserResponse(
            id=user["id"],
            phone=user["phone"],
            email=user.get("email"),
            full_name=user["full_name"],
            role=UserRole(user["role"]),
            department_id=user.get("department_id"),
            is_active=user["is_active"],
            is_verified=user["is_verified"],
            created_at=user["created_at"],
            last_login_at=user.get("last_login_at")
        )

    def _generate_uuid(self) -> str:
        """Generate a UUID-like string."""
        import uuid
        return str(uuid.uuid4())


# Global instance
auth_service = AuthService()