"""Geospatial utility functions."""
import math
from decimal import Decimal
from typing import Tuple


def calculate_distance(
    lat1: float, lon1: float,
    lat2: float, lon2: float
) -> float:
    """
    Calculate distance between two points using Haversine formula.
    Returns distance in kilometers.
    """
    R = 6371  # Earth radius in km

    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)

    a = (
        math.sin(dlat / 2) ** 2 +
        math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
        math.sin(dlon / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return round(R * c, 2)


def calculate_distance_decimal(
    lat1: Decimal, lon1: Decimal,
    lat2: Decimal, lon2: Decimal
) -> Decimal:
    """Calculate distance using Decimal coordinates."""
    return Decimal(str(calculate_distance(
        float(lat1), float(lon1),
        float(lat2), float(lon2)
    )))


def calculate_bearing(
    lat1: float, lon1: float,
    lat2: float, lon2: float
) -> float:
    """
    Calculate bearing from point 1 to point 2.
    Returns bearing in degrees (0-360).
    """
    dlon = math.radians(lon2 - lon1)
    lat1_rad = math.radians(lat1)
    lat2_rad = math.radians(lat2)

    y = math.sin(dlon) * math.cos(lat2_rad)
    x = math.cos(lat1_rad) * math.sin(lat2_rad) - \
        math.sin(lat1_rad) * math.cos(lat2_rad) * math.cos(dlon)

    bearing = math.degrees(math.atan2(y, x))
    return (bearing + 360) % 360


def is_within_radius(
    center_lat: float, center_lon: float,
    point_lat: float, point_lon: float,
    radius_km: float
) -> bool:
    """Check if a point is within radius of center."""
    distance = calculate_distance(center_lat, center_lon, point_lat, point_lon)
    return distance <= radius_km


def get_bounding_box(
    center_lat: float, center_lon: float,
    radius_km: float
) -> Tuple[float, float, float, float]:
    """
    Get bounding box coordinates for a radius around a point.
    Returns (min_lat, min_lon, max_lat, max_lon).
    """
    # Approximate: 1 degree latitude ~= 111 km
    # 1 degree longitude ~= 111 km * cos(latitude)
    lat_delta = radius_km / 111.0
    lon_delta = radius_km / (111.0 * math.cos(math.radians(center_lat)))

    min_lat = center_lat - lat_delta
    max_lat = center_lat + lat_delta
    min_lon = center_lon - lon_delta
    max_lon = center_lon + lon_delta

    return (min_lat, min_lon, max_lat, max_lon)


def format_coordinates(lat: float, lon: float) -> str:
    """Format coordinates as string for Google Maps API."""
    return f"{lat:.6f}, {lon:.6f}"


def parse_coordinates(coord_str: str) -> Tuple[float, float]:
    """Parse coordinate string 'lat, lon' into tuple."""
    parts = coord_str.split(",")
    if len(parts) == 2:
        return float(parts[0].strip()), float(parts[1].strip())
    raise ValueError("Invalid coordinate format")


class GeoPoint:
    """Simple geospatial point class."""

    def __init__(self, latitude: float, longitude: float):
        self.latitude = latitude
        self.longitude = longitude

    def distance_to(self, other: "GeoPoint") -> float:
        """Distance to another point in km."""
        return calculate_distance(
            self.latitude, self.longitude,
            other.latitude, other.longitude
        )

    def bearing_to(self, other: "GeoPoint") -> float:
        """Bearing to another point in degrees."""
        return calculate_bearing(
            self.latitude, self.longitude,
            other.latitude, other.longitude
        )

    def __repr__(self) -> str:
        return f"GeoPoint({self.latitude:.6f}, {self.longitude:.6f})"

    def to_dict(self) -> dict:
        return {"latitude": self.latitude, "longitude": self.longitude}

    @classmethod
    def from_dict(cls, data: dict) -> "GeoPoint":
        return cls(data["latitude"], data["longitude"])