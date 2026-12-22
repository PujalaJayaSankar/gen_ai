"""API tests that run without a database."""
from app.services.auth_service import auth_service


def test_root(client):
    r = client.get("/")
    assert r.status_code == 200
    assert r.json()["docs"] == "/api/docs"


def test_health(client):
    # Without a running database the endpoint still answers 200 with status degraded.
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] in ("healthy", "degraded")
    assert body["database"] in ("connected", "disconnected")
    assert body["cache"] in ("connected", "disconnected")


def test_not_found_format(client):
    r = client.get("/api/v1/does-not-exist")
    assert r.status_code == 404
    body = r.json()
    assert body["success"] is False
    assert body["error"] == "Not Found"


def test_protected_routes_need_token(client):
    for url in [
        "/api/v1/bookings",
        "/api/v1/categories",
        "/api/v1/fare/estimate?item_category_id=cat-bulk&pickup_lat=1&pickup_lon=2&drop_lat=3&drop_lon=4",
        "/api/v1/driver/available",
        "/api/v1/admin/dashboard",
        "/api/v1/payments/cb-1",
        "/api/v1/tracking/cb-1",
    ]:
        r = client.get(url)
        assert r.status_code == 401, url
        assert r.json()["success"] is False


def test_bad_token_rejected(client):
    r = client.get(
        "/api/v1/bookings",
        headers={"Authorization": "Bearer not-a-real-token"},
    )
    assert r.status_code == 401
    assert r.json()["error"] == "Invalid or expired token"


def test_refresh_rejects_invalid_token(client):
    r = client.post("/api/v1/auth/refresh", json={"refresh_token": "bad-token"})
    assert r.status_code == 401


def test_otp_model_validation(client):
    r = client.post("/api/v1/auth/request-otp", json={"phone": "123"})
    assert r.status_code == 400
    assert r.json()["error"] == "Validation failed"


def test_jwt_round_trip():
    token = auth_service.create_access_token("user-1", "rider")
    payload = auth_service.verify_token(token)
    assert payload["sub"] == "user-1"
    assert payload["role"] == "rider"
    assert payload["type"] == "access"


def test_refresh_token_type():
    token = auth_service.create_refresh_token("user-1")
    payload = auth_service.verify_token(token)
    assert payload["type"] == "refresh"


def test_all_trd_routes_registered():
    paths = {route.path for route in __import__("app.main", fromlist=["app"]).app.routes}
    expected = [
        "/api/v1/auth/request-otp",
        "/api/v1/auth/verify-otp",
        "/api/v1/auth/refresh",
        "/api/v1/auth/logout",
        "/api/v1/categories",
        "/api/v1/bookings",
        "/api/v1/bookings/{booking_id}",
        "/api/v1/bookings/{booking_id}/cancel",
        "/api/v1/bookings/{booking_id}/reschedule",
        "/api/v1/bookings/{booking_id}/tracking",
        "/api/v1/bookings/{booking_id}/rate-driver",
        "/api/v1/bookings/{booking_id}/report-issue",
        "/api/v1/driver/available",
        "/api/v1/driver/status",
        "/api/v1/driver/trips",
        "/api/v1/driver/trips/{booking_id}",
        "/api/v1/driver/trips/{booking_id}/accept",
        "/api/v1/driver/trips/{booking_id}/reject",
        "/api/v1/driver/trips/{booking_id}/en-route",
        "/api/v1/driver/trips/{booking_id}/complete",
        "/api/v1/driver/earnings",
        "/api/v1/driver/ratings",
        "/api/v1/admin/categories",
        "/api/v1/admin/bookings",
        "/api/v1/admin/dashboard",
        "/api/v1/admin/rates",
        "/api/v1/admin/users",
        "/api/v1/fare/estimate",
        "/api/v1/fare/split",
        "/api/v1/tracking/location",
        "/api/v1/tracking/{booking_id}",
        "/ws/tracking/{booking_id}",
    ]
    for path in expected:
        assert path in paths, path
