"""Shared pytest fixtures.

These tests do not need MySQL or Valkey. The app is imported without running
startup events, so no database connection is opened.
"""
import os

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("RATE_LIMIT_ENABLED", "false")
os.environ.setdefault("ALLOWED_HOSTS", '["*"]')

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    return TestClient(app)


@pytest.fixture()
def auth_header():
    """Create a valid Bearer header for a fake user id."""
    from app.services.auth_service import auth_service

    token = auth_service.create_access_token("test-user-id", "rider")
    return {"Authorization": f"Bearer {token}"}
