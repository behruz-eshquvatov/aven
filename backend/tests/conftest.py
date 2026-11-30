import os
import sys

# Ensure backend root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# Force isolated test database before loading application or settings
os.environ["MONGO_DB_NAME"] = "english_test"
os.environ["MONGO_URI"] = "mongodb://127.0.0.1:27017/english_test"

from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import settings
from app.infrastructure.database import db_manager
from app.main import app

# Ensure singleton settings reflects the isolated test database
settings.MONGO_DB_NAME = "english_test"
settings.MONGO_URI = "mongodb://127.0.0.1:27017/english_test"


@pytest.fixture(autouse=True, scope="session")
def enforce_test_database_isolation():
    """
    Safety guard ensuring tests NEVER mutate development or production databases.
    Fails immediately if MONGO_DB_NAME is not strictly 'english_test'.
    """
    if settings.MONGO_DB_NAME != "english_test":
        raise RuntimeError(
            f"CRITICAL TEST ISOLATION FAILURE: settings.MONGO_DB_NAME is '{settings.MONGO_DB_NAME}'. "
            "Tests must run strictly against 'english_test'."
        )
    if "english_test" not in settings.MONGO_DB_NAME.lower():
        raise RuntimeError(
            f"CRITICAL TEST ISOLATION FAILURE: Database name '{settings.MONGO_DB_NAME}' does not contain '_test'."
        )


@pytest.fixture
async def async_client() -> AsyncGenerator[AsyncClient, None]:
    """
    Function-scoped async HTTP client fixture.
    Runs within the FastAPI lifespan context manager so AsyncMongoClient
    and Redis pools bind to this exact event loop.
    """
    async with app.router.lifespan_context(app):
        # Additional safety assertion on active database connection
        active_db = db_manager.get_database()
        if active_db.name != "english_test":
            raise RuntimeError(
                f"CRITICAL LIFESPAN ERROR: Connected to '{active_db.name}' instead of 'english_test'!"
            )
        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://testserver",
        ) as client:
            yield client
