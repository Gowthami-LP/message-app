"""Shared pytest configuration and MongoDB test fixtures."""

import os

# Use a separate database so tests never modify application data.
os.environ.setdefault("MONGO_URI", "mongodb://127.0.0.1:27017")
os.environ["MONGO_DB"] = "message_app_test"

import pytest
from fastapi.testclient import TestClient

from backend.main import app, db


@pytest.fixture(scope="session")
def test_client():
    """Start FastAPI once for the complete test session."""
    with TestClient(app) as client:
        yield client

        # Remove test data before the application closes its DB connection.
        db.drop_collection("users")
        db.drop_collection("sessions")
        db.drop_collection("attempts")


@pytest.fixture(autouse=True)
def clean_database(test_client):
    """Give every test clean collections and no existing login cookie."""
    db.users.delete_many({})
    db.sessions.delete_many({})
    db.attempts.delete_many({})
    test_client.cookies.clear()
