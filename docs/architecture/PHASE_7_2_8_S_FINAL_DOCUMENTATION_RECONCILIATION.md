# Phase 7.2.8-S — Final Documentation & Evidence Reconciliation Report

**Project:** IELTS Educational Modular Monolith  
**Architecture:** Legacy Express.js + FastAPI Modular Monolith + Shared MongoDB + Node.js Reverse Proxy Gateway + Client Nginx Ingress  
**Role:** Senior Software Architect & Independent Technical Auditor  
**Execution Mode:** Strictly Read-Only Audit & Targeted Documentation Reconciliation  
**Date:** 2026-11-21  
**Milestone:** Phase 7.2.8-S  
**Verdict:** **PASS WITH CONDITIONS** (Documentation and Code Parity Reconciled; Live Containerized Deployment Verification remains blocked by Docker daemon host unavailability)

---

## 1. Initial Git Working-Tree Status and Change Attribution

Before performing any operations in Phase 7.2.8-S, the Git repository was inspected in a strictly non-destructive manner using `git status --short`, `git status --porcelain`, and `git diff --name-status`.

### 1.1 Initial Tracked File Status
The audit recorded exactly 19 tracked file modifications/deletions present prior to this phase:
- `M client/nginx.conf` — Ingress reverse proxy configuration for `/api/` and `/ws/`.
- `M client/src/components/student/ReadingPassageWithBlocks.jsx` — Frontend exam layout adjustment.
- `M client/src/components/student/exam/ExamPhoneLockPairing.jsx` — QR-code and phone pairing UI component.
- `M client/src/components/student/exam/useExamPhoneLockMonitor.js` — Client telemetry hook for mobile device monitoring.
- `M client/pages/student/StudentListeningBlockPage.jsx` — Audio player and timing layout.
- `M client/pages/student/StudentListeningFullTestDetailPage.jsx` — Test attempt inspection component.
- `M client/pages/student/StudentTestStartPage.jsx` — Exam initiation UI.
- `M client/pages/student/StudentWritingTask1TaskPage.jsx` — Writing Task 1 submission form.
- `M client/pages/student/StudentWritingTask2TaskPage.jsx` — Writing Task 2 submission form.
- `M client/vite.config.js` — Vite dev server proxy target configuration.
- `D data.json` — Deleted local mock artifact.
- `D db.json` — Deleted local mock database artifact.
- `M docker-compose.yml` — Multi-container composition defining Express, FastAPI, MongoDB, and Proxy services.
- `M server/config/db.js` — Fail-closed MongoDB connection guard for Express.
- `M server/controllers/authController.js` — Refresh token cookie configuration and rotation handlers.
- `M server/package.json` — Express server dependencies.
- `M server/server.js` — HTTP and WebSocket server startup configuration.
- `M server/services/examPhoneLockWs.js` — Native WebSocket telemetry server.
- `M server/utils/authTokens.js` — JWT signing and cookie serialization helper.

### 1.2 Initial Untracked Files and Directories
The repository contained the following untracked directories and artifacts:
- `.agents/` — Assistant skill configurations and behavioral guidelines.
- `.env.example` — Template environment variables.
- `.github/` — Workflow definitions.
- `PROJECT_DOCUMENTATION.md` & `README.md` — Project-level architectural overviews.
- `backend/` — FastAPI modular monolith implementation, application layers, and pytest test suite.
- `client/public/practice 4.docx` — Sample exam asset.
- `client/src/components/student/exam/ExamPhoneBreachWarningModal.jsx` — Exam security warning modal.
- `client/src/utils/device.js` — Client user-agent detection utility.
- `docker-compose.staging.yml` — Staging container topology with authenticated MongoDB.
- `docs/` — Architectural documentation, contracts, and phase audit reports.
- `frontend/` — Frontend workspace.
- `proxy/` — Node.js reverse proxy gateway implementation (`proxy/gateway.js`) and test suite (`proxy/test/gateway.test.js`).
- `scripts/` — Project automation scripts.
- `server/config/jwtValidation.js` — Node.js JWT validation bridge for Express.
- `server/tests/` — Automated test suites for Express server components.

**Mandatory Safety Confirmation:** No destructive Git operations (`git reset`, `git checkout`, `git restore`, `git clean`) were executed. All pre-existing user modifications and untracked files were preserved completely intact.

---

## 2. `/api/v1/system/info` Endpoint Classification & Route Tracing

A critical finding from Phase 7.2.8-R was an ambiguity in the documentation regarding whether `/api/v1/system/info` was a legacy Express route, a newly introduced FastAPI route, or a proxy-synthesized path.

### 2.1 Route Registration & Upstream Handler Tracing
1. **Express Backend (`server/`):**
   - Inspection of `server/routes/systemRoutes.js` confirms that Express registers only one subpath:
     ```javascript
     router.get('/health', systemController.getHealth);
     ```
   - In `server/controllers/systemController.js`, Express defines:
     - `getHealth` (mounted at `GET /api/v1/system/health`)
     - `getApiIndex` (mounted at `GET /api/v1/` in `server/server.js`)
   - Express **never** registered `GET /api/v1/system/info`. An HTTP request directly to Express for `/api/v1/system/info` yields an HTTP `404 Not Found`.
2. **FastAPI Backend (`backend/app/modules/system/presentation/router.py`):**
   - FastAPI explicitly declares and implements:
     ```python
     @router.get("/system/info", response_model=SystemInfoResponse)
     async def get_system_info() -> SystemInfoResponse: ...
     ```
   - This endpoint returns application build metadata, Python runtime version, database status, and Git commit hash (`git_commit_sha`). It is tested and verified by `backend/tests/test_reverse_proxy_routing.py::test_system_info_endpoint`.
3. **Node.js Gateway (`proxy/gateway.js`):**
   - Lines 188–190 of `proxy/gateway.js` explicitly check for `/api/v1/system/info`:
     ```javascript
     if (pathname === "/api/v1/system/info") {
       if (method === "GET" || method === "HEAD") {
         return { upstreamUrl: FASTAPI_URL, serviceName: "fastapi", isPilot: true };
       }
       return { upstreamUrl: EXPRESS_URL, serviceName: "express", isPilot: false };
     }
     ```
4. **Proxy Synthesized Paths (`proxy/gateway.js`):**
   - The Gateway synthesizes `/health` (on port 8080) and `/api/v1/system/health` directly by pinging upstream services without delegating entirely to an upstream if one is degraded.

### 2.2 Denominator Impact Conclusion
- **Definitive Classification:** `GET /api/v1/system/info` is a **net-new FastAPI administrative endpoint**.
- **Impact on 156 Legacy Scope:** It does **NOT** alter the legacy denominator of 156 endpoints.
- **Relationship to Legacy `GET /api/v1/`:** Legacy Express endpoint `GET /api/v1/` (`systemController.getApiIndex`) is classified as `PARTIALLY_MIGRATED` because its conceptual purpose (API discovery/status) is superseded by `/api/v1/system/info`, but the exact `/api/v1/` route path is not mounted in FastAPI and continues to fall back to Express.

---

## 3. Rollback Truth Table & Runtime Configuration Evidence

### 3.1 Four-State Target Combination Truth Table
The gateway routing behavior is governed by two in-memory state flags: `state.pilotWritingTarget` and `state.pilotExaminationsTarget`. Both default to `"fastapi"`.

| State Combination | `pilotWritingTarget` | `pilotExaminationsTarget` | Writing Catalog Requests (`GET /api/v1/writing-task1/items`, etc.) | Approved Examination Requests (`GET /api/v1/examinations/audio/...`, etc.) | Examination Mutations & Fallbacks (`POST /start`, `PUT /answers`, `POST /submit`) |
| :---: | :---: | :---: | :---: | :---: | :---: |
| **Combo 1** | `"fastapi"` | `"fastapi"` | **FastAPI** (`:8000`) *(Test 4)* | **FastAPI** (`:8000`) *(Tests 27b, 27c, 27d)* | **Express** (`:5000`) *(Tests 27e, 27f, 27g)* |
| **Combo 2** | `"fastapi"` | `"express"` | **FastAPI** (`:8000`) *(Test 4)* | **Express** (`:5000`) *(Test 27k)* | **Express** (`:5000`) *(Fallback path)* |
| **Combo 3** | `"express"` | `"fastapi"` | **Express** (`:5000`) *(Test 8)* | **Express** (`:5000`) *(Test 27l)* | **Express** (`:5000`) *(Fallback path)* |
| **Combo 4** | `"express"` | `"express"` | **Express** (`:5000`) *(Test 8)* | **Express** (`:5000`) *(Established by code logic)* | **Express** (`:5000`) *(Fallback path)* |

### 3.2 Cross-Impact Analysis
- **Hierarchical Gating Dependency:** In `proxy/gateway.js` (lines 173–179):
  ```javascript
  const isWritingPilot = state.pilotWritingTarget === "fastapi";
  const isExaminationsPilot = isWritingPilot && (state.pilotExaminationsTarget || "fastapi") === "fastapi";
  ```
  Setting `pilotWritingTarget = "express"` automatically disables **both** the Writing catalog pilot and the Examination pilot (Combo 3).
- **Independent Examination Rollback:** Setting `pilotExaminationsTarget = "express"` rolls back **only** the Examination pilot while leaving the Writing pilot active on FastAPI (Combo 2).
- **Runtime Dynamic Updating Without Restart:**
  The gateway provides `POST /proxy/config` secured by `PROXY_ADMIN_SECRET` with timing-safe SHA-256 validation. It updates `state.pilotWritingTarget` and `state.pilotExaminationsTarget` in-memory. Subsequent incoming requests immediately evaluate the updated targets without dropping connections or restarting the process. This dynamic update is verified by automated gateway tests 8, 27k, and 27l.

---

## 4. Corrected Migration Metrics & Calculation Methodology

To eliminate discrepancies between documentation and code, all 156 legacy endpoints were parsed and reconciled against the FastAPI codebase and test suite.

### 4.1 Reconciled Legacy Status Breakdown (156 Endpoints)
- **VERIFIED_MIGRATED:** **67** (42.95%) — Implemented in FastAPI with passing automated tests.
- **IMPLEMENTED_UNVERIFIED:** **2** (1.28%) — Implemented in FastAPI (`POST /auth/register/start`, `POST /auth/register/verify-otp`), pending explicit test invocation.
- **PARTIALLY_MIGRATED:** **11** (7.05%) — Partially implemented or superseded (e.g. `GET /api/v1/`).
- **NOT_MIGRATED:** **74** (47.44%) — Exists in Express only (73 HTTP endpoints + 1 WebSocket endpoint).
- **INTENTIONALLY_RETIRED:** **2** (1.28%) — Obsolete legacy endpoints safely retired (`POST /writing-tasks/bulk-upload`, `POST /students/:id/archive`).
- **TOTAL:** **156** (100.00%)

### 4.2 Four Independent Metric Dimensions
The architecture defines four separate, non-overlapping metric dimensions:

1. **FastAPI Implementation Coverage:**
   $$\text{Coverage} = \frac{67 + 2 + 11}{156} = \frac{80}{156} = 51.28\%$$
   *Definition:* Endpoints possessing concrete Python route handlers in `backend/app/`.

2. **Automated Verification Coverage:**
   $$\text{Coverage} = \frac{67}{156} = 42.95\%$$
   *Definition:* Migrated legacy endpoints with dedicated passing unit/integration tests in the test suite.

3. **Configured FastAPI Routing Coverage:**
   $$\text{Coverage} = \frac{8}{156} = 5.13\%$$
   *Definition:* The percentage of legacy endpoints whose requests are explicitly configured to route through the gateway to FastAPI. This metric describes repository routing configuration, not verified live production traffic (currently the 8 read-only Writing catalog endpoints). All other 148 legacy endpoints fall back to Express.

4. **Live Deployment Verification:**
   $$\text{Status} = \text{UNCONFIRMED / BLOCKED (0 / 156 verified in live container network)}$$
   *Definition:* Endpoints verified active in multi-container runtime execution under live network traffic. Blocked due to host Docker daemon unavailability.
   *Operational Clarification:* `0/156` live deployment verification indicates that no legacy endpoints have been independently verified through the live multi-container deployment; it does not mean that no endpoints are operational. Furthermore, the 81 automated tests executed during gateway and configuration audits verify proxy contracts and security guards, but do not establish endpoint-level verification for all 67 verified legacy endpoints. Endpoint-level verification coverage continues to follow the evidence and classification rules in `LEGACY_MIGRATION_MATRIX.md`.

---

## 5. Configured Routing vs. Live Deployment Distinction

A critical architectural distinction is enforced throughout the documentation:

| Dimension | Configured Gateway Routing | Live Deployment Verification |
| :--- | :--- | :--- |
| **Verification Scope** | Reverse proxy code logic, unit tests, integration test mocks. | Multi-container Docker Compose staging/production runtime. |
| **Current Status** | **VERIFIED (Code & Test Level)** | **BLOCKED (Environment Level)** |
| **Execution Evidence** | `node --test proxy/test/gateway.test.js` (44/44 passed).<br>`pytest backend/tests/test_reverse_proxy_routing.py` (13/13 passed). | Host Docker daemon is not running (`error during connect...`). Container network execution could not proceed. |
| **Target Endpoints** | 8 Writing catalog routes (`GET/HEAD`) + approved Exam read allowlist + `/api/v1/system/info`. | 0 endpoints verified in live container cluster. |

No documentation or metric shall state or imply that the migration is "deployed in production" or "live verified" until the Docker daemon blocker is resolved and end-to-end containerized traffic tests are completed.

---

## 6. Git Working-Tree Changes and Attribution for Phase 7.2.8-S

During Phase 7.2.8-S, modifications were strictly confined to documentation files and temporary audit scripts:

### 6.1 Modified Documentation Files
1. `docs/architecture/LEGACY_MIGRATION_MATRIX.md`:
   - Updated Section 1.3 to include all four metric dimensions (Implementation, Automated Verification, Configured Routing, and Live Deployment).
   - Updated Section 2.2 line 98 (`GET /api/v1/`) to explicitly document that `GET /api/v1/system/info` is a net-new administrative endpoint that does not alter the 156 legacy denominator.
2. `docs/architecture/PHASE_7_2_ROUTING_CONTRACT.md`:
   - Updated Section 2 table row for `/api/v1/system/info` confirming its status as a net-new FastAPI administrative endpoint.
   - Updated Section 3 state sanitization specification to document `pilotExaminationsTarget`.
   - Added Section 3.1: "Rollback Truth Table & Runtime Dynamic Configuration (Phase 7.2.8 Hardening)" documenting all 4 combinations, runtime update without restart, and hierarchical gating cross-impact.

### 6.2 Created Report File
1. `docs/architecture/PHASE_7_2_8_S_FINAL_DOCUMENTATION_RECONCILIATION.md` (This document).

### 6.3 Temporary Scratch Files
- `scratch/recalculate_metrics.py` (stored in `<appDataDir>\brain\<conversation-id>\scratch\`, outside the Git workspace).

**Zero application source code, tests, configuration files, or database schemas were modified.**

---

## 7. Independent Automated Test Execution Results

All automated test suites governing the routing gateway, token bridges, MongoDB configuration, and FastAPI reverse proxy behavior were independently executed during this audit:

| Test Suite | Command | Total Tests | Passed | Failed | Duration |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **Proxy Gateway Tests** | `node --test proxy/test/gateway.test.js` | 44 | 44 | 0 | 0.72s |
| **Express JWT Tests** | `node --test server/tests/jwtValidation.test.js` | 9 | 9 | 0 | 0.24s |
| **MongoDB Config Guard** | `pytest backend/tests/test_mongodb_config.py -q` | 15 | 15 | 0 | 0.14s |
| **FastAPI Proxy Routing** | `pytest backend/tests/test_reverse_proxy_routing.py -q` | 13 | 13 | 0 | 34.57s |
| **Total** | | **81** | **81** | **0** | **~35.7s** |

All 81 automated tests passed with 100% success.

---

## 8. Unresolved Inconsistencies, Gaps, or Unavailable Evidence

1. **Docker Daemon Unavailable:**
   The Docker daemon remains inactive on the host Windows environment (`error during connect: open //./pipe/docker_engine`). Live multi-container deployment verification cannot proceed until Docker Desktop / Docker Engine is started.
2. **Pre-Existing Uncommitted User Working Tree:**
   The repository contains 19 modified/deleted tracked files and several untracked directories originating prior to Phase 7.2.8-S. These changes were preserved intact and will require a dedicated git commit/stash strategy when deployment verification resumes.
3. **Legacy `GET /api/v1/` Alias:**
   `GET /api/v1/` remains on Express. If clients rely on `GET /api/v1/` instead of `GET /api/v1/system/info`, they will continue to receive the Express response. This is intentional and safe.

---

## 9. Final Git Working-Tree Status and Final Verdict

### 9.1 Final Working-Tree Status
A final non-destructive inspection confirms:
- 19 tracked files modified/deleted (pre-existing user changes, unchanged).
- Documentation files updated strictly within `docs/architecture/`.
- Zero application code, test, or infrastructure modifications.

### 9.2 Final Verdict
$$\mathbf{PASS\ WITH\ CONDITIONS}$$

- **Conditions for Full Production Cutover:**
  1. The host Docker daemon must be activated to permit Phase 7.2.6-S / 7.2.9 live deployment verification.
  2. Multi-container end-to-end integration tests must be executed against the live Docker Compose network (`ielts-client` $\to$ `ielts-proxy` $\to$ `ielts-server` / `ielts-fastapi` $\to$ `ielts-mongodb`).
  3. Pre-existing user modifications must be staged or reviewed prior to live deployment tagging.
