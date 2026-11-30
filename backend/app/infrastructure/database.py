from pymongo.asynchronous.database import AsyncDatabase
from pymongo.asynchronous.mongo_client import AsyncMongoClient

from app.core.config import settings
from app.core.logging import logger


class DatabaseManager:
    """Manages the official PyMongo Async client singleton lifecycle."""

    def __init__(self) -> None:
        self.client: AsyncMongoClient | None = None
        self.db: AsyncDatabase | None = None

    async def connect(self) -> None:
        """Establish connection pool to MongoDB."""
        if self.client is not None:
            return

        logger.info(f"Connecting to MongoDB at {settings.MONGO_URI.split('@')[-1]}")
        self.client = AsyncMongoClient(
            settings.MONGO_URI,
            maxPoolSize=settings.MONGO_MAX_CONNECTIONS,
            minPoolSize=settings.MONGO_MIN_CONNECTIONS,
            serverSelectionTimeoutMS=5000,
        )
        self.db = self.client[settings.MONGO_DB_NAME]

        # Verify connection by executing a ping command
        try:
            await self.db.command("ping")
            logger.info(f"Successfully connected to MongoDB database '{settings.MONGO_DB_NAME}'")
            await self.init_indexes()
        except Exception as err:
            logger.critical(f"Failed to connect to MongoDB: {err}")
            raise

    async def init_indexes(self) -> None:
        """Idempotently initialize required database indexes."""
        if self.db is None:
            return
        try:
            # Examination attempts indexes
            await self.db["examination_attempts"].create_index(
                [("studentId", 1), ("status", 1), ("submittedAt", -1)],
                background=True,
            )
            # Reading blocks & tests indexes
            await self.db["reading_blocks"].create_index([("passageId", 1)], background=True)
            await self.db["reading_blocks"].create_index(
                [("questionFamily", 1), ("blockType", 1)],
                background=True,
            )
            await self.db["reading_tests"].create_index(
                [("status", 1), ("updatedAt", -1)],
                background=True,
            )
            # Study activity heatmap index
            await self.db["study_activities"].create_index(
                [("studentId", 1), ("date", -1)],
                background=True,
            )
            # Email OTP TTL and lookup indexes
            await self.db["emailotps"].create_index(
                [("expiresAt", 1)],
                expireAfterSeconds=0,
                background=True,
            )
            await self.db["emailotps"].create_index(
                [("email", 1), ("type", 1)],
                background=True,
            )
            # Refresh sessions indexes
            await self.db["refresh_sessions"].create_index(
                [("session_family_id", 1)],
                background=True,
            )
            await self.db["refresh_sessions"].create_index(
                [("current_token_hash", 1)],
                background=True,
            )
            await self.db["refresh_sessions"].create_index(
                [("expires_at", 1)],
                expireAfterSeconds=0,
                name="refresh_sessions_expires_at_ttl",
                background=True,
            )
            await self.db["student_unit_progress"].create_index(
                [("studentUserId", 1), ("unitId", 1)],
                unique=True,
                name="student_unit_progress_unique",
            )
            await self.db["student_task_attempts"].create_index(
                [
                    ("studentUserId", 1),
                    ("attemptCategory", 1),
                    ("taskType", 1),
                    ("taskRefId", 1),
                    ("attemptNumber", 1),
                ],
                unique=True,
                partialFilterExpression={"pythonSequence": True},
                name="python_task_attempt_sequence",
            )
            logger.info("MongoDB compound indexes initialized successfully.")
        except Exception as err:
            logger.warning(f"Non-critical index initialization warning: {err}")

    async def disconnect(self) -> None:
        """Close connection pool."""
        if self.client is not None:
            logger.info("Closing MongoDB connection pool...")
            await self.client.close()
            self.client = None
            self.db = None
            logger.info("MongoDB connection closed.")

    def get_database(self) -> AsyncDatabase:
        """Return the active AsyncDatabase instance."""
        if self.db is None:
            raise RuntimeError("Database connection has not been initialized.")
        return self.db


db_manager = DatabaseManager()
