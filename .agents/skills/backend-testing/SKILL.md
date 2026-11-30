---
name: backend-testing
description: Use when writing, executing, or reviewing backend tests, including pytest unit tests, FastAPI API tests, MongoDB integration tests, tenant isolation, examination concurrency, and background jobs.
---

# Backend Testing Practices

This skill specifies methodologies, automated test layers, fixtures, and execution rules for verifying the IELTS platform backend with high confidence and deterministic repeatability.

---

## 1. Testing Layers & Directory Structure

```
tests/
├── unit/                     # Pure domain logic tests (no DB, no network)
│   ├── test_band_calculator.py
│   ├── test_exam_lifecycle.py
│   └── test_risk_heuristics.py
├── application/              # Use case tests with mock repositories
│   ├── test_submit_reading_attempt.py
│   └── test_evaluate_essay_use_case.py
├── integration/              # Tests against ephemeral MongoDB test instance
│   ├── test_attempt_repository.py
│   ├── test_user_repository.py
│   └── test_tenant_isolation.py
├── api/                      # FastAPI endpoint tests using TestClient / httpx
│   ├── test_auth_routes.py
│   ├── test_examination_routes.py
│   └── test_teacher_routes.py
├── concurrency/              # Race condition, locking, & idempotency tests
│   ├── test_idempotent_submissions.py
│   └── test_concurrent_answer_updates.py
├── fixtures/                 # Shared payloads, sample exams, DTO factories
│   └── exam_fixtures.py
└── conftest.py               # Global pytest fixtures and lifespan hooks
```

---

## 2. Mandatory Test Scenarios

1. **Authentication & Session Lifecycle:**
   - Successful login with correct credentials -> JWT + secure cookie issued.
   - Rejection of invalid passwords and non-existent users.
   - Refresh token rotation and instant revocation on reuse detection.
2. **Tenant Isolation & Permissions:**
   - Attempting to query an organization's class with a student token from another organization -> `403 Forbidden` or `404 Not Found`.
   - Modifying someone else's exam attempt -> `403 Forbidden`.
3. **Examination Idempotency:**
   - Repeatedly posting the same submission payload must return the original graded score without creating duplicate records or altering existing grades.
4. **Concurrent Answer Updates:**
   - Sending two concurrent answer updates to an active session must handle conflict resolution gracefully without state corruption.
5. **Session Interruption & Recovery:**
   - Reconnecting to an in-progress exam after 10 minutes must compute the correct remaining server time without resetting the clock.
6. **External Provider Resilience:**
   - Simulating OpenRouter API 500 errors or rate limits -> Use case must capture the failure, preserve the essay text, and set status to `EVALUATION_FAILED` or queue a background retry.

---

## 3. Pytest Fixture Patterns

### Ephemeral Database Fixture:
```python
import pytest
from pymongo.asynchronous import AsyncMongoClient

@pytest.fixture(scope="session")
async def mongo_client():
    client = AsyncMongoClient("mongodb://127.0.0.1:27017/english_test")
    yield client
    await client.drop_database("english_test")
    await client.close()

@pytest.fixture
async def clean_db(mongo_client):
    db = mongo_client["english_test"]
    yield db
    # Clean collections after each test
    for collection_name in await db.list_collection_names():
        await db[collection_name].delete_many({})
```

### FastAPI Async Client Fixture:
```python
import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app

@pytest.fixture
async def api_client():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client
```

---

## 4. Testing Rules & Discipline

- **Test Behavior, Not Implementation:** Focus assertions on inputs, observable outputs, domain state transitions, and HTTP contracts.
- **No Production Operations:** Never run tests against staging or production databases.
- **Async Resource Teardown:** Ensure all client sessions and connections are closed to prevent unclosed socket warnings.
- **Reporting Standards:** Always clearly differentiate between:
  - Tests executed and passed.
  - Tests executed and failed.
  - Tests skipped or not executed.
  - Known untested edge cases.
