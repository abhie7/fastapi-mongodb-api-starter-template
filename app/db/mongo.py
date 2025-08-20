from typing import Optional
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase, AsyncIOMotorCollection
from beanie import init_beanie
import structlog

from ..config.settings import settings
from ..models.user import User, RefreshToken

logger = structlog.get_logger(__name__)


class MongoManager:
    """MongoDB connection manager"""

    def __init__(self):
        self.client: Optional[AsyncIOMotorClient] = None
        self.database: Optional[AsyncIOMotorDatabase] = None

    async def connect(self) -> None:
        """Create database connection"""
        try:
            logger.info("Connecting to MongoDB", uri=settings.MONGO_URI)

            self.client = AsyncIOMotorClient(
                settings.MONGO_URI,
                minPoolSize=settings.MONGO_MIN_CONNECTIONS,
                maxPoolSize=settings.MONGO_MAX_CONNECTIONS,
                serverSelectionTimeoutMS=5000,
                connectTimeoutMS=10000,
                socketTimeoutMS=10000,
            )

            # Verify connection
            await self.client.admin.command('ping')

            self.database = self.client[settings.MONGO_DB]

            # Initialize Beanie ODM with models
            await init_beanie(
                database=self.database,
                document_models=[User, RefreshToken]
            )

            logger.info("Successfully connected to MongoDB")

        except Exception as e:
            logger.error("Failed to connect to MongoDB", error=str(e))
            raise

    async def disconnect(self) -> None:
        """Close database connection"""
        if self.client:
            self.client.close()
            logger.info("Disconnected from MongoDB")

    def get_database(self) -> AsyncIOMotorDatabase:
        """Get database instance"""
        if self.database is None:
            raise RuntimeError("Database not connected")
        return self.database

    def get_collection(self, collection_name: str) -> AsyncIOMotorCollection:
        """Get a specific collection"""
        if self.database is None:
            raise RuntimeError("Database not connected")
        return self.database[collection_name]


class MongoDB:
    """Legacy MongoDB class for backward compatibility"""
    client: Optional[AsyncIOMotorClient] = None
    database: Optional[AsyncIOMotorDatabase] = None

    @classmethod
    async def connect(cls) -> None:
        """Create database connection"""
        try:
            logger.info("Connecting to MongoDB", uri=settings.MONGO_URI)

            cls.client = AsyncIOMotorClient(
                settings.MONGO_URI,
                minPoolSize=settings.MONGO_MIN_CONNECTIONS,
                maxPoolSize=settings.MONGO_MAX_CONNECTIONS,
                serverSelectionTimeoutMS=5000,
                connectTimeoutMS=10000,
                socketTimeoutMS=10000,
            )

            # Verify connection
            await cls.client.admin.command('ping')

            cls.database = cls.client[settings.MONGO_DB]

            # Initialize Beanie ODM with models
            await init_beanie(
                database=cls.database,
                document_models=[User, RefreshToken]
            )

            logger.info("Successfully connected to MongoDB")

        except Exception as e:
            logger.error("Failed to connect to MongoDB", error=str(e))
            raise

    @classmethod
    async def disconnect(cls) -> None:
        """Close database connection"""
        if cls.client:
            cls.client.close()
            logger.info("Disconnected from MongoDB")

    @classmethod
    def get_database(cls) -> AsyncIOMotorDatabase:
        """Get database instance"""
        if cls.database is None:
            raise RuntimeError("Database not connected")
        return cls.database


# Global database instance
database = MongoDB()