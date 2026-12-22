"""Service helper tests that run without a database."""
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.services.fare_service import FareService
from app.utils.geo import calculate_distance, calculate_bearing, is_within_radius
from app.utils.validators import validate_phone, validate_coordinates, normalize_phone
from app.models.booking import FareEstimateRequest
from app.models.rating import RatingCreate, DisputeCreate


def test_haversine_distance_delhi_to_gurgaon():
    svc = FareService()
    route = svc._haversine_distance(28.6139, 77.2090, 28.4595, 77.0266)
    assert 20 < route["distance_km"] < 30
    assert route["duration_minutes"] > 0


def test_geo_helpers():
    d = calculate_distance(28.6139, 77.2090, 28.6139, 77.2090)
    assert d == 0
    assert 0 <= calculate_bearing(28.6, 77.2, 28.7, 77.3) <= 360
    assert is_within_radius(28.6, 77.2, 28.61, 77.21, 5)
    assert not is_within_radius(28.6, 77.2, 29.0, 78.0, 5)


def test_validate_phone():
    assert validate_phone("+919876543210")
    assert validate_phone("9876543210")
    assert not validate_phone("123")
    assert not validate_phone("")
    assert normalize_phone("+91 98765-43210") == "+919876543210"


def test_validate_coordinates():
    assert validate_coordinates(28.6139, 77.2090)
    assert validate_coordinates(-90, 180)
    assert not validate_coordinates(91, 0)
    assert not validate_coordinates(0, 181)
    assert not validate_coordinates("abc", 0)


def test_fare_model_requires_valid_coordinates():
    with pytest.raises(ValidationError):
        FareEstimateRequest(
            item_category_id="cat-bulk",
            pickup_location_lat=Decimal("95"),
            pickup_location_lon=Decimal("77"),
            drop_off_location_lat=Decimal("28"),
            drop_off_location_lon=Decimal("77"),
        )


def test_rating_and_dispute_models():
    assert RatingCreate(rating=5).rating == 5
    with pytest.raises(ValidationError):
        RatingCreate(rating=6)
    with pytest.raises(ValidationError):
        DisputeCreate(issue_type="other", description="no")
    assert DisputeCreate(issue_type="damage", description="Item was damaged").issue_type == "damage"
