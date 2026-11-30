---
name: fastapi-engineering
description: Use when creating, reviewing, debugging, or refactoring the IELTS platform's Python FastAPI backend, including asynchronous endpoints, Pydantic schemas, dependency injection, middleware, and application lifecycle.
---

# FastAPI Engineering

This skill provides comprehensive standards and patterns for building and reviewing the IELTS educational platform backend using modern asynchronous FastAPI and Pydantic v2.

---

## 1. Architecture & Layering

Follow the project's modular monolith architecture. Keep HTTP presentation strictly separate from application use cases, domain logic, and persistence infrastructure.

```
module_name/
├── presentation/
│   ├── router.py             # FastAPI router definitions & endpoints
│   ├── requests.py           # Pydantic v2 request schemas
│   └── responses.py          # Pydantic v2 response schemas
├── application/
│   ├── use_cases/            # Application business workflows
│   ├── dtos.py               # Inter-layer data transfer objects
│   └── interfaces/           # Repository and service interfaces
├── domain/
│   ├── entities.py           # Pure Python domain models & value objects
│   └── rules.py              # Pure domain rules & band formulas
└── infrastructure/
    ├── repositories.py       # PyMongo Async database repositories
    └── adapters.py           # External client adapters
```

---

## 2. Implementation Rules

- **FastAPI Routers:** Organize endpoints by bounded contexts using `APIRouter(prefix="/...", tags=["..."])`.
- **Pydantic v2 Validation:**
  - Define explicit request and response models for every endpoint.
  - Set `str_strip_whitespace=True` and `extra="forbid"`.
  - Use Pydantic's `@field_validator` and `@model_validator` for domain constraints.
- **Dependency Injection:**
  - Inject application use cases and services via `Depends()`.
  - Construct dependencies using factory functions (e.g., `get_submission_use_case()`).
- **Asynchronous Execution:**
  - Declare route handlers as `async def`.
  - Use asynchronous database queries (`await collection.find_one(...)`).
  - Do not call blocking synchronous I/O or sleep inside async routes.
- **Lifespan Management:**
  - Manage shared application resources (`AsyncMongoClient`, `Redis`, `httpx.AsyncClient`) inside the `lifespan` handler.
  - Expose clients on `app.state` and provide typed dependency injection providers.
- **Thin Route Handlers:**
  - Route handlers must only validate input, call the application use case, and return the result.
  - Never put domain logic, raw database queries, or scoring algorithms directly inside router functions.
- **Centralized Exception Handling:**
  - Register exception handlers using `@app.exception_handler(DomainException)`.
  - Ensure uniform error payloads with predictable error codes and helpful messages.

---

## 3. Database Access Rules

- **Official PyMongo Async Driver:**
  - Use `pymongo.asynchronous.AsyncMongoClient`.
  - **Do not introduce Motor.**
  - Access collections via repository classes implemented in the infrastructure layer.
- **No Direct Route Access:**
  - Never call `db[collection]` directly inside route functions.
  - Pass filtered query parameters through repository abstractions.

---

## 4. Code Pattern Example

### Thin Router Handler:
```python
from fastapi import APIRouter, Depends, status, HTTPException
from app.modules.examination.presentation.requests import SubmitReadingAttemptRequest
from app.modules.examination.presentation.responses import AttemptResultResponse
from app.modules.examination.application.use_cases import SubmitReadingAttemptUseCase
from app.core.dependencies import get_current_student, get_submit_reading_use_case

router = APIRouter(prefix="/reading", tags=["Reading Examination"])

@router.post(
    "/attempts",
    response_model=AttemptResultResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit and auto-grade a Reading test attempt",
)
async def submit_reading_attempt(
    payload: SubmitReadingAttemptRequest,
    current_student: AuthenticatedUser = Depends(get_current_student),
    use_case: SubmitReadingAttemptUseCase = Depends(get_submit_reading_use_case),
) -> AttemptResultResponse:
    dto = payload.to_dto(student_id=current_student.id, org_id=current_student.org_id)
    result = await use_case.execute(dto)
    return AttemptResultResponse.from_dto(result)
```

---

## 5. Review Checklist

Before approving or finalizing any FastAPI code:
- [ ] Is the route handler thin, handling only HTTP presentation concerns?
- [ ] Is business logic cleanly encapsulated inside an application use case?
- [ ] Are dependencies injected explicitly using `Depends()`?
- [ ] Are asynchronous operations genuinely non-blocking?
- [ ] Are request and response schemas explicit Pydantic v2 models?
- [ ] Is authorization and tenant isolation validated on the backend?
- [ ] Are errors and edge cases handled consistently through centralized handlers?
- [ ] Are automated unit and integration tests provided?
