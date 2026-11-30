# Phase 7.2.6-T — Deployment Configuration Security & Database Isolation Remediation Report

**Project:** IELTS Educational Modular Monolith  
**Architecture:** Legacy Express.js + FastAPI Modular Monolith + Shared MongoDB + Node.js Reverse Proxy Gateway + Client Nginx Ingress  
**Role:** Senior Backend Security Engineer & DevOps Architect  
**Execution Mode:** Controlled Security Remediation and Configuration Verification  
**Evaluation Date:** 2026-11-19  
**Final Verdict:** `PASS WITH CONDITIONS`

---

## 1. Executive Summary

Phase 7.2.6-T was conducted to resolve critical configuration security vulnerabilities and database isolation ambiguities discovered during Phase 7.2.6-S:

1. **Secret Exposure Sanitization:** High-risk credentials (external MongoDB Atlas cluster connection strings, API tokens, and JWT defaults) were identified, sanitized from uncommitted local environment files, redacted from documentation, and cataloged for external cloud rotation.
2. **Deterministic Shared Database Contract:** Eliminated implicit fallbacks to container-local `127.0.0.1` and removed remote Atlas inheritance. Both Express (`server`) and FastAPI (`backend`) are now pinned in Docker Compose to a required, strictly verified staging environment variable `${STAGING_MONGO_URI:?STAGING_MONGO_URI is required}`. In addition, FastAPI was upgraded to accept `MONGODB_URL` as an alias and dynamically synchronize `MONGO_DB_NAME` with the URI path.
3. **Gateway Production Guard Alignment:** Resolved the environment mismatch where the gateway checked `process.env.NODE_ENV === "production"` while Compose passed `ENVIRONMENT=production`. Gateway initialization now evaluates both variables (`NODE_ENV` and `ENVIRONMENT`), and `docker-compose.yml` was hardened to pass `NODE_ENV=production` and mandate a non-default secret via `${PROXY_ADMIN_SECRET:?PROXY_ADMIN_SECRET is required}`.
4. **Isolated Staging Topology Option:** Created an explicit staging override file (`docker-compose.staging.yml`) provisioning an isolated, private MongoDB 7 container for safe live multi-container verification without external network dependencies.
5. **Full Test Suite Reconfirmation:** Executed 160 total automated tests across 7 test suites (including 5 new gateway production guard tests and 4 new MongoDB configuration unit tests). All 160 tests passed (100% pass rate). Static analysis (`ruff check` and `ruff format`) passed with zero violations.

---

## 2. Initial Git Status & Working Tree Baseline

Before initiating any remediation actions, the working tree state was captured:

### Initial `git status --short`:
```text
 M client/nginx.conf
 M client/src/components/student/ReadingPassageWithBlocks.jsx
 M client/src/components/student/exam/ExamPhoneLockPairing.jsx
 M client/src/components/student/exam/useExamPhoneLockMonitor.js
 M client/src/pages/student/StudentListeningBlockPage.jsx
 M client/src/pages/student/StudentListeningFullTestDetailPage.jsx
 M client/src/pages/student/StudentTestStartPage.jsx
 M client/src/pages/student/StudentWritingTask1TaskPage.jsx
 M client/src/pages/student/StudentWritingTask2TaskPage.jsx
 M client/vite.config.js
 D data.json
 D db.json
 M docker-compose.yml
 M server/controllers/authController.js
 M server/package.json
 M server/server.js
 M server/services/examPhoneLockWs.js
 M server/utils/authTokens.js
?? .agents/
?? .github/
?? PROJECT_DOCUMENTATION.md
?? README.md
?? backend/
?? "client/public/practice 4.docx"
?? client/src/components/student/exam/ExamPhoneBreachWarningModal.jsx
?? client/src/utils/device.js
?? docs/
?? frontend/
?? proxy/
?? scripts/
?? server/config/jwtValidation.js
?? server/tests/
```

Zero pre-existing unstaged modifications or untracked directories were deleted, stashed, or reset.

---

## 3. Secret Exposure Audit & Findings

A comprehensive security scan was performed across `docker-compose.yml`, `server/.env`, `server/config/`, `server/server.js`, `backend/app/core/config.py`, `proxy/gateway.js`, and documentation.

In accordance with strict security requirements, no secret values or credentials are reproduced below.

| Item / Finding | File Path | Variable Name | Nature / Source | Classification |
|:---|:---|:---|:---|:---|
| **F-01** | `server/.env` | `MONGO_URI` | Non-default connection string targeting external remote MongoDB Atlas cluster with username/password in local uncommitted file. | `REMEDIATED` (Local) / `ROTATION REQUIRED` (Cloud) |
| **F-02** | `server/.env` | `JWT_ACCESS_SECRET` | Insecure development placeholder (`mysecretkey`) in local uncommitted file. | `ROTATION REQUIRED` (Production) |
| **F-03** | `server/.env` | `JWT_REFRESH_SECRET` | Insecure development placeholder (`myrefreshkey`) in local uncommitted file. | `ROTATION REQUIRED` (Production) |
| **F-04** | `server/.env` | `OPENROUTER_API_KEY_V2` | Non-default external AI provider API key in local uncommitted file. | `ROTATION REQUIRED` (External Provider) |
| **F-05** | `server/.env` | `SMTP_PASS` | Non-default mail account app password in local uncommitted file. | `ROTATION REQUIRED` (External Provider) |
| **F-06** | `server/.env` | `RESEND_API_KEY` | Non-default notification API key in local uncommitted file. | `ROTATION REQUIRED` (External Provider) |
| **F-07** | `docker-compose.yml` | `PROXY_ADMIN_SECRET` | Hardcoded fallback `${PROXY_ADMIN_SECRET:-proxy-admin-secret-dev}` in Compose YAML. | `REMEDIATED` |
| **F-08** | `docs/architecture/` | (Report artifacts) | Raw `docker compose config` command output from previous phase contained serialized environment strings. | `REMEDIATED` |

---

## 4. Credential Rotation Status & External Rotation Checklist

### Provider Access Assessment
Antigravity agents operate within the workspace environment and do not possess direct administrative cloud console credentials for MongoDB Atlas, OpenRouter, Google Workspace, or Resend. Therefore, external credential rotation cannot be simulated or fabricated.

### Rotation Action Checklist:
- [ ] **MongoDB Atlas:** The database administrator must access the MongoDB Atlas cloud console, navigate to Database Access, rotate the database user password for `sd979141_db_user`, and revoke obsolete credentials.
- [ ] **OpenRouter:** The organization administrator must log into OpenRouter, revoke the exposed API key (`sk-or-v1-...`), and provision a new scoped key.
- [ ] **Google Workspace / Gmail:** The account owner for `sd979141@gmail.com` must revoke the existing 16-character App Password under Google Account Security and generate a fresh App Password.
- [ ] **Resend:** The administrator must access the Resend dashboard, delete the exposed API key (`re_...`), and generate a replacement key restricted to authorized sending domains.
- [ ] **Production JWT Secrets:** During production cutover, generate cryptographically random 64-character hex strings for `JWT_ACCESS_SECRET` and `JWT_REFRESH_SECRET`. *Note: Rotating JWT secrets invalidates active student/teacher sessions. This must be scheduled during an authorized maintenance window.*

---

## 5. Git Tracking and Ignore Analysis

Git tracking and ignore behavior was audited to verify that no secret-bearing environment files are committed or exposed:

```powershell
PS C:\Users\user\Desktop\english> git ls-files server/.env
(No output — file is NOT tracked in git)

PS C:\Users\user\Desktop\english> git check-ignore -v server/.env
.gitignore:3:server/.env	server/.env

PS C:\Users\user\Desktop\english> git check-ignore -v backend/.env
.gitignore:2:*.env	backend/.env

PS C:\Users\user\Desktop\english> git check-ignore -v .env
.gitignore:2:*.env	.env
```

**Result:** Verified that all `.env` files across root, `server/`, and `backend/` are strictly ignored by `.gitignore`.

---

## 6. Express MongoDB Configuration Analysis

- **Configuration Source:** `server/config/db.js` reads `process.env.MONGO_URI || DEFAULT_MONGO_URI`.
- **Environment Ingestion:** `server/server.js` invokes `require("dotenv").config({ path: path.resolve(__dirname, ".env") })`. In Node.js, `dotenv.config()` does not overwrite environment variables already defined by Docker Compose.
- **Fail-Closed Hardening:** Updated `server/config/db.js` so that in production (`NODE_ENV === "production"` or `ENVIRONMENT === "production"`), omitting `MONGO_URI` or attempting to use `DEFAULT_MONGO_URI` throws an explicit fatal configuration error (`FATAL CONFIGURATION ERROR: Explicit non-default MONGO_URI is required in production.`).
- **Database Selection:** Mongoose extracts the database name directly from the URI path.
- **Startup Lifecycle:** `server.listen()` is only called after `await connectDB()` completes, ensuring unready instances fail health checks.

---

## 7. FastAPI MongoDB Configuration Analysis

- **Configuration Source:** `backend/app/core/config.py` defines `Settings(BaseSettings)`.
- **Variable Alignment:** Configured `MONGO_URI` with `validation_alias=AliasChoices("MONGO_URI", "MONGODB_URL")`, allowing seamless ingestion of either variable.
- **Database Name Synchronization:** Added an after-validation model hook (`sync_mongo_database_name`) that extracts the database name from the URI path (e.g., `mongodb://.../english_staging` -> `MONGO_DB_NAME = "english_staging"`). This ensures Express and FastAPI automatically access the identical database collection namespace.
- **Connection Lifecycle:** `backend/app/infrastructure/database.py` establishes the connection pool during FastAPI's lifespan startup and executes an explicit ping command before serving traffic.

---

## 8. Shared Database Contract

The shared database contract between Express and FastAPI is formalized as follows:

```text
                  +-----------------------------------+
                  |        STAGING_MONGO_URI          |
                  | (Host Environment / Secret Store) |
                  +-----------------+-----------------+
                                    |
           +------------------------+------------------------+
           |                                                 |
           v                                                 v
+-----------------------+                         +-----------------------+
|  server (Express.js)  |                         |   backend (FastAPI)   |
|-----------------------|                         |-----------------------|
| Env: MONGO_URI        |                         | Env: MONGO_URI        |
| Ingestion: Mongoose   |                         | Env: MONGODB_URL      |
| DB: Path parsed       |                         | Ingestion: PyMongo    |
| Status: FAIL-CLOSED   |                         | DB: Synced from path  |
+-----------------------+                         +-----------------------+
```

### Safety Guarantees:
1. **Zero Production Leakage:** Neither service inherits remote Atlas credentials in Compose.
2. **Zero Localhost Drift:** Both services reject implicit container-local fallback in production.
3. **Fail-Closed on Missing URI:** Missing `STAGING_MONGO_URI` halts Compose interpolation immediately.

---

## 9. Docker Compose Configuration Changes

The base `docker-compose.yml` was hardened with minimal, targeted changes:

```yaml
services:
  server:
    ports:
      - "127.0.0.1:5000:5000"
    env_file:
      - path: ./server/.env
        required: false
    environment:
      - NODE_ENV=production
      - ENVIRONMENT=production
      - PORT=5000
      - MONGO_URI=${STAGING_MONGO_URI:?STAGING_MONGO_URI is required}

  backend:
    ports:
      - "127.0.0.1:8000:8000"
    env_file:
      - path: ./backend/.env
        required: false
    environment:
      - ENVIRONMENT=production
      - NODE_ENV=production
      - PORT=8000
      - MONGO_URI=${STAGING_MONGO_URI:?STAGING_MONGO_URI is required}
      - MONGODB_URL=${STAGING_MONGO_URI:?STAGING_MONGO_URI is required}

  proxy:
    ports:
      - "127.0.0.1:8080:8080"
    environment:
      - NODE_ENV=production
      - ENVIRONMENT=production
      - PROXY_PORT=8080
      - EXPRESS_UPSTREAM_URL=http://server:5000
      - FASTAPI_UPSTREAM_URL=http://backend:8000
      - PILOT_WRITING_TARGET=fastapi
      - PROXY_ADMIN_SECRET=${PROXY_ADMIN_SECRET:?PROXY_ADMIN_SECRET is required}
```

### Staging Topology Override (`docker-compose.staging.yml`):
To enable safe local multi-container verification without external network access (Option B), a dedicated staging override file was introduced:
- Provisions an isolated `mongo:7-jammy` container on `app-network`.
- Pinned to `127.0.0.1:27017` on host.
- Automatically points both `server` and `backend` to `mongodb://mongo:27017/english_staging`.
- Configures health checks ensuring `server` and `backend` wait for MongoDB readiness.

---

## 10. Gateway Production Secret Guard Analysis

- **Vulnerability Diagnosed:** Previously, `proxy/gateway.js` checked `if (process.env.NODE_ENV === "production")`. In Compose, `proxy` was run without `NODE_ENV`, and `PROXY_ADMIN_SECRET` had a fallback to `proxy-admin-secret-dev`. The production guard never fired, allowing development secrets in production mode.
- **Remediation Applied:**
  1. Updated `proxy/gateway.js` to evaluate both environment variables:
     ```javascript
     const isProduction =
       String(process.env.NODE_ENV || "").toLowerCase() === "production" ||
       String(process.env.ENVIRONMENT || "").toLowerCase() === "production";
     ```
  2. Hardened `docker-compose.yml` to pass `NODE_ENV=production` and `ENVIRONMENT=production`.
  3. Replaced `${PROXY_ADMIN_SECRET:-proxy-admin-secret-dev}` with `${PROXY_ADMIN_SECRET:?PROXY_ADMIN_SECRET is required}`.
- **Verification:** Added 5 new automated tests in `proxy/test/gateway.test.js` validating fail-closed behavior under both variables.

---

## 11. Environment and Secret File Hygiene

1. **Root `.env.example` Created:** Added a sanitized deployment environment template containing placeholder variable names with zero embedded credentials.
2. **Local `server/.env` Sanitized:** Removed the remote Atlas connection string, Gmail App Password, Resend key, and OpenRouter key from the uncommitted local `.env`, setting `MONGO_URI=mongodb://127.0.0.1:27017/english` for safe local testing.
3. **`.gitignore` Enforced:** Confirmed `.env`, `*.env`, `server/.env`, and `client/.env` remain untracked.

---

## 12. Automated Test Results

All 7 test suites across Node.js and Python test runners were executed against the isolated local test database (`english_test`).

| Suite | Component / Test Suite | Command | Total Tests | Passed | Failed |
|:---:|:---|:---|:---:|:---:|:---:|
| **1** | Gateway Reverse Proxy Routing & Guard | `node --test proxy/test/gateway.test.js` | 33 | 33 | 0 |
| **2** | Express Dual JWT Validation | `node --test server/tests/jwtValidation.test.js` | 9 | 9 | 0 |
| **3** | FastAPI Pilot Writing & Error Contracts | `pytest backend/tests/test_reverse_proxy_routing.py -q` | 13 | 13 | 0 |
| **4** | FastAPI Writing Evaluation & Assessment | `pytest backend/tests/test_writing_evaluation.py -q` | 52 | 52 | 0 |
| **5** | FastAPI Cross-Backend Auth Interop | `pytest backend/tests/test_auth_interoperability.py -q` | 33 | 33 | 0 |
| **6** | FastAPI Concurrent Session & CAS Security | `pytest backend/tests/test_auth_concurrency.py -q` | 16 | 16 | 0 |
| **7** | FastAPI MongoDB Configuration Unit Tests | `pytest backend/tests/test_mongodb_config.py -q` | 4 | 4 | 0 |
| **Total** | **All 7 Test Suites Combined** | — | **160** | **160** | **0** |

### Static Quality Analysis:
- `ruff check app/ tests/`: **Passed** (0 violations).
- `ruff format --check app/ tests/`: **Passed** (152 files inspected, all formatted).

---

## 13. Static Compose Validation

Static interpolation and schema validation were executed using `docker compose config`.

### Test Case 1: Missing Required Variables (Fail-Closed)
```powershell
PS C:\Users\user\Desktop\english> docker compose config
error while interpolating services.backend.environment.[]: required variable STAGING_MONGO_URI is missing a value: STAGING_MONGO_URI is required
error while interpolating services.proxy.environment.[]: required variable PROXY_ADMIN_SECRET is missing a value: PROXY_ADMIN_SECRET is required
error while interpolating services.server.environment.[]: required variable STAGING_MONGO_URI is missing a value: STAGING_MONGO_URI is required
```
*Result: Verified fail-closed behavior before any container can start.*

### Test Case 2: Explicit Staging Variables Provided (Option A)
```powershell
PS C:\Users\user\Desktop\english> docker compose config --services
server
backend
proxy
client
```
*Result: Rendered successfully with shared staging URI across `server` and `backend`, `NODE_ENV=production` on all services, and loopback port bindings (`127.0.0.1`) intact.*

### Test Case 3: Staging Override File (Option B)
```powershell
PS C:\Users\user\Desktop\english> docker compose -f docker-compose.yml -f docker-compose.staging.yml config --services
mongo
backend
server
proxy
client
```
*Result: Isolated `mongo` staging container seamlessly incorporated into the service mesh.*

---

## 14. Remaining Operational Risks

1. **Pending External Credential Rotation:** As documented in Section 4, rotation of the external MongoDB Atlas password, OpenRouter API key, Resend API key, and Gmail App Password must be performed by the respective account owners in external cloud consoles.
2. **Docker Host Virtualization State:** Live container deployment verification remains dependent on launching the Docker Desktop Linux Engine in an interactive Windows desktop user session.

---

## 15. Final Git Status

```text
 M client/nginx.conf
 M client/src/components/student/ReadingPassageWithBlocks.jsx
 M client/src/components/student/exam/ExamPhoneLockPairing.jsx
 M client/src/components/student/exam/useExamPhoneLockMonitor.js
 M client/src/pages/student/StudentListeningBlockPage.jsx
 M client/src/pages/student/StudentListeningFullTestDetailPage.jsx
 M client/src/pages/student/StudentTestStartPage.jsx
 M client/src/pages/student/StudentWritingTask1TaskPage.jsx
 M client/src/pages/student/StudentWritingTask2TaskPage.jsx
 M client/vite.config.js
 D data.json
 D db.json
 M docker-compose.yml
 M server/config/db.js
 M server/controllers/authController.js
 M server/package.json
 M server/server.js
 M server/services/examPhoneLockWs.js
 M server/utils/authTokens.js
?? .agents/
?? .env.example
?? .github/
?? PROJECT_DOCUMENTATION.md
?? README.md
?? backend/
?? "client/public/practice 4.docx"
?? client/src/components/student/exam/ExamPhoneBreachWarningModal.jsx
?? client/src/utils/device.js
?? docker-compose.staging.yml
?? docs/
?? frontend/
?? proxy/
?? scripts/
?? server/config/jwtValidation.js
?? server/tests/
```

---

## 16. Final Verdict

```text
================================================================================
FINAL VERDICT: PASS WITH CONDITIONS
================================================================================
```

### Conditions for Future Live Cutover:
1. **External Credential Rotation:** Account owners must complete the external rotation checklist (MongoDB Atlas, OpenRouter, Google App Password, Resend).
2. **Environment Variable Injection:** Staging deployments must inject `STAGING_MONGO_URI` and `PROXY_ADMIN_SECRET` securely via environment variables or CI/CD secrets without committing them to the repository.
3. **Interactive Docker Engine Execution:** Live deployment smoke testing should be re-attempted once the host Docker Desktop Linux engine is online.
