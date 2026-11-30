---
name: api-design-engineering
description: Use when creating, reviewing, designing, or refactoring RESTful APIs, HTTP endpoints, Pydantic DTO contracts, URL schemes, pagination, idempotency mechanisms, error response structures, and OpenAPI specifications.
---

# API Design Engineering

This skill provides comprehensive standards, RESTful guidelines, schema validation rules, and error contract conventions for designing public and private HTTP APIs across the IELTS educational platform.

---

## 1. RESTful URL Design & Resource Hierarchy

### 1.1 Resource Naming Conventions
- Always use **plural nouns** for resource collections (e.g., `/classes`, `/attempts`, `/students`).
- Use kebab-case for multi-word paths (e.g., `/daily-tasks`, `/writing-task1`, `/phone-exemption`).
- Express relationships using clean sub-resource nesting (maximum 2 levels deep):
  ```
  /api/v1/classes/{class_id}/students
  /api/v1/classes/{class_id}/homework-units
  /api/v1/students/{student_id}/attempts
  ```
- Avoid deep nesting (> 2 levels). If accessing a deeply nested entity, use top-level resources with query filters:
  - ❌ `/api/v1/organizations/{org_id}/teachers/{t_id}/classes/{c_id}/students/{s_id}/attempts/{a_id}`
  - ✅ `/api/v1/attempts/{attempt_id}`

### 1.2 HTTP Verb Usage
| Verb | Usage | Idempotent | Safe | Typical Status Codes |
| :--- | :--- | :---: | :---: | :--- |
| `GET` | Read single resource or list | Yes | Yes | `200 OK`, `404 Not Found` |
| `POST` | Create resource or execute non-idempotent action | No | No | `201 Created`, `200 OK`, `400 Bad Request` |
| `PUT` | Full replacement of existing resource | Yes | No | `200 OK`, `404 Not Found` |
| `PATCH` | Partial update of existing resource | No* | No | `200 OK`, `400 Bad Request` |
| `DELETE` | Remove existing resource | Yes | No | `204 No Content`, `404 Not Found` |

---

## 2. Request & Response Payload Conventions

### 2.1 Pydantic v2 Schema Modeling
- Keep Request models, Internal DTOs, and Response models strictly isolated.
- Request payloads must forbid unknown fields:
  ```python
  from pydantic import BaseModel, ConfigDict, Field

  class SubmitAnswerRequest(BaseModel):
      model_config = ConfigDict(
          extra="forbid",
          str_strip_whitespace=True,
          populate_by_name=True,
      )
      question_number: int = Field(..., ge=1, le=40, description="IELTS question number 1-40")
      answer_text: str = Field(..., min_length=1, max_length=120)
  ```
- Response models must never expose internal database keys (`_id`, `password_hash`, `refresh_token_hash`).

### 2.2 Standard Success Response
For single resource endpoints, return the object directly with accurate typing:
```json
{
  "id": "att_672b12fa",
  "test_id": "rd_cambridge_18_t1",
  "student_id": "usr_99812",
  "status": "COMPLETED",
  "band_score": 7.5,
  "submitted_at": "2026-11-16T18:30:00Z"
}
```

### 2.3 Standard Paginated Response
All list endpoints must support standardized pagination:
```json
{
  "items": [...],
  "pagination": {
    "total_count": 142,
    "limit": 20,
    "offset": 0,
    "has_next": true,
    "cursor": "eyJpZCI6ICJhdHRfNjc..."
  }
}
```

---

## 3. Idempotency Mechanisms

Critical write operations (examination submissions, billing charges, unit completions) must support **Idempotency Keys**:

### Specification:
- Client sends header: `Idempotency-Key: <UUIDv4>`
- Application checks Redis for existing key with prefix `idempotency:<user_id>:<key>`:
  - If found with state `COMPLETED`: Return cached response status code and body immediately.
  - If found with state `IN_PROGRESS`: Return `409 Conflict` (Operation currently in progress).
  - If not found: Cache key as `IN_PROGRESS` with a 120-second TTL, execute the use case, save outcome to Redis with a 24-hour TTL, and return.

---

## 4. Standardized Error Format

All error responses must follow a consistent, machine-readable envelope:

```json
{
  "error": {
    "code": "EXAMINATION_TIME_EXPIRED",
    "message": "The allotted duration for this examination has expired.",
    "status_code": 400,
    "timestamp": "2026-11-16T22:15:00Z",
    "details": [
      {
        "field": "time_spent_seconds",
        "issue": "Submitted duration (3720s) exceeds maximum allowed (3600s + grace)."
      }
    ]
  }
}
```

### Error Code Taxonomy:
- `VALIDATION_ERROR` (422 / 400)
- `AUTHENTICATION_FAILED` (401)
- `PERMISSION_DENIED` (403)
- `RESOURCE_NOT_FOUND` (404)
- `RESOURCE_CONFLICT` (409)
- `RATE_LIMIT_EXCEEDED` (429)
- `INTERNAL_SERVER_ERROR` (500)

---

## 5. Versioning & OpenAPI Documentation

- **URI Versioning:** Prefix all endpoints with `/api/v1`.
- **Breaking Changes:** Any breaking schema change (field removal, type alteration) mandates a version bump (`/api/v2`) with documented migration paths.
- **OpenAPI Schema Quality:**
  - Every router endpoint must include `summary`, `description`, `response_model`, and `responses={...}` specifying potential error codes.
  - Decorate security requirements using FastAPI dependencies (`security=[{"BearerAuth": []}]`).
