# Phase 7.2.8-R — Independent Examination Routing Remediation Audit

**Date:** 2026-11-20  
**Auditor:** Senior Software Architect & Independent Application Security Auditor  
**Project:** IELTS Educational Modular Monolith  
**Scope:** Strictly read-only independent audit of Phase 7.2.8 remediation across `proxy/gateway.js`, `proxy/test/gateway.test.js`, Express route definitions, FastAPI routers, MongoDB persistence collections, and rollback mechanisms.  
**Audit Verdict:** `PASS — EXAMINATION ROUTING REMEDIATION VERIFIED, STRICT PERSISTENCE & ROLLBACK SAFETY ESTABLISHED`

---

## 1. Executive Summary & Verdict

Phase 7.2.8 was initiated to resolve critical vulnerabilities identified in Phase 7.2.7:
1. An unrestricted wildcard `/api/v1/examinations(\/.*)?$` routed all HTTP methods (`POST`, `PUT`, `DELETE`) to FastAPI.
2. Examination routes bypassed the emergency runtime rollback mechanism (`isPilot: false`).
3. Dual-write and split-persistence risks existed because FastAPI examination write endpoints mutate `examination_attempts`, whereas Express writes to `listening_attempts` and `reading_full_test_attempts`.

### Independent Audit Verdict: `PASS`
This read-only audit independently verifies that:
- **Wildcard Eliminated:** The unrestricted wildcard was completely removed. No unapproved examination routes or write operations can reach FastAPI.
- **Three-Tier Defense Implemented:** All examination write requests (`POST`, `PUT`, `PATCH`, `DELETE`) are trapped by a dedicated fail-closed interceptor and routed to Express.
- **Strict Method-and-Path Allowlist:** Only 8 explicitly verified, read-only inspection endpoints are eligible for FastAPI routing under `GET` and `HEAD`.
- **Teacher Route Boundary Isolated:** The `/teacher/*` examination sub-routes are strictly anchored and parameterized; arbitrary or unapproved teacher subpaths cannot reach FastAPI.
- **Rollback Fully Enforced:** Approved examination routes carry `isPilot: true` and honor both `state.pilotWritingTarget` and `state.pilotExaminationsTarget`. Rollback disables every examination route to FastAPI.
- **Endpoint Classification Clarified:** Fallback paths under `/api/v1/examinations/*` have no Express handlers and are classified as **fail-closed unavailable endpoints (HTTP 404)** rather than functional legacy fallbacks.
- **Persistence Ownership Preserved:** Express remains the sole authoritative writer for candidate examination submissions. FastAPI examination write handlers are completely unreachable through the gateway.
- **Zero Test Regressions:** All 44 proxy gateway tests, 9 Express JWT tests, 15 MongoDB config tests, and 13 reverse proxy integration tests passed independently.

---

## 2. Route-by-Route Audit & Matching Evidence

### 2.1 Complete Route-by-Route Ledger under `/api/v1/examinations`

| HTTP Method | Inbound Request Path | Gateway Regex Matcher | Gateway Target | Upstream Handler | Persistence Operation | Audit Classification |
| :--- | :--- | :--- | :---: | :--- | :--- | :--- |
| `GET`/`HEAD` | `/api/v1/examinations/audio/{id}` | `^\/api\/v1\/examinations\/audio\/[^\/]+\/?$` | **FastAPI** (`isPilot: true`) | `stream_examination_audio` | Read-only stream from `listening_audios` | **Operational Pilot Route** |
| `POST` | `/api/v1/examinations/audio/{id}` | Trapped by `isExaminationWriteRoute` | **Express** (`isPilot: false`) | *None* (Express 404) | None (Write rejected) | **Unavailable (Fail-Closed)** |
| `GET`/`HEAD` | `/api/v1/examinations/attempts/active` | `^\/api\/v1\/examinations\/attempts\/active\/?$` | **FastAPI** (`isPilot: true`) | `get_active_attempt` | Read-only lookup on `examination_attempts` | **Operational Pilot Route** |
| `GET`/`HEAD` | `/api/v1/examinations/attempts/{id}` | `^\/api\/v1\/examinations\/attempts\/(?!start(?:\/|$))[^\/]+\/?$` | **FastAPI** (`isPilot: true`) | `get_examination_attempt` | Read-only lookup on `examination_attempts` | **Operational Pilot Route** |
| `GET`/`HEAD` | `/api/v1/examinations/attempts/{id}/result` | `^\/api\/v1\/examinations\/attempts\/[^\/]+\/result\/?$` | **FastAPI** (`isPilot: true`) | `get_attempt_result` | Read-only lookup on `examination_attempts` | **Operational Pilot Route** |
| `POST` | `/api/v1/examinations/attempts/start` | Trapped by `isExaminationWriteRoute` | **Express** (`isPilot: false`) | *None* (Express 404) | None (Write rejected) | **Unavailable (Fail-Closed)** |
| `PUT` | `/api/v1/examinations/attempts/{id}/answers` | Trapped by `isExaminationWriteRoute` | **Express** (`isPilot: false`) | *None* (Express 404) | None (Write rejected) | **Unavailable (Fail-Closed)** |
| `POST` | `/api/v1/examinations/attempts/{id}/submit` | Trapped by `isExaminationWriteRoute` | **Express** (`isPilot: false`) | *None* (Express 404) | None (Write rejected) | **Unavailable (Fail-Closed)** |
| `GET`/`HEAD` | `/api/v1/examinations/students/me/history` | `^\/api\/v1\/examinations\/students\/me\/history\/?$` | **FastAPI** (`isPilot: true`) | `list_student_history` | Read-only lookup on `examination_attempts` | **Operational Pilot Route** |
| `GET`/`HEAD` | `/api/v1/examinations/teacher/classes/{id}/students/{id}/attempts` | `^\/api\/v1\/examinations\/teacher\/classes\/[^\/]+\/students\/[^\/]+\/attempts\/?$` | **FastAPI** (`isPilot: true`) | `get_teacher_class_student_attempts` | Read-only lookup on `examination_attempts` | **Operational Pilot Route** |
| `GET`/`HEAD` | `/api/v1/examinations/teacher/attempts/{id}` | `^\/api\/v1\/examinations\/teacher\/attempts\/[^\/]+\/?$` | **FastAPI** (`isPilot: true`) | `get_teacher_attempt_detail` | Read-only lookup on `examination_attempts` | **Operational Pilot Route** |
| `GET`/`HEAD` | `/api/v1/examinations/teacher/classes/{id}/assignments/{id}/results` | `^\/api\/v1\/examinations\/teacher\/classes\/[^\/]+\/assignments\/[^\/]+\/results\/?$` | **FastAPI** (`isPilot: true`) | `get_teacher_assignment_results` | Read-only aggregation on `examination_attempts` | **Operational Pilot Route** |
| `ALL` | `/api/v1/examinations/sessions` | Trapped by write guard or subpath fallback | **Express** (`isPilot: false`) | *None* (Express 404) | None (Unapproved route) | **Unavailable (Fail-Closed)** |
| `ALL` | `/api/v1/examinations/unknown/*` | Trapped by write guard or subpath fallback | **Express** (`isPilot: false`) | *None* (Express 404) | None (Unapproved route) | **Unavailable (Fail-Closed)** |

---

## 3. Method-and-Path Matching Analysis

### 3.1 Strict Method-Aware Defense in `proxy/gateway.js`
In `proxy/gateway.js` lines 145–185, the routing logic enforces three successive gates:

```javascript
// Gate 1: Fail-closed interceptor for all examination write operations
const isExaminationWriteRoute =
  !isApprovedReadMethod && /^\/api\/v1\/examinations(\/.*)?$/.test(normalized);

if (isExaminationWriteRoute) {
  return { upstreamUrl: state.expressUpstream, serviceName: "express", isPilot: false };
}

// Gate 2: Explicit read-only allowlist
const isApprovedExaminationRoute =
  isApprovedReadMethod && (
    /^\/api\/v1\/examinations\/audio\/[^\/]+\/?$/.test(normalized) ||
    /^\/api\/v1\/examinations\/attempts\/active\/?$/.test(normalized) ||
    /^\/api\/v1\/examinations\/attempts\/(?!start(?:\/|$))[^\/]+\/?$/.test(normalized) ||
    /^\/api\/v1\/examinations\/attempts\/[^\/]+\/result\/?$/.test(normalized) ||
    /^\/api\/v1\/examinations\/students\/me\/history\/?$/.test(normalized) ||
    /^\/api\/v1\/examinations\/teacher\/classes\/[^\/]+\/students\/[^\/]+\/attempts\/?$/.test(normalized) ||
    /^\/api\/v1\/examinations\/teacher\/attempts\/[^\/]+\/?$/.test(normalized) ||
    /^\/api\/v1\/examinations\/teacher\/classes\/[^\/]+\/assignments\/[^\/]+\/results\/?$/.test(normalized)
  );

if (isApprovedExaminationRoute) {
  // Gate 3: Rollback check
  const isExaminationsPilotActive =
    state.pilotWritingTarget === "fastapi" &&
    (state.pilotExaminationsTarget || "fastapi") === "fastapi";

  if (isExaminationsPilotActive) {
    return { upstreamUrl: state.fastapiUpstream, serviceName: "fastapi", isPilot: true };
  }
  return { upstreamUrl: state.expressUpstream, serviceName: "express", isPilot: true };
}

// Gate 4: Catch-all fallback for unapproved/unknown examination subpaths
if (/^\/api\/v1\/examinations(\/.*)?$/.test(normalized)) {
  return { upstreamUrl: state.expressUpstream, serviceName: "express", isPilot: false };
}
```

### 3.2 Audit of `/teacher/*` Sub-Routes
Verification confirms that `/teacher/*` sub-routes **cannot leak arbitrary or unapproved future endpoints**:
1. **Segment Count and Anchoring:**
   - `/teacher/classes/[^/]+/students/[^/]+/attempts/?$`: strictly requires 6 path segments under `/api/v1/examinations`.
   - `/teacher/attempts/[^/]+/?$`: strictly requires 3 path segments under `/api/v1/examinations`.
   - `/teacher/classes/[^/]+/assignments/[^/]+/results/?$`: strictly requires 6 path segments.
2. **Rejection of Unapproved Teacher Endpoints:**
   Any unapproved future teacher subpaths under `/api/v1/examinations/teacher/`:
   - `GET /api/v1/examinations/teacher/overview` $\to$ **Does not match** $\to$ Falls back to Express.
   - `GET /api/v1/examinations/teacher/classes` $\to$ **Does not match** $\to$ Falls back to Express.
   - `GET /api/v1/examinations/teacher/students` $\to$ **Does not match** $\to$ Falls back to Express.
   - `GET /api/v1/examinations/teacher/analytics` $\to$ **Does not match** $\to$ Falls back to Express.
   - `POST /api/v1/examinations/teacher/*` $\to$ Intercepted by Gate 1 (`isExaminationWriteRoute`) $\to$ Falls back to Express.
3. **Legacy Teacher Routes Untouched:**
   Legacy teacher routes outside `/examinations` (e.g. `/api/v1/teacher/classes`) do not match any examination regex and fall through directly to Express fallback (line 193).

### 3.3 Route Ordering: Static vs Parameterized Paths
- **Gateway Matching:**
  The negative lookahead `(?!start(?:\/|$))` on `/api/v1/examinations/attempts/[^\/]+` prevents `start` from ever matching the single-segment parameter matcher.
  `/attempts/active` is explicitly listed and matched.
  Sub-resource `/attempts/:id/result` has 3 segments and cannot match the 2-segment pattern `/attempts/:id`.
- **FastAPI Router Matching:**
  In `backend/app/modules/examinations/presentation/router.py`:
  - Line 102: `@router.get("/attempts/active")` is declared **before** line 120: `@router.get("/attempts/{attempt_id}")`.
  FastAPI route evaluation order ensures that literal `/active` is never captured as an `{attempt_id}` string.

---

## 4. Rollback Truth Table

The gateway configuration supports independent and composite rollback through `state.pilotWritingTarget` and `state.pilotExaminationsTarget`.

| `pilotWritingTarget` | `pilotExaminationsTarget` | Writing Catalog (`GET`/`HEAD`) | Approved Examination Route (`GET`/`HEAD`) | Unapproved Route / Any Write Method |
| :---: | :---: | :---: | :---: | :---: |
| `"fastapi"` | `"fastapi"` | **FastAPI** (`isPilot: true`) | **FastAPI** (`isPilot: true`) | **Express** (`isPilot: false`) |
| `"fastapi"` | `"express"` | **FastAPI** (`isPilot: true`) | **Express** (`isPilot: true`) | **Express** (`isPilot: false`) |
| `"express"` | `"fastapi"` | **Express** (`isPilot: true`) | **Express** (`isPilot: true`) | **Express** (`isPilot: false`) |
| `"express"` | `"express"` | **Express** (`isPilot: true`) | **Express** (`isPilot: true`) | **Express** (`isPilot: false`) |

### Rollback Properties Verified:
1. **Global Emergency Rollback:** Setting `pilotWritingTarget: "express"` via `POST /proxy/config` immediately disables both Writing catalog and all Examination routes to FastAPI.
2. **Selective Examination Rollback:** Operators can independently revert examination routes by setting `pilotExaminationsTarget: "express"` without impacting Writing catalog traffic.
3. **Fail-Closed Write Immunity:** In all configurations, write operations on examination paths unconditionally route to Express with `isPilot: false`.

---

## 5. Persistence Ownership & Endpoint Classification

### 5.1 MongoDB Persistence Tracing
A complete trace from HTTP entry points to MongoDB collections confirms:

```mermaid
flowchart TD
    Client["Client Traffic"]

    subgraph Gateway["Reverse Proxy Gateway (Port 8080)"]
        G_Read["Approved Read Allowlist (GET)"]
        G_Write["All Write Methods (POST, PUT)"]
        G_Legacy["Legacy Routes (/listening-*, /reading/*)"]
    end

    subgraph ExpressBackend["Express Backend (Port 5000)"]
        Exp_Write["submitListeningTestAttempt / submitFullReadingTestAttempt"]
        Exp_404["Express Router: /api/v1/examinations/* (NO HANDLER -> 404)"]
    end

    subgraph FastApiBackend["FastAPI Backend (Port 8000)"]
        Fast_Read["stream_audio_response / get_active_attempt"]
        Fast_Write["start_examination_attempt / save_answers (UNREACHABLE)"]
    end

    subgraph MongoDbCollections["MongoDB Collections"]
        Col_Audios[("listening_audios (Shared Read-Only)")]
        Col_LegacyAttempts[("listening_attempts & reading_full_test_attempts (Express Sole Authority)")]
        Col_FastApiAttempts[("examination_attempts (FastAPI Isolated)")]
    end

    Client --> Gateway
    Gateway -->|Approved Read| G_Read --> Fast_Read --> Col_Audios
    Gateway -->|Write to /examinations/*| G_Write --> Exp_404
    Gateway -->|Legacy Test Submissions| G_Legacy --> Exp_Write --> Col_LegacyAttempts
```

### 5.2 Operational vs Unavailable Endpoint Classification

| Path & Method | Status in Gateway | Status on Upstream | Operational Classification |
| :--- | :---: | :---: | :--- |
| `GET /api/v1/examinations/audio/:id` | Forwarded to FastAPI | FastAPI handles from `listening_audios` | **Operational Pilot Route** |
| `GET /api/v1/examinations/attempts/active` | Forwarded to FastAPI | FastAPI handles from `examination_attempts` | **Operational Pilot Route** |
| `GET /api/v1/examinations/attempts/:id/result` | Forwarded to FastAPI | FastAPI handles from `examination_attempts` | **Operational Pilot Route** |
| `POST /api/v1/examinations/attempts/start` | Forwarded to Express | Express has no handler (404) | **Unavailable (Fail-Closed)** |
| `PUT /api/v1/examinations/attempts/:id/answers`| Forwarded to Express | Express has no handler (404) | **Unavailable (Fail-Closed)** |
| `POST /api/v1/examinations/attempts/:id/submit`| Forwarded to Express | Express has no handler (404) | **Unavailable (Fail-Closed)** |
| `POST /api/v1/examinations/sessions` | Forwarded to Express | Express has no handler (404) | **Unavailable (Fail-Closed)** |
| `POST /api/v1/listening-tests/:id/submit` | Forwarded to Express | Express handles; writes `listening_attempts` | **Operational Legacy Route** |
| `POST /api/v1/reading/full-tests/:id/submit` | Forwarded to Express | Express handles; writes `reading_full_test_attempts` | **Operational Legacy Route** |

> [!IMPORTANT]
> **Key Architectural Finding:** Fallback paths under `/api/v1/examinations/*` are **NOT functional legacy fallbacks** because Express has zero route handlers for `/api/v1/examinations/*`. They are **fail-closed unavailable endpoints** that return HTTP 404. This behavior is architecturally correct: it prevents unapproved examination attempts from being created in FastAPI while ensuring Express remains the sole authoritative writer for candidate submissions through existing legacy paths.

---

## 6. Review of `/api/v1/system/info`

- **Matching Logic:** Line 188 of `proxy/gateway.js` independently matches `^\/api\/v1\/system\/info\/?$` after the examination block.
- **Method Restriction:** Strictly restricted to `isApprovedReadMethod` (`GET`, `HEAD`). Non-GET methods fall through to line 193 (Express fallback).
- **Isolation Confirmed:** It has zero coupling with examination regexes, zero collection dependencies, and zero impact on candidate testing flows.
- **Coverage Separation:** Properly excluded from examination metrics and legacy migration progress calculations.

---

## 7. Independent Automated Test Results

All test suites were independently executed during this audit. Zero test failures were observed.

### 7.1 Proxy Gateway Test Suite (`proxy/test/gateway.test.js`)
- **Command:** `node --test proxy/test/gateway.test.js`
- **Result:** **44 passed**, 0 failed, 0 cancelled (Duration: 716ms total, 406ms suite)
- **Key Verification Tests Confirmed:**
  - `✔ 27. Examination Safety: Unapproved write POST /examinations/sessions falls back to Express` (2.4ms)
  - `✔ 27b. Examination Allowlist: Approved GET /examinations/audio/:id routes to FastAPI` (3.8ms)
  - `✔ 27c. Examination Allowlist: Approved GET /examinations/attempts/active routes to FastAPI` (3.2ms)
  - `✔ 27d. Examination Allowlist: Approved GET /examinations/attempts/:id/result routes to FastAPI` (7.4ms)
  - `✔ 27e. Examination Method Guard: Unapproved write POST on approved audio path falls back to Express` (5.9ms)
  - `✔ 27f. Examination Persistence Protection: POST /examinations/attempts/start strictly falls back to Express` (4.4ms)
  - `✔ 27g. Examination Persistence Protection: PUT /examinations/attempts/:id/answers strictly falls back to Express` (5.8ms)
  - `✔ 27h. Examination Persistence Protection: POST /examinations/attempts/:id/submit strictly falls back to Express` (6.2ms)
  - `✔ 27i. Examination Route Isolation: Unknown subpath GET /examinations/unknown/path falls back to Express` (6.7ms)
  - `✔ 27j. Examination Route Isolation: Unrelated path /examinations-fake falls back to Express` (4.2ms)
  - `✔ 27k. Examination Rollback Guard: Dynamic rollback disables examination routes to FastAPI` (10.6ms)
  - `✔ 27l. Examination General Rollback Guard: Setting pilotWritingTarget to express disables examination routes` (7.8ms)
  - `✔ 28. System Info: GET /system/info routes to FastAPI; POST falls back to Express` (3.4ms)

### 7.2 Express JWT Configuration Suite (`server/tests/jwtValidation.test.js`)
- **Command:** `node --test server/tests/jwtValidation.test.js`
- **Result:** **9 passed**, 0 failed (Duration: 242ms total, 12ms suite)

### 7.3 FastAPI MongoDB Configuration Suite (`backend/tests/test_mongodb_config.py`)
- **Command:** `pytest backend/tests/test_mongodb_config.py -q`
- **Result:** **15 passed**, 1 warning in 0.14s

### 7.4 Reverse Proxy Integration Suite (`backend/tests/test_reverse_proxy_routing.py`)
- **Command:** `pytest backend/tests/test_reverse_proxy_routing.py -q`
- **Result:** **13 passed**, 5 warnings in 34.57s

---

## 8. Git Diff & Working Tree State Inspection

### 8.1 Inspection of Modified Files
- `proxy/gateway.js`: Method-aware examination allowlist, write interceptor, rollback controls, and status reporting.
- `proxy/test/gateway.test.js`: Expanded test suite (from 33 to 44 tests) covering all negative, method, and rollback cases.
- `docs/architecture/LEGACY_MIGRATION_MATRIX.md`: Corrected verify-otp classification (67 verified, 2 unverified) and partitioned coverage metrics.
- `docs/architecture/PHASE_7_2_ROUTING_CONTRACT.md`: Updated examination row to reflect method-aware allowlist.
- `docs/architecture/PHASE_7_2_8_EXAMINATION_ROUTING_SAFETY_REMEDIATION.md`: Phase 7.2.8 remediation report.

### 8.2 Audit of Python Formatting Check
A review of the command history confirmed that `ruff format --check app/ tests/` was executed as a read-only validation check (`--check`). It reported "152 files already formatted" and produced **zero file modifications** across the 152 backend Python files. No unexpected or unrelated code modifications occurred.

### 8.3 Working Tree Status
All pre-existing user modifications in `client/` and `server/` remain intact and undisturbed.

---

## 9. Remaining Architectural Risks Prior to Phase 7.3

1. **Docker Environment Blocked:** Live multi-container deployment verification remains blocked until a functioning Docker daemon environment is available.
2. **Historical Git Credentials:** The documented 5-step `git-filter-repo` history scrubbing sequence remains pending administrative execution.
3. **Module Boundary Decoupling:** 16 private cross-module imports in `assignments` and `enrollment` (importing `classrooms` internals) must be refactored to use `classrooms.public` before expanding pilot scope.
4. **42 Unmigrated Super-Admin Endpoints:** Administrative functionality remains on legacy Express using insecure URL password parameters.
