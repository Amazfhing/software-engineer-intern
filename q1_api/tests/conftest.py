"""Pytest configuration."""
import pytest
from motor.motor_asyncio import AsyncIOMotorClient

from app.database import get_database
from app.main import app


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    import asyncio
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
async def test_db():
    """Create and clean test database."""
    client = AsyncIOMotorClient("mongodb://localhost:27017")
    db = client["identity_verification_test"]

    # Clean collections before test
    await db.batches.delete_many({})
    await db.cases.delete_many({})

    # Override database dependency
    async def override_get_db():
        return db

    app.dependency_overrides[get_database] = override_get_db

    yield db

    # Clean after test
    await db.batches.delete_many({})
    await db.cases.delete_many({})

    # Clear overrides
    app.dependency_overrides.clear()
