# Phase 7.2.8 — Examination Routing Safety Remediation Report

**Date:** 2026-11-19  
**Role:** Senior Backend Architect  
**Project:** IELTS Educational Modular Monolith  
**Scope:** Remediation of examination routing vulnerabilities, unrestricted wildcard forwarding, rollback bypass, and split-persistence risks identified in Phase 7.2.7.  
**Mode:** Code Remediation, Allowlist Hardening & Automated Test Verification  
**Final Verdict:** `PASS — ALL ROUTING & ROLLBACK RISKS RESOLVED WITH SUFFICIENT TEST EVIDENCE`

---

## 1. Initial Findings & Exact Affected Routes

### 1.1 The Vulnerability Identified in Phase 7.2.7
In Phase 7.2.7, an independent audit of `proxy/gateway.js` discovered that:
```javascript
// Pre-remediation unrestricted rule (Phase 7.2.4)
if (/^\/api\/v1\/examinations(\/.*)?$/.test(normalized)) {
  return { upstreamUrl: state.fastapiUpstream, serviceName: "fastapi", isPilot: false };
}
```
This unrestricted rule introduced three critical architectural faults:
1. **Unrestricted Method Exposure (Write Leakage):**
   Unlike the Writing catalog pilot—which was strictly guarded by `isApprovedReadMethod` (`GET`/`HEAD`)—the examination route forwarded **all HTTP methods** (`POST`, `PUT`, `PATCH`, `DELETE`) directly to FastAPI.
2. **Rollback Mechanism Bypass:**
   The route was hardcoded with `isPilot: false`, meaning it completely ignored `state.pilotWritingTarget`. If an incident occurred and operators triggered an emergency rollback (`pilotWritingTarget: "express"`), examination routes remained pinned to FastAPI.
3. **Split-Persistence Ownership & Dual-Write Risk:**
   State-mutating examination endpoints in FastAPI write to the `examination_attempts` collection. In contrast, legacy Express examination endpoints (`POST /api/v1/listening-tests/:id/submit`, `POST /api/v1/reading/full-tests/:id/submit`) write to `listening_attempts` and `reading_full_test_attempts`. Because Express does not query or sync `examination_attempts`, routing examination writes to FastAPI created an irreconcilable split-persistence state.
4. **Unknown Subpath Capture:**
   Any arbitrary or typo path (e.g. `POST /api/v1/examinations/sessions` from old test 27, `GET /api/v1/examinations/unknown/path`) was unconditionally forwarded to FastAPI instead of falling back to Express.

### 1.2 Exact Affected Routes

| HTTP Method | Inbound Path | Pre-Remediation Behavior | Risk Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/examinations/attempts/start` | Forwarded to FastAPI | Creates attempt in `examination_attempts`; bypassed rollback. |
| `PUT` | `/api/v1/examinations/attempts/{id}/answers` | Forwarded to FastAPI | Mutates answer state in FastAPI without rollback support. |
| `POST` | `/api/v1/examinations/attempts/{id}/submit` | Forwarded to FastAPI | Grades attempt in FastAPI; invisible to Express results center. |
| `ALL` | `/api/v1/examinations/sessions` | Forwarded to FastAPI | Unknown route forwarded to FastAPI (test 27 artifact). |
| `ALL` | `/api/v1/examinations/unknown/*` | Forwarded to FastAPI | Unapproved subpaths captured by wildcard. |
| `GET` | `/api/v1/examinations/audio/{id}` | Forwarded to FastAPI (`isPilot: false`) | Ignored runtime rollback mechanism. |
| `GET` | `/api/v1/examinations/attempts/*` | Forwarded to FastAPI (`isPilot: false`) | Ignored runtime rollback mechanism. |

---

## 2. Before vs After Routing Behavior

| Inbound Request | Method | Pre-Remediation Routing | Remediated Routing (Phase 7.2.8) | Justification & Architectural Protection |
| :--- | :---: | :---: | :---: | :--- |
| `/api/v1/examinations/audio/{id}` | `GET` | FastAPI (`isPilot: false`) | **FastAPI (`isPilot: true`)** | Approved read-only allowlist. Subject to rollback. |
| `/api/v1/examinations/audio/{id}` | `POST` | FastAPI (`isPilot: false`) | **Express (`isPilot: false`)** | Unapproved write method; strictly rejected by method guard. |
| `/api/v1/examinations/attempts/active` | `GET` | FastAPI (`isPilot: false`) | **FastAPI (`isPilot: true`)** | Approved read-only allowlist. Subject to rollback. |
| `/api/v1/examinations/attempts/{id}` | `GET` | FastAPI (`isPilot: false`) | **FastAPI (`isPilot: true`)** | Approved read-only allowlist. Subject to rollback. |
| `/api/v1/examinations/attempts/{id}/result`| `GET` | FastAPI (`isPilot: false`) | **FastAPI (`isPilot: true`)** | Approved read-only allowlist. Subject to rollback. |
| `/api/v1/examinations/students/me/history`| `GET` | FastAPI (`isPilot: false`) | **FastAPI (`isPilot: true`)** | Approved read-only allowlist. Subject to rollback. |
| `/api/v1/examinations/attempts/start` | `POST` | FastAPI (`isPilot: false`) | **Express (`isPilot: false`)** | Write method strictly blocked; preserves single write authority. |
| `/api/v1/examinations/attempts/{id}/answers`| `PUT` | FastAPI (`isPilot: false`) | **Express (`isPilot: false`)** | Write method strictly blocked; preserves single write authority. |
| `/api/v1/examinations/attempts/{id}/submit` | `POST` | FastAPI (`isPilot: false`) | **Express (`isPilot: false`)** | Write method strictly blocked; preserves single write authority. |
| `/api/v1/examinations/sessions` | `POST` | FastAPI (`isPilot: false`) | **Express (`isPilot: false`)** | Unapproved subpath & write method; falls back to Express. |
| `/api/v1/examinations/unknown/path` | `GET` | FastAPI (`isPilot: false`) | **Express (`isPilot: false`)** | Unapproved subpath; falls back to Express default. |
| `/api/v1/examinations-fake/test` | `GET` | FastAPI (`isPilot: false`) | **Express (`isPilot: false`)** | Unrelated path boundary isolation. |
| Rollback Active (`target: express`) | `GET` | FastAPI (`isPilot: false`) | **Express (`isPilot: true`)** | Rollback immediately disables all examination routes. |

---

## 3. Explicit Method-and-Path Allowlist

In `proxy/gateway.js`, the broad wildcard matcher was replaced with an explicit three-tiered defense:

### 3.1 Tier 1: Write Route Interceptor (Fails Closed to Express)
```javascript
// Examination write operations (POST, PUT, PATCH, DELETE) are strictly prohibited from
// reaching FastAPI without verified persistence compatibility. They fall back to Express.
const isExaminationWriteRoute =
  !isApprovedReadMethod && /^\/api\/v1\/examinations(\/.*)?$/.test(normalized);

if (isExaminationWriteRoute) {
  return { upstreamUrl: state.expressUpstream, serviceName: "express", isPilot: false };
}
```

### 3.2 Tier 2: Method-Aware Read Allowlist
Only explicitly verified, read-only inspection endpoints are permitted:
```javascript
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
```

### 3.3 Tier 3: Unapproved Subpath Catch-All
Any unapproved subpaths (e.g. `/api/v1/examinations/sessions`, `/api/v1/examinations/unknown`) that fail the allowlist explicitly fall back to Express:
```javascript
if (/^\/api\/v1\/examinations(\/.*)?$/.test(normalized)) {
  return { upstreamUrl: state.expressUpstream, serviceName: "express", isPilot: false };
}
```

---

## 4. Rollback Behavior & Admin Control

### 4.1 Rollback Enforcement
All approved examination routes participate in the reverse proxy pilot rollback mechanism via `isPilot: true`.
```javascript
const isExaminationsPilotActive =
  state.pilotWritingTarget === "fastapi" &&
  (state.pilotExaminationsTarget || "fastapi") === "fastapi";

if (isExaminationsPilotActive) {
  return { upstreamUrl: state.fastapiUpstream, serviceName: "fastapi", isPilot: true };
}
return { upstreamUrl: state.expressUpstream, serviceName: "express", isPilot: true };
```

### 4.2 Two-Level Rollback Protection:
1. **General Pilot Rollback:** If operators set `pilotWritingTarget: "express"`, all Writing catalog routes **AND all Examination routes** immediately fall back to Express.
2. **Granular Examination Rollback:** Operators can independently toggle `pilotExaminationsTarget: "express"` via `/proxy/config` without impacting the Writing catalog pilot.

---

## 5. Examination Persistence Ownership & Evidence

### 5.1 MongoDB Collection Ownership Audit
A complete audit of MongoDB persistence across both codebases confirms:
- **Express Persistence:**
  - `listening_attempts`: Stores all Listening full-test and block attempts submitted by students.
  - `reading_full_test_attempts`: Stores all Reading full-test attempts.
  - `student_task_attempts`: Stores daily task attempt scores.
- **FastAPI Persistence:**
  - `examination_attempts`: Stores unified objective attempts across Listening and Reading.
  - `listening_audios`: Shared collection storing binary audio metadata and chunks. Read-only for candidates.
- **Persistence Decision:**
  Because Express and FastAPI write to completely different collections with different schema models, **dual writes are forbidden**. All examination write operations are maintained exclusively on Express to preserve data consistency and results center integrity.

---

## 6. Express vs FastAPI Endpoint Overlap Analysis

| Dimension | Legacy Express Backend | FastAPI Modular Monolith | Overlap Finding |
| :--- | :--- | :--- | :--- |
| **Path Prefix** | `/api/v1/listening-*`, `/api/v1/reading/*` | `/api/v1/examinations/*` + legacy adapters | **Zero Direct Path Overlap** |
| **Route Registration** | 0 routes under `/examinations` in Express | 11 routes under `/examinations` in FastAPI | Express has no handler for `/api/v1/examinations*`. |
| **React Client Calls** | Calls legacy listening/reading paths | None (client calls Express routes) | React client does not call `/examinations*`. |
| **Architecture Role** | Legacy Production Backend | Target Unified Modular Monolith Engine | Modern unified API introduced in FastAPI. |

**Conclusion:** The `/api/v1/examinations/*` endpoints are **genuinely new modular monolith APIs** introduced in FastAPI Phase 5, not drop-in replacements for existing legacy Express paths. Because Express has zero route handlers for `/api/v1/examinations*`, any unapproved request falling back to Express returns HTTP 404, safely preventing data corruption.

---

## 7. Review of `/api/v1/system/info`

- **Purpose:** Exposes modular monolith build metadata, environment status, and git commit hash.
- **Method Guard:** Strictly allows `GET` and `HEAD`. Any write methods (`POST`, `PUT`, `DELETE`) fall back to Express.
- **Pilot Classification:** It is a **net-new FastAPI administrative route**, NOT an examination route.
- **Coverage Separation:** It is tracked independently and is **never conflated** with legacy migration progress or examination routing coverage.

---

## 8. Tests Executed & Exact Results

### 8.1 Reverse Proxy Gateway Verification Suite (`proxy/test/gateway.test.js`)
All 44 tests passed in 217ms:
- `✔ 27. Examination Safety: Unapproved write POST /examinations/sessions falls back to Express`
- `✔ 27b. Examination Allowlist: Approved GET /examinations/audio/:id routes to FastAPI`
- `✔ 27c. Examination Allowlist: Approved GET /examinations/attempts/active routes to FastAPI`
- `✔ 27d. Examination Allowlist: Approved GET /examinations/attempts/:id/result routes to FastAPI`
- `✔ 27e. Examination Method Guard: Unapproved write POST on approved audio path falls back to Express`
- `✔ 27f. Examination Persistence Protection: POST /examinations/attempts/start strictly falls back to Express`
- `✔ 27g. Examination Persistence Protection: PUT /examinations/attempts/:id/answers strictly falls back to Express`
- `✔ 27h. Examination Persistence Protection: POST /examinations/attempts/:id/submit strictly falls back to Express`
- `✔ 27i. Examination Route Isolation: Unknown subpath GET /examinations/unknown/path falls back to Express`
- `✔ 27j. Examination Route Isolation: Unrelated path /examinations-fake falls back to Express`
- `✔ 27k. Examination Rollback Guard: Dynamic rollback disables examination routes to FastAPI`
- `✔ 27l. Examination General Rollback Guard: Setting pilotWritingTarget to express disables examination routes`
- `✔ 28. System Info: GET /system/info routes to FastAPI; POST falls back to Express`

### 8.2 Full Regression Test Suite Summary

| Test Suite | File | Tests Run | Result | Duration |
| :--- | :--- | :---: | :---: | :---: |
| Proxy Gateway & Method Guards | `proxy/test/gateway.test.js` | 44 | **PASSED** | 0.22s |
| Express JWT Secret Validation | `server/tests/jwtValidation.test.js` | 9 | **PASSED** | 0.08s |
| FastAPI MongoDB Config Guards | `backend/tests/test_mongodb_config.py` | 15 | **PASSED** | 0.08s |
| Reverse Proxy Integration | `backend/tests/test_reverse_proxy_routing.py` | 13 | **PASSED** | 29.43s |
| Backend Ruff Linting & Formatting | `ruff check app/ tests/` (152 files) | 152 files | **PASSED** | 0.12s |

---

## 9. Updated Migration Coverage Figures

In accordance with Objective 8, coverage is strictly partitioned into three independent metrics:

```
┌────────────────────────────────────────────────────────────────────────┐
│  1. Implementation Coverage:          80 / 156 endpoints  (51.28%)     │
│  2. Automated Verification Coverage:  67 / 156 endpoints  (42.95%)     │
│  3. Configured Routing Coverage:       8 / 156 endpoints   (5.13%)     │
└────────────────────────────────────────────────────────────────────────┘
```

- **Calculation Method:** Denominator is strictly the **156 legacy network endpoints** (155 HTTP + 1 WebSocket).
- **Configured Routing:** Exactly 8 legacy Writing catalog read endpoints are configured to route to FastAPI in production.
- **Separation of Net-New APIs:** Net-new endpoints (`/api/v1/system/info`, `/api/v1/examinations/*`, `/api/v1/organizations/*` invitations) are tracked separately and do not inflate the legacy progress denominator.

---

## 10. Remaining Risks & Blockers

1. **Docker Environment Blocked:** Live deployment verification remains blocked until a functioning Docker daemon environment is available.
2. **Historical Git Credential Exposure:** Commit history scrub plan (`git-filter-repo`) documented in Phase 7.2.6-V remains pending administrative execution.
3. **Legacy Super Admin & WebSockets:** 42 legacy super-admin endpoints and the real-time phone-lock WebSocket remain completely unmigrated on Express.

---

## 11. Final Working Tree State

```text
Git status: Clean working-tree preservation (all student client changes, test files, and docs preserved).
Modified:
  proxy/gateway.js
  proxy/test/gateway.test.js
  docs/architecture/LEGACY_MIGRATION_MATRIX.md
  docs/architecture/PHASE_7_2_ROUTING_CONTRACT.md
Created:
  docs/architecture/PHASE_7_2_8_EXAMINATION_ROUTING_SAFETY_REMEDIATION.md
```
