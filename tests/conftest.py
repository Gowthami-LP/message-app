"""Shared pytest configuration and MongoDB test fixtures."""

import os
import sys
from pathlib import Path

# Find the project root directory.
PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Add project root to Python's import search path.
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Configure a separate database and Redis DB for testing.
os.environ.setdefault("MONGO_URI", "mongodb://127.0.0.1:27017")
os.environ["MONGO_DB"] = "message_app_test"
os.environ.setdefault("REDIS_URL", "redis://127.0.0.1:6379/1")

import pytest
from fastapi.testclient import TestClient

from backend.main import app, db
from backend.redis_client import redis_client


@pytest.fixture(scope="session")
def test_client():
    """Start FastAPI once for the complete test session."""
    with TestClient(app) as client:
        yield client

        # Remove test data before the application closes its DB connections.
        db.drop_collection("users")
        db.drop_collection("sessions")
        redis_client.flushdb()


@pytest.fixture(autouse=True)
def clean_database(test_client):
    """Give every test clean collections, Redis state, and no existing login cookie."""
    db.users.delete_many({})
    db.sessions.delete_many({})
    redis_client.flushdb()
    test_client.cookies.clear()
