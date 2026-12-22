# Cargo Transportation API (FastAPI + MySQL 8.4 + Valkey)

Implements the backend in `On_Demand_Cargo_Transportation_TRD.md` section 3.3.

## Setup

```bash
cd gen_ai
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt   # Windows
# source .venv/bin/activate && pip install -r requirements.txt   # Linux/macOS
cp .env.example .env        # fill DATABASE_URL, JWT_SECRET_KEY and API keys
```

Create the database, then run migrations, optional test data, and start the API:

```bash
.venv/Scripts/python -m alembic upgrade head
.venv/Scripts/python -m scripts.seed_test_data     # optional: admin, 6 riders, 6 drivers, 2 bookings
.venv/Scripts/python run.py                        # Windows: selector event loop for MySQL TLS
python run.py                                      # Linux / macOS: use uvicorn directly if you prefer
```

Docs: `http://localhost:8000/api/docs`. Web app: `http://localhost:8000/app/`. Health: `GET /api/v1/health`.

## Run the application (step by step)

1. Go to the backend folder:

   ```bash
   cd gen_ai
   ```

2. Create a virtual environment and install the Python packages:

   ```bash
   python -m venv .venv
   .venv/Scripts/python -m pip install -r requirements.txt
   ```

3. Create `.env` from `.env.example` and fill these values:

   ```bash
   cp .env.example .env
   ```

   - `DATABASE_URL` (MySQL connection string)
   - `JWT_SECRET_KEY` (any long random string)
   - `DATABASE_SSL=true` if your MySQL host needs TLS
   - `DATABASE_POOL_SIZE=2` for small free MySQL hosts
   - API keys for Razorpay, Firebase and Google Maps (optional for now)

4. Create the database on your MySQL host, then create the tables:

   ```bash
   .venv/Scripts/python -m alembic upgrade head
   ```

5. Add test data (admin, 6 riders, 6 drivers, 2 bookings):

   ```bash
   .venv/Scripts/python -m scripts.seed_test_data
   ```

6. Build the web app once (if `frontend/dist` does not exist yet):

   ```bash
   cd frontend
   npm install
   npm run build
   cd ..
   ```

7. Start the API server:

   ```bash
   .venv/Scripts/python run.py
   ```

   On Linux or macOS, use `python run.py` or `uvicorn app.main:app`.

8. Open the app:

   - Web app: `http://localhost:8000/app/`
   - API docs: `http://localhost:8000/api/docs`
   - Health check: `http://localhost:8000/api/v1/health`

9. Sign in with a test phone. The OTP is printed in the server log line `[OTP] Phone: ..., OTP: ...`.

   - Rider: `+910000000201`
   - Driver: `+910000000101`
   - Admin: `+910000000001`

If the server shows MySQL connection errors, restart it. Free MySQL hosts drop idle connections. Run `scripts/reset_otp_limits.py` if a test phone hits the OTP limit.

## Application execution flow

### 1. Startup (what runs when you start `run.py`)

1. `run.py` sets the Windows event loop policy (needed for MySQL TLS), then starts uvicorn.
2. `app/main.py` creates the FastAPI app and registers CORS, rate limit and error handlers.
3. On startup, the app opens the MySQL connection pool (`app/database.py`).
4. The app checks the cache (Valkey/Redis). If it is down, the app continues without cache.
5. Routers under `/api/v1` and the WebSocket `/ws/tracking/{booking_id}` are added.
6. If `frontend/dist/index.html` exists, the built web app is served at `/app`.

### 2. Request flow (every API call)

```
Client (web app or Postman)
  -> CORS + rate limit (100 requests/minute per IP)
  -> Auth check (JWT bearer token, except public routes)
  -> Router (app/api/v1/*.py)
  -> Service (app/services/*.py)  <->  Cache (Valkey, optional)
  -> MySQL (SQLAlchemy async, aiomysql)
  -> JSON response (or error JSON with status code)
```

- Routers only parse the request and call a service.
- Services hold the business rules (fare, booking state, driver actions, payments).
- Models (`app/models`) define the tables. Alembic migrations create them.

### 3. Login flow (OTP + JWT)

1. User sends a phone number to `POST /api/v1/auth/request-otp`.
2. The server saves a 6-digit OTP (valid 5 minutes) and prints it to the log.
3. User sends the phone and OTP to `POST /api/v1/auth/verify-otp`.
4. The server returns an access token (short life) and a refresh token.
5. The client sends `Authorization: Bearer <access_token>` on every protected call.
6. `POST /api/v1/auth/refresh` gives a new access token.

### 4. Booking flow (rider)

1. Rider gets a fare estimate: `GET /api/v1/fare/estimate`.
2. Rider creates a booking: `POST /api/v1/bookings`. The booking starts as `requested`.
3. The server finds the nearest online driver with the right vehicle type and sets `driver_id` on the booking.
4. Driver lists the trip with `GET /api/v1/driver/trips` and accepts it: `POST /api/v1/driver/trips/{id}/accept`. The status changes to `accepted`.
5. Driver moves to en-route, then completes the trip with `/en-route` and `/complete`. The status changes to `en_route` and then `completed`.
6. Driver sends live location to `POST /api/v1/tracking/location`.
7. Rider watches live updates on WebSocket `WS /ws/tracking/{booking_id}?token=<access_token>` or polls `GET /api/v1/bookings/{id}/tracking`.
8. Rider can cancel, reschedule, rate the driver, or report an issue.
9. Driver earnings and ratings come from `GET /api/v1/driver/earnings` and `/driver/ratings`.

### 5. Payment flow (Razorpay)

1. `POST /api/v1/payments/create-order` creates a Razorpay order for a booking.
2. The client pays with Razorpay Checkout and sends the result to `POST /api/v1/payments/verify`.
3. Razorpay calls `POST /api/v1/payments/webhook` to confirm the payment.
4. `GET /api/v1/payments/{booking_id}` shows the payment status.
5. Admin can refund with `POST /api/v1/payments/refund/{booking_id}`.

### 6. Admin flow

1. Admin signs in with the admin phone.
2. Dashboard: `GET /api/v1/admin/dashboard` shows counts and totals.
3. Users: `GET /api/v1/admin/users`.
4. Bookings: `GET /api/v1/admin/bookings`.
5. Rates: `POST /api/v1/admin/rates` sets fare rates; `GET/POST/PUT /api/v1/admin/categories` manages cargo categories.

### 7. One full example: Ramesh books a sofa move

This example follows one trip from start to end. The flow uses the sample data from `seed_test_data.py`.

**The story:** Ramesh (rider phone `+910000000201`) wants to move a sofa in Delhi. Pickup is `28.6139, 77.2090`. Drop is `28.7041, 77.1025`. The category is `cat-furniture`.

#### Step 1. Rider login: ask for an OTP

```http
POST /api/v1/auth/request-otp
Content-Type: application/json

{"phone": "+910000000201"}
```

Response:

```json
{"success": true, "message": "OTP sent successfully", "expires_in": 300}
```

The server writes the OTP to the log: `[OTP] Phone: +910000000201, OTP: 482913`. Read the last number from the log.

#### Step 2. Rider login: verify the OTP and get a token

```http
POST /api/v1/auth/verify-otp
Content-Type: application/json

{"phone": "+910000000201", "otp": "482913"}
```

Response (short form):

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "expires_in": 1800,
  "user": {"id": "...", "phone": "+910000000201", "role": "rider"}
}
```

Keep `access_token` as `RIDER_TOKEN`. Send it on every rider call: `Authorization: Bearer <RIDER_TOKEN>`.

#### Step 3. Rider gets a fare estimate

```http
GET /api/v1/fare/estimate?item_category_id=cat-furniture&pickup_lat=28.6139&pickup_lon=77.2090&drop_lat=28.7041&drop_lon=77.1025
Authorization: Bearer <RIDER_TOKEN>
```

Response (short form):

```json
{
  "fare_estimate": "24.66",
  "breakdown": {
    "base_fare": "3.00",
    "distance_km": "14.44",
    "per_km_rate": "1.50",
    "distance_cost": "21.66",
    "waiting_charge": "0.00",
    "total": "24.66"
  },
  "expires_in_minutes": 5,
  "vehicle_recommendation": "3-wheeler",
  "item_category": "furniture"
}
```

The fare shows how much the trip costs: base fare + (rate per km x distance). The server calculates distance with the Haversine formula (straight-line distance).

#### Step 4. Rider creates the booking

```http
POST /api/v1/bookings
Authorization: Bearer <RIDER_TOKEN>
Content-Type: application/json

{
  "item_category_id": "cat-furniture",
  "pickup_location_lat": "28.6139",
  "pickup_location_lon": "77.2090",
  "drop_off_location_lat": "28.7041",
  "drop_off_location_lon": "77.1025"
}
```

Response `201 Created` (short form):

```json
{
  "id": "8c1f2a5e-3b7d-4e1a-9f52-0d6c7b8a9e10",
  "rider_id": "...",
  "driver_id": "a1b2c3d4-...",
  "status": "requested",
  "fare_estimate": "24.66",
  "distance_km": "14.44"
}
```

What the server did: saved the row in `bookings`, found the nearest online driver with a 3-wheeler, and set `driver_id`. Save the `id` as `BOOKING_ID`.

#### Step 5. Driver login and list trips

Driver Kumar (phone `+910000000101`) logs in the same way as Steps 1 and 2. Keep the driver token as `DRIVER_TOKEN`.

```http
GET /api/v1/driver/trips?active_only=true
Authorization: Bearer <DRIVER_TOKEN>
```

The response is a list of trips. The trip with `BOOKING_ID` and `status` = `requested` is there. If the server assigned another driver, sign in as that driver instead (check `driver_id` in the booking response).

#### Step 6. Driver accepts the trip

```http
POST /api/v1/driver/trips/<BOOKING_ID>/accept
Authorization: Bearer <DRIVER_TOKEN>
```

Response: the booking with `"status": "accepted"` and `accepted_at` set.

#### Step 7. Driver goes en-route and sends location

```http
POST /api/v1/driver/trips/<BOOKING_ID>/en-route
Authorization: Bearer <DRIVER_TOKEN>
```

Response: the booking with `"status": "en_route"`.

Now the driver sends a GPS point:

```http
POST /api/v1/tracking/location
Authorization: Bearer <DRIVER_TOKEN>
Content-Type: application/json

{"booking_id": "<BOOKING_ID>", "latitude": "28.6200", "longitude": "77.2000"}
```

Response:

```json
{"success": true, "message": "Location updated"}
```

The server saves the location, calculates the ETA, and puts the ETA in the cache.

#### Step 8. Rider watches the trip

Option A: poll once.

```http
GET /api/v1/bookings/<BOOKING_ID>/tracking
Authorization: Bearer <RIDER_TOKEN>
```

Option B: open a WebSocket. The server sends new data every 15 seconds.

```
ws://localhost:8000/ws/tracking/<BOOKING_ID>?token=<RIDER_TOKEN>
```

Sample message:

```json
{
  "booking_id": "<BOOKING_ID>",
  "driver_id": "a1b2c3d4-...",
  "driver_latitude": "28.6200",
  "driver_longitude": "77.2000",
  "eta_minutes": 27,
  "distance_remaining_km": "13.34",
  "status": "en_route",
  "last_update": "2026-12-21T10:32:00"
}
```

#### Step 9. Driver completes the trip

```http
POST /api/v1/driver/trips/<BOOKING_ID>/complete
Authorization: Bearer <DRIVER_TOKEN>
```

Response: the booking with `"status": "completed"` and `completed_at` set.

#### Step 10. Rider rates the driver

```http
POST /api/v1/bookings/<BOOKING_ID>/rate-driver
Authorization: Bearer <RIDER_TOKEN>
Content-Type: application/json

{"rating": 5, "review": "Fast and careful delivery"}
```

Response:

```json
{"success": true, "rating": {"booking_id": "<BOOKING_ID>", "rating": 5, "review": "Fast and careful delivery", "...": "..."}}
```

#### Step 11. Driver checks earnings

```http
GET /api/v1/driver/earnings
Authorization: Bearer <DRIVER_TOKEN>
```

#### Step 12. Admin checks the trip

Admin (phone `+910000000001`) logs in and gets `ADMIN_TOKEN` with the same OTP steps.

```http
GET /api/v1/admin/dashboard
Authorization: Bearer <ADMIN_TOKEN>
GET /api/v1/admin/bookings
Authorization: Bearer <ADMIN_TOKEN>
```

The dashboard shows counts and totals. The bookings list includes the completed trip.

#### What changed in the database

| Step | Table | Change |
|------|-------|--------|
| 1 | `otp_codes`, `otp_requests` | New OTP row and rate-limit row |
| 2 | `users` | User is found or created |
| 4 | `bookings` | New row, `status` = `requested` |
| 6 | `bookings` | `status` = `accepted`, `accepted_at` set |
| 7 | `bookings`, `drivers`, `vehicles` | `status` = `en_route`, driver location saved |
| 9 | `bookings` | `status` = `completed`, `completed_at` set |
| 10 | `ratings` | New rating row |

#### Same example in the web app

Open `http://localhost:8000/app/`. Sign in as the rider, create the booking in **New booking**, then sign in as the driver in another tab and accept the trip in **Trips**. The buttons in the web app call the same API routes as this example.

## Frontend (React + TypeScript)

The web app lives in `frontend/` and is served by FastAPI at `/app/`. It has views for riders (book, estimate fare, track, cancel, rate, report issue), drivers (online toggle, trips, accept/reject/en-route/complete, live location, earnings, ratings), and admins (dashboard, users, bookings, rates).

Build it once; the API server serves `frontend/dist` at `/app` when it exists:

```bash
cd frontend
npm install
npm run build
cd ..
# restart run.py, then open http://localhost:8000/app/
```

Sign in with a test phone (`+910000000201` rider, `+910000000101` driver, `+910000000001` admin). The OTP is in the server log line `[OTP] Phone: ...`.

## Checks

```bash
.venv/Scripts/python -m pytest -q                  # unit tests, no DB needed
.venv/Scripts/python scripts/smoke_test.py         # full API flow, server must be running
.venv/Scripts/python scripts/ws_check.py           # WebSocket tracking check
.venv/Scripts/python scripts/reset_otp_limits.py   # clear OTP rate limits for seeded test phones
```

## Database hosts

- Any MySQL 8.x or MySQL-compatible host works (for example TiDB Cloud Starter or filess.io free MySQL).
- Set `DATABASE_SSL=true` when the host requires TLS. `run.py` and Alembic handle the Windows event-loop quirk for TLS automatically.
- Keep `DATABASE_POOL_SIZE` at or below the host's connection limit (2 works well for filess.io free, which allows 5 and drops connections when the limit is reached).

## Endpoints

| Area | Routes |
|------|--------|
| Auth | `POST /api/v1/auth/request-otp`, `verify-otp`, `refresh`, `logout` |
| Categories | `GET /api/v1/categories`, `GET /api/v1/categories/{id}` (+ admin create/update/delete) |
| Bookings (rider) | `POST/GET /api/v1/bookings`, `GET /{id}`, `POST /{id}/cancel`, `/reschedule`, `GET /{id}/tracking`, `POST /{id}/rate-driver`, `/{id}/report-issue` |
| Driver | `POST /api/v1/driver/register`, `GET /driver/me`, `/driver/available`, `POST /driver/status`, `/driver/location`, `GET /driver/trips`, `GET /driver/trips/{id}`, `POST /driver/trips/{id}/accept`, `/reject`, `/en-route`, `/complete`, `GET /driver/earnings`, `/driver/ratings`, `POST/GET /driver/vehicle` |
| Fare | `GET /api/v1/fare/estimate`, `POST /api/v1/fare/split` |
| Tracking | `POST /api/v1/tracking/location`, `GET /api/v1/tracking/{booking_id}`, `WS /ws/tracking/{booking_id}` |
| Admin | `GET/POST /api/v1/admin/categories`, `PUT /admin/categories/{id}`, `GET /admin/bookings`, `/admin/dashboard`, `POST /admin/rates`, `GET /admin/users` |
| Payments | `POST /api/v1/payments/create-order`, `/verify`, `/webhook`, `GET /payments/{booking_id}`, `POST /payments/refund/{booking_id}` |

All routes except `auth/request-otp`, `auth/verify-otp`, `auth/refresh`, `payments/webhook`, `health` and `/` need `Authorization: Bearer <access_token>`.

## Notes

- Auth is phone OTP + JWT. OTP is printed to the server console until an SMS provider is set up.
- Drivers call `POST /api/v1/driver/register` once to create a driver profile; the user role changes to `driver`.
- Admin routes need a user with role `admin` or `dept_admin`.
- Rate limits: 100 requests/minute per IP. Set `RATE_LIMIT_ENABLED=false` to disable.
- Redis/Valkey is optional at startup. If it is down, the cache calls return `None`/`False`.
