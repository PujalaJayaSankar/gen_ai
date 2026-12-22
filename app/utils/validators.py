"""Input validation helpers."""
import re
from typing import Tuple

PHONE_PATTERN = re.compile(r"^\+?[1-9]\d{9,14}$")


def validate_phone(phone: str) -> bool:
    """Return True if the phone number has 10 to 15 digits, with an optional leading +."""
    if not phone or not isinstance(phone, str):
        return False
    return bool(PHONE_PATTERN.match(phone.strip()))


def validate_coordinates(latitude: float, longitude: float) -> bool:
    """Return True if latitude is in [-90, 90] and longitude is in [-180, 180]."""
    try:
        lat = float(latitude)
        lon = float(longitude)
    except (TypeError, ValueError):
        return False
    return -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0


def normalize_phone(phone: str) -> str:
    """Remove spaces and dashes from a phone number."""
    return re.sub(r"[\s\-]", "", phone or "")
