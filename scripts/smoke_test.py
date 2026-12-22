"""End-to-end smoke test against a running API server.

Run from the gen_ai folder:
    .venv/Scripts/python scripts/smoke_test.py

It reads the DB connection from .env, reads OTP codes directly from the
otp_codes table (the app also prints them to the server log), and checks the
main rider, driver, tracking, rating, and admin flows.
"""
import re
import ssl
import sys
from pathlib import Path

import httpx
import pymysql

BASE = "http://127.0.0.1:8000"
ENV = Path(__file__).resolve().parent.parent / ".env"

results = []


def check(name, cond, info=""):
    results.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name + (f"  [{info}]" if info and not cond else ""))


def db_connect():
    line = [l.strip() for l in ENV.read_text(encoding="utf-8").splitlines() if l.startswith("DATABASE_URL=")][0]
    url = line.split("=", 1)[1]
    m = re.match(r"^[a-zA-Z0-9+]+://([^:@/]+):(.*)@([^/:]+):(\d+)/([^?]+)$", url)
    user, pw, host, port, db = m.groups()
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return pymysql.connect(host=host, port=int(port), user=user, password=pw, database=db,
                           ssl=ctx, cursorclass=pymysql.cursors.DictCursor)


def query(sql, params=()):
    cn = db_connect()
    try:
        with cn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()
    finally:
        cn.close()


def login(c, phone):
    r = c.post(f"{BASE}/api/v1/auth/request-otp", json={"phone": phone})
    if r.status_code != 200:
        return None, None, f"request-otp {r.status_code}: {r.text[:150]}"
    rows = query("SELECT otp_code FROM otp_codes WHERE phone = %s", (phone,))
    if not rows:
        return None, None, "no OTP row"
    otp = rows[0]["otp_code"]
    r = c.post(f"{BASE}/api/v1/auth/verify-otp", json={"phone": phone, "otp": otp})
    if r.status_code != 200:
        return None, None, f"verify-otp {r.status_code}: {r.text[:150]}"
    data = r.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data, None


def main():
    c = httpx.Client(timeout=30)

    # 1. Health and public checks
    r = c.get(f"{BASE}/api/v1/health")
    body = r.json() if r.status_code == 200 else {}
    check("GET /health 200", r.status_code == 200, r.text[:120])
    check("health database connected", body.get("database") == "connected", str(body))
    check("health reports cache state", body.get("cache") in ("connected", "disconnected"), str(body))
    check("docs page 200", c.get(f"{BASE}/api/docs").status_code == 200)
    r = c.get(f"{BASE}/app/")
    check("frontend page 200", r.status_code == 200 and "text/html" in r.headers.get("content-type", ""), r.text[:120])
    check("no token -> 401", c.get(f"{BASE}/api/v1/categories").status_code == 401)

    # 2. Rider login (seeded rider +910000000201)
    rider_h, rider_tok, err = login(c, "+910000000201")
    check("rider request-otp + verify-otp", rider_h is not None, err or "")
    if not rider_h:
        return finish()
    check("access + refresh tokens returned", bool(rider_tok.get("access_token") and rider_tok.get("refresh_token")))

    # refresh token
    r = c.post(f"{BASE}/api/v1/auth/refresh", json={"refresh_token": rider_tok["refresh_token"]})
    check("POST /auth/refresh 200", r.status_code == 200 and r.json().get("access_token"), r.text[:120])

    # 3. Categories
    r = c.get(f"{BASE}/api/v1/categories", headers=rider_h)
    cats = r.json().get("categories", []) if r.status_code == 200 else []
    check("GET /categories 200 with 4 seeded categories", r.status_code == 200 and len(cats) >= 4, f"{r.status_code} n={len(cats)}")

    # 4. Fare estimate
    r = c.get(f"{BASE}/api/v1/fare/estimate", headers=rider_h, params={
        "item_category_id": "cat-furniture",
        "pickup_lat": "28.6139", "pickup_lon": "77.2090",
        "drop_lat": "28.7041", "drop_lon": "77.1025",
    })
    est = r.json() if r.status_code == 200 else {}
    check("GET /fare/estimate 200", r.status_code == 200 and est.get("fare_estimate"), r.text[:150])

    split_body = {
        "item_category_id": "cat-furniture",
        "pickup_location_lat": "28.6139", "pickup_location_lon": "77.2090",
        "drop_off_location_lat": "28.7041", "drop_off_location_lon": "77.1025",
        "riders": 3,
    }
    r = c.post(f"{BASE}/api/v1/fare/split", headers=rider_h, json=split_body)
    check("POST /fare/split 200", r.status_code == 200, r.text[:150])

    # 5. Booking flow (complete trip)
    booking_body = {
        "item_category_id": "cat-furniture",
        "pickup_location_lat": "28.6139", "pickup_location_lon": "77.2090",
        "drop_off_location_lat": "28.7041", "drop_off_location_lon": "77.1025",
    }
    r = c.post(f"{BASE}/api/v1/bookings", headers=rider_h, json=booking_body)
    booking = r.json() if r.status_code == 201 else {}
    check("POST /bookings 201", r.status_code == 201, r.text[:200])
    booking_id = booking.get("id")
    check("booking assigned to a driver", bool(booking.get("driver_id")), str(booking.get("status")))
    if not booking_id:
        return finish()

    r = c.get(f"{BASE}/api/v1/bookings/{booking_id}", headers=rider_h)
    check("GET /bookings/{id} 200", r.status_code == 200, r.text[:150])
    r = c.get(f"{BASE}/api/v1/bookings", headers=rider_h)
    check("GET /bookings 200", r.status_code == 200 and r.json().get("total", 0) >= 1, r.text[:150])

    if not booking.get("driver_id"):
        print("No driver assigned; cannot test driver flow.")
        return finish()

    # 6. Driver login for the assigned driver
    drow = query(
        "SELECT u.phone FROM drivers d JOIN users u ON u.id = d.user_id WHERE d.id = %s",
        (booking["driver_id"],),
    )[0]
    driver_h, _, err = login(c, drow["phone"])
    check("assigned driver login", driver_h is not None, err or "")
    if not driver_h:
        return finish()

    r = c.get(f"{BASE}/api/v1/driver/me", headers=driver_h)
    check("GET /driver/me 200", r.status_code == 200, r.text[:150])
    r = c.get(f"{BASE}/api/v1/driver/available", headers=driver_h)
    check("GET /driver/available 200", r.status_code == 200, r.text[:150])
    r = c.post(f"{BASE}/api/v1/driver/status", headers=driver_h, json={"is_online": True})
    check("POST /driver/status 200", r.status_code == 200, r.text[:150])
    r = c.post(f"{BASE}/api/v1/driver/location", headers=driver_h, json={"latitude": "28.6139", "longitude": "77.2090"})
    check("POST /driver/location 200", r.status_code == 200, r.text[:150])
    r = c.get(f"{BASE}/api/v1/driver/trips/{booking_id}", headers=driver_h)
    check("GET /driver/trips/{id} 200", r.status_code == 200, r.text[:150])
    r = c.get(f"{BASE}/api/v1/driver/trips", headers=driver_h)
    trip_ids = [b.get("id") for b in (r.json() if r.status_code == 200 else [])]
    check("GET /driver/trips lists assigned booking", r.status_code == 200 and booking_id in trip_ids, r.text[:150])

    r = c.post(f"{BASE}/api/v1/driver/trips/{booking_id}/accept", headers=driver_h)
    check("POST /driver/trips/{id}/accept -> accepted", r.status_code == 200 and r.json().get("status") == "accepted", r.text[:150])
    r = c.post(f"{BASE}/api/v1/driver/trips/{booking_id}/en-route", headers=driver_h)
    check("POST /driver/trips/{id}/en-route -> en_route", r.status_code == 200 and r.json().get("status") == "en_route", r.text[:150])

    # 7. Tracking
    r = c.post(f"{BASE}/api/v1/tracking/location", headers=driver_h, json={
        "booking_id": booking_id, "latitude": "28.620000", "longitude": "77.210000",
    })
    check("POST /tracking/location 200", r.status_code == 200, r.text[:150])
    r = c.get(f"{BASE}/api/v1/bookings/{booking_id}/tracking", headers=rider_h)
    trk = r.json() if r.status_code == 200 else {}
    check("GET /bookings/{id}/tracking 200", r.status_code == 200 and trk.get("booking_id") == booking_id, r.text[:150])
    r = c.get(f"{BASE}/api/v1/tracking/{booking_id}", headers=rider_h)
    check("GET /tracking/{booking_id} 200", r.status_code == 200, r.text[:150])

    # 8. Complete, rate, report issue
    r = c.post(f"{BASE}/api/v1/driver/trips/{booking_id}/complete", headers=driver_h)
    check("POST /driver/trips/{id}/complete -> completed", r.status_code == 200 and r.json().get("status") == "completed", r.text[:150])

    r = c.get(f"{BASE}/api/v1/driver/earnings", headers=driver_h)
    check("GET /driver/earnings 200", r.status_code == 200, r.text[:150])

    r = c.post(f"{BASE}/api/v1/bookings/{booking_id}/rate-driver", headers=rider_h, json={"rating": 5, "review": "Good trip"})
    check("POST /bookings/{id}/rate-driver 200", r.status_code == 200 and r.json().get("success"), r.text[:150])
    r = c.get(f"{BASE}/api/v1/driver/ratings", headers=driver_h)
    check("GET /driver/ratings 200", r.status_code == 200, r.text[:150])
    r = c.post(f"{BASE}/api/v1/bookings/{booking_id}/report-issue", headers=rider_h, json={"issue_type": "damage", "description": "Box was slightly crushed"})
    check("POST /bookings/{id}/report-issue 200", r.status_code == 200 and r.json().get("success"), r.text[:150])

    # 9. Cancel + reschedule on a second booking
    r = c.post(f"{BASE}/api/v1/bookings", headers=rider_h, json=booking_body)
    b2 = r.json() if r.status_code == 201 else {}
    b2_id = b2.get("id")
    check("second booking created", r.status_code == 201 and bool(b2_id), r.text[:150])
    if b2_id:
        r = c.post(f"{BASE}/api/v1/bookings/{b2_id}/reschedule", headers=rider_h, json={
            "pickup_lat": "28.6200", "pickup_lon": "77.2150", "drop_lat": "28.7000", "drop_lon": "77.1050",
        })
        check("POST /bookings/{id}/reschedule 200", r.status_code == 200, r.text[:150])
        r = c.post(f"{BASE}/api/v1/bookings/{b2_id}/cancel", headers=rider_h, json={"reason": "changed_plan"})
        check("POST /bookings/{id}/cancel 200", r.status_code == 200 and r.json().get("status") == "cancelled", r.text[:150])

    # 10. Payments (no Razorpay keys yet: order fails cleanly, webhook rejects bad signature)
    r = c.get(f"{BASE}/api/v1/payments/{booking_id}", headers=rider_h)
    check("GET /payments/{booking} -> 404 when no payment", r.status_code == 404, r.text[:150])
    r = c.post(f"{BASE}/api/v1/payments/create-order", headers=rider_h, params={"booking_id": booking_id})
    check("POST /payments/create-order without keys fails cleanly (400)", r.status_code == 400, r.text[:150])
    r = c.post(f"{BASE}/api/v1/payments/webhook", content=b"{}", headers={"X-Razorpay-Signature": "bad"})
    check("POST /payments/webhook rejects bad signature (400)", r.status_code == 400, r.text[:150])

    # 11. Admin flow (seeded admin +910000000001)
    admin_h, _, err = login(c, "+910000000001")
    check("admin login", admin_h is not None, err or "")
    if admin_h:
        for name, url in [
            ("GET /admin/dashboard", "/api/v1/admin/dashboard"),
            ("GET /admin/users", "/api/v1/admin/users"),
            ("GET /admin/bookings", "/api/v1/admin/bookings"),
            ("GET /admin/categories", "/api/v1/admin/categories"),
        ]:
            r = c.get(f"{BASE}{url}", headers=admin_h)
            check(f"{name} 200", r.status_code == 200, r.text[:150])
        r = c.post(f"{BASE}/api/v1/admin/rates", headers=admin_h, json={"waiting_charge_per_min": "0.50"})
        check("POST /admin/rates 200", r.status_code == 200 and r.json().get("success"), r.text[:150])
        # non-admin blocked
        r = c.get(f"{BASE}/api/v1/admin/dashboard", headers=rider_h)
        check("rider blocked from /admin (403)", r.status_code == 403, r.text[:150])
        r = c.get(f"{BASE}/api/v1/driver/me", headers=rider_h)
        check("rider blocked from /driver/me (403)", r.status_code == 403, r.text[:150])

    # 12. Logout
    r = c.post(f"{BASE}/api/v1/auth/logout", headers=rider_h)
    check("POST /auth/logout 200", r.status_code == 200, r.text[:150])

    return finish()


def finish():
    failed = [n for n, ok in results if not ok]
    print(f"\nTOTAL: {len(results) - len(failed)} passed, {len(failed)} failed")
    if failed:
        print("FAILED: " + "; ".join(failed))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
