# Backend Conventions & Coding Standards

Apply these persistent conventions to all Python, FastAPI, and asynchronous backend development.

---

## 1. Language & Framework Standards
- **Python Version:** Python 3.11+ using modern typing features (`|` union syntax, `TypeAlias`, `Self`).
- **Framework:** FastAPI with explicit Pydantic v2 schemas.
- **Database Driver:** Use the official asynchronous PyMongo API (`pymongo.asynchronous.AsyncMongoClient`).
  - **Strict Rule:** Do not install or import Motor.
- **Asynchronous I/O:** Every database query, network call, and cache operation must use `async`/`await`. Avoid running blocking synchronous calls inside async event loops.

---

## 2. FastAPI Route & Controller Conventions
1. **Thin Route Handlers:** Routes must contain only:
   - Dependency injection resolution (`Depends`).
   - Invocation of an application use case / service.
   - Return of typed Pydantic response models.
2. **Explicit Response Models:**
   - Always declare `response_model=...` and appropriate `status_code` in router decorators.
   - Do not return raw dictionary payloads or unmapped database documents.
3. **HTTP Status Code Discipline:**
   - `200 OK`: Successful read or update.
   - `201 Created`: Successful resource creation (include `Location` header where appropriate).
   - `204 No Content`: Successful action with empty response body.
   - `400 Bad Request`: Malformed payload or validation rule breach.
   - `401 Unauthorized`: Missing or invalid authentication token.
   - `403 Forbidden`: Authenticated user lacks permission or tenant context.
   - `404 Not Found`: Resource does not exist.
   - `409 Conflict`: Duplicate key error or state collision.
   - `422 Unprocessable Entity`: Schema validation error.
   - `500 Internal Server Error`: Unexpected server exception.

---

## 3. Pydantic v2 Schemas & Data Transfer Objects (DTOs)
- Keep request schemas, response schemas, and internal DTOs distinct:
  - `CreateClassRequest`
  - `UpdateClassRequest`
  - `ClassResponse`
  - `ClassDTO`
- Use Pydantic v2 configurations:
  ```python
  from pydantic import BaseModel, ConfigDict

  class CoreDTO(BaseModel):
      model_config = ConfigDict(
          populate_by_name=True,
          str_strip_whitespace=True,
          extra="forbid",
      )
  ```
- Exclude internal database identifiers (`_id`, internal hashes) from public response models.

---

## 4. Application Lifespan & Client Management
- Manage long-lived infrastructure clients using FastAPI's `lifespan` context manager:
  ```python
  from contextlib import asynccontextmanager
  from fastapi import FastAPI
  from pymongo.asynchronous import AsyncMongoClient
  import redis.asyncio as aioredis
  import httpx

  @asynccontextmanager
  async def lifespan(app: FastAPI):
      # Initialize singletons
      app.state.mongo_client = AsyncMongoClient(settings.MONGO_URI)
      app.state.redis_client = aioredis.from_url(settings.REDIS_URL)
      app.state.http_client = httpx.AsyncClient(timeout=30.0)
      yield
      # Clean teardown
      await app.state.mongo_client.close()
      await app.state.redis_client.close()
      await app.state.http_client.aclose()
  ```
- Access clients via FastAPI dependency injection rather than importing global instances.

---

## 5. Error Handling & Exception Flow
- Define custom domain exceptions inheriting from a base `DomainException`.
- Handle domain exceptions globally using FastAPI exception handlers that translate domain errors into standardized error responses:
  ```json
  {
    "error_code": "EXAM_ALREADY_SUBMITTED",
    "message": "This examination attempt has already been submitted and cannot be modified.",
    "details": {}
  }
  ```
- Never catch generic exceptions silently with empty `except:` or `pass`.
