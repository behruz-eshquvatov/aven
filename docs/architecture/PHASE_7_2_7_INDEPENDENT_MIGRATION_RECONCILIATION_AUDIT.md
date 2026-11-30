# Phase 7.2.7 — Independent Legacy Migration Reconciliation Audit

**Date:** 2026-11-19  
**Auditor:** Senior Software Architect (Independent Audit)  
**Project:** IELTS Educational Modular Monolith  
**Scope:** Complete line-by-line reconciliation of all 156 legacy Express.js endpoints against FastAPI implementation, test suites, database collection ownership, and Node.js gateway routing rules.  
**Mode:** Strictly Read-Only Independent Architectural Verification  
**Audit Verdict:** `PASS WITH CONDITIONS — RECONCILIATION COMPLETE, BOUNDED AUDIT DISCOVERIES & UNDOCUMENTED EXPANSIONS IDENTIFIED`

---

## 1. Executive Summary & Audit Verdict

This independent architectural audit performs a rigorous, evidence-based reconciliation of the Strangler-Fig migration from the legacy Express.js backend to the FastAPI Modular Monolith.

### Key Audit Findings:
1. **Reconciliation Denominator Reconciled:** The legacy codebase contains exactly **156 network endpoints** (155 HTTP endpoints + 1 WebSocket endpoint).
   - **67 endpoints (42.95%)** are **VERIFIED_MIGRATED** (backed by passing automated tests).
   - **2 endpoints (1.28%)** are **IMPLEMENTED_UNVERIFIED** (FastAPI route exists, but zero direct automated test calls).
   - **11 endpoints (7.05%)** are **PARTIALLY_MIGRATED** (core functionality exists or is superseded by a unified route, but specific legacy sub-paths or aliases are missing).
   - **74 endpoints (47.44%)** are **NOT_MIGRATED** (42 Super Admin endpoints, teacher directory/progress reports, student results center, and the real-time phone-lock WebSocket).
   - **2 endpoints (1.28%)** are **INTENTIONALLY_RETIRED** (insecure test seeder `POST /students/:id/seed` and database seeder `POST /writing-task2-opinion/initialize`).
2. **Production Routing Reality Check:** Despite **80/156 endpoints (51.28%)** being implemented in FastAPI code, **only 8 legacy endpoints (5.13%)** are actively routed to FastAPI in production. All other 147 legacy endpoints fall back to Express (plus 1 health check synthesized by the proxy).
3. **Undocumented Scope Expansion (`ALL /api/v1/examinations*`):**
   The Phase 7.2 pilot specification (`PHASE_7_2_MIGRATION_PILOT.md`) strictly limited the pilot to *read-only Writing catalog routes*. However, `proxy/gateway.js` routes `ALL /api/v1/examinations*` to FastAPI for **all HTTP methods** (`GET`, `POST`, `PUT`, `DELETE`) with `isPilot: false`. This allows state-mutating requests to hit FastAPI, bypassing the runtime rollback switch (`pilotWritingTarget`).
4. **Architectural Boundary Violations:**
   A static code audit identified **16 private cross-module imports** in `backend/app/modules/assignments/` and `enrollment/` importing directly from `classrooms` internal repositories (`PyMongoClassroomRepository`), use cases, and exceptions instead of using `public.py`. Furthermore, the `users`, `studentprofiles`, `class_memberships`, and `class_join_requests` MongoDB collections are directly accessed across multiple modules.
5. **Documentation Discrepancy Corrected:**
   `POST /api/v1/auth/register/verify-otp` was misclassified as unverified in `LEGACY_MIGRATION_MATRIX.md`. Audit verification confirmed it is covered by 8+ rigorous automated tests in `backend/tests/test_auth_interoperability.py`.

### Final Verdict: `PASS WITH CONDITIONS`
The core pilot boundary for Writing catalog routes is secure and method-guarded. However, progression to subsequent phases requires resolving the undocumented examination write routing, correcting architectural import violations, and establishing a plan for the 74 unmigrated endpoints.

---

## 2. Reconciled Inventory of all 156 Legacy Endpoints

### 2.1 Reconciled Summary Totals

| Classification | HTTP Endpoints | WebSocket Endpoints | Total Network Endpoints | Percentage of Legacy Scope |
| :--- | :---: | :---: | :---: | :---: |
| **VERIFIED_MIGRATED** | 67 | 0 | **67** | **42.95%** |
| **IMPLEMENTED_UNVERIFIED** | 2 | 0 | **2** | **1.28%** |
| **PARTIALLY_MIGRATED** | 11 | 0 | **11** | **7.05%** |
| **NOT_MIGRATED** | 73 | 1 | **74** | **47.44%** |
| **INTENTIONALLY_RETIRED** | 2 | 0 | **2** | **1.28%** |
| **RECONCILED TOTAL** | **155** | **1** | **156** | **100.00%** |

*Note: In addition to the 156 legacy endpoints, FastAPI implements **18 net-new endpoints** (tenancy invitations, member RBAC, teacher assignment cohort aggregations, writing review overrides, and worker retries) that did not exist in the legacy Express codebase.*

---

### 2.2 Category 1: Authentication & Identity (`/api/v1/auth`) — 11 Endpoints

| Method | Legacy Route | FastAPI Equivalent | Module | Status | Gateway Destination | Persistence Owner | Audit Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/check-email` | `POST /api/v1/auth/check-email` | `identity` | **VERIFIED_MIGRATED** | Express | MongoDB `users` | Tested in `test_auth_endpoints.py`. |
| `POST` | `/api/v1/auth/register` | `POST /api/v1/auth/register` | `identity` | **VERIFIED_MIGRATED** | Express | MongoDB `users`, `studentprofiles` | Tested in `test_auth_endpoints.py`. |
| `POST` | `/api/v1/auth/register/start` | `POST /api/v1/auth/register/start` | `identity` | **IMPLEMENTED_UNVERIFIED** | Express | MongoDB `emailotps` | Implemented via `StartRegisterUseCase`; zero tests invoke this endpoint directly. |
| `POST` | `/api/v1/auth/register/verify-otp` | `POST /api/v1/auth/register/verify-otp` | `identity` | **VERIFIED_MIGRATED** | Express | MongoDB `users`, `emailotps` | **Audit Discovery:** Tested by 8 scenarios in `test_auth_interoperability.py`. |
| `POST` | `/api/v1/auth/login` | `POST /api/v1/auth/login` | `identity` | **VERIFIED_MIGRATED** | Express | MongoDB `users`, `refresh_sessions` | Tested in `test_auth_endpoints.py`. Bcrypt to Argon2id auto-upgrade. |
| `POST` | `/api/v1/auth/refresh` | `POST /api/v1/auth/refresh` | `identity` | **VERIFIED_MIGRATED** | Express | MongoDB `refresh_sessions` | Tested in `test_auth_concurrency.py`. SHA-256 token rotation. |
| `POST` | `/api/v1/auth/logout` | `POST /api/v1/auth/logout` | `identity` | **VERIFIED_MIGRATED** | Express | MongoDB `refresh_sessions` | Tested in `test_auth_endpoints.py` & `test_auth_concurrency.py`. |
| `POST` | `/api/v1/auth/forgot-password` | `POST /api/v1/auth/forgot-password` | `identity` | **IMPLEMENTED_UNVERIFIED** | Express | MongoDB `emailotps` | Implemented via `RequestPasswordResetUseCase`; zero tests invoke this endpoint directly. |
| `POST` | `/api/v1/auth/reset-password/verify` | `POST /api/v1/auth/reset-password/verify` | `identity` | **VERIFIED_MIGRATED** | Express | MongoDB `emailotps` | Tested in `test_auth_endpoints.py`. |
| `POST` | `/api/v1/auth/reset-password` | `POST /api/v1/auth/reset-password` | `identity` | **VERIFIED_MIGRATED** | Express | MongoDB `users`, `refresh_sessions` | Tested in `test_auth_endpoints.py`. Revokes sessions on reset. |
| `GET` | `/api/v1/auth/me` | `GET /api/v1/auth/me` | `identity` | **VERIFIED_MIGRATED** | Express | MongoDB `users` | Tested in `test_auth_endpoints.py` & `test_auth_interoperability.py`. |

---

### 2.3 Category 2: System & Core Infrastructure — 3 Endpoints

| Method | Legacy Route | FastAPI Equivalent | Module | Status | Gateway Destination | Persistence Owner | Audit Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/` | `GET /` | `system` (root) | **VERIFIED_MIGRATED** | Express (Fallback) | None | Tested in `test_foundation.py`. Returns API info & docs links. |
| `GET` | `/api/v1/` | `GET /api/v1/system/info` | `system` | **PARTIALLY_MIGRATED** | Express (Fallback) | None | Superseded by `/api/v1/system/info`; exact `/api/v1/` route is not mounted in FastAPI. |
| `GET` | `/api/v1/system/health` | `GET /api/v1/system/health` | `system` | **VERIFIED_MIGRATED** | Reverse Proxy | MongoDB / Redis Ping | Intercepted by proxy; pings upstream Express and FastAPI health endpoints. |

---

### 2.4 Category 3: Organizations & Tenancy — 1 Endpoint

| Method | Legacy Route | FastAPI Equivalent | Module | Status | Gateway Destination | Persistence Owner | Audit Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/organizations/search` | `GET /api/v1/organizations/search` | `organizations` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `organizations` | Tested in `test_organization_endpoints.py`. Prefix search with `limit=20`. |

*(Note: 10 net-new organization endpoints for invitations and memberships exist in FastAPI and are tracked in Section 2.15)*.

---

### 2.5 Category 4: Teacher Classrooms & Educational Management (`/api/v1/teacher/classes`) — 16 Endpoints

| Method | Legacy Route | FastAPI Equivalent | Module | Status | Gateway Destination | Persistence Owner | Audit Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/teacher/classes` | `GET /api/v1/teacher/classes` | `classrooms` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `classes` | Tested in `test_educational_management.py`. |
| `POST` | `/api/v1/teacher/classes` | `POST /api/v1/teacher/classes` | `classrooms` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `classes` | Tested in `test_educational_management.py`. |
| `GET` | `/api/v1/teacher/classes/:classId` | `GET /api/v1/teacher/classes/{class_id}` | `classrooms` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `classes` | Tested in `test_educational_management.py`. |
| `PUT` | `/api/v1/teacher/classes/:classId` | `PUT /api/v1/teacher/classes/{class_id}` | `classrooms` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `classes` | Tested in `test_educational_management.py`. |
| `DELETE` | `/api/v1/teacher/classes/:classId` | `DELETE /api/v1/teacher/classes/{class_id}` | `classrooms` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `classes` | Tested in `test_educational_management.py`. Soft-archives cohort. |
| `GET` | `/api/v1/teacher/classes/:classId/overview` | `GET /api/v1/teacher/classes/{class_id}/overview` | `classrooms` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `classes`, `class_memberships` | Tested in `test_educational_management.py`. |
| `GET` | `/api/v1/teacher/classes/:classId/homework-units` | `GET /api/v1/teacher/classes/{class_id}/homework-units` | `assignments` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `daily_task_units` | Tested in `test_educational_management.py`. |
| `GET` | `/api/v1/teacher/classes/:classId/units/:unitId/homework` | *None* | `assignments` | **PARTIALLY_MIGRATED** | Express (Fallback) | MongoDB `daily_task_units` | Covered by homework-units; sub-unit route alias is missing. |
| `GET` | `/api/v1/teacher/classes/:classId/students` | `GET /api/v1/teacher/classes/{class_id}/students` | `enrollment` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `class_memberships` | Tested in `test_educational_management.py`. |
| `GET` | `/api/v1/teacher/classes/:classId/students/search` | *None* | `enrollment` | **NOT_MIGRATED** | Express (Fallback) | MongoDB `users` | Unmigrated search query `?q=...`. |
| `POST` | `/api/v1/teacher/classes/:classId/students/invite` | `POST /api/v1/teacher/classes/{class_id}/students/invite` | `enrollment` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `class_join_requests` | Tested in `test_educational_management.py`. |
| `POST` | `/api/v1/teacher/classes/:classId/invite` | `POST /api/v1/teacher/classes/{class_id}/invite` | `enrollment` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `class_join_requests` | Tested in `test_educational_management.py` (legacy alias). |
| `DELETE` | `/api/v1/teacher/classes/:classId/students/:studentId` | `DELETE /api/v1/teacher/classes/{class_id}/students/{student_id}` | `enrollment` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `class_memberships` | Tested in `test_educational_management.py`. |
| `POST` | `/api/v1/teacher/classes/:classId/message` | *None* | `notifications` | **NOT_MIGRATED** | Express (Fallback) | MongoDB `notifications` | Unmigrated class announcement broadcaster. |
| `GET` | `/api/v1/teacher/classes/:classId/students/:studentId/progress` | *None* | `daily_tasks` | **NOT_MIGRATED** | Express (Fallback) | MongoDB `student_daily_tasks` | Unmigrated homework progress tracking. |
| `GET` | `/api/v1/teacher/classes/:classId/students/:studentId/attempts` | `GET /api/v1/teacher/classes/{class_id}/students/{student_id}/attempts` | `examinations` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `examination_attempts` | Tested in `test_examinations.py`. |
| `GET` | `/api/v1/teacher/classes/:classId/students/:studentId/analytics` | *None* | `analytics` | **NOT_MIGRATED** | Express (Fallback) | MongoDB `student_analytics` | Unmigrated student cohort analytics. |

---

### 2.6 Category 5: Teacher Profile & Directory (`/api/v1/teacher/*`) — 9 Endpoints

| Method | Legacy Route | FastAPI Equivalent | Module | Status | Gateway Destination | Persistence Owner | Audit Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/teacher/me/profile` | `GET /api/v1/teacher/me/profile` | `profiles` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `teacher_profiles` | Tested in `test_educational_management.py`. |
| `PATCH` | `/api/v1/teacher/me/profile` | `PATCH /api/v1/teacher/me/profile` | `profiles` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `teacher_profiles` | Tested in `test_educational_management.py`. |
| `PATCH` | `/api/v1/teacher/me/profile/password` | *None* | `identity` | **PARTIALLY_MIGRATED** | Express (Fallback) | MongoDB `users` | Consolidated to `POST /auth/change-password`; legacy alias missing. |
| `PATCH` | `/api/v1/teacher/students/:studentId/phone-exemption` | `PATCH /api/v1/teacher/students/{student_id}/phone-exemption` | `profiles` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `studentprofiles` | Tested in `test_educational_management.py`. |
| `GET` | `/api/v1/teacher/students` | *None* | `enrollment` | **NOT_MIGRATED** | Express (Fallback) | MongoDB `class_memberships` | Unmigrated organization-wide student directory. |
| `GET` | `/api/v1/teacher/students/:studentId/attempts` | `GET /api/v1/teacher/students/{student_id}/attempts` | `examinations` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `examination_attempts` | Tested in `test_examinations.py`. |
| `GET` | `/api/v1/teacher/students/:studentId/attempts/:attemptId` | `GET /api/v1/teacher/students/{student_id}/attempts/{attempt_id}` | `examinations` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `examination_attempts` | Tested in `test_examinations.py`. |
| `GET` | `/api/v1/teacher/notifications` | *None* | `notifications` | **NOT_MIGRATED** | Express (Fallback) | MongoDB `notifications` | Unmigrated notification inbox. |
| `PATCH` | `/api/v1/teacher/notifications/:notificationId/read` | *None* | `notifications` | **NOT_MIGRATED** | Express (Fallback) | MongoDB `notifications` | Unmigrated notification read marker. |

---

### 2.7 Category 6: Student Classroom Memberships (`/api/v1/student/*`) — 5 Endpoints

| Method | Legacy Route | FastAPI Equivalent | Module | Status | Gateway Destination | Persistence Owner | Audit Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/student/classes/memberships` | `GET /api/v1/student/classes/memberships` | `enrollment` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `class_memberships` | Tested in `test_educational_management.py`. |
| `POST` | `/api/v1/student/class-join-requests/:requestId/respond` | `POST /api/v1/student/class-join-requests/{request_id}/respond` | `enrollment` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `class_join_requests` | Tested in `test_educational_management.py`. |
| `POST` | `/api/v1/student/classes/:classId/leave` | `POST /api/v1/student/classes/{class_id}/leave` | `enrollment` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `class_memberships` | Tested in `test_educational_management.py`. |
| `GET` | `/api/v1/student/notifications` | *None* | `notifications` | **NOT_MIGRATED** | Express (Fallback) | MongoDB `notifications` | Unmigrated student notifications. |
| `PATCH` | `/api/v1/student/notifications/:notificationId/read` | *None* | `notifications` | **NOT_MIGRATED** | Express (Fallback) | MongoDB `notifications` | Unmigrated notification marker. |

---

### 2.8 Category 7: Student Profile & Study Activity (`/api/v1/students/me/*`, `/api/v1/users/*`) — 10 Endpoints

| Method | Legacy Route | FastAPI Equivalent | Module | Status | Gateway Destination | Persistence Owner | Audit Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/students/me/profile` | `GET /api/v1/students/me/profile` | `profiles` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `studentprofiles` | Tested in `test_educational_management.py`. |
| `PATCH` | `/api/v1/students/me/profile` | `PATCH /api/v1/students/me/profile` | `profiles` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `studentprofiles` | Tested in `test_educational_management.py`. |
| `POST` | `/api/v1/students/me/profile/email/request-otp` | *None* | `identity` | **PARTIALLY_MIGRATED** | Express (Fallback) | MongoDB `emailotps` | Identity handles OTPs, but student email change endpoint is not mounted. |
| `POST` | `/api/v1/students/me/profile/email/verify-otp` | *None* | `identity` | **PARTIALLY_MIGRATED** | Express (Fallback) | MongoDB `users`, `emailotps` | See above. |
| `PATCH` | `/api/v1/students/me/profile/password` | *None* | `identity` | **PARTIALLY_MIGRATED** | Express (Fallback) | MongoDB `users` | Consolidated to `POST /auth/change-password`. |
| `POST` | `/api/v1/students/me/study-activity/visit` | `POST /api/v1/students/me/study-activity/events` | `study_activity` | **PARTIALLY_MIGRATED** | Express (Fallback) | MongoDB `study_activities` | Superseded by unified events router; legacy path alias missing. |
| `POST` | `/api/v1/students/me/study-activity/task-time` | `POST /api/v1/students/me/study-activity/events` | `study_activity` | **PARTIALLY_MIGRATED** | Express (Fallback) | MongoDB `study_activities` | Superseded by unified events router; legacy path alias missing. |
| `GET` | `/api/v1/students/me/study-activity/heatmap` | `GET /api/v1/students/me/study-activity/heatmap` | `study_activity` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `study_activities` | Tested in `test_educational_management.py`. |
| `GET` | `/api/v1/users/me/heatmap` | `GET /api/v1/users/me/heatmap` | `study_activity` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `study_activities` | Tested in `test_educational_management.py` (legacy alias). |
| `POST` | `/api/v1/users/me/heatmap/day` | *None* | `study_activity` | **PARTIALLY_MIGRATED** | Express (Fallback) | MongoDB `users.studyHeatmap` | Superseded by server-side activity aggregation; manual day upsert missing. |

---

### 2.9 Category 8: Student Daily Tasks & Results Center (`/api/v1/students/me/*`) — 14 Endpoints

| Method | Legacy Route | FastAPI Equivalent | Module | Status | Gateway Destination | Persistence Owner | Audit Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/students/me/dashboard` | `GET /api/v1/students/me/dashboard` | `profiles` | **VERIFIED_MIGRATED** | Express (Fallback) | Composite MongoDB read | Tested in `test_student_dashboard.py`. Returns composite payload. |
| `GET` | `/api/v1/students/me/daily-tasks` | `GET /api/v1/students/me/daily-tasks` | `profiles` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `daily_task_units` | Tested in `test_student_dashboard.py`. 30-day curriculum units. |
| `GET` | `/api/v1/students/me/daily-tasks/recent-completed` | *None* | `daily_tasks` | **NOT_MIGRATED** | Express (Fallback) | MongoDB `student_task_attempts` | Unmigrated task completions endpoint. |
| `GET` | `/api/v1/students/me/task-attempts/recent-completed` | `GET /api/v1/students/me/task-attempts/recent-completed` | `profiles` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `examination_attempts` | Tested in `test_student_dashboard.py`. Status filtered. |
| `GET` | `/api/v1/students/me/task-attempts` | *None* | `daily_tasks` | **NOT_MIGRATED** | Express (Fallback) | MongoDB `student_task_attempts` | Unmigrated student attempt log. |
| `GET` | `/api/v1/students/me/results` | *None* | `results_center` | **NOT_MIGRATED** | Express (Fallback) | Multi-collection attempts | Unmigrated results center summary. |
| `GET` | `/api/v1/students/me/results/:taskGroupId/attempts` | *None* | `results_center` | **NOT_MIGRATED** | Express (Fallback) | Multi-collection attempts | Unmigrated task group attempt list. |
| `GET` | `/api/v1/students/me/results/:taskGroupId/attempts/:attemptRef` | `GET /api/v1/examinations/attempts/{attempt_id}/result` | `examinations` | **PARTIALLY_MIGRATED** | Express (Fallback) | MongoDB `examination_attempts` | UUID result lookup exists; compound taskGroupId route missing. |
| `GET` | `/api/v1/students/me/results/:taskGroupId/writing-redirect` | *None* | `results_center` | **NOT_MIGRATED** | Express (Fallback) | MongoDB `writing_*_analyses` | Unmigrated AI analysis redirect. |
| `GET` | `/api/v1/students/me/results/history` | *None* | `results_center` | **NOT_MIGRATED** | Express (Fallback) | MongoDB `student_task_attempts` | Unmigrated score history timeline. |
| `GET` | `/api/v1/students/me/results/task-detail` | *None* | `results_center` | **NOT_MIGRATED** | Express (Fallback) | MongoDB `student_task_attempts` | Unmigrated task detail review. |
| `POST` | `/api/v1/students/me/daily-tasks/attempts` | *None* | `daily_tasks` | **NOT_MIGRATED** | Express (Fallback) | MongoDB `student_task_attempts` | Unmigrated task attempt creator. |
| `POST` | `/api/v1/students/me/daily-tasks/tasks/complete` | *None* | `daily_tasks` | **NOT_MIGRATED** | Express (Fallback) | MongoDB `student_daily_tasks` | Unmigrated task unit completion. |
| `GET` | `/api/v1/students/me/analytics` | *None* | `analytics` | **NOT_MIGRATED** | Express (Fallback) | MongoDB `student_analytics` | Unmigrated radar and trend analytics. |

---

### 2.10 Category 9: Teacher Student Directory Management (`/api/v1/students/*`) — 12 Endpoints

| Method | Legacy Route | FastAPI Equivalent | Module | Status | Gateway Destination | Persistence Owner | Audit Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/students/` | *None* | `enrollment` | **NOT_MIGRATED** | Express (Fallback) | MongoDB `users` | Unpaginated legacy student list. |
| `POST` | `/api/v1/students/:studentId/seed` | *None* | *None* | **INTENTIONALLY_RETIRED** | Express (Fallback) | MongoDB `student_daily_tasks` | Insecure test seeder exposed in production Express routing. |
| `GET` | `/api/v1/students/:studentId/profile` | *None* | `profiles` | **NOT_MIGRATED** | Express (Fallback) | MongoDB `studentprofiles` | Unmigrated teacher student profile view. |
| `PUT` | `/api/v1/students/:studentId/profile` | *None* | `profiles` | **NOT_MIGRATED** | Express (Fallback) | MongoDB `studentprofiles` | Unmigrated student profile edit by teacher. |
| `GET` | `/api/v1/students/:studentId/daily-tasks` | *None* | `daily_tasks` | **NOT_MIGRATED** | Express (Fallback) | MongoDB `student_daily_tasks` | Unmigrated student daily task inspection. |
| `PUT` | `/api/v1/students/:studentId/daily-tasks` | *None* | `daily_tasks` | **NOT_MIGRATED** | Express (Fallback) | MongoDB `student_daily_tasks` | Unmigrated student daily task customization. |
| `PATCH` | `/api/v1/students/:studentId/daily-tasks/units/:unitId/tasks/:taskId/status` | *None* | `daily_tasks` | **NOT_MIGRATED** | Express (Fallback) | MongoDB `student_daily_tasks` | Unmigrated manual task status override. |
| `GET` | `/api/v1/students/:studentId/analytics` | *None* | `analytics` | **NOT_MIGRATED** | Express (Fallback) | MongoDB `student_analytics` | Unmigrated student analytics report. |
| `PUT` | `/api/v1/students/:studentId/analytics` | *None* | `analytics` | **NOT_MIGRATED** | Express (Fallback) | MongoDB `student_analytics` | Unmigrated student analytics override. |
| `POST` | `/api/v1/students/:studentId/study-activity/visit` | *None* | `study_activity` | **NOT_MIGRATED** | Express (Fallback) | MongoDB `users.studyHeatmap` | Unmigrated proxy study visit logging. |
| `POST` | `/api/v1/students/:studentId/study-activity/task-time` | *None* | `study_activity` | **NOT_MIGRATED** | Express (Fallback) | MongoDB `users.studyHeatmap` | Unmigrated proxy study task time logging. |
| `GET` | `/api/v1/students/:studentId/study-activity/heatmap` | *None* | `study_activity` | **NOT_MIGRATED** | Express (Fallback) | MongoDB `users.studyHeatmap` | Unmigrated student heatmap inspection. |

---

### 2.11 Category 10: Listening Examinations & Practice (`/api/v1/listening-*`) — 12 Endpoints

| Method | Legacy Route | FastAPI Equivalent | Module | Status | Gateway Destination | Persistence Owner | Audit Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/listening-tests` | `GET /api/v1/listening-tests` | `examinations` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `listening_tests` | Tested in `test_content_library.py`. |
| `GET` | `/api/v1/listening-tests/part-groups` | `GET /api/v1/listening-tests/part-groups` | `examinations` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `listening_tests` | Tested in `test_content_library.py`. Parts 1–4 grouping. |
| `GET` | `/api/v1/listening-tests/:testId` | `GET /api/v1/listening-tests/{test_id}` | `examinations` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `listening_tests` | Tested in `test_content_library.py`. Hydrated test with blocks. |
| `GET` | `/api/v1/listening-tests/:testId/parts/:partNumber` | *None* | `examinations` | **NOT_MIGRATED** | Express (Fallback) | MongoDB `listening_tests` | Unmigrated single-part practice endpoint. |
| `POST` | `/api/v1/listening-tests/:testId/submit` | `POST /api/v1/listening-tests/{test_id}/submit` | `examinations` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `examination_attempts` | Tested in `test_content_library.py`. Objective server scoring. |
| `GET` | `/api/v1/listening-blocks/families` | `GET /api/v1/listening-blocks/families` | `examinations` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `listening_blocks` | Tested in `test_content_library.py`. Distinct question types. |
| `GET` | `/api/v1/listening-blocks/practice` | `GET /api/v1/listening-blocks/practice` | `examinations` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `listening_blocks` | Tested in `test_content_library.py`. Family/block filtering. |
| `GET` | `/api/v1/listening-blocks/:blockId/audio` | `GET /api/v1/listening-blocks/{block_id}/audio` | `examinations` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `listening_audios` | Tested in `test_examinations.py`. HTTP 206 byte streaming. |
| `GET` | `/api/v1/listening-blocks/:blockId/attempts/latest` | `GET /api/v1/examinations/attempts/active` | `examinations` | **PARTIALLY_MIGRATED** | Express (Fallback) | MongoDB `examination_attempts` | Active attempt check exists; completed block history missing. |
| `POST` | `/api/v1/listening-blocks/:blockId/submit` | `POST /api/v1/listening-blocks/{block_id}/submit` | `examinations` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `examination_attempts` | Tested in `test_content_library.py`. Single block submission. |
| `GET` | `/api/v1/listening-blocks/:blockId` | `GET /api/v1/listening-blocks/{block_id}` | `examinations` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `listening_blocks` | Tested in `test_content_library.py`. Single block detail. |
| `GET` | `/api/v1/listening-blocks` | `GET /api/v1/listening-blocks` | `examinations` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `listening_blocks` | Tested in `test_content_library.py`. Paginated blocks catalog. |

---

### 2.12 Category 11: Reading Examinations & Practice (`/api/v1/reading/*`) — 5 Endpoints

| Method | Legacy Route | FastAPI Equivalent | Module | Status | Gateway Destination | Persistence Owner | Audit Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/reading/full-tests` | `GET /api/v1/reading/full-tests` | `examinations` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `reading_tests` | Tested in `test_content_library.py`. Catalog of 3-passage tests. |
| `GET` | `/api/v1/reading/full-tests/:testId` | `GET /api/v1/reading/full-tests/{test_id}` | `examinations` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `reading_tests`, `passages` | Tested in `test_content_library.py`. Multi-collection hydration. |
| `POST` | `/api/v1/reading/full-tests/:testId/submit` | `POST /api/v1/reading/full-tests/{test_id}/submit` | `examinations` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `examination_attempts` | Tested in `test_content_library.py`. Objective server scoring. |
| `GET` | `/api/v1/reading/passages-with-blocks` | `GET /api/v1/reading/passages-with-blocks` | `examinations` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `reading_passages`, `blocks`| Tested in `test_content_library.py`. By-passage practice. |
| `GET` | `/api/v1/reading/practice` | `GET /api/v1/reading/practice` | `examinations` | **VERIFIED_MIGRATED** | Express (Fallback) | MongoDB `reading_blocks` | Tested in `test_content_library.py`. Question family filtering. |

---

### 2.13 Category 12: Writing Tasks & AI Evaluation (`/api/v1/writing-*`) — 15 Endpoints

| Method | Legacy Route | FastAPI Equivalent | Module | Status | Gateway Destination | Persistence Owner | Audit Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/writing-task1/items` | `GET /api/v1/writing-task1/items` | `writing` | **VERIFIED_MIGRATED** | **FastAPI** | MongoDB `writing_task1_items` | **Pilot Route.** Tested in `test_writing_evaluation.py`. |
| `GET` | `/api/v1/writing-task1/items/:itemId` | `GET /api/v1/writing-task1/items/{item_id}` | `writing` | **VERIFIED_MIGRATED** | **FastAPI** | MongoDB `writing_task1_items` | **Pilot Route.** Tested in `test_writing_evaluation.py`. |
| `GET` | `/api/v1/writing-task1/visuals/:imageId` | `GET /api/v1/writing-task1/visuals/{image_id}` | `writing` | **VERIFIED_MIGRATED** | **FastAPI** | MongoDB `writing_task1_visuals` | **Pilot Route.** Streams binary charts. |
| `POST` | `/api/v1/writing-task1/analyses` | `POST /api/v1/writing-task1/analyses` | `writing` | **VERIFIED_MIGRATED** | Express | Express: `writing_task1_analyses` | Kept on Express in gateway to avoid split-brain storage. |
| `GET` | `/api/v1/writing-task1/analyses/:analysisId`| `GET /api/v1/writing-task1/analyses/{analysis_id}`| `writing`| **VERIFIED_MIGRATED** | Express | Express: `writing_task1_analyses` | Kept on Express for historical analysis lookup. |
| `GET` | `/api/v1/writing-task2/items` | `GET /api/v1/writing-task2/items` | `writing` | **VERIFIED_MIGRATED** | **FastAPI** | MongoDB `writing_task2_items` | **Pilot Route.** Tested in `test_writing_evaluation.py`. |
| `GET` | `/api/v1/writing-task2/items/:itemId` | `GET /api/v1/writing-task2/items/{item_id}` | `writing` | **VERIFIED_MIGRATED** | **FastAPI** | MongoDB `writing_task2_items` | **Pilot Route.** Tested in `test_writing_evaluation.py`. |
| `POST` | `/api/v1/writing-task2/analyses` | `POST /api/v1/writing-task2/analyses` | `writing` | **VERIFIED_MIGRATED** | Express | Express: `writing_task2_analyses` | Kept on Express to preserve submission history. |
| `GET` | `/api/v1/writing-task2/analyses/:analysisId`| `GET /api/v1/writing-task2/analyses/{analysis_id}`| `writing`| **VERIFIED_MIGRATED** | Express | Express: `writing_task2_analyses` | Kept on Express for historical analysis lookup. |
| `GET` | `/api/v1/writing-task2-opinion/` | `GET /api/v1/writing-task2-opinion/` | `writing` | **VERIFIED_MIGRATED** | **FastAPI** | MongoDB `writing_task2_opinions` | **Pilot Route.** Opinion topic bank. |
| `GET` | `/api/v1/writing-task2-opinion/structure` | `GET /api/v1/writing-task2-opinion/structure` | `writing` | **VERIFIED_MIGRATED** | **FastAPI** | Schema definition | **Pilot Route.** Essay structure guidelines. |
| `POST` | `/api/v1/writing-task2-opinion/initialize` | *None* | *None* | **INTENTIONALLY_RETIRED**| Express (Fallback) | MongoDB `writing_task2_opinions` | Insecure database seeder endpoint. |
| `POST` | `/api/v1/writing-task2-opinion/analyses` | `POST /api/v1/writing-task2-opinion/analyses` | `writing` | **VERIFIED_MIGRATED** | Express | Express: `writing_task2_analyses` | Kept on Express (opinion submission alias). |
| `GET` | `/api/v1/writing-task2-opinion/analyses/:analysisId`| `GET /api/v1/writing-task2-opinion/analyses/{id}`| `writing`| **VERIFIED_MIGRATED** | Express | Express: `writing_task2_analyses` | Kept on Express (opinion analysis alias). |
| `GET` | `/api/v1/writing-task2-opinion/:essayId` | `GET /api/v1/writing-task2-opinion/{essay_id}` | `writing` | **VERIFIED_MIGRATED** | **FastAPI** | MongoDB `writing_task2_opinions` | **Pilot Route.** Prompt item lookup. |

---

### 2.14 Category 13: Super Admin Administration (`/api/v1/super-admin/:password/*`) — 42 Endpoints

> [!WARNING]
> All 42 legacy super-admin endpoints pass credentials via a plain-text URL parameter (`/:password`) without tenant context or standard JWT authorization. None have been ported to FastAPI.

| Method | Legacy Route | Collections / Capability | FastAPI Status | Gateway Destination | Target Architecture Requirement |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/super-admin/:password` | Validates super admin password | **NOT_MIGRATED** | Express (Fallback) | Port to `GET /api/v1/admin/status` with `platform_admin` RBAC. |
| `GET` | `/api/v1/super-admin/:password/listening` | Lists audio metadata | **NOT_MIGRATED** | Express (Fallback) | Port to Admin Media module. |
| `POST` | `/api/v1/super-admin/:password/listening` | Uploads binary MP3 to MongoDB | **NOT_MIGRATED** | Express (Fallback) | Replace with S3 object storage upload. |
| `POST` | `/api/v1/super-admin/:password/listening/blocks/extract` | OCR listening question extractor | **NOT_MIGRATED** | Express (Fallback) | Move to Admin AI Ingestion service. |
| `POST` | `/api/v1/super-admin/:password/listening/blocks` | Upserts listening block | **NOT_MIGRATED** | Express (Fallback) | Port to Admin Content module. |
| `GET` | `/api/v1/super-admin/:password/listening/blocks` | Lists listening blocks | **NOT_MIGRATED** | Express (Fallback) | Port to Admin Content module. |
| `GET` | `/api/v1/super-admin/:password/listening/tests` | Lists listening tests | **NOT_MIGRATED** | Express (Fallback) | Port to Admin Content module. |
| `POST` | `/api/v1/super-admin/:password/listening/tests` | Creates listening test | **NOT_MIGRATED** | Express (Fallback) | Port to Admin Content module. |
| `GET` | `/api/v1/super-admin/:password/listening/:audioId/stream`| Streams raw audio | **NOT_MIGRATED** | Express (Fallback) | Superseded by `/api/v1/examinations/audio/{id}`. |
| `DELETE` | `/api/v1/super-admin/:password/listening/:audioId` | Deletes audio document | **NOT_MIGRATED** | Express (Fallback) | Port to Admin Media module. |
| `GET` | `/api/v1/super-admin/:password/writing-task1` | Task 1 summary counts | **NOT_MIGRATED** | Express (Fallback) | Port to Admin Content module. |
| `GET` | `/api/v1/super-admin/:password/writing-task1/items` | Lists Task 1 items | **NOT_MIGRATED** | Express (Fallback) | Port to Admin Content module. |
| `GET` | `/api/v1/super-admin/:password/writing-task1/visuals` | Lists Task 1 images | **NOT_MIGRATED** | Express (Fallback) | Port to Admin Media module. |
| `DELETE` | `/api/v1/super-admin/:password/writing-task1/visuals/:imageId` | Deletes Task 1 visual | **NOT_MIGRATED** | Express (Fallback) | Port to Admin Media module. |
| `POST` | `/api/v1/super-admin/:password/writing-task1/extract-question-topic` | OCR extracts topic from chart | **NOT_MIGRATED** | Express (Fallback) | Move to Admin AI Ingestion service. |
| `POST` | `/api/v1/super-admin/:password/writing-task1/visuals` | Uploads visual binary image | **NOT_MIGRATED** | Express (Fallback) | Port to Admin Media module (S3). |
| `POST` | `/api/v1/super-admin/:password/writing-task1/items` | Saves Task 1 item | **NOT_MIGRATED** | Express (Fallback) | Port to Admin Content module. |
| `GET` | `/api/v1/super-admin/:password/writing-task2` | Task 2 summary counts | **NOT_MIGRATED** | Express (Fallback) | Port to Admin Content module. |
| `GET` | `/api/v1/super-admin/:password/writing-task2/items` | Lists Task 2 items | **NOT_MIGRATED** | Express (Fallback) | Port to Admin Content module. |
| `GET` | `/api/v1/super-admin/:password/writing-task2/items/:itemId` | Single Task 2 item inspect | **NOT_MIGRATED** | Express (Fallback) | Port to Admin Content module. |
| `POST` | `/api/v1/super-admin/:password/writing-task2/extract-image` | OCR extracts prompt from image | **NOT_MIGRATED** | Express (Fallback) | Move to Admin AI Ingestion service. |
| `POST` | `/api/v1/super-admin/:password/writing-task2/extract-text` | LLM prompt normalizer | **NOT_MIGRATED** | Express (Fallback) | Move to Admin AI Ingestion service. |
| `POST` | `/api/v1/super-admin/:password/writing-task2/items` | Saves Task 2 prompt item | **NOT_MIGRATED** | Express (Fallback) | Port to Admin Content module. |
| `DELETE` | `/api/v1/super-admin/:password/writing-task2/items/:itemId` | Deletes Task 2 prompt | **NOT_MIGRATED** | Express (Fallback) | Port to Admin Content module. |
| `GET` | `/api/v1/super-admin/:password/reading` | Reading overview counts | **NOT_MIGRATED** | Express (Fallback) | Port to Admin Content module. |
| `GET` | `/api/v1/super-admin/:password/reading/passages` | Lists reading passages | **NOT_MIGRATED** | Express (Fallback) | Port to Admin Content module. |
| `GET` | `/api/v1/super-admin/:password/reading/blocks` | Lists reading blocks | **NOT_MIGRATED** | Express (Fallback) | Port to Admin Content module. |
| `GET` | `/api/v1/super-admin/:password/reading/tests` | Lists reading tests | **NOT_MIGRATED** | Express (Fallback) | Port to Admin Content module. |
| `POST` | `/api/v1/super-admin/:password/reading/passages/extract` | OCR extracts passage from photo | **NOT_MIGRATED** | Express (Fallback) | Move to Admin AI Ingestion service. |
| `POST` | `/api/v1/super-admin/:password/reading/blocks/extract` | OCR extracts question block | **NOT_MIGRATED** | Express (Fallback) | Move to Admin AI Ingestion service. |
| `POST` | `/api/v1/super-admin/:password/reading/passages` | Saves reading passage | **NOT_MIGRATED** | Express (Fallback) | Port to Admin Content module. |
| `POST` | `/api/v1/super-admin/:password/reading/blocks` | Saves reading block | **NOT_MIGRATED** | Express (Fallback) | Port to Admin Content module. |
| `POST` | `/api/v1/super-admin/:password/reading/tests` | Saves reading test | **NOT_MIGRATED** | Express (Fallback) | Port to Admin Content module. |
| `GET` | `/api/v1/super-admin/:password/daily-units/sources` | Lists curriculum sources | **NOT_MIGRATED** | Express (Fallback) | Port to Admin Curriculum module. |
| `GET` | `/api/v1/super-admin/:password/daily-units` | Lists 30-day curriculum units | **NOT_MIGRATED** | Express (Fallback) | Port to Admin Curriculum module. |
| `POST` | `/api/v1/super-admin/:password/daily-units` | Creates curriculum unit | **NOT_MIGRATED** | Express (Fallback) | Port to Admin Curriculum module. |
| `PUT` | `/api/v1/super-admin/:password/daily-units/:unitId` | Updates curriculum unit | **NOT_MIGRATED** | Express (Fallback) | Port to Admin Curriculum module. |
| `DELETE` | `/api/v1/super-admin/:password/daily-units/:unitId` | Deletes curriculum unit | **NOT_MIGRATED** | Express (Fallback) | Port to Admin Curriculum module. |
| `GET` | `/api/v1/super-admin/:password/organizations` | Lists all organizations | **NOT_MIGRATED** | Express (Fallback) | Superseded by clean `GET /api/v1/organizations`. |
| `POST` | `/api/v1/super-admin/:password/organizations` | Creates organization | **NOT_MIGRATED** | Express (Fallback) | Superseded by clean `POST /api/v1/organizations`. |
| `PUT` | `/api/v1/super-admin/:password/organizations/:organizationId` | Updates organization | **NOT_MIGRATED** | Express (Fallback) | Superseded by clean `PATCH /api/v1/organizations/{id}`. |
| `DELETE` | `/api/v1/super-admin/:password/organizations/:organizationId` | Deletes organization | **NOT_MIGRATED** | Express (Fallback) | Superseded by clean `DELETE /api/v1/organizations/{id}`. |

---

### 2.15 Category 14: Realtime WebSockets (`/ws/*`) — 1 Endpoint

| Protocol | Legacy Route | Legacy Handler | Business Purpose | FastAPI Status | Gateway Destination | Persistence Owner | Audit Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `WS` | `/ws/exam-phone-lock` | `examPhoneLockWs.js` | Pairs student PC with mobile phone camera for proctoring & focus loss detection. | **NOT_MIGRATED** | Express (WebSocket upgrade event) | In-memory `activeSessions` map | Node.js gateway forwards all upgrade requests to Express. |

---

## 3. Module-by-Module Coverage & Completion Audit

To prevent misleading claims of completion, this audit evaluates each bounded context across three independent dimensions:
- **Implementation Coverage:** Percentage of legacy endpoints with functioning code in FastAPI.
- **Automated Verification Coverage:** Percentage of legacy endpoints verified by direct automated unit/integration tests.
- **Production Routing Coverage:** Percentage of legacy endpoints actively forwarded to FastAPI by `proxy/gateway.js`.

### 3.1 Reconciled Coverage Metrics by Bounded Context

| Bounded Context | Legacy Scope | Implementation Coverage | Automated Verification Coverage | Production Routing Coverage | Verified Migrated | Implemented Unverified | Partially Migrated | Not Migrated | Retired | Routed to FastAPI |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Authentication & Identity (`/auth`)** | 11 | **100.0%** (11/11) | **81.8%** (9/11) | **0.0%** (0/11) | 9 | 2 | 0 | 0 | 0 | 0 |
| **System & Core Infrastructure** | 3 | **100.0%** (3/3) | **66.7%** (2/3) | **0.0%** (0/3) | 2 | 0 | 1 | 0 | 0 | 0 |
| **Organizations & Tenancy** | 1 | **100.0%** (1/1) | **100.0%** (1/1) | **0.0%** (0/1) | 1 | 0 | 0 | 0 | 0 | 0 |
| **Teacher Classrooms & Cohorts** | 16 | **75.0%** (12/16) | **68.8%** (11/16) | **0.0%** (0/16) | 11 | 0 | 1 | 4 | 0 | 0 |
| **Teacher Profile & Directory** | 9 | **66.7%** (6/9) | **55.6%** (5/9) | **0.0%** (0/9) | 5 | 0 | 1 | 3 | 0 | 0 |
| **Student Classroom Memberships** | 5 | **60.0%** (3/5) | **60.0%** (3/5) | **0.0%** (0/5) | 3 | 0 | 0 | 2 | 0 | 0 |
| **Student Profile & Study Activity** | 10 | **100.0%** (10/10) | **40.0%** (4/10) | **0.0%** (0/10) | 4 | 0 | 6 | 0 | 0 | 0 |
| **Student Daily Tasks & Results Center** | 14 | **28.6%** (4/14) | **21.4%** (3/14) | **0.0%** (0/14) | 3 | 0 | 1 | 10 | 0 | 0 |
| **Teacher Student Management** | 12 | **0.0%** (0/12) | **0.0%** (0/12) | **0.0%** (0/12) | 0 | 0 | 0 | 11 | 1 | 0 |
| **Listening Examinations & Practice** | 12 | **91.7%** (11/12) | **83.3%** (10/12) | **0.0%** (0/12) | 10 | 0 | 1 | 1 | 0 | 0 |
| **Reading Examinations & Practice** | 5 | **100.0%** (5/5) | **100.0%** (5/5) | **0.0%** (0/5) | 5 | 0 | 0 | 0 | 0 | 0 |
| **Writing Tasks & Evaluation** | 15 | **93.3%** (14/15) | **93.3%** (14/15) | **53.3%** (8/15) | 14 | 0 | 0 | 0 | 1 | 8 |
| **Super Admin Administration** | 42 | **0.0%** (0/42) | **0.0%** (0/42) | **0.0%** (0/42) | 0 | 0 | 0 | 42 | 0 | 0 |
| **Realtime WebSockets** | 1 | **0.0%** (0/1) | **0.0%** (0/1) | **0.0%** (0/1) | 0 | 0 | 0 | 1 | 0 | 0 |
| **TOTALS** | **156** | **51.3%** (80/156) | **42.9%** (67/156) | **5.1%** (8/156) | **67** | **2** | **11** | **74** | **2** | **8** |

### 3.2 Audit Findings on Unverified Endpoints
1. `POST /api/v1/auth/register/start` (in `identity` router):
   - Implemented via `StartRegisterUseCase` in FastAPI.
   - Requires generating a 6-digit OTP and sending an email via Resend.
   - **Finding:** No test in `backend/tests/` issues an HTTP POST to this route. It is verified only via mock service tests, not end-to-end API test.
2. `POST /api/v1/auth/forgot-password` (in `identity` router):
   - Implemented via `RequestPasswordResetUseCase` in FastAPI.
   - **Finding:** Integration tests in `test_auth_endpoints.py` directly seeded password reset tokens in MongoDB rather than testing the HTTP endpoint request.

---

## 4. Production Routing Audit: Approved Contract vs Actual Gateway Behavior

An audit of `proxy/gateway.js` against `docs/architecture/PHASE_7_2_MIGRATION_PILOT.md` and `PHASE_7_2_ROUTING_CONTRACT.md` revealed key alignments and one critical deviation:

### 4.1 Approved Writing Catalog & Method Guard Routing (VERIFIED)
- **Approved Contract:** Only read-only `GET` and `HEAD` requests for Writing catalog prompts and visuals may be routed to FastAPI.
- **Implementation in `proxy/gateway.js` (lines 87–141):**
  - Confirmed: `isApprovedReadMethod = method === "GET" || method === "HEAD"`.
  - Non-GET requests on catalog paths (`POST`, `PUT`, `DELETE`) fall back to Express (`serviceName: "express"`, `isPilot: false`).
  - Runtime switch `pilotWritingTarget` allows immediate rollback to Express without redeployment.
  - Test verification: Covered by 33 passing tests in `proxy/test/gateway.test.js`.

### 4.2 Writing Submission & Analysis Safety Fencing (VERIFIED)
- **Approved Contract:** Submissions and analyses must remain strictly on Express to avoid MongoDB collection divergence during the pilot.
- **Implementation in `proxy/gateway.js` (lines 112–121):**
  - All `/analyses`, `/initialize`, and `/draft` routes strictly return `serviceName: "express"` regardless of method or `pilotWritingTarget` setting.

### 4.3 CRITICAL FINDING: Undocumented Scope Expansion on `ALL /api/v1/examinations*`
- **Specification Baseline:** In `docs/architecture/PHASE_7_2_MIGRATION_PILOT.md`, the pilot was strictly scoped to **Writing Content & Catalog Read-Only Routes**. Examination routes were not part of the pilot scope.
- **Actual Implementation in `proxy/gateway.js` (lines 143–146):**
  ```javascript
  // 4. Examination Lifecycle Routes (FastAPI exclusive)
  if (/^\/api\/v1\/examinations(\/.*)?$/.test(normalized)) {
    return { upstreamUrl: state.fastapiUpstream, serviceName: "fastapi", isPilot: false };
  }
  ```
- **Architectural Risks Identified:**
  1. **Write Traffic Allowed:** Unlike the Writing catalog, there is **zero HTTP method guard** on `/api/v1/examinations*`. Any client request (`POST /api/v1/examinations/attempts/start`, `PUT /api/v1/examinations/attempts/{id}/answers`, `POST /.../submit`) is forwarded directly to FastAPI.
  2. **Rollback Switch Ineffective:** Because `isPilot: false`, toggling `PILOT_WRITING_TARGET="express"` does **NOT** roll back `/api/v1/examinations*`.
  3. **Split-Brain Exam Persistence:** While `/api/v1/examinations/*` routes to FastAPI, legacy examination submissions (`POST /api/v1/listening-tests/:id/submit`, `POST /api/v1/reading/full-tests/:id/submit`) fall back to Express! If a frontend component uses the legacy submit path, the attempt is written to legacy Express collections (`listening_attempts`, `reading_full_test_attempts`). If it uses the modern examinations path, it writes to `examination_attempts`.
- **Verdict:** **Undocumented Scope Expansion & Write Leakage**. While FastAPI's examination engine is fully functional and tested, exposing state-mutating examination endpoints in what was authorized as a read-only pilot violates strict Strangler-Fig phasing.

### 4.4 Broad Matchers & Fallback Behavior
- `GET /api/v1/system/info`: Routed to FastAPI for `GET/HEAD`. Safe and read-only.
- `server.on("upgrade")`: The reverse proxy gateway catches all WebSocket upgrades on port 8080 and forwards them to Express without path validation. While functional for `/ws/exam-phone-lock`, any future WebSocket routes targeting FastAPI would be blocked or misrouted.
- **Default Fallback:** 147 legacy routes and all unmapped URLs fall back safely to Express.

---

## 5. Architectural Integrity & Cross-Module Boundaries Audit

An automated inspection of module boundaries in `backend/app/modules/` against the architectural principles in `AGENTS.md` identified the following findings:

### 5.1 Confirmed Private Cross-Module Imports (16 Violations)
`AGENTS.md` Principle 5 ("Explicit Module Boundaries") and Principle 7 ("Public Interfaces & Events") require modules to encapsulate models and use cases, interacting only via `public.py` contracts.

The audit detected **16 direct imports of internal classroom components**:
- **In `assignments`:**
  - `backend/app/modules/assignments/public.py:10` -> imports `PyMongoClassroomRepository`
  - `backend/app/modules/assignments/application/use_cases.py:18` -> imports `IClassroomRepository`
  - `backend/app/modules/assignments/application/use_cases.py:61, 66, 127, 132, 171` -> imports `ClassroomNotFoundException`
  - `backend/app/modules/assignments/presentation/router.py:29` -> imports `PyMongoClassroomRepository`
- **In `enrollment`:**
  - `backend/app/modules/enrollment/application/use_cases.py:3` -> imports `IClassroomRepository`
  - `backend/app/modules/enrollment/application/use_cases.py:39, 44, 178, 226` -> imports `ClassroomNotFoundException`
  - `backend/app/modules/enrollment/presentation/responses.py:3` -> imports `ClassroomDTO`
  - `backend/app/modules/enrollment/presentation/router.py:5` -> imports `GetClassroomUseCase`
  - `backend/app/modules/enrollment/presentation/router.py:6` -> imports `PyMongoClassroomRepository`

*Risk:* Tight coupling between `assignments`, `enrollment`, and `classrooms` creates hidden dependency chains. A refactoring in `classrooms` internals will unexpectedly break `enrollment` and `assignments`.

### 5.2 Direct Multi-Module MongoDB Collection Access
`AGENTS.md` Principle 8 ("Data Ownership: Each module owns its specific MongoDB collections and is the sole authority for writing to them"):
- `users` collection is accessed directly by **4 modules**: `identity`, `enrollment`, `profiles`, and `study_activity`.
- `studentprofiles` is accessed directly by **2 modules**: `identity` (creates student profile document on signup) and `profiles`.
- `class_memberships` and `class_join_requests` are accessed directly by **2 modules**: `classrooms` and `enrollment`.
- `organization_memberships` is accessed directly by **2 modules**: `organizations` and `enrollment`.

*Remediation Required:* Introduce formal public services (e.g. `IIdentityService.get_user(...)`, `IClassroomService.verify_membership(...)`) rather than having repositories query other domains' raw collections.

---

## 6. Discrepancies and Misleading Claims in Previous Documentation

1. **"Identity & Authentication 100% Verified":**
   - *Previous Claim:* Documented in status summaries as 100% verified.
   - *Audit Finding:* While 9 endpoints are thoroughly verified, 2 endpoints (`/register/start` and `/forgot-password`) have zero direct automated test calls in the test suite. Verification is **81.8%**, not 100%.
2. **"`POST /auth/register/verify-otp` Unverified":**
   - *Previous Claim:* In `LEGACY_MIGRATION_MATRIX.md`, classified as `MIGRATED_BUT_NOT_VERIFIED`.
   - *Audit Finding:* Incorrectly classified. In Phase 7.1, 8 comprehensive test scenarios were implemented in `test_auth_interoperability.py`. It is fully verified.
3. **"Functional MVP Complete" Conflation with Production Traffic:**
   - *Previous Claim:* Roadmaps describe the Listening, Reading, and Dashboard MVP as "complete".
   - *Audit Finding:* While code exists and passes tests in isolation, **0% of Reading and Listening traffic is routed to FastAPI in production**. The production deployment is still running 94.9% on Express.
4. **Read-Only Pilot Scope Compliance:**
   - *Previous Claim:* Phase 7.2 pilot is strictly read-only and limited to Writing catalog.
   - *Audit Finding:* `proxy/gateway.js` routes state-mutating requests (`POST`, `PUT`) on `/api/v1/examinations*` to FastAPI, which was not approved in the original pilot scope.

---

## 7. Prioritized Recommendations for Subsequent Milestones

### Phase 7.2 Immediate Hardening:
1. **Restrict `/api/v1/examinations*` in Gateway:**
   - If Phase 7.2 remains a strictly read-only pilot, add method-aware guards to `/api/v1/examinations*` or route examination write methods (`POST /start`, `PUT /answers`, `POST /submit`) to Express until Phase 7.3 formal cutover.
   - Bind `/api/v1/examinations*` to the rollback switch (`isPilot: true`) so operators can revert to Express during incidents.

### Phase 7.3 — Reading & Listening Catalog Pilot:
2. **Promote Content Library Endpoints to Pilot:**
   - Content discovery routes (`GET /api/v1/listening-tests*`, `GET /api/v1/reading/full-tests*`, `GET /api/v1/reading/passages-with-blocks`) are verified read-only endpoints. Route them through the Node gateway with method guards.

### Module Boundary Remediation:
3. **Refactor `classrooms` Public Contract:**
   - Create `IClassroomService` in `backend/app/modules/classrooms/public.py`.
   - Migrate `assignments` and `enrollment` to use `IClassroomService` rather than importing `PyMongoClassroomRepository` or `ClassroomNotFoundException` directly.
4. **Decouple Collection Access:**
   - Move `studentprofiles` document initialization from `identity` into an event handler or `profiles` public service.

### Testing Gap Closures:
5. **Add Direct Tests for Missing Endpoints:**
   - Add direct API integration tests for `POST /api/v1/auth/register/start` and `POST /api/v1/auth/forgot-password`.
