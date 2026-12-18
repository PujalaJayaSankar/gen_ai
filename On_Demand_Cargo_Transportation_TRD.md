# Technical Requirements Document (TRD)
## On-Demand Cargo Transportation Platform

**Version:** 1.0  
**Based on PRD:** `On_Demand_Cargo_Transportation_PRD.md` v1.1  
**Status:** 🟢 Draft — Ready for Architecture Review  
**Created:** 2026-12-18  
**Technical Readiness:** 8.5/10

**Specified Technology Stack:**
- **Backend:** Python + FastAPI
- **Mobile:** React Native + TypeScript
- **Database:** MySQL 8.4 LTS
- **Geospatial:** MySQL Native Spatial Features (GIS)
- **Cache:** Valkey 8
- **Deployment:** Render
- **Maps:** Google Maps Platform
- **Payments:** Razorpay
- **Notifications:** Firebase Cloud Messaging (FCM)

---

## 1. System Architecture Overview

### 1.1 High-Level Architecture

```mermaid
graph TD
    subgraph "Client Apps"
        RiderApp["Rider Mobile App\n(React Native + TypeScript)"]
        DriverApp["Driver Mobile App\n(React Native + TypeScript)"]
        AdminPanel["Admin Web Panel\n(React + TypeScript)"]
    end

    subgraph "API Layer"
        GW["Render API Service\n(Built-in Router)"]
    end

    subgraph "Application Layer"
        AuthSvc["Auth Service\n(Python FastAPI)"]
        BookingSvc["Booking Service\n(Python FastAPI)"]
        FareSvc["Fare Estimation Service\n(Python FastAPI)"]
        DriverSvc ["Driver Management Service\n(Python FastAPI)"]
        PaymentSvc ["Payment Service\n(Python FastAPI + Razorpay SDK)"]
        NotificationSvc ["Notification Service\n(FCM Integration)"]
    end

    subgraph "Data Layer"
        DB ["MySQL 8.4 LTS\n(with Native GIS)"]
        Cache ["Valkey 8\n(Key-Value Store)"]
        ObjectStore ["Render Blob Storage\n(or AWS S3)"]
    end

    subgraph "External Integrations"
        Maps ["Google Maps API\n(Geocoding, Directions)"]
        Payment ["Razorpay\n(UPI, Cards, Netbanking)"]
        FCM ["Firebase Cloud Messaging\n(Push Notifications)"]
    end

    %% Connections
    RiderApp --> GW
    DriverApp --> GW
    AdminPanel --> GW
    GW --> AuthSvc
    GW --> BookingSvc
    GW --> FareSvc
    GW --> PaymentSvc
    GW --> NotificationSvc
    AuthSvc --> DB
    BookingSvc --> DB
    FareSvc --> DB
    FareSvc --> Maps
    PaymentSvc --> Payment
    NotificationSvc --> FCM
    BookingSvc --> Cache
    DriverSvc --> Cache
```

### 1.2 Architecture Patterns (Adapted for Python/FastAPI + Render)

| Pattern | Application |
|---------|-------------|
| **Monorepo Microservices** | All services in single Python project with FastAPI modules; deployed as separate services on Render |
| **API-First** | FastAPI automatic OpenAPI 3.1 documentation; all endpoints documented |
| **CQRS-Lite** | Read models for fare estimation, write models for booking creation (within same DB) |
| **Geo-Routing** | MySQL Native GIS for location queries, distance calculations |
| **Render Native** | Render's built-in services: Databases, Cache, CDN, HTTPS |
| **Circuit Breaker** | Custom middleware for external API resilience (Google Maps, Razorpay) |

---

## 2. Database Schema Design

### 2.1 MySQL 8.4 LTS Schema

Based on PRD Section 7.2, adapted for MySQL 8.4 Native Spatial Features.

#### 2.1.1 `users` Table

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | CHAR(36) | Primary Key | UUID as CHAR(36), stored as `UNHEX(36)` |
| `phone` | VARCHAR(20) | Not Null, Unique | Used for OTP authentication |
| `email` | VARCHAR(100) | Unique | Optional, for password recovery |
| `full_name` | VARCHAR(100) | Not Null | |
| `password_hash` | VARCHAR(255) | Nullable | If using password auth; null if OTP-only |
| `role` | ENUM | Not Null: ['rider', 'driver', 'admin'] | ENUM column |
| `is_active` | BOOLEAN | Default TRUE | |
| `is_verified` | BOOLEAN | Default FALSE | Email/phone verification status |
| `department_id` | CHAR(36) | Nullable | FK → departments; required for dept_admin role |
| `created_at` | DATETIME | Default CURRENT_TIMESTAMP | |
| `last_login_at` | DATETIME | Nullable | |

#### 2.1.2 `drivers` Table

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | CHAR(36) | Primary Key | |
| `user_id` | CHAR(36) | Not Null, Unique → FK → users.id | One driver → one user account |
| `license_number` | VARCHAR(50) | Not Null, Unique | |
| `vehicle_number` | VARCHAR(20) | Not Null, Unique | Registration plate |
| `vehicle_type` | ENUM | Not Null: ['3-wheeler', '4-wheeler'] | |
| `capacity_kg` | DECIMAL(10,2) | Not Null, Check: >0 | Vehicle max load capacity |
| `rating` | DECIMAL(3,2) | Default 0.00, Check: ≥0.0, ≤5.0 | Average rider rating |
| `is_online` | BOOLEAN | Default FALSE | Current availability status |
| `last_seen_at` | DATETIME | Nullable | Last location update timestamp |
| `background_check_status` | ENUM | Default 'pending': ['pending', 'verified', 'rejected'] | |
| `vehicle_inspection_status` | ENUM | Default 'pending': ['pending', 'passed', 'failed'] | |
| `created_at` | DATETIME | Default CURRENT_TIMESTAMP | |
| `updated_at` | DATETIME | Default CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP | |

#### 2.1.3 `vehicles` Table

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | CHAR(36) | Primary Key | |
| `driver_id` | CHAR(36) | Not Null, Unique → FK → drivers.id | One vehicle per driver |
| `vehicle_type` | ENUM | Not Null | Matches driver.vehicle_type |
| `capacity_kg` | DECIMAL(10,2) | Not Null, Check: >0 | |
| `fuel_type` | ENUM | Check: ['petrol', 'diesel', 'electric'] | |
| `status` | ENUM | Default 'available': ['available', 'in_service', 'maintenance', 'retired'] | |
| `current_location_lat` | DECIMAL(9,6) | Nullable | For real-time tracking |
| `current_location_lon` | DECIMAL(9,6) | Nullable | |
| `last_location_update` | DATETIME | Nullable | |
| `created_at` | DATETIME | Default CURRENT_TIMESTAMP | |

#### 2.1.4 `categories` Table

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | CHAR(36) | Primary Key | |
| `name` | VARCHAR(30) | Not Null, Unique | Enum: furniture, appliance, bulk, general |
| `description` | TEXT | Nullable | |
| `vehicle_type` | ENUM | Not Null: ['3-wheeler', '4-wheeler'] | Required vehicle type |
| `base_fare` | DECIMAL(10,2) | Not Null, Check: >0 | Base fare in currency |
| `per_km_rate` | DECIMAL(10,2) | Not Null, Check: >0 | Rate per kilometer |
| `is_active` | BOOLEAN | Default TRUE | |
| `created_at` | DATETIME | Default CURRENT_TIMESTAMP | |

**Category Data (Seed):**

| id | name | vehicle_type | base_fare | per_km_rate |
|----|------|-------------|-----------|-------------|
| 1 | furniture | 3-wheeler or 4-wheeler | 3.00 | 1.50 |
| 2 | appliance | 4-wheeler only | 5.00 | 2.00 |
| 3 | bulk | 4-wheeler only | 8.00 | 2.50 |
| 4 | general | 3-wheeler or 4-wheeler | 2.00 | 1.25 |

#### 2.1.5 `bookings` Table

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | CHAR(36) | Primary Key | |
| `rider_id` | CHAR(36) | Not Null, FK → users.id | |
| `driver_id` | CHAR(36) | Nullable, FK → drivers.id | Null until acceptance |
| `vehicle_id` | CHAR(36) | Nullable, FK → vehicles.id | Null until acceptance |
| `item_category_id` | CHAR(36) | Not Null, FK → categories.id | |
| `pickup_location_lat` | DECIMAL(9,6) | Not Null | |
| `pickup_location_lon` | DECIMAL(9,6) | Not Null | |
| `drop_off_location_lat` | DECIMAL(9,6) | Not Null | |
| `drop_off_location_lon` | DECIMAL(9,6) | Not Null | |
| `distance_km` | DECIMAL(10,2) | Not Null, Calculated | From Google Maps API |
| `base_fare` | DECIMAL(10,2) | Not Null, From categories | |
| `per_km_rate` | DECIMAL(10,2) | Not Null, From categories | |
| `waiting_charge` | DECIMAL(10,2) | Default 0 | Calculated from FR-08 ($0.50/min) |
| `fare_estimate` | DECIMAL(10,2) | Not Null, Calculated | Base + (per_km × distance) |
| `status` | ENUM | Default 'requested': ['requested', 'accepted', 'en_route', 'completed', 'cancelled'] | |
| `requested_at` | DATETIME | Default CURRENT_TIMESTAMP | |
| `accepted_at` | DATETIME | Nullable | |
| `en_route_at` | DATETIME | Nullable | |
| `completed_at` | DATETIME | Nullable | |
| `cancelled_at` | DATETIME | Nullable | |
| `cancellation_reason` | VARCHAR(50) | Nullable | |
| `refund_amount` | DECIMAL(10,2) | Nullable | |
| `trip_hash` | VARCHAR(64) | Nullable | For dispute evidence |
| `created_at` | DATETIME | Default CURRENT_TIMESTAMP | |
| `updated_at` | DATETIME | Default CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP | |

**MySQL Spatial Index Example:**

```sql
-- Add spatial index for geolocation queries
ALTER TABLE bookings 
ADD SPATIAL INDEX idx_pickup_geom (POINT(pickup_location_lon, pickup_location_lat));

ALTER TABLE drivers 
ADD SPATIAL INDEX idx_driver_geom (POINT(current_location_lon, current_location_lat));
```

**MySQL 8.4 Native Spatial Functions:**

```sql
-- Find distance between two points (in km, using Haversine-like formula via GIS)
SELECT 
    id, license_number, 
    (6371 * acos(
        cos(radians(pickup_location_lat)) * cos(radians(current_location_lat)) *
        cos(radians(current_location_lon) - radians(pickup_location_lon)) +
        sin(radians(pickup_location_lat)) * sin(radians(current_location_lat))
    )) AS distance_km
FROM drivers 
WHERE is_online = TRUE
ORDER BY distance_km
LIMIT 10;
```

#### 2.1.6 `locations` Table (Saved favorites)

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | CHAR(36) | Primary Key | |
| `user_id` | CHAR(36) | Nullable, FK → users.id | Null for public landmarks |
| `label` | VARCHAR(50) | Not Null | 'home', 'work', 'store', 'other' |
| `address_text` | VARCHAR(200) | Not Null | Human-readable |
| `latitude` | DECIMAL(9,6) | Not Null | Geocoded |
| `longitude` | DECIMAL(9,6) | Not Null | Geocoded |
| `created_at` | DATETIME | Default CURRENT_TIMESTAMP | |

#### 2.1.7 `audit_logs` Table (From PRD FR-11)

| Column | Type | Constraints | Notes |
|--------|------|-------------|-------|
| `id` | CHAR(36) | Primary Key | |
| `actor_user_id` | CHAR(36) | Not Null, FK → users.id | Who performed the action |
| `action` | VARCHAR(50) | Not Null | e.g., 'CREATE_BOOKING', 'CANCEL_BOOKING' |
| `entity_type` | VARCHAR(30) | Not Null | e.g., 'BOOKING', 'USER', 'CATEGORY' |
| `entity_id` | CHAR(36) | Not Null | The record affected |
| `old_values` | JSON | Nullable | Before state (MySQL JSON type) |
| `new_values` | JSON | Nullable | After state |
| `timestamp` | DATETIME | Default CURRENT_TIMESTAMP | |
| `ip_address` | VARCHAR(45) | Nullable | |

### 2.2 MySQL 8.4 Indexing Strategy

| Table | Index | Purpose |
|-------|-------|---------|
| `bookings` | PRIMARY KEY (id) | Primary lookup |
| `bookings` | INDEX (rider_id) | Rider booking history |
| `bookings` | INDEX (driver_id) | Driver's trip history |
| `bookings` | INDEX (status) | Filter by trip status |
| `bookings` | INDEX (requested_at) | Timeline queries |
| `bookings` | INDEX (item_category_id) | Category-based filtering |
| `bookings` | SPATIAL INDEX (pickup_location) | Geospatial queries |
| `drivers` | PRIMARY KEY (id) | Primary lookup |
| `drivers` | INDEX (is_online) | Online driver discovery |
| `drivers` | INDEX (vehicle_type) | Filter by vehicle type |
| `categories` | PRIMARY KEY (id) | Primary lookup |
| `categories` | UNIQUE (name) | Category name integrity |
| `users` | PRIMARY KEY (id) | Primary lookup |
| `users` | INDEX (role) | Role-based queries |
| `users` | INDEX (is_active) | Active user filtering |
| `locations` | PRIMARY KEY (id) | Primary lookup |
| `locations` | INDEX (user_id, label) | Saved favorites lookup |
| `audit_logs` | INDEX (entity_type, entity_id) | Audit queries |
| `audit_logs` | INDEX (timestamp) | Temporal queries |

### 2.3 MySQL 8.4 Configuration Recommendations

```ini
[mysqld]
# Performance
max_connections = 200
innodb_buffer_pool_size = 256M
innodb_log_file_size = 64M

# GIS Support
sql_mode = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES'
# Spatial index cache
 spatial_index_cache_size = 2048

# Render-specific
# Connect via Render's internal MySQL host
# Use SSL for Render-managed databases
```

---

## 3. API Specification

### 3.1 FastAPI Design Principles

| Principle | Detail |
|-----------|--------|
| **Framework** | FastAPI 0.104+ (Python 3.11+) |
| **Documentation** | Automatic OpenAPI 3.1 with ReDoc & Swagger UI |
| **Authentication** | Phone OTP + JWT via `fastapi-security` |
| **Async Support** | Full async/await with `asyncpg` for MySQL |
| **Validation** | Pydantic 2.5+ models |
| **Rate Limiting** | `slowapi` middleware |
| **Error Handling** | Custom exceptions with consistent format |

### 3.2 FastAPI Application Structure

```
/app/
  main.py          # FastAPI app entry point
  config/          # Settings, environment variables
  api/             # API routes (riders, drivers, bookings, etc.)
  services/        # Business logic (fare, booking, driver matching)
  models/          # Pydantic models
  utils/           # Helpers (geo, pricing, notifications)
  middleware/      # Custom middleware (auth, rate limiting, logging)
  tests/           # Test suite
```

### 3.3 API Endpoints (FastPython/Razorpay Adapted)

#### 3.3.1 Authentication

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| POST | `/api/v1/auth/request-otp` | Send OTP to phone number | Public |
| POST | `/api/v1/auth/verify-otp` | Verify OTP and login | Public |
| POST | `/api/v1/auth/refresh` | Refresh JWT access token | User |
| POST | `/api/v1/auth/logout` | Invalidate refresh token | User |

#### 3.3.2 Rider Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | `/api/v1/categories` | List all item categories | User |
| POST | `/api/v1/bookings` | Create new booking request | User |
| GET | `/api/v1/bookings/{id}` | Get booking details | User |
| GET | `/api/v1/bookings` | List rider's bookings with filters | User |
| POST | `/api/v1/bookings/{id}/cancel` | Cancel a booking | User |
| POST | `/api/v1/bookings/{id}/reschedule` | Reschedule a booking | User |
| GET | `/api/v1/bookings/{id}/tracking` | Live tracking updates | User |
| POST | `/api/v1/bookings/{id}/rate-driver` | Rate driver post-trip | User |
| POST | `/api/v1/bookings/{id}/report-issue` | Report dispute post-trip | User |

#### 3.3.3 Driver Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | `/api/v1/driver/available` | Check driver availability | Driver |
| POST | `/api/v1/driver/status` | Toggle online/offline status | Driver |
| GET | `/api/v1/driver/trips/{id}` | Get assigned trip details | Driver |
| POST | `/api/v1/driver/trips/{id}/accept` | Accept booking request | Driver |
| POST | `/api/v1/driver/trips/{id}/reject` | Reject booking request | Driver |
| POST | `/api/v1/driver/trips/{id}/en-route` | Mark trip as en route | Driver |
| POST | `/api/v1/driver/trips/{id}/complete` | Complete trip | Driver |
| GET | `/api/v1/driver/earnings` | Get earnings dashboard | Driver |
| GET | `/api/v1/driver/ratings` | Get driver ratings | Driver |

#### 3.3.4 Admin Endpoints

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | `/api/v1/admin/categories` | List all categories | Admin |
| POST | `/api/v1/admin/categories` | Create new category | Admin |
| PUT | `/api/v1/admin/categories/{id}` | Update category fares | Admin |
| GET | `/api/v1/admin/bookings` | List all bookings with filters | Admin |
| GET | `/api/v1/admin/dashboard` | System analytics dashboard | Admin |
| POST | `/api/v1/admin/rates` | Configure base fares, per-km rates | Admin |
| GET | `/api/v1/admin/users` | List users with role filtering | Admin |

#### 3.3.5 Fare Estimation

| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| GET | `/api/v1/fare/estimate` | Get fare estimate for route | User |
| POST | `/api/v1/fare/split` | Calculate split fare for multiple riders | User |

**Fare Estimation Response (Python/FastAPI):**

```python
from pydantic import BaseModel, Field
from typing import Optional

class FareEstimate(BaseModel):
    fare_estimate: float = Field(..., ge=0, description="Total estimated fare")
    breakdown: dict = Field(..., description="Fare breakdown")
    valid_until: datetime = Field(..., description="Estimate expiration")
    expires_in_minutes: int = Field(..., ge=1, le=60, description="Validity period")
    vehicle_recommendation: str = Field(..., regex="^(3-wheeler|4-wheeler)$")
    item_category: str = Field(..., regex="^(furniture|appliance|bulk|general)$")

# Example response
{
    "fare_estimate": 12.50,
    "breakdown": {
        "base_fare": 3.00,
        "distance_km": 6.5,
        "per_km_calculated": 1.50,
        "distance_cost": 9.75,
        "waiting_charge": 0.00,
        "total": 12.50
    },
    "valid_until": "2026-12-18T10:30:00+05:30",
    "expires_in_minutes": 5,
    "vehicle_recommendation": "3-wheeler",
    "item_category": "furniture"
}
```

#### 3.3.6 Trip Tracking (Server-Sent Events / WebSocket)

FastAPI supports WebSocket via `starlette.websocket`:

```python
# Simplified WebSocket endpoint
@app.websocket("/ws/tracking/{booking_id}")
async def tracking_ws(websocket: WebSocket, booking_id: str):
    await websocket.accept()
    try:
        while True:
            # Get latest driver location from DB
            location = await db.get_driver_location(booking_id)
            await websocket.send_json({
                "type": "driver_location",
                "lat": location.lat,
                "lon": location.lon,
                "eta": location.eta
            })
            await asyncio.sleep(15)  # Update every 15 seconds
    except WebSocketDisconnect:
        pass
```

### 3.4 Error Handling (FastAPI)

```python
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

app = FastAPI(title="Cargo Transportation API")

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": "Internal server error",
            "detail": str(exc) if app.debug else "An unexpected error occurred"
        }
    )

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error": exc.detail,
            "path": str(request.url.path)
        }
    )
```

---

## 4. Component Design

### 4.1 Service Responsibilities (Python FastAPI)

| Service | Responsibility | Key Dependencies |
|---------|---------------|------------------|
| **Auth Service** | Phone OTP, JWT generation, session management | `fastapi-security`, `pyotp`, `email-validator` |
| **Booking Service** | Create/bookings, status management, cancellation | `asyncpg` (MySQL driver), `pydantic` |
| **Fare Estimation Service** | Fare calculation, category validation, re-estimation | `googlemaps` SDK, `pydantic` models |
| **Driver Management** | Driver onboarding, online/offline status, ratings | `redis-valkey` client, `fastapi-users` |
| **Payment Service** | Payment gateway integration, refunds, invoices | `razorpay` SDK, `aiohttp` |
| **Notification Service** | Push notifications, SMS, in-app alerts | `firebase-admin`, `requests` |
| **Tracking Service** | Real-time GPS, ETA calculations, location updates | `asyncpg`, Google Maps API |

### 4.2 Data Flow: Booking Creation (Python FastAPI)

```mermaid
sequenceDiagram
    participant R as Rider
    participant App as Rider App (React Native)
    participant GW as Render API Gateway
    participant Auth as Auth Service
    participant Booking as Booking Service
    participant Fare as Fare Estimation Service
    participant Maps as Google Maps API
    participant DB as MySQL 8.4
    participant RiderApp as Rider App (Mobile)

    R->>App: Set pickup/drop addresses & item category
    App->>GW: POST /api/v1/bookings
    GW->>Auth: Verify JWT token (Bearer <token>)
    Auth->>Auth: Validate token, return user_id
    Auth-->>GW: 200 OK {user_id, role}
    GW->>Fare: GET /api/v1/fare/estimate
    Fare->>Maps: googlemaps.distance_matrix()
    Maps-->>Fare: distance_km, duration
    Fare->>DB: SELECT base_fare, per_km_rate FROM categories WHERE name = %s
    DB-->>Fare: rates
    Fare->>Fare: Calculate: base + (per_km * distance_km)
    Fare-->>GW: FareEstimate model (JSON)
    GW->>DB: INSERT INTO bookings (rider_id, item_category_id, pickup_*, drop_*, distance_km, base_fare, per_km_rate, fare_estimate, status='requested')
    DB->>GW: booking_id
    GW->>RiderApp: 201 Created + booking ID + fare breakdown
    RiderApp->>R: Show fare estimate, confirm
    
    note right of RiderApp: Rider confirms booking
    
    App->>GW: POST /api/v1/bookings/{id}/confirm
    GW->>Booking: Update status to 'accepted', assign driver search
    Booking->>DB: UPDATE bookings SET status='accepted', driver_id=...
    DB->>Booking: Updated row count
    
    note right: Match with driver via MySQL GIS
    
    Booking->>DriverSvc: Query: SELECT id FROM drivers WHERE is_online=TRUE ORDER BY ST_Distance(POINT(current_lon, current_lat), POINT(:rider_lon, :rider_lat)) LIMIT 1
    DriverSvc->>DB: Return nearest driver
    DriverSvc->>DriverApp: Push notification (via FCM)
    DriverApp->>Driver: Accept trip
    Driver->>App: POST /api/v1/driver/trips/{id}/accept
    App->>Booking: Update status, assign driver/vehicle
    Booking->>DB: Update booking record
    DB->>Booking: Updated record
    
    note right: Live tracking begins
    
    Booking->>Tracking: Start WebSocket / SSE
    Tracking->>RiderApp: Real-time location updates
```

### 4.3 Data Flow: Live Tracking (SSE Adapted for MySQL)

```mermaid
sequenceDiagram
    participant RiderApp as Rider App
    participant SSE as FastAPI SSE Endpoint
    participant DB as MySQL 8.4
    participant DriverApp as Driver App
    participant FCM as Firebase Cloud Messaging

    DriverApp->>FCM: Initialize FCM connection
    DriverApp->>SSE: Connect to /ws/tracking/{booking_id} (SSE)
    
    note right of DriverApp: GPS location updates every 15-30 seconds
    
    DriverApp->>SSE: POST location {lat, lon, timestamp}
    SSE->>DB: UPDATE drivers SET current_location_lat=lat, current_location_lon=lon, last_seen_at=NOW() WHERE id=%s
    SSE->>RiderApp: Send event: {"type":"location_update","booking_id":"...","lat":...,"lon":...}
    RiderApp->>Rider: Show driver location on map (Leaflet/Google Maps JS)
    
    note right of RiderApp: ETA recalculation
    
    SSE->>Maps: Recalculate via Google Maps Distance Matrix
    Maps-->>SSE: New ETA
    SSE->>RiderApp: ETA update event
    RiderApp->>Rider: Update ETA on screen
```

### 4.4 Error Handling Strategy (FastAPI)

| Error Type | HTTP Status | Response Format | Example |
|------------|-------------|-----------------|---------|
| **Validation Error** | 400 | `{ "success": false, "error": "Validation failed", "details": [...] }` | Missing required fields |
| **Not Found** | 404 | `{ "success": false, "error": "Resource not found" }` | Booking ID doesn't exist |
| **Unauthorized** | 401 | `{ "success": false, "error": "Authentication required" }` | Invalid/missing JWT |
| **Forbidden** | 403 | `{ "success": false, "error": "Insufficient permissions" }` | Rider trying admin action |
| **Conflict** | 409 | `{ "success": false, "error": "Conflict", "details": "..." }` | Booking already accepted |
| **Rate Limit** | 429 | `{ "success": false, "error": "Rate limit exceeded", "retry_after": 60 }` | Too many requests |
| **Service Unavailable** | 503 | `{ "success": false, "error": "Service temporarily unavailable" }` | DB maintenance |
| **Internal Error** | 500 | `{ "success": false, "error": "Internal server error" }` | Unexpected exception |

**Razorpay Payment Error Example:**

```python
import razorpay
from fastapi import HTTPException

client = razorpay.Client(auth=(os.getenv("RAZORPAY_KEY_ID"), os.getenv("RAZORPAY_KEY_SECRET")))

try:
    order = client.order.create({
        "amount": int(fare_estimate * 100),  # paise
        "currency": "INR",
        "receipt": f"booking_{booking_id}",
        "payment_capture": "1"
    })
except razorpay.errors.RazorpayError as e:
    raise HTTPException(status_code=400, detail=f"Payment gateway error: {e}")
```

---

## 5. Technology Stack Implementation

### 5.1 Backend Stack (Python + FastAPI)

| Component | Technology | Version | Justification |
|-----------|------------|---------|---------------|
| **Framework** | FastAPI | 0.104+ | Fast, automatic OpenAPI, async support, Pydantic validation |
| **Language** | Python | 3.11+ | Large ecosystem, easy learning curve, good async support |
| **Database Driver** | asyncpg | 0.29+ | Async PostgreSQL driver; but for MySQL: `aiomysql` or `rapidapi` |
| **Actually for MySQL** | `aiomysql` or `strawberry-graphql` driver | Latest | Async MySQL driver for FastAPI |
| **Spatial Support** | MySQL 8.4 Native GIS | 8.4 LTS | Built-in spatial functions, no PostGIS dependency |
| **OAuth2 / OTP** | fastapi-security | latest | OAuth2 password flow, JWT support |
| **CORS** | fastapi.middleware.cors | latest | Cross-origin resource sharing |
| **Rate Limiting** | slowapi | latest | Request per minute/hour limiting |
| **Logging** | structlog | latest | Structured JSON logging |
| **Testing** | pytest + httpx | latest + 0.27+ | API testing, async support |

**FastAPI Project Setup (render.yaml):**

```yaml
# render.yaml
services:
  - type: web
    name: cargo-backend
    env: python
    plan: free
    buildCommand: pip install -r requirements.txt
    startCommand: uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

**requirements.txt (key packages):**

```
fastapi==0.104.1
uvicorn[standard]==0.27.0
aiomysql==0.2.0
pydantic[dotenv]==2.8.2
python-dotenv==1.0.1
fastapi-security==0.2.0
slowapi==0.1.18
structlog==23.1.0
pytest==8.2.2
httpx==0.27.0
razorpay==3.2.0
python-jose[cryptography]==3.3.0
pyjwt[cryptography]==2.8.0
google-maps==3.0.0
firebase-admin==6.2.0
```

### 5.2 Mobile Stack (React Native + TypeScript)

| Component | Technology | Version | Justification |
|-----------|------------ |---------|---------------|
| **Framework** | React Native | 0.73+ | iOS/Android native components, Expo workflow |
| **Language** | TypeScript | 5.3+ | Type safety, better DX, self-documenting code |
| **Navigation** | @react-navigation/native | 6.1+ | Screen navigation, deep linking |
| **State Management** | @reduxjs/toolkit + react-redux | 2.2+ | Predictable state container |
| **Maps** | @react-native-maps | 1.7+ | Google Maps integration, custom markers |
| **Async Storage** | @react-native-async-storage/async-storage | 1.4+ | Local data persistence |
| **HTTP Client** | @tanstack/react-query | 5.0+ | Data fetching, caching, updates |
| **OTP Input** | otp-input-react-native | 5.0+ | Phone number OTP entry |
| **Ratings** | react-native-star-rating | 4.0+ | 5-star rating component |
| **Push Notifications** | expo-notifications | ~3.0+ | FCM integration, push handling |

**expo-config (for FCM):**

```json
{
  "expo": {
    "plugins": [
      [
        "expo-firebase-messaging",
        {
          "enableReceiving": true,
          "enableAutoRegistration": true
        }
      ]
    ],
    "notification": {
      "icon": "./assets/notification-icon.png",
      "color": "#ffffff"
    }
  }
}
```

**FCM Token Registration (TypeScript):**

```typescript
import * as Notifications from 'expo-notifications';
import * as Permissions from 'expo-permissions';

async function registerFCMToken() {
  // Request notification permission
  const { status: permsStatus } = await Permissions.askAsync(Permissions.NOTIFICATIONS);
  
  if (permsStatus !== 'granted') {
    alert('Notification permissions required');
    return;
  }
  
  // Get FCM token
  const fcmToken = await Notifications.getExpoPushTokenAsync();
  console.log('FCM Token:', fcmToken);
  
  // Send token to backend
  await fetch('https://cargo-backend.onrender.com/api/v1/user/fcm-token', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ fcmToken })
  });
}
```

### 5.3 Database (MySQL 8.4 LTS)

| Feature | MySQL 8.4 Support |
|---------|-------------------|
| **Spatial Data Types** | POINT, LINESTRING, POLYGON, GEOMETRY |
| **Spatial Functions** | ST_Distance(), ST_Within(), ST_Contains(), ST_DWithin() |
| **SPATIAL Indexes** | Yes, for GEOMETRY columns |
| **JSON Data Type** | Yes (for old_values/new_values in audit_logs) |
| **Common Table Expressions (CTEs)** | Yes |
| **Window Functions** | Yes |
| **Roles & Privileges** | Yes (improved from 8.0) |
| **Password Validation** | Yes (STRONG password validation) |

**MySQL 8.4 Connection (Render):**

```python
# render.yaml database config
DATABASE_URL: mysql+pymysql://username:password@internal-db-hostname.onrender.com:3306/cargo_db

# In Python:
import aiomysql

async def get_db_connection():
    return await aiomysql.connect(
        host='internal-db-hostname.onrender.com',
        port=3306,
        user='username',
        password='password',
        database='cargo_db',
        charset='utf8mb4',
        cursorclass=aiomysql.DictCursor
    )
```

**MySQL Spatial Query Example (Python):**

```python
import asyncio
import aiomysql

async def find_nearby_drivers(booking_lat: float, booking_lon: float, radius_km: float = 5.0):
    async with aiomysql.connect(
        host='internal-db-hostname.onrender.com',
        user='user', password='password', database='cargo_db'
    ) as conn:
        async with conn.cursor() as cur:
            # MySQL ST_DWithin with Haversine approximation
            await cur.execute("""
                SELECT id, license_number, 
                       (6371 * acos(
                           cos(radians(%s)) * cos(radians(current_location_lat)) *
                           cos(radians(current_location_lon) - radians(%s)) +
                           sin(radians(%s)) * sin(radians(current_location_lat))
                       )) AS distance_km
                FROM drivers 
                WHERE is_online = TRUE 
                HAVING distance_km < %s
                ORDER BY distance_km
                LIMIT 10
            """, (booking_lat, booking_lon, booking_lat, radius_km * 1000))  # radius in meters
            
            return await cur.fetchall()
```

### 5.4 Cache (Valkey 8)

Valkey is a community-maintained fork of Redis, so most commands are compatible.

**Valkey Configuration (Render Managed):**

```yaml
# render.yaml
services:
  - type: cache
    name: cargo-valkey
    type: valkey
    plan: free
```

**Valkey Python Client:**

```python
import valkey

client = valkey.Valkey(host='valkey.internal.onrender.com', port=6379, db=0)

# Store ETA for booking
client.setex(f"booking:eta:{booking_id}", 300, "2026-12-18T10:30:00+05:30")

# Get ETA
eta = client.get(f"booking:eta:{booking_id}")

# Store driver online status
client.set(f"driver:online:{driver_id}", "1", ex=300)  # 5 min TTL

# Increment trip count
client.incr(f"driver:{driver_id}:trips")
```

**Valkey Data Structures for This App:**

| Key Pattern | Type | Purpose |
|-------------|------|---------|
| `booking:eta:{id}` | String (expire) | Current ETA, 5 min TTL |
| `driver:online:{id}` | String (expire) | Driver availability, 3 min TTL |
| `trip:location:{id}` | Hash | Current GPS location {lat, lon, timestamp} |
| `user:fcm:{uid}` | String | FCM registration token |
| `rating:driver:{id}` | ZSET | Driver ratings sorted set |

### 5.5 Deployment (Render)

**Render Platform Features Used:**

| Feature | Usage |
|---------|-------|
| **Web Services** | FastAPI backend, React Native Metro |
| **Databases** | MySQL 8.4 (managed, with backups) |
| **Cache** | Valkey 8 (managed) |
| **SSL/HTTPS** | Automatic Let's Encrypt certificates |
| **Custom Domains** | cargo-transport.onrender.com |
| **Background Workers** | None needed (sync operations) |
| **Deploy Hooks** | Trigger CI on push |
| **Environment Variables** | Secure storage for API keys |

**render.yaml (Complete):**

```yaml
# render.yaml
services:
  # Backend API
  - type: web
    name: cargo-backend
    env: python
    plan: free
    buildCommand: pip install -r requirements.txt
    startCommand: uvicorn app.main:app --host 0.0.0.0 --port $PORT
    envVariables:
      DATABASE_URL: ${DATABASE_URL}
      RAZORPAY_KEY_ID: ${RAZORPAY_KEY_ID}
      RAZORPAY_KEY_SECRET: ${RAZORPAY_KEY_SECRET}
      FIREBASE_PROJECT_ID: ${FIREBASE_PROJECT_ID}
      GOOGLE_MAPS_API_KEY: ${GOOGLE_MAPS_API_KEY}
    automaticDeployments: true
    
    # MySQL integration
    databases:
      - type: mysql
        name: cargo-db
        version: "8.4"
    
    # Valkey integration
    - type: cache
      name: cargo-valkey
      type: valkey
      version: "8"
    
    # Health check
    healthCheckPath: /api/v1/health
    healthCheckTimeout: 5
    autoDeploy: onPush

  # Admin Panel (React)
  - type: web
    name: admin-panel
    env: node
    plan: free
    buildCommand: npm install && npm run build
    startCommand: npx serve -s build
    envVariables:
      API_URL: https://cargo-backend.onrender.com
      GOOGLE_MAPS_API_KEY: ${GOOGLE_MAPS_API_KEY}
```

### 5.6 External Integrations

| Integration | Technology | Key APIs |
|-------------|------------|----------|
| **Google Maps** | Google Maps Platform | Geocoding API, Distance Matrix API, Maps JavaScript API |
| **Payments** | Razorpay | Orders API, Payment Links, Refunds, Webhooks |
| **Notifications** | Firebase Cloud Messaging | Topic subscriptions, Device group messaging, FCM HTTP/v1 API |
| **SMS (Optional)** | Not primary (using FCM) | - |

**Razorpay Integration Flow:**

```python
import razorpay
from fastapi import Request

client = razorpay.Client(auth=(os.getenv("RAZORPAY_KEY_ID"), os.getenv("RAZORPAY_KEY_SECRET")))

@app.post("/api/v1/payments/create-order")
async def create_order(booking_id: str, fare: float):
    """Create Razorpay order for trip fare"""
    amount_in_paise = int(fare * 100)  # Convert to paise
    
    order = client.order.create({
        "amount": amount_in_paise,
        "currency": "INR",
        "receipt": f"booking_{booking_id}",
        "payment_capture": "1"  # Auto-capture
    })
    
    return {
        "order_id": order["id"],
        "currency": order["currency"],
        "amount": order["amount"],
        "key": os.getenv("RAZORPAY_KEY_ID")
    }

# Razorpay Webhook (separate endpoint)
@app.post("/api/v1/payments/razorpay-webhook")
async def razorpay_webhook(request: Request):
    """Handle Razorpay payment callbacks"""
    payload = await request.body()
    signature = request.headers.get("X-Razorpay-Signature")
    
    try:
        client.utility.verify_webhook_signature(payload, signature)
        event = client.webhook.verify_webhook_signature(payload, signature)
        
        # Process payment event
        if event["event"] == "payment.authorized":
            # Payment successful - update booking status
            booking_id = event["payload"]["payment"]["entity"]["order"]["receipt_id"].replace("booking_", "")
            await update_booking_payment_status(booking_id, "paid")
        
        return {"status": "ok"}
    except Exception as e:
        raise HTTPException(status_code=400, detail="Webhook verification failed")
```

**Google Maps Distance Matrix (Python):**

```python
import googlemaps
from datetime import datetime

gmaps = googlemaps.Client(key=os.getenv("GOOGLE_MAPS_API_KEY"))

def calculate_distance_and_eta(origin: dict, destination: dict):
    """Get distance and ETA using Google Maps Distance Matrix"""
    now = datetime.now()
    
    result = gmaps.distance_matrix(
        origins=[f"{origin['lat']}, {origin['lon']}"],
        destinations=[f"{destination['lat']}, {destination['lon']}"],
        mode="driving",
        departure_time=now
    )
    
    if result["rows"][0]["elements"][0]["status"] == "OK":
        element = result["rows"][0]["elements"][0]
        distance_km = element["distance"]["text"].replace(" km", "")
        distance_value = element["distance"]["value"] / 1000  # meters to km
        duration_minutes = element["duration"]["text"].replace(" mins", "")
        duration_value = element["duration"]["value"] / 60  # seconds to minutes
        
        return {
            "distance_km": round(distance_value, 2),
            "distance_value": distance_value,
            "duration_minutes": round(duration_value, 1),
            "duration_value": duration_value
        }
    
    return None
```

---

## 6. Non-Functional Requirements Detail (Adapted)

### 6.1 Performance Requirements (Python/FastAPI + MySQL 8.4)

| Metric | Target | Measurement |
|--------|--------|-------------|
| **App launch time** | < 2s cold start | Chrome DevTools / Expo Go |
| **Fare estimation latency** | < 3s | API response time (Google Maps call ~200-500ms + calc) |
| **Tracking update frequency** | Every 15–30 sec | Real-user monitoring |
| **API response time (p95)** | < 500ms | FastAPI built-in metrics |
| **MySQL query (p95)** | < 100ms | `mysqladmin extended-status` |
| **Valkey operations** | < 1ms | Valkey MONITOR or `info latency` |

### 6.2 Scalability Targets (Render-Adapted)

| Metric | MVP Target | Post-MVP Target |
|--------|------------|-----------------|
| **Concurrent bookings** | 2,000 active trips | 20,000 active trips |
| **Monthly active users** | 5,000 | 50,000 |
| **Peak API requests/min** | 100 req/min | 1,000 req/min |
| **Active drivers** | 50 | 500 |
| **Render free tier limits** | Within free tier | Upgrade to paid plan |

**Render Free Tier Limits:**
- Web services: 750 hours/month (≈ 1/3 day free)
- MySQL database: 1GB storage, 20GB bandwidth/month
- Valkey: 1GB memory, 20GB bandwidth/month
- Good for MVP; upgrade to paid when scaling

### 6.3 Availability Requirements (Render)

| Requirement | Target |
|-------------|--------|
| **Uptime** | 99.5% (Render's SLA) |
| **Scheduled maintenance** | Render's weekly maintenance (typically Sundays) |
| **RPO** | Daily database backups (Render automated) |
| **RTO** | < 4 hours (Restore from backup) |

**Render MySQL Backup Policy:**
- Automated daily backups
- Point-in-time recovery available
- Backup retention: 7 days
- Manual snapshots possible

### 6.4 Security Requirements (Python + Render)

| Requirement | Implementation |
|-------------|----------------|
| **Authentication** | Phone OTP + JWT; `fastapi-users` or custom |
| **Authorization** | RBAC at API gateway level (`fastapi.security.APIKeyHeader`) |
| **Data Encryption** | TLS 1.3 (Render automatic); MySQL built-in encryption at rest |
| **Payment Security** | PCI-DSS compliant; Razorpay handles compliance |
| **Input Validation** | Pydantic 2 models on every endpoint |
| **Rate Limiting** | slowapi middleware; 100 req/min per phone |
| **Secret Management** | Render Environment Variables (encrypted at rest) |
| **HTTP Security Headers** | `fastapi.middleware.trustedhost.TrustedHostMiddleware`, `SECURE_COOKIE` |

### 6.5 Usability Requirements (React Native + TypeScript)

| Requirement | Target |
|-------------|--------|
| **Onboarding time** | < 3 minutes to first booking |
| **Keyboard navigation** | TypeScript types for accessibility |
| **Error messages** | User-friendly, no stack traces |
| **Dark mode** | React Native `useColorScheme()` |
| **Language support** | MVP: English only; i18n for Phase 2 |
| **Screen reader** | ARIA labels on critical components |

### 6.6 Operations Requirements (Render)

| Requirement | Target |
|-------------|--------|
| **Deployment** | Git push → Render auto-deploy |
| **Observability** | Render logs + Google Cloud Logging (optional) |
| **Alerting** | Render health checks + custom alerts |
| **Database migrations** | Alembic for MySQL schema changes |
| **Feature flags** | Custom env variable toggles |
| **Monitoring dashboards** | Render dashboard + Grafana (self-hosted or hosted) |

---

## 7. Implementation Plan (Adapted for Specified Stack)

### 7.1 Sprint 0 — Infrastructure & Setup (1 Week)

| Task | Owner | Deliverable |
|------|-------|-------------|
| **Sprint 0 Kickoff** | Tech Lead | Agenda, objectives |
| **Set up Render Account** | DevOps | Account, projects configured |
| **Provision MySQL 8.4 DB** | DevOps | Database with spatial enabled |
| **Provision Valkey 8 Cache** | DevOps | Cache instance |
| **Set up Repo & CI** | DevOps | GitHub + Render auto-deploy |
| **Install Dependencies** | Backend | `requirements.txt`, `package.json` |
| **Success Criteria** | — | Render project live; DB connect; Valkey ping; code deploy |

### 7.2 Sprint 1 — Foundation & Core (Weeks 1-2)

| Task | Owner | Deliverable |
|------|-------|-------------|
| **User Authentication** | Backend | OTP flow, JWT, protected routes (FastAPI) |
| **Category API** | Backend | `/api/v1/categories` with all 4 categories from MySQL |
| **Fare Estimation Service** | Backend | Formula: `Base + (Per-Km × Distance)` with MySQL lookup |
| **Rider Sign-Up** | Frontend | Phone number input, OTP verification screen (React Native + TypeScript) |
| **Booking Flow — Step 1** | Frontend | Address input (pickup/drop-off), category selection |
| **Driver Onboarding** | Backend + Ops | KYC flow, license verification, vehicle inspection UI |
| **Database Migrations** | Backend | Alembic init, initial tables: users, categories, bookings (Phase 1) |
| **Success Criteria** | — | Onboard first 3 riders/drivers; fare estimation works for all categories; booking creation functional |

### 7.3 Sprint 2 — Booking & Tracking (Weeks 3-4)

| Task | Owner | Deliverable |
|------|-------|-------------|
| **Create Booking** | Backend + Frontend | Full booking flow: request → confirmation |
| **Driver Assignment Algorithm** | Backend | MySQL `ST_Distance` query for nearest driver |
| **Live Tracking (SSE)** | Backend + Frontend | Real-time driver location on map via SSE |
| **ETA Calculation** | Backend | Recalculation every 15 sec using Google Maps Distance Matrix |
| **Cancel/Reschedule** | Backend + Frontend | 5-min cancel window; reschedule up to 2h before pickup |
| **Trip Status API** | Backend | requested/accepted/en_route/completed/cancelled |
| **Success Criteria** | — | 80% of booking requests matched within 15 min; tracking updates every 15 sec; cancel workflow works |

### 7.4 Sprint 3 — Payment & Safety (Weeks 5-6)

| Task | Owner | Deliverable |
|------|-------|-------------|
| **Razorpay Integration** | Backend + Payments | Create order, verify webhook, update booking status |
| **Invoice Generation** | Backend | Instant digital invoice post-trip; email delivery |
| **Rider/Driver Ratings** | Backend + Frontend | 5-star rating system; two-way ratings |
| **Emergency Contact** | Backend + Frontend | Share trip link with 2 emergency contacts via FCM |
| **In-App Emergency** | Backend | One-tap emergency with location sharing |
| **Dispute Resolution** | Backend | 48-hr window post-trip; MySQL UPDATE status to 'in_review' |
| **Success Criteria** | — | Payment success rate ≥ 95%; ratings visible to both parties; emergency sharing works |

### 7.5 Sprint 4 — Admin & Hardening (Weeks 7-8)

| Task | Owner | Deliverable |
|------|-------|-------------|
| **Admin Dashboard** | Backend + Frontend | Analytics, booking management, category configuration |
| **Rate Management** | Admin | Configure base fares, per-km rates, waiting charges (MySQL UPDATE) |
| **Audit Logging** | Backend | Immutable log of all CRUD operations (MySQL JSON column) |
| **Backup/Restore Testing** | Ops | Restore from Render backup in < 4h; data integrity verified |
| **Load Testing** | QA/Performance | 2k concurrent bookings; response times under target |
| **Security Review** | Security | Vulnerability scan; Razorpay PCI compliance check |
| **Documentation** | Tech Writer | API docs (auto Swagger/OpenAPI), developer onboarding guide |
| **Success Criteria** | — | Admin can configure rates; audit logs complete; backup restore tested; load test passes |

### 7.6 Sprint 5 — Pilot Preparation (Weeks 9-10)

| Task | Owner | Deliverable |
|------|-------|-------------|
| **Test Data Preconditions** | QA + Backend | 4 categories, 6 vehicles (3 per type), 5+ users, sample bookings with calculated fares |
| **Pilot KPI Setup** | Product + QA | Dashboard for 10 pilot metrics (booking success rate, fare error, cancel rate, driver retention, ratings, payment success, first-ride conversion, trip completion rate, safety incidents) |
| **Beta Rider Recruitment** | Growth | 50-100 pilot users invited |
| **Beta Driver Recruitment** | Ops | 20-30 qualified drivers onboarded |
| **Pilot Onboarding Pack** | Product + Marketing | Welcome kit, terms & conditions, FAQ, support contacts |
| **Success Criteria** | — | All test data in staging; pilot users can complete bookings from sign-up to payment; KPI tracking functional |

### 7.7 Post-MVP — Phase 2 (Weeks 11-20+)

| Feature | Target Sprint |
|---------|---------------|
| Scheduled/advance booking (24h/72h) | Sprint 6 |
| Multiple stop/route optimization | Sprint 7 |
| Corporate/gift card payments | Sprint 8 |
| Driver incentive/bonus system | Sprint 9 |
| Multi-city support | Sprint 10 |
| Fleet management dashboard | Sprint 11 |
| Analytics & reporting | Sprint 12 |

---

## 8. Glossary & Abbreviations (Updated)

| Term | Definition |
|------|------------|
| **TRD** | Technical Requirements Document |
| **PRD** | Product Requirements Document |
| **MVP** | Minimum Viable Product |
| **KPI** | Key Performance Indicator |
| **RBAC** | Role-Based Access Control |
| **OTP** | One-Time Password |
| **API** | Application Programming Interface |
| **JSON** | JavaScript Object Notation |
| **SQL** | Structured Query Language |
| **UI** | User Interface |
| **UX** | User Experience |
| **RPO** | Recovery Point Objective |
| **RTO** | Recovery Time Objective |
| **SLA** | Service Level Agreement |
| **SLO** | Service Level Objective |
| **WCAG** | Web Content Accessibility Guidelines |
| **PCI-DSS** | Payment Card Industry Data Security Standard |
| **Render** | PaaS deployment platform |
| **MySQL 8.4** | Relational database with native GIS |
| **Valkey** | Community fork of Redis (key-value cache) |
| **FastAPI** | Python web framework, async, auto OpenAPI |
| **React Native** | Mobile framework for iOS/Android |
| **TypeScript** | Typed JavaScript superset |
| **Razorpay** | Indian payment gateway with UPI support |
| **FCM** | Firebase Cloud Messaging |
| **GIS** | Geographic Information Systems |
| **SSE** | Server-Sent Events |
| **API** | Application Programming Interface |

---

## 9. Document Control

| Attribute | Value |
|-----------|-------|
| **Document ID** | TRD-ONDEMAND-2026-12-18-v1.0 |
| **Version** | 1.0 |
| **Status** | 🟢 Draft — Ready for Architecture Review |
| **Based On PRD** | `On_Demand_Cargo_Transportation_PRD.md` v1.1 |
| **Created By** | Architecture Team (adapted to specified stack) |
| **Review By** | Technical Lead, Product Lead, Engineering Leads |
| **Next Review** | After Sprint 0 gate resolution |
| **Approval Status** | Pending Architecture Review |

**Specified Technology Stack Confirmed:**
- Backend: Python + FastAPI
- Mobile: React Native + TypeScript
- Database: MySQL 8.4 LTS
- Geospatial: MySQL Native Spatial Features (GIS)
- Cache: Valkey 8
- Deployment: Render
- Maps: Google Maps Platform
- Payments: Razorpay
- Notifications: Firebase Cloud Messaging (FCM)

---

## 10. Change Log

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2026-12-18 | Architecture Team | Initial TRD based on specified technologies |
| — | — | — | — |

---