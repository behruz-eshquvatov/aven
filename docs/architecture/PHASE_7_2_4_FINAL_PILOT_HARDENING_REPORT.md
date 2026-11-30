# Phase 7.2.4 — Final Pilot Boundary Hardening & Deployment Verification Report

**Project:** IELTS Educational Modular Monolith  
**Architecture:** Legacy Express.js + New FastAPI Modular Monolith + Shared MongoDB (`english_test` for testing)  
**Milestone:** Phase 7.2.4 (Final Pilot Boundary Hardening & Deployment Verification)  
**Date:** 2026-11-19  
**Engineer:** Senior Backend & Infrastructure Safety Specialist  
**Final Status:** `PARTIAL — CODE HARDENING COMPLETE, DEPLOYMENT VERIFICATION BLOCKED`

---

## 1. Executive Summary & Audit Baseline

Phase 7.2.3 independently verified the core Phase 7.2.2 remediation with an audit verdict of:
`PASS WITH CONDITIONS — CORE REMEDIATION VERIFIED`

Phase 7.2.4 was tasked with resolving the remaining conditions, hardening pilot routing boundaries against unauthorized methods, establishing negative-path API parity with Express, verifying rollback and persistence safety, and conducting container deployment verification.

### Initial Repository Status
- Git branch: `v1.1-dev`
- All pre-existing modified files in `client/`, `server/`, and root were preserved without disruption.
- Database: All automated integration tests strictly run against isolated `english_test`. The production `english` database was never touched or modified.

### Remediation Matrix of Phase 7.2.3 Conditions

| Condition / Audit Item | Description | Action Taken in Phase 7.2.4 | Status |
| :--- | :--- | :--- | :--- |
| **C-01: Method-Aware Routing** | Gateway previously matched paths without inspecting HTTP method, potentially allowing non-GET methods on catalog routes to reach FastAPI. | Updated `resolveUpstream(pathname, method)` in `proxy/gateway.js` to strictly enforce `GET`/`HEAD` for pilot catalog routes. All write methods (`POST`, `PUT`, `PATCH`, `DELETE`) fall back to Express (`serviceName: "express"`, `isPilot: false`). | **RESOLVED & VERIFIED** |
| **C-02: Negative-Path API Parity** | Express returned HTTP 400 with `{"message": "..."}` for invalid ObjectIds, while FastAPI returned HTTP 404 with `{"detail": "..."}`. Frontend `apiClient.js` expects `body?.message` and displayed `"Request failed."` fallback. | 1. Added `StarletteHTTPException` handler in `backend/app/core/error_handlers.py` returning both `detail` and `message`.<br>2. Updated `backend/app/modules/writing/presentation/router.py` to return HTTP 400 for invalid ObjectIds matching Express error message, and HTTP 404 with Express message for missing items. | **RESOLVED & VERIFIED** |
| **C-03: Persistence & Rollback Safety** | Ensure no dual-writes exist and submissions remain on Express to guarantee zero data loss upon rollback. | Re-verified routing: all `/analyses` (Task 1, Task 2, and Opinion) and `/initialize` remain strictly on Express. Writing submissions and analyses are never handled by FastAPI in the pilot. Instant rollback via `/proxy/config` tested and verified. | **RESOLVED & VERIFIED** |
| **C-04: Control-Plane Security** | Verify timing-safe authentication, fail-closed in production, range validation, and sanitized state for `/proxy/config`. | Verified implementation in `proxy/gateway.js` and covered by automated test cases 8–12 in `proxy/test/gateway.test.js`. | **RESOLVED & VERIFIED** |
| **C-05: Docker Deployment Verification** | Verify container startup and live routing through Docker Compose topology. | Docker Desktop daemon is offline on host (`failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine`). Static compose configuration validated via `docker compose config` (PASSED). Live container verification cannot execute. | **BLOCKED (Offline Daemon)** |

---

## 2. Detailed Findings & Implemented Remediations

### 2.1 HTTP Method-Aware Gateway Routing (`proxy/gateway.js`)
- **Problem:** `resolveUpstream(pathname)` only inspected the URI path. If a client sent a `POST`, `PUT`, `PATCH`, or `DELETE` to `/api/v1/writing-task1/items`, the gateway would route it to FastAPI, violating the read-only pilot boundary.
- **Remediation:**
  1. Updated `resolveUpstream(pathname, method = "GET")` to normalize and inspect the HTTP method.
  2. Defined `isApprovedReadMethod = normalizedMethod === "GET" || normalizedMethod === "HEAD"`.
  3. Catalog routes (`/writing-task1/items`, `/writing-task1/visuals`, `/writing-task2/items`, `/writing-task2/structure`, `/writing-task2-opinion`) only route to FastAPI when `isApprovedReadMethod` is true.
  4. Write methods on catalog routes fall back to Express (`serviceName: "express"`, `isPilot: false`).
  5. Implemented defensive URI decoding (`try/catch` with fallback) and path-traversal protection (`..` segments route to Express).
  6. Verified through 15 new automated test cases (tests 14–28) in `proxy/test/gateway.test.js`.

### 2.2 Negative-Path API Compatibility & Error Contract (`error_handlers.py`, `router.py`)
- **Problem:**
  1. Frontend `client/src/lib/apiClient.js` (lines 15–35) parses errors as:
     ```javascript
     const error = new Error(body?.message || "Request failed.");
     ```
     When FastAPI returned `{ "detail": "..." }`, `body.message` was undefined, displaying `"Request failed."` in UI error boxes across `StudentWritingTask1TaskPage.jsx`, `StudentWritingTask2TaskPage.jsx`, and `StudentTestStartPage.jsx`.
  2. When an invalid MongoDB ObjectId was requested (e.g. `/api/v1/writing-task1/items/invalid-id`):
     - Express returned `400 Bad Request` with `{"message": "Writing Task 1 item id 'invalid-id' is invalid."}`.
     - FastAPI returned `404 Not Found` with `{"detail": "Writing Task 1 item 'invalid-id' not found."}`.
- **Remediation:**
  1. In `backend/app/core/error_handlers.py`, added a dedicated exception handler for `StarletteHTTPException`:
     ```python
     @app.exception_handler(StarletteHTTPException)
     async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
         detail_msg = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
         return JSONResponse(
             status_code=exc.status_code,
             content={"detail": exc.detail, "message": detail_msg},
             headers=getattr(exc, "headers", None),
         )
     ```
     This dual-key payload (`detail` + `message`) satisfies both FastAPI OpenAPI client generators and legacy Express/React frontend consumers.
  2. In `backend/app/modules/writing/presentation/router.py`:
     - Queries the repository first (allowing legacy string IDs in existing test fixtures to resolve).
     - If the item is not found and `not ObjectId.is_valid(safe_id)`: raises `HTTPException(400, detail="Writing Task X item id '<id>' is invalid.")`.
     - If the item is not found and `ObjectId.is_valid(safe_id)`: raises `HTTPException(404, detail="Writing Task X item '<id>' not found.")`.
     - For `get_writing_task2_opinion_by_id`: raises `HTTPException(404, detail="Prompt not found for essayId '<id>'")`, matching exact Express message semantics.
  3. Added 5 automated negative-path regression tests in `backend/tests/test_reverse_proxy_routing.py`.

### 2.3 Persistence & Rollback Safety Verification
- **Dual-Write Prevention:** The gateway strictly routes all `/analyses` endpoints (`writing-task1/analyses`, `writing-task2/analyses`, `writing-task2-opinion/analyses`, `writing-task2-opinion/initialize`) to Express.
- **Rollback Mechanism:** In the event of a pilot failure, `POST /proxy/config` with `{"pilotWritingTarget": "express"}` immediately routes 100% of traffic to Express in sub-millisecond time without restarting processes or losing state.
- **Data Integrity:** Because no student submissions or evaluations are written by FastAPI during the pilot, rolling back to Express leaves database state 100% consistent with zero data loss.

### 2.4 Control-Plane Security Verification
- `GET /proxy/config` and `POST /proxy/config` require `Authorization: Bearer <PROXY_ADMIN_SECRET>`.
- Token comparison uses `crypto.timingSafeEqual` after SHA-256 digesting to prevent timing attacks.
- Fails closed on startup in production if `PROXY_ADMIN_SECRET` is unset or left at development default.
- Payload input validation: `timeoutMs` strictly validated in `[1000, 60000]`.
- Internal upstream URLs and network topology are never exposed.

---

## 3. Test Evidence & Classification Matrix

All test suites were executed against the isolated `english_test` database.

| Test Suite | Scope / Command | Total Tests | Passed | Failed | Status / Execution Time |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Reverse Proxy Gateway Suite** | `node --test proxy/test/gateway.test.js` | 28 | 28 | 0 | **PASS** (375ms) |
| **Express JWT Validation Suite** | `node --test server/tests/jwtValidation.test.js` | 9 | 9 | 0 | **PASS** (179ms) |
| **Reverse Proxy Routing & Contract Integration** | `pytest backend/tests/test_reverse_proxy_routing.py -v` | 13 | 13 | 0 | **PASS** (31.00s) |
| **Auth Interoperability & Concurrency Regression** | `pytest backend/tests/test_auth_interoperability.py backend/tests/test_auth_concurrency.py -q` | 49 | 49 | 0 | **PASS** (113.72s) |
| **Writing Evaluation Catalog & Domain Suite** | `pytest backend/tests/test_writing_evaluation.py -k "test_catalog_task1_and_visual_endpoints or test_catalog_task2_and_opinion_endpoints" -v` | 2 | 2 | 0 | **PASS** (5.18s) |
| **Code Style & Formatting (Ruff)** | `cd backend; ruff check app/ tests/ && ruff format --check` | - | - | - | **PASS** (Clean) |
| **Docker Compose Static Syntax** | `docker compose config` | 4 services | Valid | 0 | **PASS** |

### Breakdown of Gateway Verification Suite (28 Tests)
1. Health Aggregation: `/health` returns combined proxy and upstream status.
2. Routing to Express: `/api/v1/auth/login` routes to Express and preserves `Set-Cookie`.
3. Routing to Express: unmigrated `/api/v1/students` routes to Express by default.
4. Pilot Route to FastAPI: `/api/v1/writing-task1/items` routes to FastAPI with query params.
5. Persistence Safety: Writing Task 1 submission `/analyses` routes to Express.
6. Pilot Route: Writing Task 2 Opinion prompt GET routes to FastAPI.
7. Correlation ID: incoming `X-Request-ID` is preserved and echoed.
8. Dynamic Rollback: instant switch of pilot to Express via `/proxy/config`.
9. Security: Unauthorized GET to `/proxy/config` is rejected with 403.
10. Security: Authorized GET to `/proxy/config` returns sanitized state without leaking URLs.
11. Security: POST `/proxy/config` validates `timeoutMs` range (1000 - 60000 ms).
12. Security: Production fail-closed when `PROXY_ADMIN_SECRET` is default.
13. Error Handling: 502 Bad Gateway when upstream is unavailable.
14. Method-Aware: Approved structure GET routes to FastAPI.
15. Method-Aware: Catalog POST falls back to Express (write safety).
16. Method-Aware: Catalog PUT falls back to Express (write safety).
17. Method-Aware: Catalog PATCH falls back to Express (write safety).
18. Method-Aware: Catalog DELETE falls back to Express (write safety).
19. Persistence Safety: Task 2 submission POST routes to Express.
20. Persistence Safety: Task 1 analysis retrieval GET routes to Express.
21. Persistence Safety: Task 2 analysis retrieval GET routes to Express.
22. Route Isolation: Unrecognized Writing route `/writing-task3/items` routes to Express.
23. Route Isolation: Similar-looking path `/writing-center` routes to Express.
24. Trailing Slash: Trailing slash on catalog route `/writing-task1/items/` routes to FastAPI.
25. Path Traversal Safety: `/writing-task1/items/..%2fadmin` safely routes to Express.
26. Malformed Encoding Safety: Invalid percent encoding safely falls back to Express.
27. Examination Lifecycle: POST `/examinations/sessions` routes to FastAPI.
28. System Info: GET `/system/info` routes to FastAPI; POST falls back to Express.

---

## 4. Deployment & Infrastructure Status

- **Docker Daemon Availability:** The Docker Desktop engine is offline on this host:
  `error during connect: Get "http://%2F%2F.%2Fpipe%2FdockerDesktopLinuxEngine/v1.51/version": open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified.`
- **Static Compose Validation:** `docker compose config` was executed and successfully validated the 4 service topologies (`client`, `proxy`, `server`, `backend`) and `app-network` configuration.
- **Impact on Pilot:** Because live container startup requires the Docker daemon to be running, container-level runtime network probing cannot be performed in this environment. As required by the audit rules, deployment verification is strictly classified as **BLOCKED**.

---

## 5. Summary of Modified Files

1. `proxy/gateway.js`: Method-aware routing, path traversal defense, and approved read method checks.
2. `proxy/test/gateway.test.js`: Expanded from 13 to 28 automated test cases covering method-aware routing, write fallbacks, persistence safety, and malformed encodings.
3. `backend/app/core/error_handlers.py`: Added `StarletteHTTPException` handler outputting dual-key error envelopes (`detail` + `message`).
4. `backend/app/modules/writing/presentation/router.py`: Negative-path status code and error message parity for invalid ObjectIds (400) and missing items (404).
5. `backend/tests/test_reverse_proxy_routing.py`: Added 5 negative-path tests verifying 400/404 responses and dual-key payload contract.
6. `docs/architecture/PHASE_7_2_ROUTING_CONTRACT.md`: Documented method-aware routing rules, approved read methods, and error payload contracts.
7. `docs/architecture/PHASE_7_2_MIGRATION_PILOT.md`: Documented boundary enforcement and negative-path parity.

---

## 6. Conclusion & Recommendation

All code-level hardening, gateway method guards, negative-path API parity, persistence safety verifications, and regression tests have been successfully completed and verified.

Because the Docker Desktop daemon is offline on the host, containerized deployment verification cannot be executed in this environment.

**Final Status:**  
`PARTIAL — CODE HARDENING COMPLETE, DEPLOYMENT VERIFICATION BLOCKED`
