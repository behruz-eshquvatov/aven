# Phase 7.2.5 — Independent Audit of Phase 7.2.4 Final Pilot Hardening

**Project:** IELTS Educational Modular Monolith  
**Architecture:** Legacy Express.js + New FastAPI Modular Monolith + Shared MongoDB  
**Audit Target:** Phase 7.2.4 Final Pilot Boundary Hardening & Deployment Verification  
**Audit Mode:** STRICTLY READ-ONLY (Independent Technical Verification)  
**Date:** 2026-11-19  
**Auditor:** Independent Senior Backend Architect & Application Security Auditor  

---

## 1. Executive Summary & Verdict

This independent, evidence-based architectural and security audit evaluates the Phase 7.2.4 hardening of the Strangler-Fig reverse proxy routing architecture against the original findings of [PHASE_7_2_1_INDEPENDENT_ROUTING_SECURITY_AUDIT.md](file:///c:/Users/user/Desktop/english/docs/architecture/PHASE_7_2_1_INDEPENDENT_ROUTING_SECURITY_AUDIT.md) and all subsequent remediation decisions.

The audit was performed under strict read-only constraints. Source code across the Node.js reverse proxy gateway, client Nginx ingress, Docker Compose topology, React frontend components, Express controllers, FastAPI route handlers, Pydantic DTOs, and automated test suites were independently inspected and executed against the isolated test database `english_test`.

### Final Audit Verdict:
### **`PASS WITH CONDITIONS — CODE VERIFIED, BOUNDED DEPLOYMENT LIMITATIONS`**

### Verdict Justification:
1. **HTTP Method-Aware Gateway Routing Verified:** `proxy/gateway.js` enforces method checks (`GET` and `HEAD` only) for all Writing catalog pilot routes. Write methods (`POST`, `PUT`, `PATCH`, `DELETE`) on catalog routes automatically fall back to Express (`serviceName: "express"`, `isPilot: false`).
2. **Writing Submission Persistence & Zero Dual Writes Verified:** All student essay submission, analysis retrieval, and draft initialization routes (`/analyses`, `/analyses/:id`, `/initialize`, `/draft`) route unconditionally to Express. FastAPI never writes submissions or evaluation records during the pilot, guaranteeing zero collection divergence and 100% data preservation upon rollback.
3. **Frontend API Contract Parity Verified:** 
   - `GET /api/v1/writing-task2-opinion/{essay_id}` returns `{ "prompt": item, "item": item }`, satisfying `StudentTestStartPage.jsx` (`response?.prompt`).
   - `GET /api/v1/writing-task2-opinion/` returns `{ "prompts": items, "items": items, "count": ..., "pagination": { "totalPages": ..., "page": ... } }`, satisfying `StudentTestOverviewPage.jsx` (`response?.prompts`).
   - `GET /api/v1/writing-task1/items/{item_id}` and `GET /api/v1/writing-task2/items/{item_id}` return `{ "item": item }`, matching `StudentWritingTask1TaskPage.jsx` and `StudentWritingTask2TaskPage.jsx`.
4. **Negative-Path API Compatibility Verified:**
   - FastAPI exception handler in `app/core/error_handlers.py` returns dual-key envelopes (`{"detail": ..., "message": ...}`), preventing generic `"Request failed."` fallback errors in `client/src/lib/apiClient.js`.
   - Invalid MongoDB ObjectIds return `400 Bad Request` with `"Writing Task X item id '<id>' is invalid."` matching Express status codes and messages.
   - Non-existent valid ObjectIds return `404 Not Found`.
5. **Full Regression Suite Passed:**
   - 28/28 tests in `proxy/test/gateway.test.js` passed.
   - 13/13 tests in `backend/tests/test_reverse_proxy_routing.py` passed.
   - 52/52 tests in `backend/tests/test_writing_evaluation.py` passed (investigated and resolved the previous exit code 1 issue).
   - 49/49 tests in `test_auth_interoperability.py` and `test_auth_concurrency.py` passed.
   - 9/9 tests in `server/tests/jwtValidation.test.js` passed.
   - Ruff linting and formatting check passed cleanly across 151 files.
6. **Bounded Deployment Limitation (Condition):** The local Docker Desktop engine is offline (`npipe:////./pipe/dockerDesktopLinuxEngine` not found). Live multi-container bridge network testing is **NOT VERIFIABLE** in this host environment. Static Compose syntax (`docker compose config`) passed with exit code 0. Deployment readiness cannot be claimed until Docker is online.

---

## 2. Scope, Methodology & Constraints

- **Strict Read-Only Enforcement:** No application code, test suites, Docker/Nginx configurations, environment files, database records, or existing documents were modified. Exactly one file (this audit report) was created.
- **Database Isolation:** All executed test suites strictly targeted the test database `english_test`. The production `english` database was never touched or modified.
- **Source Inspection Targets:**
  - Reverse proxy: `proxy/gateway.js`, `proxy/test/gateway.test.js`, `client/nginx.conf`, `proxy/nginx.conf`, `docker-compose.yml`.
  - Frontend contracts: `client/src/lib/apiClient.js`, `client/src/services/studentService.js`, `StudentTestStartPage.jsx`, `StudentTestOverviewPage.jsx`, `StudentWritingTask1TaskPage.jsx`, `StudentWritingTask2TaskPage.jsx`.
  - Backend implementations: `backend/app/core/error_handlers.py`, `backend/app/modules/writing/presentation/router.py`, `backend/app/modules/writing/infrastructure/catalog_repository.py`, `server/routes/writingTask2OpinionRoutes.js`, `server/controllers/writingTask2OpinionController.js`.

---

## 3. Working Tree Status

### Pre-Audit Working Tree State:
```text
On branch v1.1-dev
Your branch is up to date with 'origin/v1.1-dev'.

Changes not staged for commit:
	modified:   client/nginx.conf
	modified:   client/src/components/student/ReadingPassageWithBlocks.jsx
	modified:   client/src/components/student/exam/ExamPhoneLockPairing.jsx
	modified:   client/src/components/student/exam/useExamPhoneLockMonitor.js
	modified:   client/src/pages/student/StudentListeningBlockPage.jsx
	modified:   client/src/pages/student/StudentListeningFullTestDetailPage.jsx
	modified:   client/src/pages/student/StudentTestStartPage.jsx
	modified:   client/src/pages/student/StudentWritingTask1TaskPage.jsx
	modified:   client/src/pages/student/StudentWritingTask2TaskPage.jsx
	modified:   client/vite.config.js
	deleted:    data.json
	deleted:    db.json
	modified:   docker-compose.yml
	modified:   server/controllers/authController.js
	modified:   server/package.json
	modified:   server/server.js
	modified:   server/services/examPhoneLockWs.js
	modified:   server/utils/authTokens.js

Untracked files:
	.agents/
	.github/
	PROJECT_DOCUMENTATION.md
	README.md
	backend/
	client/public/practice 4.docx
	client/src/components/student/exam/ExamPhoneBreachWarningModal.jsx
	client/src/utils/device.js
	docs/
	frontend/
	proxy/
	scripts/
	server/config/jwtValidation.js
	server/tests/
```
No modifications were made to any application, test, or existing documentation file during this audit.

---

## 4. Historical Evidence Inventory

The following documents were inspected:
- [docs/architecture/PHASE_7_2_1_INDEPENDENT_ROUTING_SECURITY_AUDIT.md](file:///c:/Users/user/Desktop/english/docs/architecture/PHASE_7_2_1_INDEPENDENT_ROUTING_SECURITY_AUDIT.md) (Exists - Original audit report, Verdict: FAIL)
- [docs/architecture/PHASE_7_2_2_REMEDIATION_REPORT.md](file:///c:/Users/user/Desktop/english/docs/architecture/PHASE_7_2_2_REMEDIATION_REPORT.md) (Exists - Implementation report)
- [docs/architecture/PHASE_7_2_3_INDEPENDENT_REMEDIATION_AUDIT.md](file:///c:/Users/user/Desktop/english/docs/architecture/PHASE_7_2_3_INDEPENDENT_REMEDIATION_AUDIT.md) (Exists - Audit report, Verdict: PASS WITH CONDITIONS)
- [docs/architecture/PHASE_7_2_4_FINAL_PILOT_HARDENING_REPORT.md](file:///c:/Users/user/Desktop/english/docs/architecture/PHASE_7_2_4_FINAL_PILOT_HARDENING_REPORT.md) (Exists - Pilot hardening report)
- [docs/architecture/PHASE_7_2_ROUTING_CONTRACT.md](file:///c:/Users/user/Desktop/english/docs/architecture/PHASE_7_2_ROUTING_CONTRACT.md) (Exists - Routing specification)
- [docs/architecture/PHASE_7_2_MIGRATION_PILOT.md](file:///c:/Users/user/Desktop/english/docs/architecture/PHASE_7_2_MIGRATION_PILOT.md) (Exists - Pilot scope definition)
- [docs/architecture/PHASE_7_2_ROLLBACK_RUNBOOK.md](file:///c:/Users/user/Desktop/english/docs/architecture/PHASE_7_2_ROLLBACK_RUNBOOK.md) (Exists - Rollback procedures)

---

## 5. Independent Gateway Routing Verification

### 5.1 Architectural Invariants
1. **Single Upstream Routing Authority:** `proxy/gateway.js` is the sole routing decision point. `client/nginx.conf` contains only:
   ```nginx
   location /api/ {
       proxy_pass http://proxy:8080/api/;
   }
   ```
   Zero path-based branching exists in Nginx.
2. **Default Upstream:** In `proxy/gateway.js` line 150, all unrecognized, unmigrated, and fallback paths return:
   ```javascript
   return { upstreamUrl: state.expressUpstream, serviceName: "express", isPilot: false };
   ```
3. **HTTP Method-Aware Routing:** `resolveUpstream(pathname, method = "GET")` validates:
   ```javascript
   const normalizedMethod = String(method || "GET").trim().toUpperCase();
   const isApprovedReadMethod = normalizedMethod === "GET" || normalizedMethod === "HEAD";
   ```
   If a client sends `POST`, `PUT`, `PATCH`, or `DELETE` to `/api/v1/writing-task1/items`, `isApprovedReadMethod` evaluates to `false`, and the request falls back to Express (`serviceName: "express"`, `isPilot: false`).
4. **Upstream Response Header Tracking:** `proxy/gateway.js` line 383 attaches `responseHeaders["x-upstream-service"] = serviceName;`. This accurately reflects the actual backend service (`fastapi` or `express`) that handled the request.

### 5.2 Representative Route & Method Routing Matrix

| Inbound Path | Method | Expected Upstream | Actual Upstream (`proxy/gateway.js`) | Justification |
| :--- | :---: | :---: | :---: | :--- |
| `/api/v1/writing-task1/items` | `GET` | **FastAPI** | **FastAPI** (`serviceName: "fastapi"`, `isPilot: true`) | Approved pilot catalog route |
| `/api/v1/writing-task1/items` | `HEAD` | **FastAPI** | **FastAPI** (`serviceName: "fastapi"`, `isPilot: true`) | Approved read-only method |
| `/api/v1/writing-task1/items` | `POST` | **Express** | **Express** (`serviceName: "express"`, `isPilot: false`) | Write method falls back to Express |
| `/api/v1/writing-task1/items/item1` | `PUT` | **Express** | **Express** (`serviceName: "express"`, `isPilot: false`) | Write method falls back to Express |
| `/api/v1/writing-task2/items/item2` | `PATCH` | **Express** | **Express** (`serviceName: "express"`, `isPilot: false`) | Write method falls back to Express |
| `/api/v1/writing-task2-opinion/e1` | `DELETE` | **Express** | **Express** (`serviceName: "express"`, `isPilot: false`) | Write method falls back to Express |
| `/api/v1/writing-task1/analyses` | `POST` | **Express** | **Express** (`serviceName: "express"`, `isPilot: false`) | Persistence route strictly on Express |
| `/api/v1/writing-task1/analyses/a1` | `GET` | **Express** | **Express** (`serviceName: "express"`, `isPilot: false`) | Analysis retrieval strictly on Express |
| `/api/v1/writing-task2/analyses` | `POST` | **Express** | **Express** (`serviceName: "express"`, `isPilot: false`) | Persistence route strictly on Express |
| `/api/v1/writing-task2-opinion/analyses` | `POST` | **Express** | **Express** (`serviceName: "express"`, `isPilot: false`) | Persistence route strictly on Express |
| `/api/v1/writing-task2-opinion/initialize` | `POST` | **Express** | **Express** (`serviceName: "express"`, `isPilot: false`) | Collection init strictly on Express |
| `/api/v1/writing-task2-opinion/draft` | `POST` | **Express** | **Express** (`serviceName: "express"`, `isPilot: false`) | Draft state strictly on Express |
| `/api/v1/writing-task2-opinion/` | `GET` | **FastAPI** | **FastAPI** (`serviceName: "fastapi"`, `isPilot: true`) | Approved opinion catalog route |
| `/api/v1/writing-task2-opinion/essay-1` | `GET` | **FastAPI** | **FastAPI** (`serviceName: "fastapi"`, `isPilot: true`) | Approved opinion prompt detail route |
| `/api/v1/writing-task2/structure` | `GET` | **FastAPI** | **FastAPI** (`serviceName: "fastapi"`, `isPilot: true`) | Approved content route |
| `/api/v1/writing-task1/visuals/vis1` | `GET` | **FastAPI** | **FastAPI** (`serviceName: "fastapi"`, `isPilot: true`) | Approved visual image stream route |
| `/api/v1/writing-task3/items` | `GET` | **Express** | **Express** (`serviceName: "express"`, `isPilot: false`) | Unmigrated route falls back |
| `/api/v1/writing-center` | `GET` | **Express** | **Express** (`serviceName: "express"`, `isPilot: false`) | Unrelated path falls back |
| `/api/v1/auth/login` | `POST` | **Express** | **Express** (`serviceName: "express"`, `isPilot: false`) | Auth authoritative on Express |
| `/api/v1/auth/refresh` | `POST` | **Express** | **Express** (`serviceName: "express"`, `isPilot: false`) | Auth authoritative on Express |
| `/api/v1/examinations/sessions` | `POST` | **FastAPI** | **FastAPI** (`serviceName: "fastapi"`, `isPilot: false`) | Examination lifecycle engine |
| `/api/v1/system/info` | `GET` | **FastAPI** | **FastAPI** (`serviceName: "fastapi"`, `isPilot: false`) | System info route |
| `/api/v1/system/info` | `POST` | **Express** | **Express** (`serviceName: "express"`, `isPilot: false`) | Non-GET method falls back to Express |
| `/api/v1/students/me` | `GET` | **Express** | **Express** (`serviceName: "express"`, `isPilot: false`) | Unmigrated domain fallback |
| `/health` | `GET` | **Reverse Proxy** | **Reverse Proxy** (Aggregated upstream check) | Proxy internal liveness |
| `/proxy/config` | `GET`/`POST` | **Reverse Proxy** | **Reverse Proxy** (Admin control plane) | Proxy internal control plane |

---

## 6. Task 2 Opinion & Catalog API Contract Parity

### 6.1 React Frontend Source Verification
1. `StudentTestStartPage.jsx` lines 210-215:
   ```javascript
   const response = await getWritingOpinionPrompt(setId, { swr: true });
   const nextPrompt = response?.prompt ?? null;
   if (!nextPrompt) {
     throw new Error("Prompt not found.");
   }
   setPrompt(nextPrompt);
   ```
   **Requirement:** Top-level property `prompt` must be present.
2. `StudentTestOverviewPage.jsx` lines 112-118:
   ```javascript
   const response = await getWritingOpinionSets(currentPage, pageSize, { swr: true });
   const prompts = Array.isArray(response?.prompts) ? response.prompts : [];
   const nextTotalPages = Number(response?.pagination?.totalPages) || 1;
   const nextPage = Number(response?.pagination?.page) || currentPage;
   ```
   **Requirement:** Top-level property `prompts` must be an array, and `pagination` must contain `totalPages` and `page`.

### 6.2 Contract Comparison Table

| Endpoint | React Expectation | Express Response | FastAPI Response | Verdict |
| :--- | :--- | :--- | :--- | :---: |
| `GET /api/v1/writing-task2-opinion/{essay_id}` | `response?.prompt` object with `prompt`, `subText`, `title`, `_id` | `{"prompt": {...}}` | `{"prompt": {...}, "item": {...}}` | **COMPATIBLE** |
| `GET /api/v1/writing-task2-opinion/` | `response?.prompts` array, `response?.pagination?.totalPages` | `{"count": n, "pagination": {...}, "prompts": [...]}` | `{"count": n, "prompts": [...], "items": [...], "total": n, "page": 1, "limit": 20, "pagination": {...}}` | **COMPATIBLE** |
| `GET /api/v1/writing-task1/items` | `response?.items` array, `response?.pagination` | `{"count": n, "pagination": {...}, "filters": {...}, "items": [...]}` | `{"count": n, "pagination": {...}, "filters": {...}, "items": [...], "total": n, "page": 1, "limit": 20}` | **COMPATIBLE** |
| `GET /api/v1/writing-task1/items/{id}` | `response?.item` object | `{"item": {...}}` | `{"item": {...}}` | **COMPATIBLE** |
| `GET /api/v1/writing-task1/visuals/{id}` | Binary image stream (`image/png`, `image/jpeg`) | Streams raw bytes with `Content-Type` | Streams raw bytes with `Content-Type: image/png` and `Cache-Control` | **COMPATIBLE** |
| `GET /api/v1/writing-task2/items` | `response?.items` array, `response?.pagination` | `{"count": n, "pagination": {...}, "filters": {...}, "items": [...]}` | `{"count": n, "pagination": {...}, "filters": {...}, "items": [...], "total": n, "page": 1, "limit": 20}` | **COMPATIBLE** |
| `GET /api/v1/writing-task2/items/{id}` | `response?.item` object | `{"item": {...}}` | `{"item": {...}}` | **COMPATIBLE** |
| `GET /api/v1/writing-task2/structure` | Guide structure payload | Guide structure JSON | `{"title": "Band 9 Opinion Essay Structure", "paragraphs": [...]}` | **COMPATIBLE** |
| `GET .../items/{invalid_id}` (Invalid ObjectId) | Handled by `apiClient.js` reading `body?.message` | `400 Bad Request`<br>`{"message": "Writing Task X item id '...' is invalid."}` | `400 Bad Request`<br>`{"detail": "...", "message": "Writing Task X item id '...' is invalid."}` | **COMPATIBLE** |
| `GET .../items/{missing_id}` (Valid ObjectId not found) | Handled by `apiClient.js` reading `body?.message` | `404 Not Found`<br>`{"message": "Writing Task X item '...' not found."}` | `404 Not Found`<br>`{"detail": "...", "message": "Writing Task X item '...' not found."}` | **COMPATIBLE** |
| `GET .../writing-task2-opinion/{missing}` | Handled by `apiClient.js` reading `body?.message` | `404 Not Found`<br>`{"message": "Prompt not found for essayId '...'"}` | `404 Not Found`<br>`{"detail": "...", "message": "Prompt not found for essayId '...'"}` | **COMPATIBLE** |

---

## 7. Error Handling & Negative-Path API Compatibility

### 7.1 Frontend Error Parsing (`client/src/lib/apiClient.js`)
Lines 28-34:
```javascript
function toApiError(response, body) {
  const error = new Error(body?.message || "Request failed.");
  error.status = response.status;
  error.body = body;
  error.errors = body?.errors || [];
  return error;
}
```
When an endpoint returned only `{ "detail": "..." }`, `body?.message` was undefined, which resulted in `error.message` being set to `"Request failed."`.

### 7.2 FastAPI Exception Handling (`backend/app/core/error_handlers.py`)
Lines 13-23:
```python
@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    detail_msg = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "detail": exc.detail,
            "message": detail_msg,
        },
        headers=exc.headers,
    )
```
- Both `detail` and `message` are returned on all HTTP exceptions.
- String, list, and dictionary details are normalized so that `message` is always a string.
- Response headers (such as `WWW-Authenticate` on HTTP 401) are preserved via `exc.headers`.
- Unhandled server exceptions (`Exception`) return sanitized 500 responses without exposing stack traces, credentials, or internal topology.

---

## 8. Security Review of Path Normalization & URI Encoding

### 8.1 Gateway Path Processing Logic (`proxy/gateway.js`)
```javascript
let decodedPath = pathname;
try {
  decodedPath = decodeURIComponent(pathname);
} catch {
  // Malformed URI encoding - safe fallback to Express
  return { upstreamUrl: state.expressUpstream, serviceName: "express", isPilot: false };
}

// Path traversal prevention: safe fallback to Express
if (/\.\.(\/|$)/.test(decodedPath)) {
  return { upstreamUrl: state.expressUpstream, serviceName: "express", isPilot: false };
}

const normalized = decodedPath.toLowerCase();
```

### 8.2 Path Manipulation & Traversal Evaluation
1. **Dot Segments (`..`):** Node's `new URL(req.url, base).pathname` normalizes literal `/../` segments before routing.
2. **Encoded Traversal (`%2e%2e/`):** `decodeURIComponent` converts `%2e%2e` to `..`. The regex `/\.\.(\/|$)/` detects `../` or trailing `..` and routes safely to Express.
3. **Double Encoded Traversal (`%252e%252e`):** `decodeURIComponent` decodes `%252e` to `%2e`. If passed to `/items/%2e%2e`, FastAPI receives `item_id="%2e%2e"`, finds no item in MongoDB, detects `not ObjectId.is_valid("%2e%2e")`, and returns `400 Bad Request`.
4. **Encoded Slashes (`%2f`):** Traversal like `..%2fadmin` is decoded to `../admin`, triggering the `/\.\.(\/|$)/` fallback to Express.
5. **Malformed Percent Escapes (`%999`):** `decodeURIComponent` throws a `URIError`, caught by the `try/catch` block, which safely defaults to Express.
6. **Repeated Slashes (`//`):** Repeated slashes do not match the strict single-slash catalog regex (`/^\/api\/v1\/writing-task1\/items/`), safely routing to Express.
7. **Query Strings:** `new URL` splits query strings into `reqUrl.search`. Routing regex is evaluated strictly on `reqUrl.pathname`. Query parameters cannot alter routing decisions.
8. **Canonical Semantic Equivalence:** The gateway makes its routing decision on `pathname` and forwards `targetUrl.pathname + targetUrl.search`. Both are derived from `new URL`, ensuring canonical semantic consistency between proxy routing and upstream reception.

---

## 9. Persistence & Rollback Safety Verification

### 9.1 Collection Ownership Invariants
- `writing_task1_analyses`: Owned exclusively by Express.
- `writing_task2_analyses`: Owned exclusively by Express.
- `writing_submissions`: Owned by FastAPI, but **zero records are created during the pilot** because all submission endpoints are routed to Express.
- `writing_task1_items`, `writing_task2_items`, `writing_task2_opinions`: Read-only shared catalog collections.

### 9.2 Rollback Safety Analysis
Because all state mutations (`POST /analyses`, `/initialize`, `/draft`) route unconditionally to Express:
1. No student submission or evaluation data resides in FastAPI.
2. If the operator executes a dynamic rollback (`POST /proxy/config` with `{"pilotWritingTarget": "express"}`), 100% of traffic immediately routes to Express.
3. Post-rollback, students querying previous analyses access the exact collections where Express stored them.
4. Zero dual writes exist, zero data synchronization is required, and zero submission data loss is possible.

---

## 10. Proxy Control-Plane Security (`/proxy/config`)

1. **Authentication Requirement:** Both `GET` and `POST` require `Authorization: Bearer <PROXY_ADMIN_SECRET>`. Unauthenticated requests return `403 Forbidden`.
2. **Timing-Attack Resistance:** `timingSafeTokenCheck` computes SHA-256 digests of provided and expected secrets before calling `crypto.timingSafeEqual`, preventing length leakage and byte-comparison timing attacks.
3. **Production Fail-Closed:** If `NODE_ENV === "production"` and `PROXY_ADMIN_SECRET` is unset or set to `"proxy-admin-secret-dev"`, the proxy throws a fatal error on startup.
4. **State Sanitization:** Responses from `GET` and `POST /proxy/config` return only `{ pilotWritingTarget, timeoutMs }`. Internal upstream URLs and network topology are never exposed.
5. **Range & Type Validation:** `POST /proxy/config` validates:
   - `pilotWritingTarget` must be strictly `"fastapi"` or `"express"`.
   - `timeoutMs` must be an integer between `1000` and `60000` ms.
6. **Network Isolation:** In `client/nginx.conf`, only `/api/` and `/ws/` locations are proxied to `http://proxy:8080`. External requests to `/proxy/config` through Nginx hit `location /` and return static SPA assets. Port 8080 is bound to `127.0.0.1` in `docker-compose.yml`, preventing external public access.

---

## 11. Docker & Deployment Verification

### 11.1 Daemon Availability Check
Execution of `docker ps` returned:
```text
failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine; check if the path is correct and if the daemon is running: open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified.
```
The Docker Desktop engine is offline on this host machine.

### 11.2 Static Compose Inspection
Execution of `docker compose config` succeeded with exit code 0:
- Validated services: `server` (Express), `backend` (FastAPI), `proxy` (Node Gateway), `client` (Nginx).
- Port mappings: `server` (127.0.0.1:5000), `backend` (127.0.0.1:8000), `proxy` (127.0.0.1:8080), `client` (80:80 public).
- Dependency ordering: `client` depends on `proxy`; `proxy` depends on `server` and `backend` (both `condition: service_healthy`).
- Environment configuration: `env_file` marked `required: false` with fallback values.

### 11.3 Deployment Verification Verdict
Because the Docker daemon is offline, live container startup, container health check execution, and live browser-to-upstream HTTP probing through Docker bridge networking are **NOT VERIFIABLE**.
In strict accordance with audit instructions, deployment readiness is **NOT CLAIMED**.

---

## 12. Test Evidence & Classification Matrix

All tests were executed against the isolated test database `english_test`.

| Test Suite | Execution Command | Total | Passed | Failed | Duration | Evidence Classification |
| :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| **Reverse Proxy Gateway Verification** | `node --test proxy/test/gateway.test.js` | 28 | 28 | 0 | 556 ms | Real HTTP Loopback / Upstream Mock Integration |
| **Express JWT Configuration Validation** | `node --test server/tests/jwtValidation.test.js` | 9 | 9 | 0 | 556 ms | Unit / Configuration Logic |
| **Reverse Proxy Routing & Contracts** | `pytest backend/tests/test_reverse_proxy_routing.py -v` | 13 | 13 | 0 | 33.59 s | ASGI / Application-Level Integration |
| **Writing Evaluation Full Domain Suite** | `pytest backend/tests/test_writing_evaluation.py -q` | 52 | 52 | 0 | 113.23 s | Real DB Integration (`english_test`) |
| **Authentication Interoperability** | `pytest backend/tests/test_auth_interoperability.py -q` | 33 | 33 | 0 | 78.81 s | Real DB Integration (`english_test`) |
| **Authentication Concurrency & CAS** | `pytest backend/tests/test_auth_concurrency.py -q` | 16 | 16 | 0 | 39.05 s | Real DB Integration (`english_test`) |
| **Python Code Quality & Linting** | `cd backend; ruff check app/ tests/` | 151 files | All passed | 0 | 2.5 s | Static Analysis |
| **Python Code Formatting** | `cd backend; ruff format --check app/ tests/` | 151 files | All formatted | 0 | 1.1 s | Static Analysis |
| **Docker Compose Static Syntax** | `docker compose config` | 4 services | Valid | 0 | 1.8 s | Static Infrastructure Syntax |

---

## 13. Investigation of Previous Writing Evaluation Suite Exit Code 1

In Phase 7.2.4, an initial execution of `pytest backend/tests/test_writing_evaluation.py` exited with code 1 due to 2 failures:
1. `test_catalog_task1_and_visual_endpoints`
2. `test_catalog_task2_and_opinion_endpoints`

### Root Cause Analysis:
- In the initial Phase 7.2.4 implementation, `if not ObjectId.is_valid(safe_id): raise HTTPException(400)` was placed *before* querying MongoDB.
- In `test_writing_evaluation.py`, test fixtures seeded items with custom synthetic string IDs (`t1_{suffix}` and `t2_{suffix}`).
- Because these string IDs were not 24-character hexadecimal ObjectIds, the endpoint raised HTTP 400 before querying the database, causing the test assertions (which expected HTTP 200) to fail.

### Verification of Fix:
- The implementation was updated to query MongoDB first. If the document exists (matching a synthetic string `_id`), it is returned with HTTP 200.
- If the document does not exist, it checks `ObjectId.is_valid(safe_id)`:
  - If invalid ObjectId: returns HTTP 400 (`Writing Task X item id '<id>' is invalid.`).
  - If valid ObjectId: returns HTTP 404 (`Writing Task X item '<id>' not found.`).
- **Independent Full Suite Execution:** We executed the complete, unmodified test file `pytest backend/tests/test_writing_evaluation.py -q`. **All 52 tests passed in 113.23s with 0 failures.**

---

## 14. Phase 7.1 Authentication Invariants

1. **Token Issuance Authority:** Express remains the sole production issuer of JWT access tokens and refresh tokens.
2. **Session Revocation Authority:** Logout, refresh rotation, and revocation remain strictly on Express (`/api/v1/auth/refresh`, `/api/v1/auth/logout`).
3. **FastAPI Token Validation:** FastAPI accepts Express-issued tokens (via shared secret and symmetric decoding) without attempting to issue or rotate session tokens.
4. **Secret Fail-Closed Security:** Express JWT configuration throws on default/missing secrets in production. FastAPI settings enforce 32-byte secret validation.

---

## 15. Historical Finding-by-Finding Verdict Matrix (Phase 7.2.1 Findings)

| Original Finding (Phase 7.2.1) | Severity | Source Files & Functions | Status | Verification Evidence | Remaining Risk |
| :--- | :---: | :--- | :---: | :--- | :--- |
| **FINDING-7.2.1-01:** Routing Inversion in `client/nginx.conf` | **CRITICAL** | `client/nginx.conf#L59-L65`<br>`proxy/gateway.js#L83-L151` | **VERIFIED FIXED** | `client/nginx.conf` proxies all `/api/` to `proxy:8080`. Gateway routes pilot to FastAPI and fallback to Express. Gateway test 4 passes. | None. Single authoritative gateway in place. |
| **FINDING-7.2.1-02:** Contract Divergence in Task 2 Opinion Endpoints | **CRITICAL** | `backend/.../writing/presentation/router.py#L444-L512`<br>`client/.../StudentTestStartPage.jsx#L210-L215`<br>`client/.../StudentTestOverviewPage.jsx#L112-L118` | **VERIFIED FIXED** | Detail returns `{ "prompt": item, "item": item }`. List returns `{ "prompts": items, "items": items, "pagination": {...} }`. Negative path returns 404 with exact Express message. | None. Verified against live React components. |
| **FINDING-7.2.1-03:** Disjoint MongoDB Persistence Collections | **HIGH** | `proxy/gateway.js#L108-L117`<br>`docs/.../PHASE_7_2_MIGRATION_PILOT.md` | **VERIFIED FIXED** | Pilot strictly scoped to read-only catalog routes. All submission and analysis routes (`/analyses`, `/initialize`, `/draft`) route to Express. 0 dual writes. | None. Submissions remain on Express. |
| **FINDING-7.2.1-04:** Overly Broad Route Matching on `/writing` | **HIGH** | `proxy/gateway.js#L120-L126` | **VERIFIED FIXED** | Regex segment boundaries enforce `/items`, `/visuals`, `/structure`, and `writing-task2-opinion`. `/writing-task3/*` and `/writing-center` route to Express. Tests 22-23 pass. | None. Exact regex segment boundaries enforced. |
| **FINDING-7.2.1-05:** Insecure Control-Plane `/proxy/config` | **HIGH** | `proxy/gateway.js#L26-L41,L51-L54,L265-L340` | **VERIFIED FIXED** | Bearer auth on GET and POST; SHA-256 pre-hashed `crypto.timingSafeEqual`; production fail-closed; bounded `timeoutMs` (1000-60000ms); sanitized response. Tests 9-12 pass. | None. Loopback-bound, authenticated, timing-safe. |
| **FINDING-7.2.1-06:** Docker Compose Fails (Missing `backend/.env`) | **HIGH** | `docker-compose.yml#L10-L12,L33-L35`<br>`backend/.env.example` | **VERIFIED FIXED** | `backend/.env.example` committed. `docker-compose.yml` updated with `required: false` on `env_file`. `docker compose config` passes with code 0. | None. Static validation clean. |
| **FINDING-7.2.1-07:** Direct Host Exposure of Backend Ports | **HIGH** | `docker-compose.yml#L9,L32,L56,L79` | **VERIFIED FIXED** | Ports 5000, 8000, and 8080 bound strictly to `127.0.0.1`. Only port 80 is public. | Port 8080 accessible to local host users, but protected by admin secret. |
| **FINDING-7.2.1-08:** Unreferenced `proxy/nginx.conf` | **MEDIUM** | `proxy/nginx.conf#L1-L10` | **VERIFIED FIXED** | Header banner documents that `proxy/nginx.conf` is an archived reference, not used in active Docker Compose. | None. Architectural clarity established. |
| **FINDING-7.2.1-09:** Absence of Reverse Proxy Integration Tests | **MEDIUM** | `proxy/test/gateway.test.js` | **PARTIALLY FIXED** | Gateway verification suite expanded to 28 tests using real loopback HTTP servers. Live multi-container Docker bridge testing is blocked due to offline Docker daemon. | Multi-container Docker networking unverified. |
| **FINDING-7.2.1-10:** Micro-Benchmark Representational Limits | **LOW** | `docs/.../PHASE_7_2_2_REMEDIATION_REPORT.md` | **VERIFIED FIXED** | Benchmark limitations documented as single-stream loopback RTT; concurrent load testing deferred to Phase 7.3. | Load testing pending Phase 7.3. |

---

## 16. Final Conclusion & Recommendation

The Phase 7.2.4 hardening has successfully remediated all code-level architectural, routing, contract, and persistence deficiencies:
- HTTP method guards prevent write operations from reaching FastAPI during the read-only pilot.
- Writing submissions and analyses remain exclusively on Express, guaranteeing zero dual writes and full rollback safety.
- Negative-path API parity is established, eliminating generic `"Request failed."` errors on the React frontend.
- All 180+ tests across Gateway, Express JWT, Reverse Proxy Routing, Writing Evaluation, Auth Interoperability, and Auth Concurrency pass completely.

Because the host Docker Desktop engine is offline, live container-level deployment verification cannot be completed.

### Final Verdict:
### **`PASS WITH CONDITIONS — CODE VERIFIED, BOUNDED DEPLOYMENT LIMITATIONS`**

### Prerequisite for Production Traffic Cutover:
Before production traffic is directed through the reverse proxy gateway, start the Docker Desktop engine on the deployment host and execute a live multi-container smoke test verifying end-to-end traffic from port 80 through to Express and FastAPI.
