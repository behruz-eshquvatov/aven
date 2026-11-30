import redis.asyncio as aioredis

from app.core.config import settings
from app.core.logging import logger


class RedisManager:
    """Manages the Redis async client singleton lifecycle."""

    def __init__(self) -> None:
        self.client: aioredis.Redis | None = None
        self.is_connected: bool = False

    async def connect(self) -> None:
        """Connect to Redis if available, with graceful warning on development."""
        try:
            logger.info(f"Connecting to Redis at {settings.REDIS_URL}")
            self.client = aioredis.from_url(
                settings.REDIS_URL,
                decode_responses=True,
                socket_connect_timeout=3,
            )
            await self.client.ping()
            self.is_connected = True
            logger.info("Successfully connected to Redis.")
        except Exception as err:
            self.is_connected = False
            logger.warning(
                f"Redis connection failed ({err}). Proceeding in degraded mode without cache."
            )

    async def disconnect(self) -> None:
        """Close Redis connection."""
        if self.client is not None:
            logger.info("Closing Redis connection...")
            await self.client.aclose()
            self.client = None
            self.is_connected = False


redis_manager = RedisManager()
