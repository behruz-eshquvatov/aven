"""Unit tests for MongoDB configuration parsing, validation, and database name synchronization."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings

VALID_JWT_ACCESS = "valid_production_access_secret_material_32bytes!"
VALID_JWT_REFRESH = "valid_production_refresh_secret_material_32bytes!"


# ---------------------------------------------------------------------------
# Development / Test Configuration Permissiveness Tests
# ---------------------------------------------------------------------------


def test_default_development_mongodb_configuration(monkeypatch):
    """Default development configuration selects english db and localhost URI."""
    monkeypatch.delenv("MONGO_DB_NAME", raising=False)
    monkeypatch.delenv("MONGO_URI", raising=False)
    monkeypatch.delenv("MONGODB_URL", raising=False)
    s = Settings(ENVIRONMENT="development")
    assert s.MONGO_URI == "mongodb://127.0.0.1:27017/english"
    assert s.MONGO_DB_NAME == "english"


def test_development_permits_localhost(monkeypatch):
    """Development environment permits localhost and loopback addresses."""
    monkeypatch.delenv("MONGO_DB_NAME", raising=False)
    s = Settings(
        ENVIRONMENT="development",
        MONGO_URI="mongodb://localhost:27017/english_dev",
    )
    assert s.MONGO_URI == "mongodb://localhost:27017/english_dev"
    assert s.MONGO_DB_NAME == "english_dev"


# ---------------------------------------------------------------------------
# URI Alias & Database Name Resolution Tests
# ---------------------------------------------------------------------------


def test_explicit_staging_uri_synchronizes_db_name(monkeypatch):
    """Explicit staging URI with custom path automatically synchronizes MONGO_DB_NAME."""
    monkeypatch.delenv("MONGO_DB_NAME", raising=False)
    s = Settings(
        ENVIRONMENT="development",
        MONGO_URI="mongodb://mongo:27017/english_staging",
    )
    assert s.MONGO_URI == "mongodb://mongo:27017/english_staging"
    assert s.MONGO_DB_NAME == "english_staging"


def test_mongodb_url_alias_accepted(monkeypatch):
    """MONGODB_URL is accepted as a valid alias for MONGO_URI."""
    monkeypatch.delenv("MONGO_DB_NAME", raising=False)
    s = Settings(
        ENVIRONMENT="development",
        MONGODB_URL="mongodb://staging-host:27017/english_custom_db?replicaSet=rs0",
    )
    assert s.MONGO_URI == "mongodb://staging-host:27017/english_custom_db?replicaSet=rs0"
    assert s.MONGO_DB_NAME == "english_custom_db"


def test_explicit_db_name_override_preserved_when_uri_lacks_path(monkeypatch):
    """Explicitly supplied MONGO_DB_NAME is preserved when URI lacks database path."""
    monkeypatch.delenv("MONGO_DB_NAME", raising=False)
    s = Settings(
        ENVIRONMENT="development",
        MONGO_URI="mongodb://mongo:27017",
        MONGO_DB_NAME="override_db",
    )
    assert s.MONGO_URI == "mongodb://mongo:27017"
    assert s.MONGO_DB_NAME == "override_db"


def test_matching_explicit_db_name_and_uri_path_succeeds(monkeypatch):
    """Explicit MONGO_DB_NAME matching URI path succeeds without conflict."""
    monkeypatch.delenv("MONGO_DB_NAME", raising=False)
    s = Settings(
        ENVIRONMENT="development",
        MONGO_URI="mongodb://mongo:27017/same_db",
        MONGO_DB_NAME="same_db",
    )
    assert s.MONGO_URI == "mongodb://mongo:27017/same_db"
    assert s.MONGO_DB_NAME == "same_db"


def test_conflicting_explicit_db_name_and_uri_path_rejected(monkeypatch):
    """Explicit MONGO_DB_NAME conflicting with URI path raises ValidationError."""
    monkeypatch.delenv("MONGO_DB_NAME", raising=False)
    with pytest.raises(ValidationError) as exc:
        Settings(
            ENVIRONMENT="development",
            MONGO_URI="mongodb://mongo:27017/db_from_uri",
            MONGO_DB_NAME="different_explicit_db",
        )
    assert "Conflicting MongoDB database names" in str(exc.value)


# ---------------------------------------------------------------------------
# Production Fail-Closed Validation Tests
# ---------------------------------------------------------------------------


def test_production_rejects_default_localhost_uri(monkeypatch):
    """Production rejects default localhost/127.0.0.1 URI."""
    monkeypatch.delenv("MONGO_DB_NAME", raising=False)
    monkeypatch.delenv("MONGO_URI", raising=False)
    monkeypatch.delenv("MONGODB_URL", raising=False)
    with pytest.raises(ValidationError) as exc:
        Settings(
            ENVIRONMENT="production",
            JWT_ACCESS_SECRET=VALID_JWT_ACCESS,
            JWT_REFRESH_SECRET=VALID_JWT_REFRESH,
        )
    assert "cannot use localhost/loopback address" in str(exc.value)


def test_production_rejects_explicit_localhost_uri(monkeypatch):
    """Production rejects explicit 'localhost' hostname."""
    monkeypatch.delenv("MONGO_DB_NAME", raising=False)
    with pytest.raises(ValidationError) as exc:
        Settings(
            ENVIRONMENT="production",
            JWT_ACCESS_SECRET=VALID_JWT_ACCESS,
            JWT_REFRESH_SECRET=VALID_JWT_REFRESH,
            MONGO_URI="mongodb://localhost:27017/english_prod",
        )
    assert "cannot use localhost/loopback address" in str(exc.value)


def test_production_rejects_explicit_127_loopback_uri(monkeypatch):
    """Production rejects 127.0.0.1 and arbitrary 127.* addresses."""
    monkeypatch.delenv("MONGO_DB_NAME", raising=False)
    with pytest.raises(ValidationError) as exc:
        Settings(
            ENVIRONMENT="production",
            JWT_ACCESS_SECRET=VALID_JWT_ACCESS,
            JWT_REFRESH_SECRET=VALID_JWT_REFRESH,
            MONGO_URI="mongodb://127.0.0.5:27017/english_prod",
        )
    assert "cannot use localhost/loopback address" in str(exc.value)


def test_production_rejects_0_0_0_0_uri(monkeypatch):
    """Production rejects 0.0.0.0 address."""
    monkeypatch.delenv("MONGO_DB_NAME", raising=False)
    with pytest.raises(ValidationError) as exc:
        Settings(
            ENVIRONMENT="production",
            JWT_ACCESS_SECRET=VALID_JWT_ACCESS,
            JWT_REFRESH_SECRET=VALID_JWT_REFRESH,
            MONGO_URI="mongodb://0.0.0.0:27017/english_prod",
        )
    assert "cannot use localhost/loopback address" in str(exc.value)


def test_production_rejects_missing_empty_uri(monkeypatch):
    """Production rejects missing or empty MONGO_URI."""
    monkeypatch.delenv("MONGO_DB_NAME", raising=False)
    with pytest.raises(ValidationError) as exc:
        Settings(
            ENVIRONMENT="production",
            JWT_ACCESS_SECRET=VALID_JWT_ACCESS,
            JWT_REFRESH_SECRET=VALID_JWT_REFRESH,
            MONGO_URI="   ",
        )
    assert "must be explicitly configured in production" in str(exc.value)


def test_production_rejects_invalid_scheme(monkeypatch):
    """Production rejects URI that does not start with mongodb:// or mongodb+srv://."""
    monkeypatch.delenv("MONGO_DB_NAME", raising=False)
    with pytest.raises(ValidationError) as exc:
        Settings(
            ENVIRONMENT="production",
            JWT_ACCESS_SECRET=VALID_JWT_ACCESS,
            JWT_REFRESH_SECRET=VALID_JWT_REFRESH,
            MONGO_URI="http://cluster.internal:27017/english_prod",
        )
    assert "must begin with 'mongodb://' or 'mongodb+srv://'" in str(exc.value)


def test_production_accepts_valid_remote_cluster_uri(monkeypatch):
    """Production accepts valid non-localhost cluster URI with database name."""
    monkeypatch.delenv("MONGO_DB_NAME", raising=False)
    s = Settings(
        ENVIRONMENT="production",
        JWT_ACCESS_SECRET=VALID_JWT_ACCESS,
        JWT_REFRESH_SECRET=VALID_JWT_REFRESH,
        MONGO_URI="mongodb://staging-mongo.internal:27017/english_prod",
    )
    assert s.MONGO_URI == "mongodb://staging-mongo.internal:27017/english_prod"
    assert s.MONGO_DB_NAME == "english_prod"


def test_production_accepts_valid_srv_uri(monkeypatch):
    """Production accepts valid mongodb+srv URI."""
    monkeypatch.delenv("MONGO_DB_NAME", raising=False)
    s = Settings(
        ENVIRONMENT="production",
        JWT_ACCESS_SECRET=VALID_JWT_ACCESS,
        JWT_REFRESH_SECRET=VALID_JWT_REFRESH,
        MONGO_URI="mongodb+srv://cluster0.example.com/english_prod?retryWrites=true",
    )
    assert s.MONGO_URI == "mongodb+srv://cluster0.example.com/english_prod?retryWrites=true"
    assert s.MONGO_DB_NAME == "english_prod"
