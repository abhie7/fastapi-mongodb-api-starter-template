from typing import Optional, List, Type
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase, AsyncIOMotorCollection
from beanie import init_beanie, Document
import structlog

from ..config.settings import settings
from ..models.user import User

logger = structlog.get_logger(__name__)


class OptimizedMongoDB:
    """Optimized MongoDB connection manager with proper OOP design"""

    def __init__(self):
        self._client: Optional[AsyncIOMotorClient] = None
        self._database: Optional[AsyncIOMotorDatabase] = None
        self._is_connected: bool = False
        self._document_models: List[Type[Document]] = [User]

    async def connect(self) -> None:
        """Establish database connection with proper error handling"""
        if self._is_connected:
            logger.warning("Database already connected")
            return

        try:
            logger.info("Connecting to MongoDB", database=settings.MONGO_DB)

            # Create client with optimized settings
            self._client = AsyncIOMotorClient(
                settings.MONGO_URI,
                minPoolSize=settings.MONGO_MIN_CONNECTIONS,
                maxPoolSize=settings.MONGO_MAX_CONNECTIONS,
                serverSelectionTimeoutMS=5000,
                connectTimeoutMS=10000,
                socketTimeoutMS=10000,
                retryWrites=True,
                retryReads=True,
            )

            # Test connection
            await self._client.admin.command('ping')

            # Set database
            self._database = self._client[settings.MONGO_DB]

            # Initialize Beanie ODM with all models
            await init_beanie(
                database=self._database,
                document_models=self._document_models
            )

            self._is_connected = True
            logger.info("Successfully connected to MongoDB")

        except Exception as e:
            logger.error("Failed to connect to MongoDB", error=str(e))
            await self.disconnect()
            raise ConnectionError(f"MongoDB connection failed: {str(e)}")

    async def disconnect(self) -> None:
        """Safely close database connection"""
        if self._client:
            try:
                self._client.close()
                logger.info("Disconnected from MongoDB")
            except Exception as e:
                logger.error("Error disconnecting from MongoDB", error=str(e))
            finally:
                self._client = None
                self._database = None
                self._is_connected = False

    @property
    def database(self) -> AsyncIOMotorDatabase:
        """Get database instance with connection check"""
        if not self._is_connected or self._database is None:
            raise RuntimeError("Database not connected. Call connect() first.")
        return self._database

    @property
    def client(self) -> AsyncIOMotorClient:
        """Get client instance with connection check"""
        if not self._is_connected or self._client is None:
            raise RuntimeError("Database not connected. Call connect() first.")
        return self._client

    def get_collection(self, collection_name: str) -> AsyncIOMotorCollection:
        """Get a specific collection with connection check"""
        return self.database[collection_name]

    @property
    def is_connected(self) -> bool:
        """Check if database is connected"""
        return self._is_connected

    async def health_check(self) -> bool:
        """Perform health check on database connection"""
        try:
            if not self._is_connected or self._client is None:
                return False

            await self._client.admin.command('ping')
            return True
        except Exception:
            return False

    def add_document_model(self, model: Type[Document]) -> None:
        """Add a document model to be initialized (must be called before connect)"""
        if self._is_connected:
            raise RuntimeError("Cannot add models after connection is established")

        if model not in self._document_models:
            self._document_models.append(model)


# Global optimized database instance
database = OptimizedMongoDB()