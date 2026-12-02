"""Database connection and configuration."""
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from typing import Optional

_client: Optional[AsyncIOMotorClient] = None
_database: Optional[AsyncIOMotorDatabase] = None


def get_mongo_client() -> AsyncIOMotorClient:
    """Get or create MongoDB client."""
    global _client
    if _client is None:
        mongo_url = "mongodb://localhost:27017"
        _client = AsyncIOMotorClient(mongo_url)
    return _client


def get_database() -> AsyncIOMotorDatabase:
    """Get database instance."""
    global _database
    if _database is None:
        client = get_mongo_client()
        _database = client["identity_verification"]
    return _database


async def get_db() -> AsyncIOMotorDatabase:
    """Dependency for route handlers."""
    return get_database()


async def close_mongo_connection():
    """Close MongoDB connection."""
    global _client
    if _client:
        _client.close()
        _client = None
