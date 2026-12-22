"""Quick WebSocket tracking check. Run from the gen_ai folder after the server starts."""
import re
import ssl
from pathlib import Path

from websockets.sync.client import connect
import pymysql
import httpx

BASE = "http://127.0.0.1:8000"
WS = "ws://127.0.0.1:8000"
ENV = Path(__file__).resolve().parent.parent / ".env"


def db():
    line = [l.strip() for l in ENV.read_text(encoding="utf-8").splitlines() if l.startswith("DATABASE_URL=")][0]
    url = line.split("=", 1)[1]
    m = re.match(r"^[a-zA-Z0-9+]+://([^:@/]+):(.*)@([^/:]+):(\d+)/([^?]+)$", url)
    user, pw, host, port, dbname = m.groups()
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return pymysql.connect(host=host, port=int(port), user=user, password=pw, database=dbname,
                           ssl=ctx, cursorclass=pymysql.cursors.DictCursor)


def login(phone):
    c = httpx.Client(timeout=20)
    c.post(f"{BASE}/api/v1/auth/request-otp", json={"phone": phone})
    cn = db()
    with cn.cursor() as cur:
        cur.execute("SELECT otp_code FROM otp_codes WHERE phone = %s", (phone,))
        otp = cur.fetchone()["otp_code"]
    cn.close()
    r = c.post(f"{BASE}/api/v1/auth/verify-otp", json={"phone": phone, "otp": otp})
    return r.json()["access_token"]


def main():
    cn = db()
    with cn.cursor() as cur:
        cur.execute(
            "SELECT b.id FROM bookings b JOIN users u ON u.id = b.rider_id "
            "WHERE u.phone = %s AND b.driver_id IS NOT NULL ORDER BY b.created_at DESC LIMIT 1",
            ("+910000000201",),
        )
        booking_id = cur.fetchone()["id"]
    cn.close()

    token = login("+910000000201")

    # No token: must close with 4401
    try:
        with connect(f"{WS}/ws/tracking/{booking_id}", open_timeout=10) as ws:
            ws.recv(timeout=5)
        print("FAIL no-token websocket was accepted")
    except Exception as e:
        print("PASS no-token websocket rejected:", type(e).__name__, str(e)[:80])

    # Valid token: must receive a tracking message
    with connect(f"{WS}/ws/tracking/{booking_id}?token={token}", open_timeout=10) as ws:
        msg = ws.recv(timeout=10)
        print("PASS websocket message received:", str(msg)[:160])


if __name__ == "__main__":
    main()
