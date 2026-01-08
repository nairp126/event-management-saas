"""
Pytest configuration and fixtures for the Event Management SaaS application.
"""

import os
import pytest
import asyncio
from typing import Generator
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

# Set testing environment BEFORE importing app modules
os.environ["ENVIRONMENT"] = "testing"
os.environ["TESTING"] = "1"

from app.main import app
from app.models.base import Base
from app.db.session import get_db, engine, SessionLocal


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session", autouse=True)
def setup_database():
    """Create database tables once for the test session."""
    # Create all tables at the start of the test session
    Base.metadata.create_all(bind=engine)
    yield
    # Drop all tables at the end of the test session
    Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def db_session(setup_database):
    """Create test database session for each test."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.rollback()  # Rollback any uncommitted changes
        db.close()


@pytest.fixture(scope="function")
def client(db_session):
    """Create test client."""
    def override_get_db():
        try:
            yield db_session
        finally:
            pass
    
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def sample_user_data():
    """Sample user data for testing."""
    return {
        "email": "test@example.com",
        "first_name": "Test",
        "last_name": "User",
        "tenant_id": "test-org"
    }


@pytest.fixture
def sample_event_data():
    """Sample event data for testing."""
    return {
        "name": "Test Event",
        "description": "Test event description",
        "start_datetime": "2024-12-01T10:00:00Z",
        "end_datetime": "2024-12-01T18:00:00Z",
        "location": "Test Venue",
        "max_attendees": 100
    }