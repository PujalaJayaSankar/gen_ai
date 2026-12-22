"""Application configuration using Pydantic Settings."""
import os
from typing import Optional
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # App
    APP_NAME: str = "Cargo Transportation API"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = Field(default=False, description="Debug mode")
    ENVIRONMENT: str = Field(default="development", description="Environment: development, staging, production")

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # Database (MySQL 8.4)
    DATABASE_URL: str = Field(
        default="mysql+aiomysql://user:password@localhost:3306/cargo_db",
        description="MySQL async connection URL"
    )
    DATABASE_POOL_SIZE: int = 10
    DATABASE_MAX_OVERFLOW: int = 20
    DATABASE_SSL: bool = Field(
        default=False,
        description="Use TLS for MySQL (required by TiDB Cloud and some hosts)"
    )

    # Cache (Valkey/Redis)
    VALKEY_HOST: str = Field(default="localhost", description="Valkey host")
    VALKEY_PORT: int = Field(default=6379, description="Valkey port")
    VALKEY_DB: int = Field(default=0, description="Valkey database number")
    VALKEY_PASSWORD: Optional[str] = Field(default=None, description="Valkey password")
    VALKEY_SSL: bool = Field(default=False, description="Use TLS for Valkey/Redis")

    # Authentication (JWT)
    JWT_SECRET_KEY: str = Field(
        default="your-secret-key-change-in-production",
        description="JWT secret key"
    )
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # OTP Settings
    OTP_LENGTH: int = 6
    OTP_EXPIRY_MINUTES: int = 5
    OTP_RATE_LIMIT_PER_HOUR: int = 3

    # Google Maps
    GOOGLE_MAPS_API_KEY: str = Field(default="", description="Google Maps API key")

    # Razorpay
    RAZORPAY_KEY_ID: str = Field(default="", description="Razorpay key ID")
    RAZORPAY_KEY_SECRET: str = Field(default="", description="Razorpay key secret")
    RAZORPAY_WEBHOOK_SECRET: str = Field(default="", description="Razorpay webhook secret")

    # Firebase Cloud Messaging
    FIREBASE_PROJECT_ID: str = Field(default="", description="Firebase project ID")
    FIREBASE_CREDENTIALS_PATH: Optional[str] = Field(
        default=None,
        description="Path to Firebase service account JSON"
    )

    # Rate Limiting
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = 100

    # CORS
    CORS_ORIGINS: list[str] = Field(
        default=["http://localhost:3000", "http://localhost:8081", "exp://localhost:8081"],
        description="Allowed CORS origins"
    )

    # Allowed Host header values (use ["*"] for Render or local development)
    ALLOWED_HOSTS: list[str] = Field(
        default=["*"],
        description="Allowed Host header values"
    )

    # Logging
    LOG_LEVEL: str = Field(default="INFO", description="Logging level")
    LOG_FORMAT: str = Field(default="json", description="Log format: json or console")

    # Admin
    ADMIN_API_KEY: str = Field(default="", description="Admin API key for internal endpoints")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True


# Global settings instance
settings = Settings()