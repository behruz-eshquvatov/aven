from datetime import datetime

from pydantic import BaseModel, Field


class HealthCheckResponse(BaseModel):
    status: str = Field(default="healthy", description="Overall system health status")
    timestamp: datetime = Field(description="Current server timestamp (UTC)")
    database_status: str = Field(description="MongoDB connection state")
    redis_status: str = Field(description="Redis connection state")
    environment: str = Field(description="Application environment (development, production)")
    version: str = Field(default="1.0.0", description="Application version")


class SystemInfoResponse(BaseModel):
    name: str = "IELTS Preparation & Performance Platform"
    description: str = "Modular Monolith Backend powered by FastAPI & PyMongo Async"
    docs_url: str = "/docs"
    api_prefix: str = "/api/v1"
    supported_modules: list[str] = [
        "identity_access",
        "examination",
        "ai_evaluation",
        "classroom",
        "analytics",
    ]
