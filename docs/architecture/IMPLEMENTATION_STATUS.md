# Backend Implementation Status & Migration Tracking

> **Last Updated:** November 2026  
> **Current Phase:** Phase 5.5.2 — Critical Security, Compatibility & Architecture Remediation (**COMPLETED & VERIFIED**)  
> **Next Phase:** Phase 6 — AI Evaluation (OpenRouter Engine, Celery Workers, Rubric Scoring)

---

## 1. Phase Progression Overview

| Phase | Description | Status | Completion Target |
| :---: | :--- | :---: | :---: |
| **Phase 1** | Deep Backend Audit & Architecture Specification | **COMPLETED** | Verified across all 19 functional areas |
| **Phase 2** | Backend Foundation (FastAPI, PyMongo Async, Config, Lifespan, Tests, Docker) | **COMPLETED** | 8/8 Automated Pytest tests passing |
| **Phase 3** | Identity & Organizations (Auth, JWT, Refresh Rotation, Tenant Context) | **COMPLETED** | 20/20 Automated Pytest tests passing |
| **Phase 4** | Core Educational Modules (Profiles, Classrooms, Enrollment, Assignments, Study Activity) | **COMPLETED** | 28/28 Automated Pytest tests passing |
| **Phase 5** | Examination System (Sessions, Server Timers, Answers, Integrity, Grading) | **COMPLETED** | 41/41 Automated Pytest tests passing |
| **Phase 5.2** | Examination Hardening & Legacy Compatibility (Reading Hydration, Audio, Multi-select, Teacher Review) | **COMPLETED** | 46/46 Automated Pytest tests passing |
| **Milestone 5.4** | Content Library & Test Catalog Discovery (Listening, Reading, Practice Groups, Submission Aliases) | **COMPLETED** | 50/50 Automated Pytest tests passing |
| **Milestone 5.5** | Student Dashboard Baseline (Composite Metric Aggregation, Active Class, Recent Attempts, Heatmap) | **COMPLETED** | 53/53 Automated Pytest tests passing |
| **Phase 5.5.2** | Critical Security, Compatibility & Architecture Remediation (Answer Key Leak Prevention, Dual Contracts, Indexing) | **COMPLETED** | 54/54 Automated Pytest tests passing |
| **Phase 6.0** | Writing Evaluation Foundation (Snapshots, Jobs, Scoring, Mock Evaluator, Teacher Reviews) | **COMPLETED** | 28/28 Automated Pytest tests passing |
| **Phase 6.0.4** | Submission Atomicity, Worker Reliability & Production Safety (F-01-F-08, F-09 Remediated) | **COMPLETED** | 88/88 Full Backend tests passing (34/34 Writing tests) |
| **Phase 6.0.6** | Result Fencing, Lease Heartbeats & Recovery Hardening (F-10, F-11, Orphan Reconciliation) | **COMPLETED & VERIFIED** | 92/92 Full Backend tests passing (38/38 Writing tests) |
| **Phase 6.1** | Results Center & Historical Exam Analytics | Next | Milestone 6.1 |
| **Phase 7** | Supporting Modules (Analytics, Heatmaps, Notifications, Media Storage) | Pending | Milestone 7 |
| **Phase 8** | Production Hardening (Security Audit, Regression Testing, Verification) | Pending | Milestone 8 |

---

## 2. Completed Milestones

### Phase 1: Systematic Audit & Specification
- [x] Inspected and cataloged all 19 functional domains in the legacy Express codebase.
- [x] Identified critical security vulnerabilities: client-side Reading exam grading, permissive teacher authorization (IDOR), and binary media stored directly in BSON documents.
- [x] Formally documented findings in [`docs/architecture/BACKEND_AUDIT_REPORT.md`](./BACKEND_AUDIT_REPORT.md).
- [x] Formally recorded foundational Architecture Decision Records in [`docs/architecture/DECISIONS.md`](./DECISIONS.md).

### Phase 2: Backend Foundation
- [x] Created `backend/pyproject.toml` with Ruff, Pyright, and Pytest configurations.
- [x] Implemented environment-based settings management with Pydantic v2 Settings (`app/core/config.py`).
- [x] Implemented official PyMongo Async API connection manager using `AsyncMongoClient` (`app/infrastructure/database.py`).
- [x] Implemented Redis async client manager with graceful degraded mode (`app/infrastructure/redis.py`).
- [x] Implemented Argon2id password hashing with backward-compatible legacy Bcrypt verification (`app/core/security.py`).
- [x] Implemented signed JWT access and refresh token lifecycle handlers (`app/core/security.py`).
- [x] Implemented structured logging (`app/core/logging.py`) and centralized domain error handlers (`app/core/error_handlers.py`).
- [x] Implemented system presentation module (`/api/v1/system/health`, `/api/v1/system/info`) with real database ping verification.
- [x] Implemented FastAPI lifespan context manager (`app/main.py`).
- [x] Created containerized Docker configuration (`backend/Dockerfile`).

### Phase 3: Identity, Authentication and Organization Management
- [x] **Identity Module (`backend/app/modules/identity/`):**
  - **Domain:** Pure Python `User`, `RefreshSession`, `EmailOtp` entities and validation rules (`domain/entities.py`, `domain/rules.py`, `domain/exceptions.py`).
  - **Application Use Cases:**
    - `StartRegisterUseCase`: 6-digit email OTP generation and dispatch via Resend/logging gateway.
    - `VerifyRegisterOtpUseCase`: Email OTP verification, account creation, and session initialization.
    - `DirectRegisterUseCase`: Fallback direct signup (student profile auto-initialization).
    - `LoginUseCase`: Verification of password with automatic legacy Bcrypt to Argon2id transparent upgrade.
    - `RefreshTokenUseCase`: Refresh token rotation with cryptographic SHA-256 token hashing, session family tracking, and instant reuse detection/revocation.
    - `LogoutUseCase`: Token session revocation and HTTP-only cookie clearing.
    - `RequestPasswordResetUseCase` & `ResetPasswordUseCase`: Secure password reset with all-session revocation.
    - `ChangePasswordUseCase`: Authenticated password change with current password validation.
  - **Infrastructure:** `PyMongoUserRepository`, `PyMongoRefreshSessionRepository`, `PyMongoEmailOtpRepository`, `EmailService`.
  - **Presentation (`/api/v1/auth/*`):** Full REST API conforming to React client (`apiClient.js`):
    - `POST /api/v1/auth/check-email`
    - `POST /api/v1/auth/register/start`
    - `POST /api/v1/auth/register/verify-otp`
    - `POST /api/v1/auth/register`
    - `POST /api/v1/auth/login`
    - `POST /api/v1/auth/refresh`
    - `POST /api/v1/auth/logout`
    - `POST /api/v1/auth/forgot-password`
    - `POST /api/v1/auth/reset-password/verify`
    - `POST /api/v1/auth/reset-password`
    - `POST /api/v1/auth/change-password`
    - `GET /api/v1/auth/me`
  - **Public Interface (`public.py`):** `IIdentityService` for inter-module queries.
- [x] **Organizations Module (`backend/app/modules/organizations/`):**
  - **Domain:** `Organization`, `OrganizationMembership`, `OrganizationInvitation` entities (`domain/entities.py`).
  - **Role Architecture:** Decoupled platform-level privileges (`platform_admin`) from organization-level roles (`organization_admin`, `teacher`, `student`). A single user can hold different roles in different organizations simultaneously.
  - **Application Use Cases:**
    - `SearchOrganizationsUseCase`: Prefix and text search for active organizations.
    - `CreateOrganizationUseCase` & `UpdateOrganizationUseCase`: Platform admin and tenant admin management.
    - `AssignMembershipUseCase` & `RemoveMembershipUseCase`: Role assignments within tenants.
    - `ListUserMembershipsUseCase`: Enumerates all active memberships for a user.
    - `CreateInvitationUseCase` & `AcceptInvitationUseCase`: Tokenized invitation flow.
    - `VerifyTenantAccessUseCase`: Dynamically validates user membership, active status, and required permissions.
  - **Infrastructure:** `PyMongoOrganizationRepository`, `PyMongoMembershipRepository`, `PyMongoInvitationRepository`.
  - **Presentation (`/api/v1/organizations/*`):**
    - `GET /api/v1/organizations/search` (matches frontend dropdowns)
    - `GET /api/v1/organizations`
    - `POST /api/v1/organizations`
    - `GET /api/v1/organizations/{id}`
    - `PATCH /api/v1/organizations/{id}`
    - `DELETE /api/v1/organizations/{id}`
    - `GET /api/v1/organizations/my-memberships`
    - `GET /api/v1/organizations/{id}/members`
    - `POST /api/v1/organizations/{id}/members`
    - `DELETE /api/v1/organizations/{id}/members/{user_id}`
    - `POST /api/v1/organizations/{id}/invitations`
    - `POST /api/v1/organizations/invitations/accept`
  - **Public Interface (`public.py`):** `IOrganizationsService` for cross-module tenant access checks.

### Phase 4: Core Educational Management
- [x] **Profiles Module (`backend/app/modules/profiles/`):**
  - **Domain:** Pure Python `StudentProfile`, `TeacherProfile`, `PhoneExemption` entities with timezone-safe expiration checks (`domain/entities.py`, `domain/exceptions.py`).
  - **Data Ownership:** Owns `studentprofiles` collection (preserving all 60 existing legacy documents with 100% backward compatibility) and teacher profile extensions.
  - **Application Use Cases:**
    - `GetStudentProfileUseCase` (with automatic provisioning for authenticated students)
    - `UpdateStudentProfileUseCase` (patch targetBand, bio, fullName)
    - `GetTeacherProfileUseCase` & `UpdateTeacherProfileUseCase` (patch bio, specialization, years)
    - `SetStudentPhoneExemptionUseCase` (default, temporary 4h, permanent 7d)
  - **Infrastructure:** `PyMongoStudentProfileRepository`, `PyMongoTeacherProfileRepository`.
  - **Presentation:**
    - `GET /api/v1/students/me/profile`
    - `PATCH /api/v1/students/me/profile`
    - `GET /api/v1/teacher/me/profile`
    - `PATCH /api/v1/teacher/me/profile`
    - `PATCH /api/v1/teacher/students/{studentId}/phone-exemption`
  - **Public Interface (`public.py`):** `IProfilesService`.

- [x] **Classrooms Module (`backend/app/modules/classrooms/`):**
  - **Domain:** `Classroom`, `ClassroomStatus` (`active`, `inactive`, `archived`) entities (`domain/entities.py`, `domain/exceptions.py`).
  - **Data Ownership:** Sole authority for `classes` MongoDB collection.
  - **Application Use Cases:**
    - `CreateClassroomUseCase` (with teacher and tenant attribution)
    - `UpdateClassroomUseCase` (ownership validated at use-case level)
    - `ArchiveClassroomUseCase` (soft deactivation)
    - `GetClassroomUseCase` & `ListTeacherClassroomsUseCase` (aggregated member and request counts)
    - `GetClassroomOverviewUseCase` (cohort statistics)
  - **Infrastructure:** `PyMongoClassroomRepository`.
  - **Presentation:**
    - `POST /api/v1/teacher/classes`
    - `GET /api/v1/teacher/classes`
    - `GET /api/v1/teacher/classes/{id}`
    - `PUT /api/v1/teacher/classes/{id}`
    - `DELETE /api/v1/teacher/classes/{id}`
    - `GET /api/v1/teacher/classes/{id}/overview`
  - **Public Interface (`public.py`):** `IClassroomService`.

- [x] **Enrollment Module (`backend/app/modules/enrollment/`):**
  - **Domain:** `ClassMembership`, `ClassJoinRequest`, `MembershipStatus`, `JoinRequestStatus` entities (`domain/entities.py`, `domain/exceptions.py`).
  - **Data Ownership:** Owns `class_memberships` and `class_join_requests` collections.
  - **Business Rules:**
    - Cross-tenant enrollment isolation: Students cannot join classrooms outside their organization.
    - Single active group constraint: Prevents duplicate active memberships across classes.
    - Idempotent invitation deduplication.
  - **Application Use Cases:**
    - `InviteStudentToClassUseCase` (by email or user ID)
    - `RespondToJoinRequestUseCase` (student accept/reject workflow)
    - `RemoveStudentFromClassUseCase` (teacher ejection)
    - `LeaveClassUseCase` (student voluntary exit)
    - `ListClassStudentsUseCase` & `ListStudentMembershipsUseCase`
  - **Infrastructure:** `PyMongoEnrollmentRepository`.
  - **Presentation:**
    - `GET /api/v1/teacher/classes/{id}/students`
    - `POST /api/v1/teacher/classes/{id}/students/invite` and alias `.../invite`
    - `DELETE /api/v1/teacher/classes/{id}/students/{studentId}`
    - `GET /api/v1/student/classes/memberships`
    - `POST /api/v1/student/class-join-requests/{requestId}/respond`
    - `POST /api/v1/student/classes/{classId}/leave`
  - **Public Interface (`public.py`):** `IEnrollmentService`.

- [x] **Assignments Module (`backend/app/modules/assignments/`):**
  - **Domain:** `Assignment`, `DailyTaskUnit`, `AssignmentStatus`, `AssignmentType` entities (`domain/entities.py`, `domain/exceptions.py`).
  - **Data Ownership:** Owns `classroom_assignments` and `daily_task_units` collections.
  - **Application Use Cases:**
    - `CreateAssignmentUseCase` (cohort-targeted homework creation)
    - `UpdateAssignmentUseCase`
    - `ListClassAssignmentsUseCase`
    - `ListStudentAssignmentsUseCase` (resolves active classroom via `IEnrollmentService`)
    - `GetClassroomHomeworkUnitsUseCase`
  - **Infrastructure:** `PyMongoAssignmentRepository`, `PyMongoDailyTaskUnitRepository`.
  - **Presentation:**
    - `GET /api/v1/teacher/classes/{id}/homework-units`
    - `GET /api/v1/teacher/classes/{id}/assignments`
    - `POST /api/v1/teacher/classes/{id}/assignments`
    - `GET /api/v1/students/me/assignments`
  - **Public Interface (`public.py`):** `IAssignmentService`.

- [x] **Study Activity Module (`backend/app/modules/study_activity/`):**
  - **Domain:** `StudyActivityEvent`, `StudyActivityType` entities (`domain/entities.py`, `domain/exceptions.py`).
  - **Data Ownership:** Owns `study_activities` collection with atomic backward-compatible synchronization to `users.studyHeatmap`.
  - **Business Rules:**
    - 5-minute sliding window duplicate suppression for idempotent client event recording.
  - **Application Use Cases:**
    - `RecordStudyActivityUseCase`
    - `GetStudentStudyHeatmapUseCase` (multi-year aggregation with user heatmap merge)
  - **Infrastructure:** `PyMongoStudyActivityRepository`.
  - **Presentation:**
    - `POST /api/v1/students/me/study-activity/events`
    - `GET /api/v1/students/me/study-activity/heatmap`
    - `GET /api/v1/users/me/heatmap` (legacy frontend alias)
  - **Public Interface (`public.py`):** `IStudyActivityService`.

### Phase 5: Examination System
- [x] **Examinations Module (`backend/app/modules/examinations/`):**
  - **Domain:** Pure Python `ExaminationAttempt`, `QuestionSnapshotItem`, `QuestionResultItem`, `ExaminationEvaluation`, `AttemptStatus`, `SectionType` (`domain/entities.py`, `domain/exceptions.py`).
  - **Data Ownership:** Owns `examination_attempts` collection in MongoDB with query-driven compound indexes (`{studentId: 1, testId: 1, status: 1}`, `{assignmentId: 1, studentId: 1}`).
  - **Authoritative Server Timing:**
    - Server clock (`server_now()`) is the sole authority for start, duration, remaining seconds, and expiration.
    - Session recovery recalculates `remaining_seconds = max(0, int((expires_at - now).total_seconds()))` without resetting or extending timers.
  - **Immutable Question Snapshots:**
    - Active attempt locks to the exact content version/snapshot at creation time.
    - Student-facing DTOs (`PublicQuestionSnapshotDTO`) strictly strip correct answer keys, preventing client-side inspection.
  - **Objective Scoring Engine (`domain/scoring.py`):**
    - Deterministic server-side grading for Listening and Reading question types.
    - Text normalization (whitespace collapse, lowercasing, case-insensitivity, article/punctuation stripping).
    - Strict word count limit enforcement (`max_words` validation).
    - Binary judgement normalization (`True`/`False`/`Not Given`, `Yes`/`No`/`Not Given`, `T`/`F`/`NG`).
    - Multi-choice set and token comparison.
    - Official IELTS Band score conversion tables (0.0 to 9.0 in 0.5 increments).
  - **Submission Idempotency & Immutability:**
    - Repeated submission requests return existing graded results idempotently without corrupting state or modifying timestamps.
    - Modifications after finalization/expiration are strictly rejected (`409 Conflict`).
  - **Study Activity Integration:**
    - Automatically records completion events to `study_activities` and student heatmap.
  - **Application Use Cases:**
    - `StartExaminationAttemptUseCase`
    - `GetActiveAttemptUseCase`
    - `GetAttemptUseCase`
    - `SaveAnswersUseCase`
    - `SubmitExaminationAttemptUseCase`
    - `GetAttemptResultUseCase`
    - `ListStudentAttemptsUseCase`
  - **Infrastructure:** `PyMongoExaminationAttemptRepository`, `PyMongoContentRepository`.
  - **Presentation (`/api/v1/examinations/*` & Legacy Aliases):**
    - `POST /api/v1/examinations/attempts/start`
    - `GET /api/v1/examinations/attempts/active`
    - `GET /api/v1/examinations/attempts/{id}`
    - `PUT /api/v1/examinations/attempts/{id}/answers`
    - `POST /api/v1/examinations/attempts/{id}/submit`
    - `GET /api/v1/examinations/attempts/{id}/result`
    - `GET /api/v1/examinations/students/me/history`
    - `POST /api/v1/listening-tests/{testId}/submit` (legacy compatibility alias)
  - **Public Interface (`public.py`):** `IExaminationService`.

### Phase 5.2: Examination Hardening and Legacy Compatibility
- [x] **Multi-Select Scoring Engine Hardening (`scoring.py`):**
  - Eliminated duplicate-choice exploit (e.g. submitting "A" twice to earn 2 points).
  - Implemented 2-pass depleting token pool matching algorithm grouped by multi-select question blocks.
- [x] **Deterministic Multi-Collection Reading Hydration (`content_repository.py`):**
  - Hydrates Reading examinations across three collections (`reading_tests` -> `reading_passages` -> `reading_blocks`).
  - Preserves passage sequence, block ordering, and question numbers.
  - Supports both full multi-passage Reading exams (3600s) and single-block reading practice (1200s).
  - Sanitizes all answer keys server-side from student-facing snapshots.
- [x] **Strict Assignment Boundary & Multi-Tenant Authorization (`use_cases.py`):**
  - Enforces assignment existence (404), draft/archived status rejection (409), deadline expiration rejection (409), student classroom enrollment (403), content test ID matching (400), and cross-organization tenancy (403).
  - Fully decoupled via `IAssignmentService` and `IEnrollmentService` public interfaces without leaking repositories.
- [x] **Byte-Range Audio Streaming (`router.py`):**
  - Supports HTTP 206 Partial Content, Content-Range, Accept-Ranges: bytes, and HTTP 416 Range Not Satisfiable.
  - Mounted on `/api/v1/listening-blocks/{block_id}/audio` (legacy Express compatibility) and `/api/v1/examinations/audio/{audio_id}`.
- [x] **IELTS General Training Reading Band Conversion (`scoring.py`):**
  - Added official Cambridge General Training conversion table alongside Academic Reading and Listening.
  - Strict parameter validation (`academic` vs `general_training`) preventing silent fallback.
- [x] **Teacher Examination Review Workflows (`use_cases.py`, `router.py`):**
  - Implemented `GET /api/v1/teacher/classes/{class_id}/students/{student_id}/attempts`.
  - Implemented `GET /api/v1/teacher/students/{student_id}/attempts/{attempt_id}`.
  - Implemented `GET /api/v1/teacher/classes/{class_id}/assignments/{assignment_id}/results`.
  - Verified classroom ownership and teacher role authorization.

### Milestone 5.4: Content Library & Test Catalog Discovery
- [x] **Listening Test Library Discovery (`catalog_router.py`, `catalog_repository.py`):**
  - `GET /api/v1/listening-tests`: Published test catalogue with pagination, part count, total block aggregations, and progression statuses.
  - `GET /api/v1/listening-tests/part-groups`: Grouped part breakdowns (Parts 1-4) with question ranges, audio binding status, and block counts.
  - `GET /api/v1/listening-tests/{test_id}`: Full test retrieval with hydrated parts, audio metadata, and stripped answer keys for unsubmitted clients.
- [x] **Listening Blocks & Practice Discovery:**
  - `GET /api/v1/listening-blocks`: Complete blocks catalog with question family and block type filtering.
  - `GET /api/v1/listening-blocks/families`: MongoDB aggregation group breakdown of question families and their supported block types.
  - `GET /api/v1/listening-blocks/practice`: Multi-block-type practice querying with CSV query parameter support.
  - `GET /api/v1/listening-blocks/{block_id}`: Single block details for individual question practice.
  - `POST /api/v1/listening-blocks/{block_id}/submit`: Legacy single-block submission alias delegating to authoritative scoring and study activity tracking.
- [x] **Reading Full Tests & Practice Discovery:**
  - `GET /api/v1/reading/full-tests`: Multi-passage reading tests with passage and block count summarization.
  - `GET /api/v1/reading/full-tests/{test_id}`: Detail retrieval with hydrated passages and linked blocks.
  - `POST /api/v1/reading/full-tests/{test_id}/submit`: Legacy reading full test submission alias with server-authoritative scoring.
  - `GET /api/v1/reading/passages-with-blocks`: Passages paired with ordered blocks supporting test ID and passage ID filters.
  - `GET /api/v1/reading/practice`: Practice groups filtered by question family and block type.

### Milestone 5.5: Student Dashboard Baseline
- [x] **Composite Student Dashboard (`GetStudentDashboardUseCase`, `profiles/presentation/router.py`):**
  - `GET /api/v1/students/me/dashboard`: Unified student landing endpoint combining:
    - **Active Classroom & Teacher:** Resolves student's active class via `IEnrollmentService` and `IClassroomService`, looking up teacher name.
    - **Performance Stats:** Authoritative calculation of `studyStreakDays` (consecutive active study days), `totalMinutesStudied` (cumulative activity duration), latest verified IELTS `bandScore`, and total `testsCompleted`.
    - **Recent Attempt History:** Summarizes last 11 completed attempts with raw score, band, question count, and navigation links.
    - **Today's Tasks & Assignments:** Integrates `IAssignmentService` for enrolled class assignments and daily task units.
    - **Full Frontend Compatibility:** Provides dual compatibility for both modern schema (`stats`, `activeClass`, `todayTasks`, `recentAttempts`) and legacy client fields (`profile`, `dailyTasks`, `heatmap`, `analyticsSummary`).
  - `GET /api/v1/students/me/daily-tasks`: Sub-resource endpoint returning `{ units: [...] }`.
  - `GET /api/v1/students/me/task-attempts/recent-completed`: Sub-resource endpoint returning `{ count, items: [...] }`.
  - Enforced student role authorization gates (`403 Forbidden` for non-students, `401 Unauthorized` for anonymous).

### Phase 5.5.2: Critical Security, Compatibility & Architecture Remediation
- [x] **SEC-01: Content Catalog Answer Key Sanitization (`sanitization.py`, `catalog_repository.py`):**
  - Implemented recursive domain sanitizer stripping `answer`, `answers`, `acceptedAnswers`, `solution`, etc., from all public catalog queries (`GET /listening-blocks/{id}`, `GET /reading/full-tests/{id}`, `GET /reading/passages-with-blocks`, `GET /reading/practice`).
  - Completely closed unauthenticated and student-accessible plain-text answer leakage.
- [x] **COMPAT-01: Listening Block Response Envelope (`catalog_router.py`):**
  - Modified `GET /listening-blocks/{id}` to return `{ "block": block, "audio": audio_info, **block }`, providing full dual compatibility for React consumers (`StudentListeningBlockPage.jsx`, `StudentListeningFullTestDetailPage.jsx`) and legacy flat payloads.
- [x] **COMPAT-02: Modal Score Metrics on Listening Block Submit (`catalog_router.py`):**
  - Enriched `POST /listening-blocks/{id}/submit` response `attempt` object with `correctCount`, `score`, `totalQuestions`, `percentage`, `band`, and `incorrectQuestionNumbers`.
- [x] **COMPAT-03: Dual Evaluation/Answers Support for Full Reading Test Submit (`catalog_router.py`):**
  - Enhanced `POST /reading/full-tests/{id}/submit` to extract student answers from `body.evaluation.answerItems` / `blockResults` when top-level `answers` dict is omitted by `StudentReadingFullPassagesPage.jsx`.
- [x] **ARCH-01 & ARCH-02: Public Monolith Service Contracts (`profiles/dashboard_use_case.py`):**
  - Refactored `GetStudentDashboardUseCase` to depend exclusively on public interfaces (`IStudyActivityService`, `IExaminationService`, `IIdentityService`, `IClassroomService`, `IEnrollmentService`, `IAssignmentService`).
  - Eliminated raw MongoDB `db["users"]` and private repository imports across module boundaries.
- [x] **DASH-01: Attempt Starvation Prevention in Dashboard (`repositories.py`):**
  - Pushed status filtering `{"status": {"$in": ["submitted", "completed"]}}` to the database query level with secondary sorting `[("submittedAt", -1), ("createdAt", -1)]`, preventing in-progress attempts from starving completed ones.
- [x] **PERF-01 & PERF-02: Compound Indexes & Bounded Passage Blocks (`database.py`, `catalog_repository.py`):**
  - Initialized compound indexes on `examination_attempts`, `reading_blocks`, `reading_tests`, and `study_activities` on startup.
  - Bounded block hydration in `list_reading_passages_with_blocks` to retrieved passage IDs.

---

## 3. Test Verification Results (Executed via Pytest)

```
============================= test session starts =============================
platform win32 -- Python 3.11.3, pytest-9.2.0, pluggy-1.7.0
rootdir: C:\Users\user\Desktop\english\backend
configfile: pyproject.toml
plugins: anyio-4.13.0, asyncio-1.5.0
asyncio: mode=Mode.AUTO, asyncio_default_fixture_loop_scope=function
collected 54 items

backend/tests/test_auth_endpoints.py .................................. [ 14%]
backend/tests/test_content_library.py ............                      [ 37%]
backend/tests/test_educational_management.py ........                  [ 51%]
backend/tests/test_examinations.py .................                    [ 83%]
backend/tests/test_foundation.py ...                                    [ 88%]
backend/tests/test_organization_endpoints.py ....                       [ 96%]
backend/tests/test_security_core.py .....                               [ 98%]
backend/tests/test_student_dashboard.py ....                            [100%]

============================= 54 passed in 102.49s =============================
```

---

## 4. Next Implementation Scope: Phase 6 (AI Evaluation)
- Implement `app.modules.ai_evaluation`:
  - OpenRouter / OpenAI client integration for Writing and Speaking evaluation.
  - Celery asynchronous evaluation tasks with Redis broker.
  - Multi-criterion IELTS assessment (Task Achievement / Response, Coherence & Cohesion, Lexical Resource, Grammatical Range & Accuracy).
  - Diagnostic feedback, error spans, and band score computation.
