# Legacy Express-to-FastAPI Migration Matrix

> **Audit Date:** November 17, 2026  
> **Audit Scope:** Complete line-by-line inspection of all Express.js routes, controllers, services, models, and database operations in `server/`, mapped to the FastAPI Modular Monolith in `backend/app/`.  
> **Status Taxonomy:**  
> - `MIGRATED_AND_VERIFIED`: Implemented in FastAPI, verified with passing automated unit/integration tests and database operations.  
> - `MIGRATED_BUT_NOT_VERIFIED`: Implemented in FastAPI but currently lacks dedicated automated test coverage.  
> - `PARTIALLY_MIGRATED`: Core capability exists or is superseded, but sub-routes, parameters, or legacy route aliases are missing.  
> - `NOT_MIGRATED`: Exists in Express.js with no corresponding implementation in FastAPI.  
> - `INTENTIONALLY_RETIRED`: Obsolete, insecure, or replaced by modern architecture with documented justification.  
> - `DUPLICATE_OR_OBSOLETE`: Redundant legacy endpoint consolidated into a single clean contract.  
> - `NEW_IN_FASTAPI`: New modern capability in FastAPI that did not exist in the legacy Express backend.  

---

## 1. Reconciled Summary Statistics

**Stage 2 study-activity update (November 30, 2026).** FastAPI implements the student and email-based visit and task-time writes, plus the email-based yearly heatmap. Teachers can access active students on their active classroom rosters within their organization. Concurrent task-time writes preserve each increment. An optional idempotency key deduplicates retries for the most recent 128 keyed writes per student. Existing teacher analytics snapshots read current study activity from the student account and retain their saved performance ranges. Legacy response fields matched Express in six local cases. This brings the running total to **101 fully implemented or securely replaced, 6 partial, 47 Express-only, and 2 retired**. The gateway serves all five routes from Express.

**Stage 2 study heatmap update (November 30, 2026).** FastAPI implements `POST /api/v1/users/me/heatmap/day`. Concurrent saves keep the highest reported total for each day and preserve activity on other days. The existing `GET /api/v1/users/me/heatmap` and `GET /api/v1/students/me/study-activity/heatmap` now return the yearly calendar and entries used by the frontend, while an explicit `daysBack` retains the native list response. The yearly responses also include the FastAPI activity totals. The legacy response fields matched Express in six local cases, including leap-year rendering and retrying a lower total. The two read routes were already counted. Completing the partial day-write route brings the running total to **96 fully implemented or securely replaced, 8 partial, 50 Express-only, and 2 retired**. The gateway serves all three routes from Express.

**Stage 2 student analytics update (November 30, 2026).** FastAPI implements `GET /api/v1/students/me/analytics`. The endpoint calculates the signed-in student's band trends, accuracy, study time, streak, curriculum scores, and weak areas. It supports week, month, and lifetime views, the legacy `range` parameter, and `all` as an alias for lifetime. Express and FastAPI matched in five local cases using UTC. This brings the running total to **95 fully implemented or securely replaced, 9 partial, 50 Express-only, and 2 retired**. The gateway serves this route from Express.

**Stage 2 teacher directory attempt review update (November 30, 2026).** FastAPI implements legacy task history and detail for `GET /api/v1/teacher/students/{studentId}/attempts` and `GET /api/v1/teacher/students/{studentId}/attempts/{attemptId}`. The list returns up to 100 completed task attempts with the student's name, email, and score labels. Detail binds the requested attempt ID to the student and uses the Results Center's evaluation, weak-area, and ownership-checked Writing review data. Older records that lack a result group use a fallback with the stored evaluation and essay fields. The list falls back to native exam history when no legacy task attempts exist, and native exam detail remains available for its owning student. Express and FastAPI matched in seven local cases. This resolves the two partial routes and brings the running total to **94 fully implemented or securely replaced, 9 partial, 51 Express-only, and 2 retired**. The gateway serves both routes from Express.

**Stage 2 teacher student directory update (November 30, 2026).** FastAPI implements `GET /api/v1/teacher/students` with classroom and organization scope, search, sorting, pagination, performance metrics, and Reading, Listening, and Writing weakness summaries. It includes active students with active enrollment in the teacher's active classrooms. Express and FastAPI matched in five local directory cases. The gateway serves this route from Express.

The directory review reclassifies the existing `GET /api/v1/teacher/students/{studentId}/attempts` and `GET /api/v1/teacher/students/{studentId}/attempts/{attemptId}` routes as partial. Their FastAPI handlers use native exam records. The legacy student page expects task-attempt history and Results Center details. The updated count is **92 fully implemented or securely replaced, 11 partial, 51 Express-only, and 2 retired**. The individual plan edit and manual task-status routes still write the legacy `studentdailytasks` snapshot. Published curriculum reads and progress updates use the newer task-attempt model. Those two writes remain Express-only pending a compatibility or retirement decision.

**Stage 2 task submission update (November 30, 2026).** FastAPI implements `POST /api/v1/students/me/daily-tasks/attempts` for daily curriculum and additional practice attempts. The endpoint checks daily locks and additional-task sequences for Reading, Listening, and Writing, uses saved Writing scores tied to the student and prompt, and records submission time on the server. Retries with an idempotency key or a stable client submission timestamp reuse the saved attempt. Daily writes refresh teacher-visible progress, and a unique MongoDB index protects attempt numbering for FastAPI writes. Express and FastAPI matched in eight local cases after normalizing generated IDs and timestamps. This brings the running total to **93 fully implemented or securely replaced, 9 partial, 52 Express-only, and 2 retired**. The gateway serves this route from Express.

**Stage 2 daily-task completion update (November 30, 2026).** FastAPI implements `POST /api/v1/students/me/daily-tasks/tasks/complete`. It validates the current student's task against the published curriculum and its calendar and prerequisite locks. Repeated calls reuse the saved completion or existing daily attempt. The attempt record is the source of truth. The write refreshes the teacher-facing `student_unit_progress` projection, and a retry can repair the projection after an interrupted write without adding an attempt. Concurrent writes reject progress updates based on a smaller attempt history. Express and FastAPI matched for a first unlocked completion, missing fields, and an unpublished task. This brings the running total to **92 fully implemented or securely replaced, 9 partial, 53 Express-only, and 2 retired**. The gateway serves this route from Express.

**Stage 2 student daily curriculum update (November 30, 2026).** FastAPI now serves the published curriculum through `GET /api/v1/students/me/daily-tasks` and `GET /api/v1/students/{studentEmail}/daily-tasks`. It derives calendar and prerequisite locks, task status, and unit attempt history from completed daily attempts without updating MongoDB during the reads. The self route now returns the daily curriculum. Classroom assignments retain their existing dashboard and assignments routes. The email route allows students to access their own curriculum and teachers to access active students in their own class and organization. FastAPI and Express responses matched in five local cases. The self route was already counted, so the supported email route brings the running total to **91 fully implemented or securely replaced, 9 partial, 54 Express-only, and 2 retired**. The gateway serves both routes from Express.

**Stage 2 classroom homework update (November 30, 2026).** FastAPI implements `GET /api/v1/teacher/classes/{classId}/homework-units` and `GET /api/v1/teacher/classes/{classId}/units/{unitId}/homework`. Both return published units, completion totals, a selected unit, and student rows with scores, time, and risk flags. The overview also retains FastAPI's existing class and published-unit catalog fields. Draft units are excluded. Writing analysis flags are used only when the report belongs to the student on the row. A local comparison matched the Express fields in five cases. This resolves two partial routes and brings the running total to **90 fully implemented or securely replaced, 9 partial, 55 Express-only, and 2 retired**. The gateway serves both routes from Express.

**Stage 2 classroom attempt history update (November 30, 2026).** `GET /api/v1/teacher/classes/{classId}/students/{studentId}/attempts` now reads up to 120 completed legacy `student_task_attempts`, sorted by submission time and then creation time, newest first. The alias requires the teacher role, classroom ownership, organization scope, and active enrollment. It falls back to native exam history when the student has no completed legacy attempts. Native history remains available through the `/api/v1/examinations` route for students with both kinds of records. Local Express and FastAPI responses matched for capped history, empty history, and a removed student. This resolves one partial route and brings the running total to **88 fully implemented or securely replaced, 11 partial, 55 Express-only, and 2 retired**. The gateway serves the compatibility alias from Express.

**Stage 2 analytics update (November 30, 2026).** FastAPI implements `GET /api/v1/teacher/classes/{classId}/students/{studentId}/analytics`. Analytics reads saved snapshots from `studentanalytics` after verifying classroom ownership, active enrollment, and organization scope. Local Express and FastAPI responses matched for a saved snapshot, an absent snapshot, a missing student, and a removed student. The gateway serves the route from Express.

The route review also reclassifies two existing FastAPI routes as partial. The classroom student `/attempts` route reads native `examination_attempts` and still needs the legacy `student_task_attempts` history. The `/homework-units` route lists curriculum units and still needs the legacy selected-unit ID, student rows, and completion totals used by the teacher UI. The updated running total is **87 fully implemented or securely replaced, 12 partial, 55 Express-only, and 2 retired**. The route tables preserve the original audit classifications.

**Stage 2 progress update (November 30, 2026).** FastAPI implements `GET /api/v1/teacher/classes/{classId}/students/{studentId}/progress`. Assignments reads `student_unit_progress` after verifying classroom ownership and active enrollment. Local Express and FastAPI responses matched for populated progress, empty progress, and a removed student. The running total is **88 fully implemented or securely replaced, 10 partial, 56 Express-only, and 2 retired**. The gateway serves this endpoint from Express.

**Stage 5 update (November 30, 2026).** The gateway supports opt-in FastAPI routing for the nine Stage 1 student results GET routes. The default target remains Express. This routing change leaves the implementation counts at **87 fully implemented or securely replaced, 10 partial, 57 Express-only, and 2 retired**.

**Stage 4 update.** FastAPI provides three role-protected replacements for legacy platform-admin operations. `GET /api/v1/admin/status` replaces the shared-password access check. `GET /api/v1/admin/daily-units` and `GET /api/v1/admin/daily-units/sources` replace the corresponding curriculum reads. This brings the running total to **87 fully implemented or securely replaced, 10 partial, 57 Express-only, and 2 retired**. The new paths are available directly in FastAPI. The gateway rollout and legacy UI migration are pending.

**Stage 3 update.** FastAPI now implements `GET /api/v1/listening-tests/{testId}/parts/{partNumber}`, including legacy block ordering, audio metadata, and student progression. This brings the running total to **84 fully implemented, 10 partial, 60 Express-only, and 2 retired**. The gateway continues to send this route to Express.

**Stage 2 update.** FastAPI now implements classroom student search, student and teacher notification inboxes, both mark-as-read routes, and classroom message delivery. The six endpoints move the running total to **83 fully implemented, 10 partial, 61 Express-only, and 2 retired**. The gateway continues to serve these routes from Express.

**Post-audit update (November 28, 2026).** Stage 1 implementation is complete. It ported eight student GET endpoints to FastAPI under `/api/v1/students/me`: `/task-attempts`, `/daily-tasks/recent-completed`, `/results/history`, `/results/task-detail`, `/results`, `/results/{taskGroupId}/attempts`, `/results/{taskGroupId}/attempts/{attemptRef}`, and `/results/{taskGroupId}/writing-redirect`. The existing `/task-attempts/recent-completed` alias now reads legacy task records and retains its native exam fallback. The compound attempt route was previously classified as partial. This gives a current total of **77 fully implemented, 10 partial, 67 Express-only, and 2 retired**. The tables below preserve the November 17 audit baseline. The Stage 1 routes remain on Express at the gateway until staging comparison and cutover.

> **Legacy Denominator Definition:**  
> - **Total Legacy HTTP Endpoints in Express:** **155** (100.0% of HTTP scope)  
> - **Total Legacy WebSocket Endpoints in Express:** **1** (`WS /ws/exam-phone-lock`)  
> - **Total Legacy Network Endpoints:** **156** (155 HTTP + 1 WebSocket)  
> 
> *Note: Net-new FastAPI endpoints (such as tenant member management, invitation tokens, and teacher assignment aggregate queries) are tracked separately in Section 2.15 and do NOT inflate the legacy endpoint denominator.*

### 1.1 Status Breakdown across All 156 Legacy Network Endpoints

| Migration Category | Legacy HTTP Endpoints | Legacy WebSocket Endpoints | Total Network Endpoints | Percentage of Legacy Scope |
| :--- | :---: | :---: | :---: | :---: |
| **MIGRATED_AND_VERIFIED** | 67 | 0 | **67** | **42.95%** |
| **MIGRATED_BUT_NOT_VERIFIED** | 2 | 0 | **2** | **1.28%** |
| **PARTIALLY_MIGRATED** | 11 | 0 | **11** | **7.05%** |
| **NOT_MIGRATED** | 73 | 1 | **74** | **47.44%** |
| **INTENTIONALLY_RETIRED** | 2 | 0 | **2** | **1.28%** |
| **RECONCILED TOTAL** | **155** | **1** | **156** | **100.00%** |

### 1.2 Status Breakdown by Functional Area (Legacy Scope Only)

| Category | Total Legacy Endpoints | Migrated & Verified | Migrated Unverified | Partially Migrated | Not Migrated | Retired / Obsolete |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Authentication & Identity (`/auth`)** | 11 | 9 | 2 | 0 | 0 | 0 |
| **System & Root (`/system`, `/`)** | 3 | 2 | 0 | 1 | 0 | 0 |
| **Organizations (`/organizations`)** | 1 | 1 | 0 | 0 | 0 | 0 |
| **Teacher Classrooms & Cohorts (`/teacher/classes`)** | 15 | 10 | 0 | 1 | 4 | 0 |
| **Teacher Directory & Management (`/teacher`)** | 8 | 4 | 0 | 1 | 3 | 0 |
| **Student Classrooms & Enrollment (`/student`)** | 5 | 3 | 0 | 0 | 2 | 0 |
| **Student Profile & Activity (`/students/me`, `/users`)** | 11 | 6 | 0 | 5 | 0 | 0 |
| **Student Daily Tasks & Results (`/students/me`)** | 14 | 3 | 0 | 1 | 10 | 0 |
| **Teacher Student Management (`/students/:id`)** | 12 | 0 | 0 | 0 | 11 | 1 |
| **Listening Examinations (`/listening-*`)** | 12 | 10 | 0 | 1 | 1 | 0 |
| **Reading Examinations (`/reading`)** | 5 | 5 | 0 | 0 | 0 | 0 |
| **Writing Tasks & Evaluation (`/writing-*`)** | 15 | 14 | 0 | 0 | 0 | 1 |
| **Super Admin (`/super-admin/:password`)** | 42 | 0 | 0 | 0 | 42 | 0 |
| **Non-HTTP / WebSockets (`/ws`)** | 1 | 0 | 0 | 0 | 1 | 0 |
| **TOTAL** | **156** | **67** | **2** | **11** | **74** | **2** |

---

### 1.3 Independent Metrics: Implementation vs Verification vs Configured Routing

To prevent conflating codebase implementation with production readiness or active traffic routing, the platform tracks four distinct, non-overlapping metrics:

| Metric Dimension | Reconciled Count | Percentage of Legacy Scope | Operational Definition |
| :--- | :---: | :---: | :--- |
| **FastAPI Implementation Coverage** | **80 / 156** | **51.28%** | Endpoints with functioning Python route handlers in FastAPI (67 verified + 2 unverified + 11 partial). |
| **Automated Verification Coverage** | **67 / 156** | **42.95%** | Endpoints with dedicated, passing automated tests in the test suite according to the classification rules in this matrix. |
| **Configured FastAPI Routing Coverage** | **8 / 156** | **5.13%** | The percentage of legacy endpoints whose requests are explicitly configured to route through the gateway to FastAPI. This metric describes repository routing configuration, not verified live production traffic (currently the 8 Writing catalog read routes). |
| **Live Deployment Verification** | **0 / 156** | **0.00%** | Endpoints verified active in containerized multi-service deployment (`ielts-proxy` $\to$ `ielts-fastapi` / `ielts-server`). Status: **UNCONFIRMED / BLOCKED** due to Docker daemon unavailability. |

> **Key Operational Distinctions:**
> 1. `0/156` Live Deployment Verification means no legacy endpoints have been independently verified through the live multi-container deployment. It does **not** mean that no endpoints are operational.
> 2. The 81 test executions executed during gateway and configuration audits (e.g. gateway unit tests, JWT validation, MongoDB config guards) verify reverse proxy routing rules and infrastructure contracts; they do not establish endpoint-level verification for all 67 verified legacy endpoints. Endpoint-level verification coverage must continue to follow the evidence and classification rules in this migration matrix.
> 3. Net-new FastAPI capabilities—such as `GET /api/v1/system/info` and the modern `/api/v1/examinations/*` allowlist—are tracked independently and do NOT inflate legacy migration progress.

---

## 2. Comprehensive Endpoint Matrix

### 2.1 Authentication & Identity (`/api/v1/auth`)

| Method | Legacy Route | Legacy Controller & Service | Collections | Frontend Consumer | FastAPI Equivalent | FastAPI Module | Status | Evidence & Compatibility Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/check-email` | `authController.checkEmail` | `users` | `RegisterPage.jsx` | `POST /api/v1/auth/check-email` | `identity` | **MIGRATED_AND_VERIFIED** | Verified by `test_check_email_availability`. Returns `{ available: boolean }`. |
| `POST` | `/api/v1/auth/register` | `authController.register` | `users`, `studentprofiles` | Direct registration fallback | `POST /api/v1/auth/register` | `identity` | **MIGRATED_AND_VERIFIED** | Verified by `test_direct_registration_and_login`. Hashes with Argon2id; auto-provisions student profile. |
| `POST` | `/api/v1/auth/register/start` | `authController.startRegister` $\to$ `emailService` | `users`, `email_otps` | `RegisterPage.jsx` | `POST /api/v1/auth/register/start` | `identity` | **MIGRATED_BUT_NOT_VERIFIED** | Implemented via `StartRegisterUseCase` in FastAPI router, but currently lacks an explicit automated test call. |
| `POST` | `/api/v1/auth/register/verify-otp` | `authController.verifyRegisterOtp` | `users`, `email_otps` | `RegisterPage.jsx` | `POST /api/v1/auth/register/verify-otp` | `identity` | **MIGRATED_BUT_NOT_VERIFIED** | Implemented via `VerifyRegisterOtpUseCase` in FastAPI router, but currently lacks an explicit automated test call. |
| `POST` | `/api/v1/auth/login` | `authController.login` | `users`, `refresh_sessions` | `LoginPage.jsx` | `POST /api/v1/auth/login` | `identity` | **MIGRATED_AND_VERIFIED** | Verified by `test_direct_registration_and_login`, `test_legacy_bcrypt_verification_and_auto_upgrade`. Supports Bcrypt auto-upgrade to Argon2id. |
| `POST` | `/api/v1/auth/forgot-password` | `authController.forgotPassword` $\to$ `emailService` | `users`, `email_otps` | `ForgotPasswordPage.jsx` | `POST /api/v1/auth/forgot-password` | `identity` | **MIGRATED_BUT_NOT_VERIFIED** | Implemented via `RequestPasswordResetUseCase` in FastAPI router; integration tests seeded token directly in DB rather than invoking this endpoint. |
| `POST` | `/api/v1/auth/reset-password/verify` | `authController.verifyResetPasswordToken` | `email_otps` | `ResetPasswordPage.jsx` | `POST /api/v1/auth/reset-password/verify` | `identity` | **MIGRATED_AND_VERIFIED** | Verified by `test_password_reset_and_change_workflows`. Validates token before password submission. |
| `POST` | `/api/v1/auth/reset-password` | `authController.resetPassword` | `users`, `email_otps`, `refresh_sessions` | `ResetPasswordPage.jsx` | `POST /api/v1/auth/reset-password` | `identity` | **MIGRATED_AND_VERIFIED** | Verified by `test_password_reset_and_change_workflows`. Resets password and revokes all active sessions. |
| `POST` | `/api/v1/auth/refresh` | `authController.refreshSession` | `refresh_sessions`, `users` | `apiClient.js` | `POST /api/v1/auth/refresh` | `identity` | **MIGRATED_AND_VERIFIED** | Verified by `test_refresh_token_rotation_and_reuse_detection`. Cryptographic SHA-256 rotation with reuse revocation. |
| `POST` | `/api/v1/auth/logout` | `authController.logout` | `refresh_sessions` | `Header.jsx`, `authSession.js` | `POST /api/v1/auth/logout` | `identity` | **MIGRATED_AND_VERIFIED** | Verified by `test_logout_and_cookie_clearance`. Revokes session token in database and clears HTTP-only cookie. |
| `GET` | `/api/v1/auth/me` | `authController.getMe` | `users`, `organizations` | `authSession.js`, `App.jsx` | `GET /api/v1/auth/me` | `identity` | **MIGRATED_AND_VERIFIED** | Verified by `test_get_current_user_profile`. Returns user identity, role, and organization context. |

---

### 2.2 System & Core Infrastructure

| Method | Legacy Route | Legacy Controller & Service | Collections | Frontend Consumer | FastAPI Equivalent | FastAPI Module | Status | Evidence & Compatibility Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/` | Root inline handler in `server.js` | None | Browser/Smoke checks | `GET /` | `system` (Root) | **MIGRATED_AND_VERIFIED** | Verified by `test_root_endpoint`. Returns API status and documentation links. |
| `GET` | `/api/v1/` | `systemController.getApiIndex` | None | API discovery | `GET /api/v1/system/info` | `system` | **PARTIALLY_MIGRATED** | Conceptually superseded by net-new FastAPI endpoint `GET /api/v1/system/info` (verified by `test_system_info_endpoint`); direct legacy `/api/v1/` path itself is not mounted in FastAPI and falls back to Express. `GET /api/v1/system/info` is tracked separately as net-new and does not alter the 156 legacy denominator. |
| `GET` | `/api/v1/system/health` | `systemController.getHealth` | MongoDB ping | Load balancer/Monitor | `GET /api/v1/system/health` | `system` | **MIGRATED_AND_VERIFIED** | Verified by `test_system_health_endpoint`. Pings MongoDB and verifies Redis cache pool health. |

---

### 2.3 Organizations & Tenancy

| Method | Legacy Route | Legacy Controller & Service | Collections | Frontend Consumer | FastAPI Equivalent | FastAPI Module | Status | Evidence & Compatibility Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/organizations/search` | `organizationController.searchOrganizations` | `organizations` | `TeacherRegistrationPage.jsx` | `GET /api/v1/organizations/search` | `organizations` | **MIGRATED_AND_VERIFIED** | Verified by `test_organization_search_and_dropdown`. Prefix/text search with limit=20. |
| `POST` | *None* | *None* | `organization_invitations` | Tenant admin | `POST /api/v1/organizations/{id}/invitations` | `organizations` | **NEW_IN_FASTAPI** | Verified by `test_tenant_access_control_and_invitations`. Issues invitation token. |
| `POST` | *None* | *None* | `organization_invitations` | Invited user | `POST /api/v1/organizations/invitations/accept` | `organizations` | **NEW_IN_FASTAPI** | Verified by `test_tenant_access_control_and_invitations`. Accepts membership invitation. |

---

### 2.4 Teacher Classrooms & Educational Management (`/api/v1/teacher/*`)

| Method | Legacy Route | Legacy Controller & Service | Collections | Frontend Consumer | FastAPI Equivalent | FastAPI Module | Status | Evidence & Compatibility Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/teacher/classes` | `teacherClassController.listTeacherClasses` | `classes`, `class_memberships` | `TeacherClassesPage.jsx` | `GET /api/v1/teacher/classes` | `classrooms` | **MIGRATED_AND_VERIFIED** | Verified by `test_classroom_crud_and_overview`. Returns classrooms owned by current teacher. |
| `POST` | `/api/v1/teacher/classes` | `teacherClassController.createTeacherClass` | `classes` | `TeacherClassesPage.jsx` | `POST /api/v1/teacher/classes` | `classrooms` | **MIGRATED_AND_VERIFIED** | Verified by `test_classroom_crud_and_overview`. Validates name, schedule, sets teacher ownership. |
| `GET` | `/api/v1/teacher/classes/:classId` | `teacherClassController.getTeacherClassDetails` | `classes` | `TeacherClassOverviewPage.jsx` | `GET /api/v1/teacher/classes/{class_id}` | `classrooms` | **MIGRATED_AND_VERIFIED** | Verified by `test_classroom_crud_and_overview`. Returns single classroom with serialized aliases. |
| `PUT` | `/api/v1/teacher/classes/:classId` | `teacherClassController.updateTeacherClass` | `classes` | `TeacherClassOverviewPage.jsx` | `PUT /api/v1/teacher/classes/{class_id}` | `classrooms` | **MIGRATED_AND_VERIFIED** | Verified by `test_classroom_crud_and_overview`. Enforces teacher ownership before modification. |
| `DELETE` | `/api/v1/teacher/classes/:classId` | `teacherClassController.deleteTeacherClass` | `classes` | `TeacherClassesPage.jsx` | `DELETE /api/v1/teacher/classes/{class_id}` | `classrooms` | **MIGRATED_AND_VERIFIED** | Verified by `test_classroom_crud_and_overview`. Soft-archives classroom cohort. |
| `GET` | `/api/v1/teacher/classes/:classId/overview` | `teacherClassController.getTeacherClassOverview` | `classes`, `class_memberships` | `TeacherClassOverviewPage.jsx` | `GET /api/v1/teacher/classes/{class_id}/overview` | `classrooms` | **MIGRATED_AND_VERIFIED** | Verified by `test_classroom_crud_and_overview`. Returns cohort aggregates and student counts. |
| `GET` | `/api/v1/teacher/classes/:classId/homework-units` | `teacherClassController.getTeacherClassHomeworkUnits` | `daily_task_units`, `classroom_assignments` | `TeacherClassOverviewPage.jsx` | `GET /api/v1/teacher/classes/{class_id}/homework-units` | `assignments` | **MIGRATED_AND_VERIFIED** | Verified by `test_classroom_assignments_flow`. Enumerates assigned homework units. |
| `GET` | `/api/v1/teacher/classes/:classId/units/:unitId/homework` | `teacherClassController.getTeacherClassUnitHomework` | `daily_task_units` | `teacherService.getTeacherClassUnitHomework` | *None* | `assignments` | **PARTIALLY_MIGRATED** | Covered by `GET /teacher/classes/{id}/homework-units`; specific sub-unit route alias is missing. |
| `GET` | `/api/v1/teacher/classes/:classId/students` | `teacherClassController.listTeacherClassStudents` | `class_memberships`, `users`, `studentprofiles` | `TeacherClassOverviewPage.jsx` | `GET /api/v1/teacher/classes/{class_id}/students` | `enrollment` | **MIGRATED_AND_VERIFIED** | Verified by `test_enrollment_lifecycle_and_duplicate_suppression`. Lists enrolled students. |
| `GET` | `/api/v1/teacher/classes/:classId/students/search` | `teacherClassController.searchStudentsForTeacherClass` | `users`, `class_memberships` | `TeacherClassOverviewPage.jsx` | *None* | `enrollment` | **NOT_MIGRATED** | Teacher search for students to add to a class by query string `?q=...`. |
| `POST` | `/api/v1/teacher/classes/:classId/students/invite` | `teacherClassController.inviteStudentToTeacherClass` | `class_memberships`, `class_join_requests` | `TeacherClassOverviewPage.jsx` | `POST /api/v1/teacher/classes/{class_id}/students/invite` | `enrollment` | **MIGRATED_AND_VERIFIED** | Verified by `test_enrollment_lifecycle_and_duplicate_suppression`. Idempotent invitation. |
| `DELETE` | `/api/v1/teacher/classes/:classId/students/:studentId` | `teacherClassController.removeStudentFromTeacherClass` | `class_memberships` | `TeacherClassOverviewPage.jsx` | `DELETE /api/v1/teacher/classes/{class_id}/students/{student_id}` | `enrollment` | **MIGRATED_AND_VERIFIED** | Verified by `test_enrollment_lifecycle_and_duplicate_suppression`. Teacher ejections. |
| `POST` | `/api/v1/teacher/classes/:classId/message` | `teacherClassController.sendMessageToTeacherClass` | `notifications` | `TeacherClassOverviewPage.jsx` | *None* | `notifications` | **NOT_MIGRATED** | Broadcasts announcements/notifications to all enrolled class members. |
| `GET` | `/api/v1/teacher/classes/:classId/students/:studentId/progress` | `teacherClassController.getTeacherClassStudentProgress` | `student_daily_task_progress` | `TeacherStudentDetailPage.jsx` | *None* | `daily_tasks` | **NOT_MIGRATED** | Student homework task completion progress within a specific class. |
| `GET` | `/api/v1/teacher/classes/:classId/students/:studentId/attempts` | `teacherClassController.getTeacherClassStudentAttempts` | `examination_attempts` | `TeacherStudentDetailPage.jsx` | `GET /api/v1/teacher/classes/{class_id}/students/{student_id}/attempts` | `examinations` | **MIGRATED_AND_VERIFIED** | Verified by `test_teacher_examination_review_endpoints`. Validates class ownership. |
| `GET` | `/api/v1/teacher/classes/:classId/students/:studentId/analytics` | `teacherClassController.getTeacherClassStudentAnalytics` | `student_analytics` | `TeacherStudentDetailPage.jsx` | *None* | `analytics` | **NOT_MIGRATED** | Returns cohort student performance breakdown. |

---

### 2.5 Teacher Profile & Directory (`/api/v1/teacher/*`)

| Method | Legacy Route | Legacy Controller & Service | Collections | Frontend Consumer | FastAPI Equivalent | FastAPI Module | Status | Evidence & Compatibility Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/teacher/me/profile` | `teacherClassController.getMyTeacherProfile` | `users`, `teacher_profiles` | `TeacherProfilePage.jsx` | `GET /api/v1/teacher/me/profile` | `profiles` | **MIGRATED_AND_VERIFIED** | Verified by `test_teacher_profile_and_phone_exemption`. Returns bio, subject, and organization. |
| `PATCH` | `/api/v1/teacher/me/profile` | `teacherClassController.updateMyTeacherProfile` | `users`, `teacher_profiles` | `TeacherProfilePage.jsx` | `PATCH /api/v1/teacher/me/profile` | `profiles` | **MIGRATED_AND_VERIFIED** | Verified by `test_teacher_profile_and_phone_exemption`. Updates bio and subject. |
| `PATCH` | `/api/v1/teacher/me/profile/password` | `teacherClassController.updateTeacherAccountPassword` | `users` | `TeacherProfilePage.jsx` | *None* (uses `POST /auth/change-password`) | `identity` | **PARTIALLY_MIGRATED** | Consolidated to `POST /api/v1/auth/change-password`. Missing legacy route alias. |
| `PATCH` | `/api/v1/teacher/students/:studentId/phone-exemption` | `teacherClassController.setStudentPhoneExemption` | `users`, `studentprofiles` | `TeacherStudentsPage.jsx` | `PATCH /api/v1/teacher/students/{student_id}/phone-exemption` | `profiles` | **MIGRATED_AND_VERIFIED** | Verified by `test_teacher_profile_and_phone_exemption`. Sets student phone lock mode. |
| `GET` | `/api/v1/teacher/students` | `teacherStudentDirectoryController.getTeacherStudents` | `class_memberships`, `users` | `TeacherStudentsPage.jsx` | *None* | `enrollment` | **NOT_MIGRATED** | Organization-wide directory of all students accessible to the teacher. |
| `GET` | `/api/v1/teacher/students/:studentId/attempts` | `teacherStudentDirectoryController.getTeacherStudentAttempts` | `examination_attempts` | `TeacherStudentsPage.jsx` | `GET /api/v1/teacher/students/{student_id}/attempts` | `examinations` | **MIGRATED_AND_VERIFIED** | Verified by `test_teacher_examination_review_endpoints`. Lists up to 120 past attempts. |
| `GET` | `/api/v1/teacher/students/:studentId/attempts/:attemptId` | `teacherStudentDirectoryController.getTeacherStudentAttemptDetail` | `examination_attempts` | `TeacherStudentDetailPage.jsx` | `GET /api/v1/teacher/students/{student_id}/attempts/{attempt_id}` | `examinations` | **MIGRATED_AND_VERIFIED** | Verified by `test_teacher_examination_review_endpoints`. Returns full question review. |
| `GET` | `/api/v1/teacher/notifications` | `teacherClassController.listTeacherNotifications` | `notifications` | Teacher navigation | *None* | `notifications` | **NOT_MIGRATED** | Teacher notification inbox. |
| `PATCH` | `/api/v1/teacher/notifications/:notificationId/read` | `teacherClassController.markTeacherNotificationRead` | `notifications` | Teacher navigation | *None* | `notifications` | **NOT_MIGRATED** | Marks teacher notification as read. |

---

### 2.6 Student Classroom Memberships (`/api/v1/student/*`)

| Method | Legacy Route | Legacy Controller & Service | Collections | Frontend Consumer | FastAPI Equivalent | FastAPI Module | Status | Evidence & Compatibility Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/student/classes/memberships` | `teacherClassController.listMyClassMemberships` | `class_memberships`, `classes` | `studentService.getMyClassMemberships` | `GET /api/v1/student/classes/memberships` | `enrollment` | **MIGRATED_AND_VERIFIED** | Verified by `test_enrollment_lifecycle_and_duplicate_suppression`. Returns active cohort and invitations. |
| `POST` | `/api/v1/student/class-join-requests/:requestId/respond` | `teacherClassController.respondToClassJoinRequest` | `class_join_requests`, `class_memberships` | `StudentDashboardPage.jsx` | `POST /api/v1/student/class-join-requests/{request_id}/respond` | `enrollment` | **MIGRATED_AND_VERIFIED** | Verified by `test_enrollment_lifecycle_and_duplicate_suppression`. Accept/reject invitation. |
| `POST` | `/api/v1/student/classes/:classId/leave` | `teacherClassController.leaveMyClass` | `class_memberships` | `StudentDashboardPage.jsx` | `POST /api/v1/student/classes/{class_id}/leave` | `enrollment` | **MIGRATED_AND_VERIFIED** | Verified by `test_enrollment_lifecycle_and_duplicate_suppression`. Student voluntary exit. |
| `GET` | `/api/v1/student/notifications` | `teacherClassController.listMyNotifications` | `notifications` | `studentService.getMyNotifications` | *None* | `notifications` | **NOT_MIGRATED** | Student notification inbox. |
| `PATCH` | `/api/v1/student/notifications/:notificationId/read` | `teacherClassController.markNotificationRead` | `notifications` | `studentService.markMyNotificationRead` | *None* | `notifications` | **NOT_MIGRATED** | Marks student notification as read. |

---

### 2.7 Student Profile, Dashboard, & Study Activity (`/api/v1/students/me/*`, `/api/v1/users/*`)

| Method | Legacy Route | Legacy Controller & Service | Collections | Frontend Consumer | FastAPI Equivalent | FastAPI Module | Status | Evidence & Compatibility Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/students/me/profile` | `studentController.getMyStudentProfile` | `users`, `studentprofiles` | `StudentProfilePage.jsx` | `GET /api/v1/students/me/profile` | `profiles` | **MIGRATED_AND_VERIFIED** | Verified by `test_student_profile_lifecycle`. Returns bio, targetBand, phoneExemption. |
| `PATCH` | `/api/v1/students/me/profile` | `studentController.updateMyAccountProfile` | `users`, `studentprofiles` | `StudentProfilePage.jsx` | `PATCH /api/v1/students/me/profile` | `profiles` | **MIGRATED_AND_VERIFIED** | Verified by `test_student_profile_lifecycle`. Updates profile fields. |
| `POST` | `/api/v1/students/me/profile/email/request-otp` | `studentController.requestChangeEmail` | `email_otps` | `StudentProfilePage.jsx` | *None* | `identity` | **PARTIALLY_MIGRATED** | Identity handles OTPs, but dedicated student email change flow is not exposed. |
| `POST` | `/api/v1/students/me/profile/email/verify-otp` | `studentController.verifyChangeEmailOtp` | `users`, `email_otps` | `StudentProfilePage.jsx` | *None* | `identity` | **PARTIALLY_MIGRATED** | See above. |
| `PATCH` | `/api/v1/students/me/profile/password` | `studentController.updateMyAccountPassword` | `users` | `StudentProfilePage.jsx` | *None* (uses `POST /auth/change-password`) | `identity` | **PARTIALLY_MIGRATED** | Consolidated to `POST /api/v1/auth/change-password`. Missing legacy route alias. |
| `POST` | `/api/v1/students/me/study-activity/visit` | `studentController.markMyStudyVisit` | `users.studyHeatmap` | `StudentDashboardPage.jsx` | `POST /api/v1/students/me/study-activity/events` | `study_activity` | **PARTIALLY_MIGRATED** | Superseded by unified events endpoint with `eventType="visit"`. Legacy route alias missing. |
| `POST` | `/api/v1/students/me/study-activity/task-time` | `studentController.addMyTaskStudyTime` | `users.studyHeatmap` | `StudentDashboardPage.jsx` | `POST /api/v1/students/me/study-activity/events` | `study_activity` | **PARTIALLY_MIGRATED** | Superseded by unified events endpoint with `eventType="task_time"`. Legacy route alias missing. |
| `GET` | `/api/v1/students/me/study-activity/heatmap` | `studentController.getMyStudyHeatmap` | `study_activities`, `users` | `StudentActivityHeatmap.jsx` | `GET /api/v1/students/me/study-activity/heatmap` | `study_activity` | **MIGRATED_AND_VERIFIED** | Verified by `test_study_activity_recording_and_heatmaps`. Multi-year aggregation. |
| `GET` | `/api/v1/users/me/heatmap` | `userController.getMyHeatmap` | `users.studyHeatmap` | `studentService.getMyHeatmap` | `GET /api/v1/users/me/heatmap` | `study_activity` | **MIGRATED_AND_VERIFIED** | Verified by `test_study_activity_recording_and_heatmaps`. Legacy alias maintained. |
| `POST` | `/api/v1/users/me/heatmap/day` | `userController.upsertMyHeatmapDay` | `users.studyHeatmap` | `studentService.upsertHeatmapDay` | *None* | `study_activity` | **PARTIALLY_MIGRATED** | Legacy client-side day increment superseded by server events; direct manual day upsert missing. |

---

### 2.8 Student Daily Tasks, Analytics & Results Center (`/api/v1/students/me/*`)

| Method | Legacy Route | Legacy Controller & Service | Collections | Frontend Consumer | FastAPI Equivalent | FastAPI Module | Status | Evidence & Compatibility Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/students/me/dashboard` | `studentController.getMyStudentDashboard` | `users`, `studentprofiles`, `classes`, `student_daily_tasks`, `class_memberships` | `StudentDashboardPage.jsx` | `GET /api/v1/students/me/dashboard` | `profiles` | **MIGRATED_AND_VERIFIED** | Verified by `test_student_dashboard`. Composite dashboard with dual modern/legacy keys (`stats`, `activeClass`, `todayTasks`, `recentAttempts`, `profile`, `dailyTasks`, `heatmap`). |
| `GET` | `/api/v1/students/me/daily-tasks` | `studentController.getMyStudentDailyTasks` | `student_daily_tasks`, `daily_task_units` | `StudentDailyTasksPage.jsx` | `GET /api/v1/students/me/daily-tasks` | `profiles` | **MIGRATED_AND_VERIFIED** | Verified by `test_student_dashboard`. Structured curriculum units payload `{ "units": [...] }`. |
| `GET` | `/api/v1/students/me/daily-tasks/recent-completed` | `studentController.getMyRecentCompletedDailyTasks` | `student_task_attempts` | `StudentRecentCompleted.jsx` | *None* | `daily_tasks` | **NOT_MIGRATED** | Returns recent task completions (up to limit=40). |
| `GET` | `/api/v1/students/me/task-attempts/recent-completed` | Alias to above | `student_task_attempts`, `examination_attempts` | `studentService.getRecentCompletedTasks` | `GET /api/v1/students/me/task-attempts/recent-completed` | `profiles` | **MIGRATED_AND_VERIFIED** | Verified by `test_student_dashboard`. Returns `{ "count": int, "items": [...] }` for completed exam tasks. |
| `GET` | `/api/v1/students/me/task-attempts` | `studentController.listMyTaskAttempts` | `student_task_attempts` | `StudentTaskResultHistoryPage.jsx` | *None* | `daily_tasks` | **NOT_MIGRATED** | Complete log of student daily task attempts. |
| `GET` | `/api/v1/students/me/results` | `studentController.listMyResultsCenterGroups` $\to$ `resultsCenterService` | `student_task_attempts`, `listening_attempts`, `reading_full_test_attempts` | `StudentResultsPage.jsx` | *None* | `results_center` | **NOT_MIGRATED** | Aggregated results center grouped by skill (Listening, Reading, Writing Task 1, Task 2). |
| `GET` | `/api/v1/students/me/results/:taskGroupId/attempts` | `studentController.listMyResultsCenterTaskAttempts` | attempts collections | `StudentResultsPage.jsx` | *None* | `results_center` | **NOT_MIGRATED** | Enumerates historical attempts for a specific task or test ID. |
| `GET` | `/api/v1/students/me/results/:taskGroupId/attempts/:attemptRef` | `studentController.getMyResultsCenterAttemptDetail` | attempts collections | `StudentResultsPage.jsx` | `GET /api/v1/examinations/attempts/{attempt_id}/result` | `examinations` | **PARTIALLY_MIGRATED** | FastAPI retrieves result by attempt UUID; compound taskGroupId + attemptRef route missing. |
| `GET` | `/api/v1/students/me/results/:taskGroupId/writing-redirect` | `studentController.getMyResultsCenterWritingRedirect` | `writing_task1_analyses`, `writing_task2_analyses` | `StudentResultsPage.jsx` | *None* | `results_center` | **NOT_MIGRATED** | Redirects student from results center item to the detailed AI analysis report page. |
| `GET` | `/api/v1/students/me/results/history` | `studentController.listMyTaskResultHistory` | `student_task_attempts` | `StudentTaskResultHistoryPage.jsx` | *None* | `results_center` | **NOT_MIGRATED** | Timeline view of all historical task scores. |
| `GET` | `/api/v1/students/me/results/task-detail` | `studentController.getMyTaskResultDetail` | `student_task_attempts` | `StudentTaskResultHistoryPage.jsx` | *None* | `results_center` | **NOT_MIGRATED** | Granular question-level detail for a past daily task attempt. |
| `POST` | `/api/v1/students/me/daily-tasks/attempts` | `studentController.createMyDailyTaskAttempt` | `student_task_attempts`, `student_daily_tasks` | `StudentListeningBlockPage.jsx`, `StudentReadingPassageTaskPage.jsx` | *None* | `daily_tasks` | **NOT_MIGRATED** | Persists student daily task attempt score and marks progress in unit. |
| `POST` | `/api/v1/students/me/daily-tasks/tasks/complete` | `studentController.markMyDailyTaskCompleted` | `student_daily_tasks` | Student task runner | *None* | `daily_tasks` | **NOT_MIGRATED** | Marks a daily task unit as completed. |
| `GET` | `/api/v1/students/me/analytics` | `studentController.getMyStudentAnalytics` $\to$ `studentAnalyticsService` | `student_analytics`, `student_task_attempts` | `StudentAnalyticsPage.jsx` | *None* | `analytics` | **NOT_MIGRATED** | Complex analytics calculation (weekly/monthly/all-time band trends, skill radar, weakness tags). |

---

### 2.9 Teacher Student Directory Management (`/api/v1/students/*`)

| Method | Legacy Route | Legacy Controller & Service | Collections | Frontend Consumer | FastAPI Equivalent | FastAPI Module | Status | Evidence & Compatibility Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/students/` | `studentController.listStudents` | `users`, `studentprofiles` | Legacy teacher admin | *None* | `enrollment` | **NOT_MIGRATED** | Unpaginated list of students. Superseded by `/teacher/classes/:id/students`. |
| `POST` | `/api/v1/students/:studentId/seed` | `studentController.seedStudentData` | `student_daily_tasks`, `student_task_attempts` | Test fixture seeder | *None* | *None* | **INTENTIONALLY_RETIRED** | Insecure test seeding endpoint exposed in production Express routing. |
| `GET` | `/api/v1/students/:studentId/profile` | `studentController.getStudentProfile` | `users`, `studentprofiles` | Teacher student inspect | *None* | `profiles` | **NOT_MIGRATED** | Teacher inspection of student profile. |
| `PUT` | `/api/v1/students/:studentId/profile` | `studentController.updateStudentProfile` | `studentprofiles` | Teacher student edit | *None* | `profiles` | **NOT_MIGRATED** | Teacher edits student target band or subscription. |
| `GET` | `/api/v1/students/:studentId/daily-tasks` | `studentController.getStudentDailyTasks` | `student_daily_tasks` | Teacher student inspect | *None* | `daily_tasks` | **NOT_MIGRATED** | Teacher inspects student's daily task curriculum. |
| `PUT` | `/api/v1/students/:studentId/daily-tasks` | `studentController.updateStudentDailyTasks` | `student_daily_tasks` | Teacher curriculum edit | *None* | `daily_tasks` | **NOT_MIGRATED** | Teacher customizes student daily task plan. |
| `PATCH` | `/api/v1/students/:studentId/daily-tasks/units/:unitId/tasks/:taskId/status` | `studentController.updateTaskStatus` | `student_daily_tasks` | Teacher manual grading | *None* | `daily_tasks` | **NOT_MIGRATED** | Teacher overrides status of a daily task. |
| `GET` | `/api/v1/students/:studentId/analytics` | `studentController.getStudentAnalytics` | `student_analytics` | `TeacherStudentDetailPage.jsx` | *None* | `analytics` | **NOT_MIGRATED** | Teacher views detailed analytics for a student. |
| `PUT` | `/api/v1/students/:studentId/analytics` | `studentController.updateStudentAnalytics` | `student_analytics` | Admin sync | *None* | `analytics` | **NOT_MIGRATED** | Overrides student analytics document. |
| `POST` | `/api/v1/students/:studentId/study-activity/visit` | `studentController.markStudyVisit` | `users.studyHeatmap` | Admin/Teacher proxy | *None* | `study_activity` | **NOT_MIGRATED** | Teacher logs visit on behalf of student. |
| `POST` | `/api/v1/students/:studentId/study-activity/task-time` | `studentController.addTaskStudyTime` | `users.studyHeatmap` | Admin/Teacher proxy | *None* | `study_activity` | **NOT_MIGRATED** | Teacher logs task time on behalf of student. |
| `GET` | `/api/v1/students/:studentId/study-activity/heatmap` | `studentController.getStudyHeatmap` | `users.studyHeatmap` | Teacher student inspect | *None* | `study_activity` | **NOT_MIGRATED** | Teacher views student activity heatmap. |

---

### 2.10 Listening Examinations & Practice (`/api/v1/listening-*`)

| Method | Legacy Route | Legacy Controller & Service | Collections | Frontend Consumer | FastAPI Equivalent | FastAPI Module | Status | Evidence & Compatibility Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/listening-tests` | `listeningTestController.listListeningTests` | `listening_tests` | `StudentListeningFullTestsPage.jsx` | `GET /api/v1/listening-tests` | `examinations` (catalog) | **MIGRATED_AND_VERIFIED** | Verified by `test_content_library`. Test catalog browsing with pagination and status filters. |
| `GET` | `/api/v1/listening-tests/part-groups` | `listeningTestController.listListeningPartGroups` | `listening_tests`, `listening_blocks` | `StudentListeningByPartPage.jsx` | `GET /api/v1/listening-tests/part-groups` | `examinations` (catalog) | **MIGRATED_AND_VERIFIED** | Verified by `test_content_library`. Groups listening tests by Parts 1–4 with total blocks and audio status. |
| `GET` | `/api/v1/listening-tests/:testId` | `listeningTestController.getListeningTestById` | `listening_tests`, `listening_blocks` | `StudentListeningFullTestDetailPage.jsx` | `GET /api/v1/listening-tests/{test_id}` | `examinations` (catalog) | **MIGRATED_AND_VERIFIED** | Verified by `test_content_library`. Hydrated listening test with ordered parts, blocks, and audio status. |
| `GET` | `/api/v1/listening-tests/:testId/parts/:partNumber` | `listeningTestController.getListeningTestPartById` | `listening_tests`, `listening_blocks` | `StudentListeningByPartPage.jsx` | *None* | `content` | **NOT_MIGRATED** | Practice by part without starting full exam. |
| `POST` | `/api/v1/listening-tests/:testId/submit` | `listeningTestController.submitListeningTestAttempt` | `listening_attempts`, `users.studyHeatmap` | `StudentListeningFullTestDetailPage.jsx` | `POST /api/v1/listening-tests/{test_id}/submit` & `POST /api/v1/examinations/attempts/{id}/submit` | `examinations` | **MIGRATED_AND_VERIFIED** | Verified by `test_legacy_listening_submit_endpoint_compatibility`. Superseded with server objective scoring and band conversion. |
| `GET` | `/api/v1/listening-blocks/families` | `listeningBlockController.listListeningQuestionFamilies` | `listening_blocks` | `StudentListeningFamilyPage.jsx` | `GET /api/v1/listening-blocks/families` | `examinations` (catalog) | **MIGRATED_AND_VERIFIED** | Verified by `test_content_library`. Distinct question types with total block counts. |
| `GET` | `/api/v1/listening-blocks/practice` | `listeningBlockController.listListeningPracticeBlocks` | `listening_blocks` | `StudentListeningFamilyPage.jsx` | `GET /api/v1/listening-blocks/practice` | `examinations` (catalog) | **MIGRATED_AND_VERIFIED** | Verified by `test_content_library`. Practice blocks filtered by question family and block type. |
| `GET` | `/api/v1/listening-blocks/:blockId/audio` | `listeningBlockController.streamListeningBlockAudio` $\to$ `audioStream.js` | `listening_audios` | HTML5 audio players | `GET /api/v1/listening-blocks/{block_id}/audio` | `examinations` | **MIGRATED_AND_VERIFIED** | Verified by `test_audio_delivery_compatibility_and_range_requests`. HTTP 206 byte-range streaming. |
| `GET` | `/api/v1/listening-blocks/:blockId/attempts/latest` | `listeningBlockController.getLatestListeningBlockAttempt` | `listening_attempts` | `StudentListeningBlockPage.jsx` | `GET /api/v1/examinations/attempts/active` | `examinations` | **PARTIALLY_MIGRATED** | Returns in-flight active session. Completed block attempt retrieval missing. |
| `POST` | `/api/v1/listening-blocks/:blockId/submit` | `listeningBlockController.submitListeningBlockAttempt` | `listening_attempts` | `StudentListeningBlockPage.jsx` | `POST /api/v1/listening-blocks/{block_id}/submit` | `examinations` | **MIGRATED_AND_VERIFIED** | Verified by `test_content_library`. Legacy submission alias supporting client-graded and attempt submission formats. |
| `GET` | `/api/v1/listening-blocks/:blockId` | `listeningBlockController.getListeningBlockById` | `listening_blocks` | `StudentListeningBlockPage.jsx` | `GET /api/v1/listening-blocks/{block_id}` | `examinations` (catalog) | **MIGRATED_AND_VERIFIED** | Verified by `test_content_library`. Single block detail with questions and audio metadata. |
| `GET` | `/api/v1/listening-blocks` | `listeningBlockController.listListeningBlocks` | `listening_blocks` | Practice catalog | `GET /api/v1/listening-blocks` | `examinations` (catalog) | **MIGRATED_AND_VERIFIED** | Verified by `test_content_library`. Paginated block catalog with audio and question counts. |

---

### 2.11 Reading Examinations & Practice (`/api/v1/reading/*`)

| Method | Legacy Route | Legacy Controller & Service | Collections | Frontend Consumer | FastAPI Equivalent | FastAPI Module | Status | Evidence & Compatibility Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/reading/full-tests` | `readingController.listFullReadingTests` | `reading_tests`, `reading_passages`, `reading_blocks` | `StudentReadingFullTestsPage.jsx` | `GET /api/v1/reading/full-tests` | `examinations` (catalog) | **MIGRATED_AND_VERIFIED** | Verified by `test_content_library`. Catalog of 3-passage full reading tests with ordered passages, blocks, and counts. |
| `GET` | `/api/v1/reading/full-tests/:testId` | `readingController.getFullReadingTestById` | `reading_tests`, `reading_passages`, `reading_blocks` | `StudentTestStartPage.jsx` | `GET /api/v1/reading/full-tests/{test_id}` | `examinations` (catalog) | **MIGRATED_AND_VERIFIED** | Verified by `test_content_library`. Multi-collection hydration with passages and blocks. |
| `POST` | `/api/v1/reading/full-tests/:testId/submit` | `readingController.submitFullReadingTestAttempt` | `reading_full_test_attempts`, `users.studyHeatmap` | `StudentReadingPassageTaskPage.jsx` | `POST /api/v1/reading/full-tests/{test_id}/submit` | `examinations` | **MIGRATED_AND_VERIFIED** | Verified by `test_content_library`. Legacy submission alias supporting client-graded and attempt submission formats. |
| `GET` | `/api/v1/reading/passages-with-blocks` | `readingController.listReadingPassagesWithBlocks` | `reading_passages`, `reading_blocks` | `StudentReadingByPassagePage.jsx` | `GET /api/v1/reading/passages-with-blocks` | `examinations` (catalog) | **MIGRATED_AND_VERIFIED** | Verified by `test_content_library`. Aggregated passages with blocks for by-passage student practice. |
| `GET` | `/api/v1/reading/practice` | `readingController.listReadingPracticeGroups` | `reading_blocks`, `reading_passages` | `StudentReadingPracticePage.jsx` | `GET /api/v1/reading/practice` | `examinations` (catalog) | **MIGRATED_AND_VERIFIED** | Verified by `test_content_library`. Family-level and block-type reading practice filtering. |

---

### 2.12 Writing Tasks & AI Evaluation (`/api/v1/writing-*`)

| Method | Legacy Route | Legacy Controller & Service | Collections | Frontend Consumer | FastAPI Equivalent | FastAPI Module | Status | Evidence & Compatibility Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/writing-task1/items` | `writingTask1Controller.listWritingTask1Items` | `writing_task1_items` | `StudentWritingTask1Page.jsx` | `GET /writing-task1/items` | `writing` | **MIGRATED_AND_VERIFIED** | Verified by `test_catalog_task1_and_visual_endpoints`. Visual prompt catalog with pagination and visual type filtering. |
| `GET` | `/api/v1/writing-task1/items/:itemId` | `writingTask1Controller.getWritingTask1ItemById` | `writing_task1_items` | `StudentWritingTask1TaskPage.jsx` | `GET /writing-task1/items/{item_id}` | `writing` | **MIGRATED_AND_VERIFIED** | Verified by `test_catalog_task1_and_visual_endpoints`. Specific Writing Task 1 prompt and asset reference. |
| `GET` | `/api/v1/writing-task1/visuals/:imageId` | `writingTask1Controller.streamWritingTask1Visual` | `writing_task1_visuals` | `StudentWritingTask1TaskPage.jsx` | `GET /writing-task1/visuals/{image_id}` | `writing` | **MIGRATED_AND_VERIFIED** | Verified by `test_catalog_task1_and_visual_endpoints`. Streams PNG/JPEG visual prompt from MongoDB BSON `$binary` with caching headers. |
| `POST` | `/api/v1/writing-task1/analyses` | `writingTask1AnalysisController.createWritingTask1Analysis` $\to$ `writingAiEvaluationService` | `writing_submissions`, `writing_evaluation_jobs`, `writing_evaluation_results` | `StudentWritingTask1TaskPage.jsx` | `POST /writing-task1/analyses` | `writing` | **MIGRATED_AND_VERIFIED** | Verified by `test_http_submit_task1_and_get_analysis`. Immutable submission creation, evaluation job, Cambridge band scoring, and structured feedback. |
| `GET` | `/api/v1/writing-task1/analyses/:analysisId` | `writingTask1AnalysisController.getWritingTask1AnalysisById` | `writing_submissions`, `writing_evaluation_jobs`, `writing_evaluation_results` | `StudentWritingTask1TaskPage.jsx` | `GET /writing-task1/analyses/{analysis_id}` | `writing` | **MIGRATED_AND_VERIFIED** | Verified by `test_http_submit_task1_and_get_analysis` & `test_http_student_isolation_forbidden`. Retrieves graded diagnostic report, score breakdown, and error spans with student ownership checks. |
| `GET` | `/api/v1/writing-task2/items` | `writingTask2Controller.listWritingTask2Items` | `writing_task2_items` | `StudentWritingTask2Page.jsx` | `GET /writing-task2/items` | `writing` | **MIGRATED_AND_VERIFIED** | Verified by `test_catalog_task2_and_opinion_endpoints`. Essay prompt catalog with essay type filtering. |
| `GET` | `/api/v1/writing-task2/items/:itemId` | `writingTask2Controller.getWritingTask2ItemById` | `writing_task2_items` | `StudentWritingTask2TaskPage.jsx` | `GET /writing-task2/items/{item_id}` | `writing` | **MIGRATED_AND_VERIFIED** | Verified by `test_catalog_task2_and_opinion_endpoints`. Specific Writing Task 2 prompt item. |
| `POST` | `/api/v1/writing-task2/analyses` | `writingTask2AnalysisController.createWritingTask2Analysis` $\to$ `writingAiEvaluationService` | `writing_submissions`, `writing_evaluation_jobs`, `writing_evaluation_results` | `StudentWritingTask2TaskPage.jsx` | `POST /writing-task2/analyses` | `writing` | **MIGRATED_AND_VERIFIED** | Verified by `test_multiple_legitimate_attempts_for_same_task`, `test_idempotency_key_deduplication`, and `test_essay_text_max_length_validation`. Evaluates Task 2 essay across 4 Cambridge criteria with immutable snapshot and mock evaluator. |
| `GET` | `/api/v1/writing-task2/analyses/:analysisId` | `writingTask2AnalysisController.getWritingTask2AnalysisById` | `writing_submissions`, `writing_evaluation_jobs`, `writing_evaluation_results` | `StudentWritingTask2ResultPage.jsx` | `GET /writing-task2/analyses/{analysis_id}` | `writing` | **MIGRATED_AND_VERIFIED** | Verified by `test_http_student_isolation_forbidden`. Retrieves graded diagnostic report and criteria scores for Task 2 essay. |
| `GET` | `/api/v1/writing-task2-opinion/` | `writingTask2OpinionController.listWritingTask2Opinions` | `writing_task2_opinions` | `StudentWritingTask2Page.jsx` | `GET /writing-task2-opinion/` | `writing` | **MIGRATED_AND_VERIFIED** | Verified by `test_catalog_task2_and_opinion_endpoints`. Paginated opinion essay topic bank. |
| `GET` | `/api/v1/writing-task2-opinion/structure` | `writingTask2OpinionController.getWritingTask2OpinionStructure` | Schema definition | Writing study guide | `GET /writing-task2-opinion/structure` | `writing` | **MIGRATED_AND_VERIFIED** | Verified by `test_catalog_task2_and_opinion_endpoints`. Band-9 essay structural templates and transitions. |
| `POST` | `/api/v1/writing-task2-opinion/initialize` | `writingTask2OpinionController.initializeWritingTask2OpinionCollection` | `writing_task2_opinions` | Dev seeder | *None* | *None* | **INTENTIONALLY_RETIRED** | Insecure database collection initializer exposed in public HTTP API. |
| `POST` | `/api/v1/writing-task2-opinion/analyses` | Alias to `writingTask2AnalysisController.createWritingTask2Analysis` | `writing_submissions`, `writing_evaluation_jobs`, `writing_evaluation_results` | `StudentWritingTask2TaskPage.jsx` | `POST /writing-task2-opinion/analyses` | `writing` | **MIGRATED_AND_VERIFIED** | Verified by `test_http_legacy_opinion_analyses_alias`. Evaluates opinion essay via AI evaluation pipeline (legacy alias). |
| `GET` | `/api/v1/writing-task2-opinion/analyses/:analysisId` | Alias to `writingTask2AnalysisController.getWritingTask2AnalysisById` | `writing_submissions`, `writing_evaluation_jobs`, `writing_evaluation_results` | `StudentWritingTask2ResultPage.jsx` | `GET /writing-task2-opinion/analyses/{analysis_id}` | `writing` | **MIGRATED_AND_VERIFIED** | Verified by `test_http_legacy_opinion_analyses_alias`. Retrieves opinion essay evaluation (legacy alias). |
| `GET` | `/api/v1/writing-task2-opinion/:essayId` | `writingTask2OpinionController.getWritingTask2OpinionByEssayId` | `writing_task2_opinions` | `StudentWritingTask2TaskPage.jsx` | `GET /writing-task2-opinion/{essay_id}` | `writing` | **MIGRATED_AND_VERIFIED** | Verified by `test_catalog_task2_and_opinion_endpoints`. Returns specific opinion essay prompt and model answers. |

---

### 2.13 Super Admin Administration (`/api/v1/super-admin/:password/*`)

> [!WARNING]
> All 42 legacy super-admin endpoints pass credentials as a plain-text URL parameter (`/:password`) without JWT or tenant context. In FastAPI, administrative operations must be protected by `platform_admin` RBAC. None of the Express super-admin routes have been ported to FastAPI.

| Method | Legacy Route | Legacy Capability & Collections | FastAPI Status | Target Architecture Requirement |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/super-admin/:password` | Validates super admin password | **NOT_MIGRATED** | Replace with standard `GET /api/v1/admin/status` with `platform_admin` role guard. |
| `GET` | `/api/v1/super-admin/:password/listening` | Lists binary audio metadata in `listening_audios` | **NOT_MIGRATED** | Move to Admin Media module. |
| `POST` | `/api/v1/super-admin/:password/listening` | Uploads binary MP3 into `listening_audios` | **NOT_MIGRATED** | Move to Admin Media module with S3 object storage upload. |
| `POST` | `/api/v1/super-admin/:password/listening/blocks/extract` | OCR image extraction for listening questions | **NOT_MIGRATED** | Move to Admin AI Ingestion service. |
| `POST` | `/api/v1/super-admin/:password/listening/blocks` | Upserts listening block in `listening_blocks` | **NOT_MIGRATED** | Move to Admin Content module. |
| `GET` | `/api/v1/super-admin/:password/listening/blocks` | Lists listening blocks for admin review | **NOT_MIGRATED** | Move to Admin Content module. |
| `GET` | `/api/v1/super-admin/:password/listening/tests` | Lists listening tests | **NOT_MIGRATED** | Move to Admin Content module. |
| `POST` | `/api/v1/super-admin/:password/listening/tests` | Saves listening test structure | **NOT_MIGRATED** | Move to Admin Content module. |
| `GET` | `/api/v1/super-admin/:password/listening/:audioId/stream` | Streams raw audio from `listening_audios` | **NOT_MIGRATED** | Superseded by `/api/v1/examinations/audio/{audio_id}`. |
| `DELETE` | `/api/v1/super-admin/:password/listening/:audioId` | Deletes audio document from `listening_audios` | **NOT_MIGRATED** | Move to Admin Media module. |
| `GET` | `/api/v1/super-admin/:password/writing-task1` | Writing Task 1 admin summary | **NOT_MIGRATED** | Move to Admin Content module. |
| `GET` | `/api/v1/super-admin/:password/writing-task1/items` | Lists Task 1 items | **NOT_MIGRATED** | Move to Admin Content module. |
| `GET` | `/api/v1/super-admin/:password/writing-task1/visuals` | Lists Task 1 visuals from `writing_task1_visuals` | **NOT_MIGRATED** | Move to Admin Media module. |
| `DELETE` | `/api/v1/super-admin/:password/writing-task1/visuals/:imageId` | Deletes Task 1 visual | **NOT_MIGRATED** | Move to Admin Media module. |
| `POST` | `/api/v1/super-admin/:password/writing-task1/extract-question-topic` | OCR extracts topic from chart image | **NOT_MIGRATED** | Move to Admin AI Ingestion service. |
| `POST` | `/api/v1/super-admin/:password/writing-task1/visuals` | Uploads binary image to `writing_task1_visuals` | **NOT_MIGRATED** | Move to Admin Media module (S3). |
| `POST` | `/api/v1/super-admin/:password/writing-task1/items` | Saves Task 1 prompt item | **NOT_MIGRATED** | Move to Admin Content module. |
| `GET` | `/api/v1/super-admin/:password/writing-task2` | Writing Task 2 admin summary | **NOT_MIGRATED** | Move to Admin Content module. |
| `GET` | `/api/v1/super-admin/:password/writing-task2/items` | Lists Task 2 items | **NOT_MIGRATED** | Move to Admin Content module. |
| `GET` | `/api/v1/super-admin/:password/writing-task2/items/:itemId` | Single Task 2 item inspect | **NOT_MIGRATED** | Move to Admin Content module. |
| `POST` | `/api/v1/super-admin/:password/writing-task2/extract-image` | OCR extracts essay prompt from image | **NOT_MIGRATED** | Move to Admin AI Ingestion service. |
| `POST` | `/api/v1/super-admin/:password/writing-task2/extract-text` | LLM normalizes raw prompt text | **NOT_MIGRATED** | Move to Admin AI Ingestion service. |
| `POST` | `/api/v1/super-admin/:password/writing-task2/items` | Saves Task 2 prompt item | **NOT_MIGRATED** | Move to Admin Content module. |
| `DELETE` | `/api/v1/super-admin/:password/writing-task2/items/:itemId` | Deletes Task 2 prompt | **NOT_MIGRATED** | Move to Admin Content module. |
| `GET` | `/api/v1/super-admin/:password/reading` | Reading admin overview counts | **NOT_MIGRATED** | Move to Admin Content module. |
| `GET` | `/api/v1/super-admin/:password/reading/passages` | Lists reading passages from `reading_passages` | **NOT_MIGRATED** | Move to Admin Content module. |
| `GET` | `/api/v1/super-admin/:password/reading/blocks` | Lists reading blocks from `reading_blocks` | **NOT_MIGRATED** | Move to Admin Content module. |
| `GET` | `/api/v1/super-admin/:password/reading/tests` | Lists reading tests from `reading_tests` | **NOT_MIGRATED** | Move to Admin Content module. |
| `POST` | `/api/v1/super-admin/:password/reading/passages/extract` | OCR extracts passage text from book photo | **NOT_MIGRATED** | Move to Admin AI Ingestion service. |
| `POST` | `/api/v1/super-admin/:password/reading/blocks/extract` | OCR extracts question block from image | **NOT_MIGRATED** | Move to Admin AI Ingestion service. |
| `POST` | `/api/v1/super-admin/:password/reading/passages` | Saves reading passage | **NOT_MIGRATED** | Move to Admin Content module. |
| `POST` | `/api/v1/super-admin/:password/reading/blocks` | Saves reading block | **NOT_MIGRATED** | Move to Admin Content module. |
| `POST` | `/api/v1/super-admin/:password/reading/tests` | Saves reading test | **NOT_MIGRATED** | Move to Admin Content module. |
| `GET` | `/api/v1/super-admin/:password/daily-units/sources` | Lists available content sources for daily tasks | **NOT_MIGRATED** | Move to Admin Curriculum module. |
| `GET` | `/api/v1/super-admin/:password/daily-units` | Lists 30-day curriculum units | **NOT_MIGRATED** | Move to Admin Curriculum module. |
| `POST` | `/api/v1/super-admin/:password/daily-units` | Creates daily task curriculum unit | **NOT_MIGRATED** | Move to Admin Curriculum module. |
| `PUT` | `/api/v1/super-admin/:password/daily-units/:unitId` | Updates curriculum unit | **NOT_MIGRATED** | Move to Admin Curriculum module. |
| `DELETE` | `/api/v1/super-admin/:password/daily-units/:unitId` | Deletes curriculum unit | **NOT_MIGRATED** | Move to Admin Curriculum module. |
| `GET` | `/api/v1/super-admin/:password/organizations` | Lists all organizations | **NOT_MIGRATED** | Superseded by clean `GET /api/v1/organizations`. |
| `POST` | `/api/v1/super-admin/:password/organizations` | Creates organization | **NOT_MIGRATED** | Superseded by clean `POST /api/v1/organizations`. |
| `PUT` | `/api/v1/super-admin/:password/organizations/:organizationId` | Updates organization | **NOT_MIGRATED** | Superseded by clean `PATCH /api/v1/organizations/{id}`. |
| `DELETE` | `/api/v1/super-admin/:password/organizations/:organizationId` | Deletes organization | **NOT_MIGRATED** | Superseded by clean `DELETE /api/v1/organizations/{id}`. |

---

### 2.14 Realtime WebSockets (`/ws/*`)

| Protocol | Legacy Route | Legacy Handler | Business Purpose | FastAPI Equivalent | FastAPI Module | Status | Evidence & Compatibility Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `WS` | `/ws/exam-phone-lock` | `examPhoneLockWs.js` $\to$ `setupExamPhoneLockWs` | Real-time pairing between candidate PC browser and mobile phone camera lock during exam sessions. Detects focus loss and lock breach. | *None* | `realtime` | **NOT_MIGRATED** | Ephemeral Node WebSocket server with 15-minute in-memory session map. Pending Redis-backed FastAPI WebSocket engine. |

*(Non-HTTP infrastructure note: Email OTP and password reset delivery via Resend API is fully migrated and verified in `app.modules.identity.infrastructure.email_service`)*.

---

### 2.15 New Modern Capabilities in FastAPI (Not in Express)

The following endpoints represent net-new modular monolith capabilities engineered to resolve security, multi-tenancy, and educational gaps identified in Phase 1–5 audits. They do not have a direct legacy Express equivalent and are not counted in the legacy Express denominator:

| HTTP Method | FastAPI Route | Owning Module | Business Capability | Automated Test Coverage |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/organizations` | `organizations` | Lists all organizations (platform admin only). | `test_organization_creation_and_platform_admin_authorization` |
| `POST` | `/api/v1/organizations` | `organizations` | Creates tenant organization (platform admin only). | `test_organization_creation_and_platform_admin_authorization` |
| `GET` | `/api/v1/organizations/{id}` | `organizations` | Retrieves tenant organization details. | `test_organization_creation_and_platform_admin_authorization` |
| `PATCH` | `/api/v1/organizations/{id}` | `organizations` | Updates tenant organization settings. | `test_organization_creation_and_platform_admin_authorization` |
| `DELETE` | `/api/v1/organizations/{id}` | `organizations` | Soft-deletes tenant organization. | `test_organization_creation_and_platform_admin_authorization` |
| `GET` | `/api/v1/organizations/{id}/members` | `organizations` | Lists all members within a tenant. | `test_multi_tenancy_single_user_multiple_roles` |
| `POST` | `/api/v1/organizations/{id}/members` | `organizations` | Assigns tenant role (`student`, `teacher`, `admin`). | `test_multi_tenancy_single_user_multiple_roles` |
| `DELETE` | `/api/v1/organizations/{id}/members/{user_id}` | `organizations` | Revokes tenant membership. | `test_multi_tenancy_single_user_multiple_roles` |
| `POST` | `/api/v1/organizations/{id}/invitations` | `organizations` | Issues secure tokenized invitation to join tenant. | `test_tenant_access_control_and_invitations` |
| `POST` | `/api/v1/organizations/invitations/accept` | `organizations` | Accepts tokenized membership invitation. | `test_tenant_access_control_and_invitations` |
| `GET` | `/api/v1/organizations/my-memberships` | `organizations` | Returns all active tenant memberships for current user. | `test_multi_tenancy_single_user_multiple_roles` |
| `GET` | `/api/v1/students/me/assignments` | `assignments` | Lists homework assignments targeting student's active cohort. | `test_classroom_assignments_flow` |
| `POST` | `/api/v1/teacher/classes/{id}/invite` | `enrollment` | Alias for student invitation to cohort. | `test_enrollment_lifecycle_and_duplicate_suppression` |
| `GET` | `/api/v1/examinations/teacher/classes/{class_id}/assignments/{assignment_id}/results` | `examinations` | Aggregates cohort submission rates and average scores for homework. | `test_teacher_examination_review_endpoints` |
| `POST` | `/api/v1/writing/submissions/{submission_id}/review` | `writing` | Teacher band override and qualitative feedback with criteria-level validation. | `test_http_teacher_review_endpoint`, `test_unaffiliated_student_teacher_review_forbidden` |
| `POST` | `/api/v1/writing/evaluations/{job_id}/retry` | `writing` | Retries failed asynchronous AI evaluation job with eligibility and attempt limits. | `test_retry_failed_evaluation_job` |
