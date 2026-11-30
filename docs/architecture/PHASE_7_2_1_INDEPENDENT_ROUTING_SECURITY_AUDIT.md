# Phase 7.2.1 — Independent Reverse Proxy, Routing & Strangler-Fig Architecture Audit
**Audit Target:** Phase 7.2 Implementation & Strangler-Fig Routing Architecture  
**Mode:** STRICTLY READ-ONLY  
**Auditor:** Independent Senior Software Architect, Reverse Proxy Security Engineer, Docker Infrastructure Engineer  
**Date:** 2026-11-18  
**Audit Verdict:** `FAIL`  

---

## 1. Executive Summary

An independent, evidence-based architectural and security audit of the Phase 7.2 implementation was conducted across the modular monolith repository. The implementation report claimed:
> `PHASE 7.2 COMPLETE — READY FOR INDEPENDENT AUDIT`

Based on rigorous static analysis, container topology tracing, routing analysis, contract verification against the React frontend, and automated execution of test suites against an isolated database, **this claim is rejected**.

The Phase 7.2 reverse proxy and Strangler-Fig implementation contains **2 CRITICAL**, **4 HIGH**, **2 MEDIUM**, and **2 LOW** severity defects. Most prominently:
1. **Disconnected/Inverted Proxy Routing (`client/nginx.conf`):** The primary container handling browser traffic (`client` on port 80) does **not** forward Writing pilot routes to FastAPI; its active directives proxy to Express (`http://server:5000`) while forging the response header `X-Upstream-Service: "fastapi"`. The standalone Node.js gateway on port 8080 is completely bypassed by the client.
2. **Frontend Contract Incompatibility (Total Student Exam Blockage):** `GET /api/v1/writing-task2-opinion/{essay_id}` in FastAPI returns `{"item": item}`, whereas the frontend component `StudentTestStartPage.jsx` strictly expects `response?.prompt`. Routing this to FastAPI throws `"Prompt not found."` and completely blocks students from starting or taking opinion essays. Furthermore, `GET /api/v1/writing-task2-opinion/` returns `{"items": [...]}` while the frontend expects `response.prompts`, rendering an empty essay list.
3. **Phantom Rollback & Disjoint MongoDB Collections:** The documentation and runbook claim that Express and FastAPI share the same submission collection (`writing_submissions`) and that Express can seamlessly read FastAPI submissions post-rollback. This is false. Express reads and writes to `writing_task1_analyses` and `writing_task2_analyses`, whereas FastAPI reads and writes to `writing_submissions`. Rolling back traffic to Express causes students who submitted essays to FastAPI to receive `404 Not Found`.
4. **Broken Docker Compose Configuration:** `docker-compose.yml` specifies `env_file: - ./backend/.env`, but `backend/.env` does not exist, causing `docker compose` to fail immediately upon execution.
5. **Insecure Control Plane Endpoint (`/proxy/config`):** `GET /proxy/config` is unauthenticated and leaks internal topology, while `POST /proxy/config` defaults to a known development secret in Docker Compose and performs a non-constant-time string comparison.
6. **Direct Internal Service Exposure:** Internal backend ports (`5000` for Express and `8000` for FastAPI) are published directly to the host interface (`0.0.0.0`), allowing any client to bypass the reverse proxy gateway entirely.

---

## 2. Scope & Methodology

- **Inspection Target:**
  - Architecture documents: `PHASE_7_2_ROUTING_INVENTORY.md`, `PHASE_7_2_ROUTING_CONTRACT.md`, `PHASE_7_2_MIGRATION_PILOT.md`, `PHASE_7_2_ROLLBACK_RUNBOOK.md`, `PHASE_7_2_IMPLEMENTATION_REPORT.md`.
  - Deployment & Docker files: `docker-compose.yml`, `client/Dockerfile`, `backend/Dockerfile`, `server/Dockerfile`.
  - Proxy implementations: `proxy/gateway.js`, `proxy/nginx.conf`, `client/nginx.conf`, `client/vite.config.js`.
  - Frontend contracts: `client/src/lib/apiClient.js`, `client/src/services/studentService.js`, `StudentTestOverviewPage.jsx`, `StudentTestStartPage.jsx`, `StudentWritingTask1Page.jsx`, `StudentWritingTask1TypePage.jsx`.
  - Backend implementations: `server/routes/`, `server/controllers/`, `backend/app/main.py`, `backend/app/modules/writing/`.
  - Verification test suites and benchmark scripts.
- **Constraints Enforced:**
  - Strictly read-only; no application code, test, or configuration modifications.
  - Safe test execution strictly against isolated test databases (`english_test`).

---

## 3. Git Status Before and After

### Pre-Audit Working Tree State:
```text
On branch v1.1-dev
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
  .agents/, .github/, PROJECT_DOCUMENTATION.md, README.md, backend/,
  client/public/practice 4.docx, client/src/components/student/exam/ExamPhoneBreachWarningModal.jsx,
  client/src/utils/device.js, docs/, frontend/, proxy/, scripts/, server/config/jwtValidation.js, server/tests/
```
No modifications were made during this audit except for the generation of this document.

---

## 4. Actual Deployment Topology & Request Tracing

### 4.1 Topology Reconstruction

The repository contains **three competing reverse proxy definitions**:
1. `client/nginx.conf` (used by the `client` container in `docker-compose.yml`, listening on port 80).
2. `proxy/gateway.js` (used by the `proxy` container in `docker-compose.yml`, listening on port 8080).
3. `proxy/nginx.conf` (standalone file, **unreferenced and unused** by any container).

```
[ACTUAL BROWSER REQUEST FLOW (Production Docker Compose)]

    Browser
       |
       | HTTP Port 80
       v
+-----------------------------------------------------------+
| ielts-client (Nginx container listening on :80)           |
|                                                           |
| location /api/v1/writing-task1/ -> http://server:5000/    |  <-- FORWARDS TO EXPRESS!
| location /api/v1/writing-task2/ -> http://server:5000/    |  <-- FORWARDS TO EXPRESS!
| location /api/v1/writing-task2-opinion/ -> server:5000/   |  <-- FORWARDS TO EXPRESS!
| location /api/ -> http://server:5000/api/                 |  <-- FORWARDS TO EXPRESS!
|                                                           |
| (Adds header X-Upstream-Service: "fastapi" falsely)       |
+-----------------------------------------------------------+
       |
       | Internal network port 5000
       v
+-----------------------------------------------------------+
| ielts-server (Express.js on :5000)                        |
|                                                           |
| Receives ALL API traffic. FastAPI is NEVER contacted.     |
+-----------------------------------------------------------+

[ORPHANED SERVICES IN DOCKER COMPOSE]

+-----------------------------------------------------------+
| ielts-proxy (Node.js Gateway on :8080)                    |
| - Listens on 8080, but client container does not use it.  |
| - Rollback via :8080/proxy/config has zero effect on web. |
+-----------------------------------------------------------+

+-----------------------------------------------------------+
| ielts-backend (FastAPI Modular Monolith on :8000)         |
| - Completely bypassed by client Nginx container.          |
+-----------------------------------------------------------+
```

### 4.2 Architectural Verdict on Topology
- **One proxy layer is unused and orphaned:** `proxy/gateway.js` on port 8080 is disconnected from client traffic.
- **`proxy/nginx.conf` is completely dead configuration:** It is never mounted or copied into any image.
- **Routing decisions are split and contradictory:** `client/nginx.conf` actively routes Writing pilot traffic to Express, contradicting the documented claim that FastAPI serves the pilot.
- **Direct bypass vulnerability:** `server:5000` and `backend:8000` are published directly to `0.0.0.0` on the host, allowing clients to bypass all proxies.

---

## 5. Route Ownership & Inventory Verification

### 5.1 Route Counts
- **Express Declared Routes:** Verified **155 route declarations** (153 in route sub-modules, 1 in `server/routes/index.js`, 1 in `server/server.js`).
  - `authRoutes.js`: 11
  - `studentRoutes.js`: 34
  - `superAdminRoutes.js`: 42
  - `teacherRoutes.js`: 25
  - `writingTask1Routes.js`: 5
  - `writingTask2Routes.js`: 4
  - `writingTask2OpinionRoutes.js`: 6
  - `listeningBlockRoutes.js`: 7
  - `listeningTestRoutes.js`: 5
  - `readingRoutes.js`: 5
  - `studentClassRoutes.js`: 5
  - `userRoutes.js`: 2
  - `organizationsRoutes.js`: 1
  - `systemRoutes.js`: 1
- **FastAPI Operations:** Verified **91 unique path templates** and **101 total method-endpoint operations** via OpenAPI inspection.

### 5.2 Endpoint Contract Divergence in Writing Pilot
The pilot specifies 14 endpoints. Inspection of FastAPI vs Express revealed two critical schema breaks:

1. **`GET /api/v1/writing-task2-opinion/`:**
   - **Express:** `{ count: number, pagination: { total, totalPages, page, limit, hasPrevPage, hasNextPage }, prompts: [...] }`
   - **FastAPI:** `{ items: [...], total: number, page: number, limit: number }`
   - **Frontend (`StudentTestOverviewPage.jsx` lines 112-118):** Reads `response?.prompts` and `response?.pagination?.totalPages`. Under FastAPI, both are `undefined`, returning an empty list of essay sets and breaking pagination.
2. **`GET /api/v1/writing-task2-opinion/{essay_id}`:**
   - **Express:** `{"prompt": prompt}`
   - **FastAPI:** `{"item": item}`
   - **Frontend (`StudentTestStartPage.jsx` lines 211-215):** Strictly asserts:
     ```javascript
     const nextPrompt = response?.prompt ?? null;
     if (!nextPrompt) throw new Error("Prompt not found.");
     ```
     Under FastAPI, this check **fails 100% of the time**, throwing an unhandled UI error and preventing any student from taking a Task 2 Opinion essay.

---

## 6. Node.js Gateway Security & Implementation Audit (`proxy/gateway.js`)

### 6.1 Control Plane Security (`/proxy/config`)
- **Unauthenticated Information Disclosure:** `GET /proxy/config` requires **no authentication**. Any user or automated scanner can query `http://host:8080/proxy/config` to discover internal upstream hostnames, ports, and routing targets.
- **Hardcoded Development Secret in Production:** `proxy/gateway.js` line 23 specifies:
  `adminSecret: process.env.PROXY_ADMIN_SECRET || "proxy-admin-secret-dev"`
  In `docker-compose.yml`, `PROXY_ADMIN_SECRET` is **not set**. The known development secret is active by default.
- **Timing Attack Vulnerability:** Line 207 compares tokens with standard string inequality (`token !== config.adminSecret`), exposing the administrative secret to timing attacks.
- **Unvalidated Timeout Manipulation:** `updates.timeoutMs` accepts arbitrary numbers without minimum or maximum bounds, allowing an operator or attacker to set `timeoutMs: -1` or `0` (immediate 504 on all requests).
- **Ephemeral State & Configuration Drift:** The routing state is in-memory only. Container restarts reset the state. Multiple horizontal replicas will diverge into split-brain states when one instance receives a POST request.

### 6.2 Header Forwarding & Request Streaming
- **Client IP & Protocol Spoofing:** Line 251 blindly trusts incoming `req.headers["x-forwarded-proto"] || "http"`. A client can spoof HTTPS status. `X-Forwarded-For` appends the client IP to existing untrusted client headers without an explicit trusted proxy boundary.
- **Body Streaming:** Streaming implementation using `req.pipe(proxyReq)` is efficient and preserves binary uploads without memory buffering, handling client aborts cleanly.

---

## 7. Authentication & Token Authority Audit

1. **Authentication Route Authority:** Confirmed. All requests to `/api/v1/auth/*` route to Express in both `proxy/gateway.js` and `client/nginx.conf`.
2. **Token Issuance:** Express remains the sole production authority for issuing tokens and rotating refresh tokens via cookies.
3. **FastAPI Dual Token Validation:** FastAPI's `decode_access_token` accepts both native tokens (`type: "access"`) and legacy Express tokens (without `type`). While this interoperability works for verification, the public exposure of port 8000 in Docker Compose permits direct access to FastAPI's `/api/v1/auth/login`, creating an unintended secondary token authority.
4. **Cookie & Header Preservation:** `Set-Cookie` (`refreshToken`) and `Authorization: Bearer` pass through the gateway without modification.

---

## 8. Rollback Architecture & MongoDB Persistence Audit

### 8.1 Disjoint Collections & Data Loss
The documentation and rollback runbook assert that rollback is instantaneous and safe because both backends share `writing_submissions`. This statement is **factually false**:

| Entity / Action | Express Model / Collection | FastAPI Model / Collection |
| :--- | :--- | :--- |
| **Task 1 Submission** | `WritingTask1Analysis` / `writing_task1_analyses` | `PyMongoWritingSubmissionRepository` / `writing_submissions` |
| **Task 2 Submission** | `WritingTask2Analysis` / `writing_task2_analyses` | `PyMongoWritingSubmissionRepository` / `writing_submissions` |
| **Evaluation Result** | Embedded in `WritingTask1Analysis` / `WritingTask2Analysis` | `PyMongoWritingEvaluationResultRepository` / `writing_evaluation_results` |

### Consequences of Rollback:
If Writing traffic is routed to FastAPI and then rolled back to Express:
1. Submissions created in FastAPI exist solely in `writing_submissions`.
2. When students query `GET /api/v1/writing-task1/analyses/:id` post-rollback, Express queries `writing_task1_analyses`, finds no record, and returns `404 Not Found`.
3. In-flight jobs in `writing_evaluation_jobs` are not tracked by Express.

---

## 9. Independent Test Execution & Verification

All test suites were executed independently in strict read-only mode against isolated environments:

| Test Suite | Command | Total | Passed | Failed | Execution Time | Nature of Test |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Proxy Gateway Suite** | `node --test proxy/test/gateway.test.js` | 9 | 9 | 0 | 0.19s | Unit / Mocked HTTP in-process |
| **FastAPI Proxy Route Suite** | `pytest backend/tests/test_reverse_proxy_routing.py -q` | 7 | 7 | 0 | 15.72s | FastAPI ASGI in-memory client (No proxy tested) |
| **Auth Interoperability** | `pytest backend/tests/test_auth_interoperability.py -q` | 33 | 33 | 0 | ~60s | Isolated DB (`english_test`) |
| **Auth Concurrency** | `pytest backend/tests/test_auth_concurrency.py -q` | 16 | 16 | 0 | ~42s | Isolated DB (`english_test`) |
| **Express JWT Validation** | `node --test server/tests/jwtValidation.test.js` | 9 | 9 | 0 | 0.15s | Unit / Environment validation |
| **Ruff Code Quality** | `ruff check backend/tests/test_reverse_proxy_routing.py` | 1 | 1 | 0 | 0.05s | Static linter |

### Critical Test Audit Observation:
The 7 tests in `backend/tests/test_reverse_proxy_routing.py` **do not test reverse proxy routing**. They use `httpx.ASGITransport(app=app)` to invoke FastAPI in memory with simulated HTTP headers. No actual reverse proxy, Docker network, or Express/FastAPI dispatching is tested end-to-end.

---

## 10. Performance Benchmark Assessment (`scripts/benchmark_proxy_latency.js`)

Inspection of `scripts/benchmark_proxy_latency.js` revealed:
1. **Mocked Upstreams:** The benchmark uses two minimal in-memory Node `http.createServer` instances returning 15-byte static JSON responses. No MongoDB, Pydantic, or Express middleware execution is measured.
2. **Sequential Requests:** All 200 requests are executed sequentially (`for` loop with `await`), testing loopback socket overhead under zero concurrency ($N=1$).
3. **Flawed Memory Reporting:** The reported RSS (54.60 MB) measures the single Node process executing the client, both mock servers, and the proxy simultaneously.
4. **Conclusion:** The claimed ~1.1-1.4ms overhead is a valid measurement of raw loopback TCP socket hopping in Node.js, but **must not be cited as a production latency guarantee**.

---

## 11. Findings & Severity Classification

### [FINDING-7.2.1-01] CRITICAL: Reverse Proxy Routing Inversion in Production Container Topology
- **Severity:** `CRITICAL`
- **Location:** [client/nginx.conf#L60-L84](file:///c:/Users/user/Desktop/english/client/nginx.conf#L60-L84), [docker-compose.yml#L69-L84](file:///c:/Users/user/Desktop/english/docker-compose.yml#L69-L84)
- **Verified Behavior:** In `docker-compose.yml`, the browser communicates with `client` on port 80. In `client/nginx.conf`, the Writing Pilot locations point to `proxy_pass http://server:5000/...` (Express), while the FastAPI target is commented out. Meanwhile, `X-Upstream-Service: "fastapi"` is injected into the response headers. The Node gateway on port 8080 is bypassed.
- **Technical Impact:** Browser traffic for the Writing Pilot is never received by FastAPI in Docker Compose; it is processed by Express while falsifying telemetry headers.
- **Remediation:** Align `client/nginx.conf` and `docker-compose.yml` to route API traffic through the designated proxy gateway, or configure `client/nginx.conf` with valid active upstreams pointing to `backend:8000`.

---

### [FINDING-7.2.1-02] CRITICAL: Contract Divergence in Writing Task 2 Opinion Endpoints (Total UI Exam Failure)
- **Severity:** `CRITICAL`
- **Location:** [backend/app/modules/writing/presentation/router.py#L384-L421](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/presentation/router.py#L384-L421), [client/src/pages/student/StudentTestStartPage.jsx#L210-L218](file:///c:/Users/user/Desktop/english/client/src/pages/student/StudentTestStartPage.jsx#L210-L218), [client/src/pages/student/StudentTestOverviewPage.jsx#L112-L118](file:///c:/Users/user/Desktop/english/client/src/pages/student/StudentTestOverviewPage.jsx#L112-L118)
- **Verified Behavior:**
  1. `GET /api/v1/writing-task2-opinion/{essay_id}` returns `{"item": item}` in FastAPI vs `{"prompt": prompt}` in Express. `StudentTestStartPage.jsx` checks `response?.prompt` and throws `"Prompt not found."` when `item` is returned.
  2. `GET /api/v1/writing-task2-opinion/` returns `{"items": [...]}` in FastAPI vs `{"prompts": [...], "pagination": {...}}` in Express. `StudentTestOverviewPage.jsx` renders an empty list.
- **Technical Impact:** Students cannot view, start, or submit Writing Task 2 Opinion essays when traffic routes to FastAPI.
- **Remediation:** Update FastAPI schemas and responses in `writing_router` to return `{ "prompt": item }` and `{ "prompts": items, "pagination": { "totalPages": ..., "total": ... } }` to match existing frontend client contracts.

---

### [FINDING-7.2.1-03] HIGH: Incompatible MongoDB Persistence Collections Creating Rollback Data Loss
- **Severity:** `HIGH`
- **Location:** [server/models/writingTask1AnalysisModel.js](file:///c:/Users/user/Desktop/english/server/models/writingTask1AnalysisModel.js), [backend/app/modules/writing/infrastructure/repositories.py](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/infrastructure/repositories.py), [docs/architecture/PHASE_7_2_ROLLBACK_RUNBOOK.md#L86-L90](file:///c:/Users/user/Desktop/english/docs/architecture/PHASE_7_2_ROLLBACK_RUNBOOK.md#L86-L90)
- **Verified Behavior:** Express writes submissions to `writing_task1_analyses` and `writing_task2_analyses`. FastAPI writes submissions to `writing_submissions`. Neither backend reads from the other collection.
- **Technical Impact:** Submissions processed by FastAPI are invisible to Express. Executing the documented emergency rollback causes student analysis lookups on rolled-back traffic to return `404 Not Found`.
- **Remediation:** Clarify database migration boundaries, build a shared read projection, or implement data synchronization/dual-collection reading before declaring seamless rollback capability.

---

### [FINDING-7.2.1-04] HIGH: Docker Compose Fails to Start Due to Missing `backend/.env`
- **Severity:** `HIGH`
- **Location:** [docker-compose.yml#L32-L33](file:///c:/Users/user/Desktop/english/docker-compose.yml#L32-L33)
- **Verified Behavior:** `docker-compose.yml` specifies `env_file: - ./backend/.env`. No `backend/.env` file exists in the repository. Running `docker compose config` or `docker compose up` fails with:
  `env file ...\backend\.env not found: GetFileAttributesEx ...`
- **Technical Impact:** Container infrastructure cannot be started or tested out-of-the-box.
- **Remediation:** Create a committed template `backend/.env.example` and update `docker-compose.yml` to reference existing environment definitions or make `env_file` optional.

---

### [FINDING-7.2.1-05] HIGH: Insecure Control-Plane Reconfiguration Endpoint (`/proxy/config`)
- **Severity:** `HIGH`
- **Location:** [proxy/gateway.js#L23](file:///c:/Users/user/Desktop/english/proxy/gateway.js#L23), [proxy/gateway.js#L197-L235](file:///c:/Users/user/Desktop/english/proxy/gateway.js#L197-L235)
- **Verified Behavior:**
  1. `GET /proxy/config` exposes internal upstreams and state to unauthenticated callers.
  2. `POST /proxy/config` defaults to `"proxy-admin-secret-dev"` in production Compose because `PROXY_ADMIN_SECRET` is unset in `docker-compose.yml`.
  3. Secret comparison is vulnerable to timing attacks (`!==`).
  4. Changes are purely in-memory and ephemeral.
- **Technical Impact:** Information disclosure, risk of unauthorized routing redirection, and configuration drift across replicas.
- **Remediation:** Require authentication for `GET /proxy/config`, enforce non-default secrets in production with fail-closed startup validation, use `crypto.timingSafeEqual`, and restrict `/proxy/config` to private loopback/internal networks.

---

### [FINDING-7.2.1-06] HIGH: Direct Host Exposure of Backend Ports Bypassing Reverse Proxy Boundary
- **Severity:** `HIGH`
- **Location:** [docker-compose.yml#L8-L9](file:///c:/Users/user/Desktop/english/docker-compose.yml#L8-L9), [docker-compose.yml#L30-L31](file:///c:/Users/user/Desktop/english/docker-compose.yml#L30-L31)
- **Verified Behavior:** Ports `5000:5000` (Express) and `8000:8000` (FastAPI) are published to the host machine.
- **Technical Impact:** Any client or network attacker can bypass the reverse proxy, bypass correlation logging, bypass rate limiting, and directly invoke Express or FastAPI endpoints (including `/api/v1/auth/login` on FastAPI).
- **Remediation:** Remove public port mappings for `server` and `backend` in production Compose; bind them strictly to internal Docker network `app-network` or `127.0.0.1`.

---

### [FINDING-7.2.1-07] MEDIUM: Unreferenced and Inactive Nginx Configuration (`proxy/nginx.conf`)
- **Severity:** `MEDIUM`
- **Location:** [proxy/nginx.conf](file:///c:/Users/user/Desktop/english/proxy/nginx.conf)
- **Verified Behavior:** `proxy/nginx.conf` exists as a standalone file but is not referenced, built, mounted, or used by any Docker container or process.
- **Technical Impact:** Confusing dual proxy specifications (`client/nginx.conf` vs `proxy/nginx.conf` vs `proxy/gateway.js`), leading to architectural divergence and unmaintained configurations.
- **Remediation:** Consolidate proxy configuration into a single authoritative definition or document explicitly whether Nginx or Node is the authoritative production gateway.

---

### [FINDING-7.2.1-08] MEDIUM: Absence of True End-to-End Reverse Proxy Integration Tests
- **Severity:** `MEDIUM`
- **Location:** [backend/tests/test_reverse_proxy_routing.py](file:///c:/Users/user/Desktop/english/backend/tests/test_reverse_proxy_routing.py), [proxy/test/gateway.test.js](file:///c:/Users/user/Desktop/english/proxy/test/gateway.test.js)
- **Verified Behavior:** `test_reverse_proxy_routing.py` invokes FastAPI directly in-memory via ASGI without any proxy in the request path. `gateway.test.js` tests `gateway.js` against dummy mock servers. No test verifies traffic through the proxy to real backend processes.
- **Technical Impact:** Route mismatches, header truncation, and payload incompatibilities between proxy and backends remain undetected by CI.
- **Remediation:** Implement an automated integration test that boots both backend processes and asserts end-to-end routing fidelity through the live reverse proxy.

---

### [FINDING-7.2.1-09] LOW: Overly Broad Route Matching on `/api/v1/writing`
- **Severity:** `LOW`
- **Location:** [proxy/gateway.js#L57](file:///c:/Users/user/Desktop/english/proxy/gateway.js#L57)
- **Verified Behavior:** `normalized.startsWith("/api/v1/writing")` matches any path beginning with `writing`, including hypothetical unmigrated routes like `/api/v1/writing-prompts`.
- **Technical Impact:** Risk of routing unintended subpaths to FastAPI.
- **Remediation:** Use explicit prefix boundaries (`/api/v1/writing/` with trailing slash).

---

### [FINDING-7.2.1-10] LOW: Micro-Benchmark Representational Limits
- **Severity:** `LOW`
- **Location:** [scripts/benchmark_proxy_latency.js](file:///c:/Users/user/Desktop/english/scripts/benchmark_proxy_latency.js)
- **Verified Behavior:** Benchmarks mock HTTP servers with sequential loopback requests ($N=1$) and measures combined harness memory.
- **Technical Impact:** Numbers do not reflect proxy behavior under concurrent load with database operations.
- **Remediation:** Document benchmark results as micro-benchmarks and conduct concurrent load tests ($c=50, 100$) against running backends prior to production deployment.

---

## 12. Production Blockers

The following items are absolute production blockers before Phase 7.2 can be closed:
1. **Resolve Routing Contradiction:** Fix `client/nginx.conf` and `docker-compose.yml` so that browser traffic actually traverses the intended proxy layer and routes Writing traffic to FastAPI.
2. **Fix Writing Task 2 Opinion Frontend Contracts:** Update FastAPI to return `{ "prompt": item }` on `/api/v1/writing-task2-opinion/{essay_id}` and `{ "prompts": [...], "pagination": {...} }` on `/api/v1/writing-task2-opinion/` so students can view and take essays.
3. **Resolve Rollback Persistence:** Ensure submissions recorded during pilot execution can either be read by Express or clearly document the non-rollback data retention policy.
4. **Fix Docker Compose Startup:** Provide `backend/.env` or adjust `docker-compose.yml` to prevent startup failure.
5. **Harden `/proxy/config`:** Protect `GET /proxy/config`, eliminate default secrets, and restrict control endpoints to internal network interfaces.

---

## 13. Audit Conclusion & Recommended Next Phase

### Verdict: **`FAIL`**

The implementation of Phase 7.2 demonstrated excellent foundation work in the zero-dependency Node.js streaming gateway and in establishing authentication header forwarding. However, the presence of critical routing contradictions in Docker Compose (`client/nginx.conf` secretly routing to Express), severe frontend contract breakage on Writing Task 2 Opinion essays, and false documentation claims regarding rollback collection compatibility require immediate remediation.

### Recommended Next Milestone:
**`Phase 7.2.2 — Reverse Proxy Routing & Contract Remediation`**
- Fix Docker Compose and `client/nginx.conf` routing targets.
- Fix Task 2 Opinion response schemas in FastAPI to match the React client.
- Secure the proxy gateway control plane.
- Implement true end-to-end proxy integration tests.
