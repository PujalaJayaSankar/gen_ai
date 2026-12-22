"""Clear OTP rate-limit rows for seeded test phones (dev/testing helper).

Run from the gen_ai folder:
    .venv/Scripts/python scripts/reset_otp_limits.py
"""
import re
import ssl
from pathlib import Path

import pymysql

ENV = Path(__file__).resolve().parent.parent / ".env"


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


def main():
    cn = db_connect()
    try:
        with cn.cursor() as cur:
            deleted = cur.execute("DELETE FROM otp_requests WHERE phone LIKE '+910000000%'")
        cn.commit()
        print(f"Cleared {deleted} OTP request rows for seeded test phones.")
    finally:
        cn.close()


if __name__ == "__main__":
    main()
