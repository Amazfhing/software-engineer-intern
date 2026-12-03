import pytest
import pytest_asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from httpx import AsyncClient, ASGITransport

from app.database import get_database
from app.main import app


@pytest_asyncio.fixture
async def test_db():
    client = AsyncIOMotorClient("mongodb://localhost:27017")
    db = client["identity_verification_test"]

    await db.batches.delete_many({})
    await db.cases.delete_many({})

    yield db

    await db.batches.delete_many({})
    await db.cases.delete_many({})
    client.close()


@pytest_asyncio.fixture
async def client(test_db):
    async def override_get_db():
        return test_db

    app.dependency_overrides = {get_database: override_get_db}

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()
