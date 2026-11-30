# Testing Standards & Verification Rules

Apply these persistent testing standards across all automated test suites and validation workflows.

---

## 1. Testing Layers & Responsibilities
All backend modules must maintain automated test suites covering six distinct layers:

1. **Domain Unit Tests:**
   - Test pure business rules, band conversion tables, scoring algorithms, and time calculation formulas.
   - Run without databases, network access, or external mocks.
2. **Application Use-Case Tests:**
   - Test command and query handlers by supplying mock repository interfaces.
   - Verify workflow coordination, validation gates, and domain event publishing.
3. **Repository Integration Tests:**
   - Test database queries, index behavior, projection filters, and atomic updates against an ephemeral MongoDB test instance.
4. **API Endpoint Tests:**
   - Test FastAPI routes using `httpx.AsyncClient` or `TestClient`.
   - Validate status codes, Pydantic schema serialization, and middleware execution.
5. **Security & Permission Tests:**
   - Verify role enforcement, cross-tenant read/write prevention, token revocation, and invalid credential rejections.
6. **Examination Concurrency & Resilience Tests:**
   - Test concurrent answer submissions, duplicate submit calls (idempotency), session recovery, and network disconnect scenarios.

---

## 2. Mandatory Test Scenarios
Every module must implement automated tests for:
- **Authentication:** Valid logins, expired tokens, tampered signatures, and revoked refresh tokens.
- **Tenant Isolation:** Cross-tenant access attempts must return `403 Forbidden` or `404 Not Found`.
- **Examination Idempotency:** Invoking a test submission endpoint twice in rapid succession must yield identical band scores and attempt IDs without duplicate attempts or score distortion.
- **Concurrency & Race Conditions:** Simultaneous answer updates from multiple requests must not overwrite or corrupt answer state.
- **External Provider Failures:** Verify system behavior and graceful error handling when OpenRouter AI or Redis is unreachable.
- **Boundary Conditions:** Submitting 0 words, exactly 150/250 words, or exceeding word limits; invalid dates; non-existent IDs.

---

## 3. Test Execution & Reporting Rules
- **No Production Testing:** Never execute destructive or test suites against staging or production environments.
- **State Independence:** Every test must set up its own state and clean up after execution.
- **Execution Truthfulness:**
  - Never state or imply that tests passed without executing them via test runner tools.
  - Test reports must categorize:
    - Executed and passed.
    - Executed and failed.
    - Not executed / skipped.
    - Known untested scenarios.
- **Coverage Target:** Aim for >= 85% branch coverage on core domain and application use cases.
