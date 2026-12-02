from typing import Self
from urllib.parse import urlparse

from pydantic import AliasChoices, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "backend/.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Server configuration
    ENVIRONMENT: str = Field(default="development")
    PORT: int = Field(default=8000)
    HOST: str = Field(default="0.0.0.0")
    DEBUG: bool = Field(default=True)
    CLIENT_ORIGIN: str = Field(default="http://localhost:5173,http://localhost")

    # MongoDB connection
    MONGO_URI: str = Field(
        default="mongodb://127.0.0.1:27017/english",
        validation_alias=AliasChoices("MONGO_URI", "MONGODB_URL"),
    )
    MONGO_DB_NAME: str = Field(default="english")
    MONGO_MAX_CONNECTIONS: int = Field(default=100)
    MONGO_MIN_CONNECTIONS: int = Field(default=10)

    # Redis connection
    REDIS_URL: str = Field(default="redis://127.0.0.1:6379/0")

    # JWT Authentication
    JWT_ACCESS_SECRET: str = Field(default="mysecretkey")
    JWT_REFRESH_SECRET: str = Field(default="myrefreshkey")
    JWT_ACCESS_EXPIRES_MINUTES: int = Field(default=15)
    JWT_REFRESH_EXPIRES_DAYS: int = Field(default=7)
    JWT_REFRESH_EXPIRES_HOURS_SESSION: int = Field(default=12)
    JWT_ALGORITHM: str = Field(default="HS256")
    AUTH_ALLOW_LEGACY_TOKENS: bool = Field(default=True)
    JWT_ISSUER: str | None = Field(default=None)
    JWT_AUDIENCE: str | None = Field(default=None)

    # OpenRouter AI Configuration
    OPENROUTER_API_KEY_V2: str = Field(default="")
    OPENROUTER_MODEL: str = Field(default="openai/gpt-4.1-mini")
    OPENROUTER_MAX_TOKENS: int = Field(default=4000)
    OPENROUTER_SITE_URL: str = Field(default="http://localhost:5173")
    OPENROUTER_APP_NAME: str = Field(default="ielts-performance-platform")

    # Writing Evaluation Service Configuration
    WRITING_EVALUATOR_PROVIDER: str = Field(default="mock")
    WRITING_TASK2_SCORER_URL: str = Field(default="")
    ALLOW_MOCK_EVALUATION: bool = Field(default=False)
    WRITING_JOB_LOCK_TIMEOUT_SECONDS: int = Field(default=300)
    WRITING_JOB_MAX_ATTEMPTS: int = Field(default=3)
    WRITING_EVALUATION_HEARTBEAT_INTERVAL_SECONDS: float = Field(default=15.0)
    WRITING_EVALUATION_PROVIDER_TIMEOUT_SECONDS: float = Field(default=120.0)
    WRITING_ORPHANED_SUBMISSION_RECONCILIATION_AGE_SECONDS: int = Field(default=300)

    # Email Service
    RESEND_API_KEY: str = Field(default="")
    RESEND_FROM: str = Field(default="AVEN <onboarding@resend.dev>")
    SMTP_HOST: str = Field(default="")
    SMTP_PORT: int = Field(default=465)
    SMTP_USER: str = Field(default="")
    SMTP_PASS: str = Field(default="")
    SMTP_SECURE: bool = Field(default=True)
    MAIL_FROM: str = Field(default="no-reply@example.com")

    # S3 / Object Storage
    S3_ENDPOINT_URL: str = Field(default="")
    S3_ACCESS_KEY: str = Field(default="")
    S3_SECRET_KEY: str = Field(default="")
    S3_BUCKET_NAME: str = Field(default="ielts-media")
    STORAGE_LOCAL_DIR: str = Field(default="./storage_data")

    @property
    def allowed_cors_origins(self) -> list[str]:
        return [
            origin.strip().rstrip("/") for origin in self.CLIENT_ORIGIN.split(",") if origin.strip()
        ]

    @model_validator(mode="after")
    def validate_jwt_secrets(self) -> Self:
        is_production = self.ENVIRONMENT.lower() in ("production", "prod")
        insecure_defaults = {
            "mysecretkey",
            "myrefreshkey",
            "dev-access-secret-change-me",
            "dev-refresh-secret-change-me",
            "secret",
            "changeme",
        }

        if is_production:
            if not self.JWT_ACCESS_SECRET or self.JWT_ACCESS_SECRET in insecure_defaults:
                raise ValueError(
                    "Production configuration error: JWT_ACCESS_SECRET must be explicitly set and cannot use insecure default values."
                )
            if not self.JWT_REFRESH_SECRET or self.JWT_REFRESH_SECRET in insecure_defaults:
                raise ValueError(
                    "Production configuration error: JWT_REFRESH_SECRET must be explicitly set and cannot use insecure default values."
                )
            if len(self.JWT_ACCESS_SECRET.encode("utf-8")) < 32:
                raise ValueError(
                    "Production configuration error: JWT_ACCESS_SECRET must be at least 32 bytes long for HS256 (RFC 7518 Section 3.2)."
                )
            if len(self.JWT_REFRESH_SECRET.encode("utf-8")) < 32:
                raise ValueError(
                    "Production configuration error: JWT_REFRESH_SECRET must be at least 32 bytes long for HS256 (RFC 7518 Section 3.2)."
                )
            if self.JWT_ACCESS_SECRET == self.JWT_REFRESH_SECRET:
                raise ValueError(
                    "Production configuration error: JWT_ACCESS_SECRET and JWT_REFRESH_SECRET must be distinct secrets."
                )

        return self

    @model_validator(mode="after")
    def validate_mongodb_config(self) -> Self:
        is_production = self.ENVIRONMENT.lower() in ("production", "prod")
        is_uri_explicit = (
            "MONGO_URI" in self.model_fields_set or "MONGODB_URL" in self.model_fields_set
        )
        is_dbname_explicit = "MONGO_DB_NAME" in self.model_fields_set

        # 1. Database name synchronization and conflict detection
        if self.MONGO_URI:
            try:
                parsed = urlparse(self.MONGO_URI)
                path = parsed.path.lstrip("/")
                uri_db_name = path.split("?")[0] if path else None

                if is_uri_explicit and is_dbname_explicit:
                    if uri_db_name and self.MONGO_DB_NAME != uri_db_name:
                        raise ValueError(
                            f"Configuration error: Conflicting MongoDB database names. "
                            f"URI path specifies '{uri_db_name}', but MONGO_DB_NAME is set to '{self.MONGO_DB_NAME}'."
                        )
                elif is_uri_explicit and uri_db_name:
                    self.MONGO_DB_NAME = uri_db_name
                elif is_dbname_explicit and not is_uri_explicit:
                    netloc = parsed.netloc or "127.0.0.1:27017"
                    query = f"?{parsed.query}" if parsed.query else ""
                    scheme = parsed.scheme or "mongodb"
                    self.MONGO_URI = f"{scheme}://{netloc}/{self.MONGO_DB_NAME}{query}"
            except ValueError:
                raise
            except Exception:
                pass

        # 2. Production fail-closed assertions
        if is_production:
            if not self.MONGO_URI or not self.MONGO_URI.strip():
                raise ValueError(
                    "Production configuration error: MONGO_URI (or MONGODB_URL) must be explicitly configured in production."
                )

            mongo_uri = self.MONGO_URI.strip()

            # Scheme validation
            if not (mongo_uri.startswith("mongodb://") or mongo_uri.startswith("mongodb+srv://")):
                raise ValueError(
                    "Production configuration error: MONGO_URI must begin with 'mongodb://' or 'mongodb+srv://'."
                )

            # Localhost / loopback rejection
            try:
                parsed = urlparse(mongo_uri)
                netloc = parsed.netloc
                if "@" in netloc:
                    netloc = netloc.split("@", 1)[1]
                hosts = []
                for h in netloc.split(","):
                    h = h.strip()
                    if not h:
                        continue
                    if "[" in h and "]" in h:
                        host = h.split("]")[0].split("[")[1].strip().lower()
                    else:
                        host = h.split(":")[0].strip().lower()
                    hosts.append(host)

                localhost_patterns = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}
                for h in hosts:
                    if h in localhost_patterns or h.startswith("127."):
                        raise ValueError(
                            f"Production configuration error: MONGO_URI cannot use localhost/loopback address '{h}' in production."
                        )
            except ValueError:
                raise
            except Exception as err:
                raise ValueError(
                    f"Production configuration error: Invalid MONGO_URI: {err}"
                ) from err

        return self


settings = Settings()
