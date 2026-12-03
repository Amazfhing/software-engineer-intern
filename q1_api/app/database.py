import os
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from typing import Optional

_client: Optional[AsyncIOMotorClient] = None
_database: Optional[AsyncIOMotorDatabase] = None


def get_mongo_url() -> str:
    return os.environ.get("MONGO_URL", "mongodb://localhost:27017")


def get_database_name() -> str:
    return os.environ.get("DATABASE_NAME", "identity_verification")


def get_mongo_client() -> AsyncIOMotorClient:
    global _client
    if _client is None:
        mongo_url = get_mongo_url()
        _client = AsyncIOMotorClient(mongo_url)
    return _client


def get_database() -> AsyncIOMotorDatabase:
    global _database
    if _database is None:
        client = get_mongo_client()
        db_name = get_database_name()
        _database = client[db_name]
    return _database


async def get_db() -> AsyncIOMotorDatabase:
    return get_database()


async def close_mongo_connection():
    global _client
    if _client:
        _client.close()
        _client = None


async def check_database_health() -> bool:
    try:
        client = get_mongo_client()
        await client.admin.command("ping")
        return True
    except Exception:
        return False
