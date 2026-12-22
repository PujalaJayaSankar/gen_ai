"""Main FastAPI application entry point."""
import uvicorn
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import settings
from app.database import init_db, close_db
from app.services.category_service import category_service
from app.utils.security import rate_limiter

# Import routers
from app.api.v1.auth import router as auth_router
from app.api.v1.categories import router as category_router
from app.api.v1.bookings import router as booking_router
from app.api.v1.drivers import router as driver_router
from app.api.v1.payments import router as payment_router
from app.api.v1.tracking import (
    router as tracking_router,
    bookings_tracking_router,
    tracking_websocket,
)
from app.api.v1.admin import router as admin_router
from app.api.v1.fare import router as fare_router


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="On-Demand Cargo Transportation API",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json"
    )

    # Set up middleware
    app = _setup_middleware(app)

    # Set up routes
    app = _setup_routes(app)

    # Set up startup/shutdown events
    @app.on_event("startup")
    async def startup_event():
        await init_db()
        try:
            await category_service.seed_default_categories()
        except Exception as exc:
            print(f"Category seed skipped: {exc}")

    @app.on_event("shutdown")
    async def shutdown_event():
        await close_db()

    return app


def _setup_middleware(app: FastAPI) -> FastAPI:
    """Set up application middleware."""
    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Trusted host middleware
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=settings.ALLOWED_HOSTS
    )

    # Global exception handler
    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": "Internal server error",
                "detail": str(exc) if settings.DEBUG else "An unexpected error occurred",
                "path": str(request.url.path)
            }
        )

    # HTTP exception handler (404, 401, 403, 409, ...)
    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "success": False,
                "error": str(exc.detail),
                "path": str(request.url.path)
            },
            headers=getattr(exc, "headers", None),
        )

    # Validation error handler (HTTP 400 per TRD section 3.4)
    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=400,
            content={
                "success": False,
                "error": "Validation failed",
                "details": exc.errors(),
                "path": str(request.url.path)
            }
        )

    # Rate limit handler
    @app.middleware("http")
    async def rate_limit_middleware(request: Request, call_next):
        if settings.RATE_LIMIT_ENABLED:
            # For simplicity, use IP-based rate limiting
            client_host = request.client.host if request.client else "unknown"
            key = f"rate_limit:{client_host}"

            if not rate_limiter.is_allowed(key, settings.RATE_LIMIT_REQUESTS_PER_MINUTE, 60):
                return JSONResponse(
                    status_code=429,
                    content={
                        "success": False,
                        "error": "Rate limit exceeded",
                        "retry_after": 60,
                        "path": str(request.url.path)
                    },
                    headers={"Retry-After": "60"}
                )

        response = await call_next(request)
        return response

    return app


def _setup_routes(app: FastAPI) -> FastAPI:
    """Set up API routes."""
    # v1 API routes with /api/v1 prefix
    api_v1_prefix = "/api/v1"

    # Authentication routes
    app.include_router(auth_router, prefix=api_v1_prefix)

    # Category routes
    app.include_router(category_router, prefix=api_v1_prefix)

    # Booking routes (includes /bookings/{id}/tracking rider endpoint)
    app.include_router(booking_router, prefix=api_v1_prefix)
    app.include_router(bookings_tracking_router, prefix=api_v1_prefix)

    # Driver routes
    app.include_router(driver_router, prefix=api_v1_prefix)

    # Payment routes
    app.include_router(payment_router, prefix=api_v1_prefix)

    # Tracking routes
    app.include_router(tracking_router, prefix=api_v1_prefix)

    # Admin routes
    app.include_router(admin_router, prefix=api_v1_prefix)

    # Fare estimation routes
    app.include_router(fare_router, prefix=api_v1_prefix)

    # WebSocket tracking stream
    app.add_api_websocket_route("/ws/tracking/{booking_id}", tracking_websocket)

    # Serve the built React frontend at /app (when frontend/dist exists)
    from pathlib import Path
    from fastapi.staticfiles import StaticFiles

    dist_dir = Path(__file__).resolve().parent.parent / "frontend" / "dist"
    if (dist_dir / "index.html").is_file():
        app.mount("/app", StaticFiles(directory=str(dist_dir), html=True), name="frontend")

    # Health check endpoint
    @app.get(f"{api_v1_prefix}/health", tags=["Health"])
    async def health_check():
        from app.database import fetch_one
        from app.utils.cache import cache

        db_ok = False
        try:
            row = await fetch_one("SELECT 1 AS ok")
            db_ok = bool(row and row.get("ok") == 1)
        except Exception:
            db_ok = False
        cache_ok = cache.is_connected()
        return {
            "status": "healthy" if db_ok else "degraded",
            "service": "cargo-transportation-api",
            "version": settings.APP_VERSION,
            "database": "connected" if db_ok else "disconnected",
            "cache": "connected" if cache_ok else "disconnected",
        }

    # Root endpoint
    @app.get("/", tags=["Root"])
    async def root():
        return {
            "message": "Cargo Transportation API",
            "version": settings.APP_VERSION,
            "docs": "/api/docs"
        }

    return app


# Create app instance
app = create_app()


if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG
    )
