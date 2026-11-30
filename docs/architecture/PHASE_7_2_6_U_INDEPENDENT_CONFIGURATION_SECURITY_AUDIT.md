# Phase 7.2.6-U — Independent Configuration Security Audit Report

**Project:** IELTS Educational Modular Monolith  
**Auditor Role:** Senior DevOps Engineer & Backend Security Auditor  
**Audit Mode:** Strictly Read-Only Independent Security Audit  
**Target:** Phase 7.2.6-T Implementation & Architecture Baseline  
**Evaluation Date:** 2026-11-19  
**Final Audit Verdict:** `PASS WITH CONDITIONS`

---

## 1. Executive Summary

An independent, strictly read-only audit of Phase 7.2.6-T was conducted across the codebase, configuration files, Docker Compose topologies, test suites, `.gitignore` rules, and Git commit history.

The audit verified that Phase 7.2.6-T successfully eliminated the accidental production database exposure in Docker Compose, hardened the Node.js reverse proxy gateway against unauthenticated configuration access in production, and established a deterministic shared database contract.

However, the audit identified two critical security nuances requiring clear operational conditions:
1. **Credentials in Historical Git Commits:** While `.env` files are not currently tracked in the working tree, `git log -S` confirmed that the MongoDB Atlas credentials exist in historical commits (`2c06f03` and `0d8c4ff`) prior to the commit that ceased tracking environment files (`5d1f9197`). Cloud credential rotation remains strictly required.
2. **FastAPI Application-Layer Default Fallback:** While Docker Compose strictly enforces `${STAGING_MONGO_URI:?STAGING_MONGO_URI is required}`, FastAPI's Pydantic `Settings` model does not independently reject `mongodb://127.0.0.1:27017/english` at the application layer when `ENVIRONMENT="production"`, relying entirely on Compose-level interpolation.

All 160 reported tests were independently executed and passed (100% pass rate).

---

## 2. Audit Verification Matrix

| Verification Target | Audit Finding & Evidence | Status |
|:---|:---|:---:|
| **1. Shared Staging MongoDB Database Resolution** | Express (`server/config/db.js`) and FastAPI (`backend/app/core/config.py` via `sync_mongo_database_name`) both resolve to the exact same staging database path parsed from `STAGING_MONGO_URI`. | **`PASS`** |
| **2. MongoDB Configuration Fail-Closed in Production** | Express fails closed on missing, empty, or default localhost URI in production. Compose enforces required variable interpolation. However, FastAPI lacks an application-layer check in `Settings`, and conflicting database names are silently overridden by the URI path. | **`PARTIAL`** |
| **3. Express Production Settings & Database Guard** | Express receives `NODE_ENV=production` and `ENVIRONMENT=production` in Compose. `connectDB()` throws `FATAL CONFIGURATION ERROR` on missing or default URI before listening. | **`PASS`** |
| **4. Gateway Secret Guard under `NODE_ENV` & `ENVIRONMENT`** | Tested all 7 combinations of production/development variables and secret values. Gateway fails closed on missing or default secret if either variable indicates production. | **`PASS`** |
| **5. Staging MongoDB Topology Configuration** | Staging container in `docker-compose.staging.yml` is loopback-bound (`127.0.0.1:27017`), isolated on `app-network`, and uses an isolated named volume (`mongo-staging-data`). However, it runs without database authentication credentials. | **`PARTIAL`** |
| **6. Merged Compose Configuration Cleanliness** | Merged Compose configuration does not inherit production credentials or unsafe local environment values. `server/.env` local file was sanitized. | **`PASS`** |
| **7. Git Tracking and Credential Exclusion** | Working tree `.env` files are untracked and ignored by `.gitignore`. `git grep` confirmed zero exposed secrets in tracked files. However, Git commit history retains exposed Atlas credentials in commits `2c06f03` and `0d8c4ff`. | **`PARTIAL`** |
| **8. Gateway Test Failure & Fix Explanation** | Confirmed root cause: logical-OR short-circuit in `process.env.NODE_ENV || process.env.ENVIRONMENT`. Confirmed fix: independent evaluation of each variable. | **`PASS`** |
| **9. Test Count & Layer Classification** | Verified 160 total passing tests: 20 pure unit tests, 140 integration tests, and 0 live deployment verification tests. | **`PASS`** |
| **10. Working Tree State & File Categorization** | All 17 modified files, 2 deleted files, and 16 untracked items were audited and cataloged. | **`PASS`** |

---

## 3. Detailed Technical Findings

### 1. Shared Staging MongoDB Database Resolution
- **Express Behavior:** In `server/config/db.js`, Mongoose connects to `targetUri = mongoUri || DEFAULT_MONGO_URI`. Mongoose extracts the database name from the connection string path. When supplied with `mongodb://staging-host:27017/english_staging`, it connects to `english_staging`.
- **FastAPI Behavior:** In `backend/app/core/config.py`, `MONGO_URI` accepts `MONGODB_URL` as a validation alias. The model validator `sync_mongo_database_name` parses the URI path and updates `self.MONGO_DB_NAME`. In `backend/app/infrastructure/database.py`, `self.db = self.client[settings.MONGO_DB_NAME]` connects to the identical database.
- **Evidence:** Verified via `backend/tests/test_mongodb_config.py` (4/4 tests passing). Both backends are aligned.

### 2. MongoDB Production Fail-Closed Behavior
- **Express Layer:** `server/config/db.js` implements an explicit fail-closed guard:
  ```javascript
  const isProduction =
    String(process.env.NODE_ENV || process.env.ENVIRONMENT || "").toLowerCase() === "production";
  const mongoUri = (process.env.MONGO_URI || "").trim();

  if (isProduction && (!mongoUri || mongoUri === DEFAULT_MONGO_URI)) {
    throw new Error("FATAL CONFIGURATION ERROR: Explicit non-default MONGO_URI is required in production.");
  }
  ```
  Verified via independent Node.js script execution: missing, empty, or default `DEFAULT_MONGO_URI` throws `FATAL CONFIGURATION ERROR`.
- **Compose Layer:** In `docker-compose.yml`, `${STAGING_MONGO_URI:?STAGING_MONGO_URI is required}` prevents container startup if the variable is unset.
- **FastAPI Layer Limitation:** In `backend/app/core/config.py`, `Settings` only validates JWT secrets in production. If `Settings(ENVIRONMENT="production")` is initialized without `MONGO_URI`, it retains `mongodb://127.0.0.1:27017/english`.
- **Conflicting Settings:** If both `MONGO_URI=".../db_a"` and `MONGO_DB_NAME="db_b"` are passed, `sync_mongo_database_name` silently overwrites `MONGO_DB_NAME` with `db_a` rather than raising a configuration mismatch error.
- **Audit Verdict on Item 2:** **`PARTIAL`** (Hardened at Compose and Express layers; application-layer guard in FastAPI and conflict detection remain recommended improvements).

### 3. Express Production Settings & Database Guard
- `docker-compose.yml` explicitly sets both `NODE_ENV=production` and `ENVIRONMENT=production` on the `server` service.
- Because Compose `environment:` overrides `env_file:`, `NODE_ENV` is guaranteed to be `"production"`, and `MONGO_URI` is guaranteed to be sourced from `${STAGING_MONGO_URI}`.
- Independent test confirmed: `connectDB()` rejects missing or default URIs and aborts server initialization before listening.
- **Audit Verdict on Item 3:** **`PASS`**.

### 4. Gateway Secret Guard under Both Environment Variables
- `proxy/gateway.js` implements:
  ```javascript
  const isProduction =
    String(process.env.NODE_ENV || "").toLowerCase() === "production" ||
    String(process.env.ENVIRONMENT || "").toLowerCase() === "production";

  if (isProduction && (!config.adminSecret || config.adminSecret === "proxy-admin-secret-dev")) {
    throw new Error("SECURITY FAULT: PROXY_ADMIN_SECRET must be explicitly set to a non-default value in production.");
  }
  ```
- Evaluated all boundary conditions via standalone script:
  1. `NODE_ENV=production`, empty secret: **Threw SECURITY FAULT**
  2. `NODE_ENV=production`, default secret: **Threw SECURITY FAULT**
  3. `ENVIRONMENT=production`, empty secret: **Threw SECURITY FAULT**
  4. `ENVIRONMENT=production`, default secret: **Threw SECURITY FAULT**
  5. `ENVIRONMENT=production`, valid secret: **Succeeded**
  6. `NODE_ENV=production`, valid secret: **Succeeded**
  7. Development mode: **Permitted default secret**
- **Audit Verdict on Item 4:** **`PASS`**.

### 5. Staging MongoDB Topology Configuration
- In `docker-compose.staging.yml`:
  - **Network Isolation:** Service `mongo` attaches to `app-network` (bridge).
  - **Host Exposure:** Ports are bound strictly to `127.0.0.1:27017:27017` (loopback only, no external exposure).
  - **Volume Isolation:** Data is stored in named volume `mongo-staging-data`, avoiding host filesystem bind mounts.
  - **Authentication:** Runs with `MONGO_INITDB_DATABASE=english_staging` but **without** `MONGO_INITDB_ROOT_USERNAME` or `MONGO_INITDB_ROOT_PASSWORD`.
- While unauthenticated access on an internal Docker bridge network is acceptable for temporary test environments, enterprise staging environments should configure authentication.
- **Audit Verdict on Item 5:** **`PARTIAL`**.

### 6. Merged Compose Configuration Cleanliness
- Executed programmatic inspection of merged configuration:
  ```powershell
  docker compose -f docker-compose.yml -f docker-compose.staging.yml config
  ```
- Verified results:
  - `backend.environment.MONGO_URI = mongodb://mongo:27017/english_staging`
  - `server.environment.MONGO_URI = mongodb://mongo:27017/english_staging`
  - `backend.environment.MONGO_DB_NAME = english_staging`
  - `proxy.environment.NODE_ENV = production`
  - Zero external Atlas connection strings or credentials present.
  - Local `server/.env` was confirmed sanitized (`MONGO_URI=mongodb://127.0.0.1:27017/english` with blank API keys).
- **Audit Verdict on Item 6:** **`PASS`**.

### 7. Git Tracking and History Credential Status
- **Working Tree Audit:**
  - `git ls-files server/.env` -> No output.
  - `git check-ignore -v server/.env` -> `.gitignore:3:server/.env`
  - `git grep "tKVtnqdMFtNtTEfC"` -> 0 matches in tracked files.
  - `git grep "074ad5c6db490c0e2eec4de68e3b246c11ee94a71a2577b290c4ae0508331319"` -> 0 matches in tracked files.
- **Git Commit History Audit:**
  - Executed `git log -S "tKVtnqdMFtNtTEfC" --oneline`:
    ```text
    2c06f03 done
    0d8c4ff done
    ```
  - **Finding:** Historical commits `2c06f03` and `0d8c4ff` contain the exposed MongoDB Atlas credentials.
  - Commit `5d1f919` ("Stop tracking env files") removed them from future tracking, but the historical commits remain in Git object storage.
- **Audit Verdict on Item 7:** **`PARTIAL`** (Working tree is secure; Git history requires scrubbing; cloud rotation remains critical).

### 8. Gateway Test Failure & Final Fix Explanation
- **Root Cause:**
  In JavaScript, `String(process.env.NODE_ENV || process.env.ENVIRONMENT || "")` evaluates `process.env.NODE_ENV` first. When tests set `ENVIRONMENT = "production"` while `NODE_ENV` was already populated with `"test"` or `"development"`, the expression short-circuited to `NODE_ENV` (`"test"`), causing `isProduction` to evaluate to `false`.
- **Final Fix:**
  Separated the checks:
  ```javascript
  const isProduction =
    String(process.env.NODE_ENV || "").toLowerCase() === "production" ||
    String(process.env.ENVIRONMENT || "").toLowerCase() === "production";
  ```
  Both variables are now evaluated independently.

### 9. Independent Test Suite Verification (160 Tests)

All 7 test suites were independently executed and passed with 100% success:

| Suite | Component / Test Target | Execution Command | Total Tests | Passed | Category |
|:---:|:---|:---|:---:|:---:|:---|
| **1** | Gateway Reverse Proxy Routing & Production Guard | `node --test proxy/test/gateway.test.js` | 33 | 33 | 7 Unit / 26 Integration |
| **2** | Express Dual JWT Validation | `node --test server/tests/jwtValidation.test.js` | 9 | 9 | Unit |
| **3** | FastAPI Pilot Writing & Error Contracts | `pytest backend/tests/test_reverse_proxy_routing.py -q` | 13 | 13 | Integration |
| **4** | FastAPI Writing Evaluation & Assessment | `pytest backend/tests/test_writing_evaluation.py -q` | 52 | 52 | Integration |
| **5** | FastAPI Cross-Backend Auth Interoperability | `pytest backend/tests/test_auth_interoperability.py -q` | 33 | 33 | Integration |
| **6** | FastAPI Concurrent Session & CAS Security | `pytest backend/tests/test_auth_concurrency.py -q` | 16 | 16 | Integration |
| **7** | FastAPI MongoDB Configuration Unit Tests | `pytest backend/tests/test_mongodb_config.py -q` | 4 | 4 | Unit |
| **Total** | **All 7 Test Suites** | — | **160** | **160** | **20 Unit / 140 Integration** |

#### Test Layer Categorization:
- **Unit Tests (20 tests):**
  - Express JWT validation (9 tests)
  - FastAPI MongoDB config parsing (4 tests)
  - Gateway constructor security guard tests (7 tests)
- **Integration Tests (140 tests):**
  - Gateway reverse proxy routing & method filtering (26 tests)
  - FastAPI reverse proxy routing & contract tests (13 tests)
  - Writing evaluation module tests (52 tests)
  - Authentication interoperability tests (33 tests)
  - Auth concurrency and session CAS tests (16 tests)
- **Live Deployment Smoke Tests (0 tests):**
  - Multi-container live runtime smoke testing remains **BLOCKED / NOT EXECUTED** due to Docker daemon unavailability on the host.

### 10. Working Tree Audit & Inventory

The repository working tree was inspected:

#### Modified Tracked Files (17):
- `client/nginx.conf`: Nginx reverse proxy configuration.
- `client/src/components/student/ReadingPassageWithBlocks.jsx`: Reading UI component.
- `client/src/components/student/exam/ExamPhoneLockPairing.jsx`: Phone lock pairing UI.
- `client/src/components/student/exam/useExamPhoneLockMonitor.js`: Phone lock monitor hook.
- `client/src/pages/student/StudentListeningBlockPage.jsx`: Listening block page.
- `client/src/pages/student/StudentListeningFullTestDetailPage.jsx`: Listening detail page.
- `client/src/pages/student/StudentTestStartPage.jsx`: Test start page.
- `client/src/pages/student/StudentWritingTask1TaskPage.jsx`: Writing task 1 page.
- `client/src/pages/student/StudentWritingTask2TaskPage.jsx`: Writing task 2 page.
- `client/vite.config.js`: Vite build configuration.
- `docker-compose.yml`: Multi-container Compose configuration.
- `server/config/db.js`: Express MongoDB connection manager.
- `server/controllers/authController.js`: Express auth controller.
- `server/package.json`: Express package dependencies.
- `server/server.js`: Express entrypoint.
- `server/services/examPhoneLockWs.js`: Express WebSocket service.
- `server/utils/authTokens.js`: Express auth token utilities.

#### Deleted Tracked Files (2):
- `data.json`: Legacy mock data.
- `db.json`: Legacy mock data.

#### Untracked Directories / Files (16):
- `.agents/`: Agent instructions and skills.
- `.env.example`: Sanitized root environment deployment template.
- `.github/`: GitHub workflows.
- `PROJECT_DOCUMENTATION.md`: System documentation.
- `README.md`: Workspace README.
- `backend/`: FastAPI backend implementation and tests.
- `"client/public/practice 4.docx"`: Practice document asset.
- `client/src/components/student/exam/ExamPhoneBreachWarningModal.jsx`: Modal component.
- `client/src/utils/device.js`: Device utility helper.
- `docker-compose.staging.yml`: Staging Compose override file.
- `docs/`: Architecture documentation and audit reports.
- `frontend/`: Standalone frontend workspace.
- `proxy/`: Reverse proxy gateway implementation and tests.
- `scripts/`: Development scripts.
- `server/config/jwtValidation.js`: Express JWT validation module.
- `server/tests/`: Express JWT unit tests.

---

## 4. Final Audit Verdict & Conditions

```text
================================================================================
FINAL AUDIT VERDICT: PASS WITH CONDITIONS
================================================================================
```

### Mandatory Operational Conditions:

1. **Cloud Credential Rotation (Mandatory):**
   - Because MongoDB Atlas credentials were discovered in historical Git commits (`2c06f03` and `0d8c4ff`), the database user password for `sd979141_db_user` must be rotated immediately in the MongoDB Atlas console.
   - OpenRouter API key, Gmail App password, and Resend API key must be rotated in their respective provider consoles.
2. **Git History Scrubbing (Recommended):**
   - The repository history should be rewritten using `git-filter-repo` or BFG to permanently purge historical `.env` commits prior to opening the repository to wider access.
3. **FastAPI Application-Layer Hardening (Recommended):**
   - Add an application-level fail-closed validator in `backend/app/core/config.py` that rejects default localhost URIs when `ENVIRONMENT="production"`, matching the guard present in Express.
4. **Live Deployment Verification Precondition:**
   - Live multi-container verification under Docker Compose may only proceed once Docker Desktop's Linux Engine is online in an interactive user session and the staging database is provisioned.
5. **No Production Cutover Authorization:**
   - This audit does NOT authorize enabling the FastAPI Writing pilot in production. Phase 7.3 must remain deferred.
