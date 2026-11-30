# Comprehensive Backend Audit Report

> **Conducted by:** Coordinated Engineering Team (Backend Architect, Database Architect, Security Reviewer, Test Engineer)  
> **Target:** IELTS Preparation and Performance Analysis Platform  
> **Source Base:** Node.js / Express backend (`server/`), React 19 frontend (`client/`), MongoDB (`english`)

---

## Executive Summary
A comprehensive audit of the existing Express.js codebase was conducted across all 19 functional areas. The existing platform possesses mature frontend features and extensive database schemas, but exhibits several critical architectural and security vulnerabilities:
1. **Zero Test Automation:** The existing backend has 0 unit tests and 0 integration tests.
2. **Client-Graded Examination Vulnerability:** Full reading test submissions accept pre-calculated client band scores.
3. **Broken Object-Level Authorization (IDOR):** Any authenticated teacher can inspect any student's data across the database regardless of class or organization.
4. **Binary Audio/Visual Data in MongoDB Documents:** Audio files and images are stored as raw binary Buffers in MongoDB documents, threatening document size limits and bloating working memory.
5. **Synchronous External AI Calls:** AI essay grading occurs directly inside HTTP request-response cycles, risking gateway timeouts.

Below is the verified audit for all 19 required functional areas.

---

## Detailed Investigation Across 19 Functional Areas

### 1. Authentication and User Management
- **Current Status:** Operational.
- **Existing Endpoints:**
  - `POST /api/v1/auth/check-email`
  - `POST /api/v1/auth/register/start` (Sends 6-digit OTP via email)
  - `POST /api/v1/auth/register/verify-otp` (Validates OTP, creates user, issues JWT + refresh cookie)
  - `POST /api/v1/auth/login` (Bcrypt check, issues access token & refresh cookie)
  - `POST /api/v1/auth/refresh` (Validates cookie, verifies token hash in DB, issues new access token)
  - `POST /api/v1/auth/logout` (Clears cookie and database refresh token hash)
  - `POST /api/v1/auth/forgot-password` (Sends reset link with 32-byte crypto token)
  - `POST /api/v1/auth/reset-password/verify`
  - `POST /api/v1/auth/reset-password`
  - `GET /api/v1/auth/me`
- **Database Collections:** `users`, `email_otps`.
- **Business Rules:**
  - Password minimum 8 characters with at least one letter and one number.
  - Email addresses validated and normalized to lowercase.
  - Access token valid for 15 minutes; refresh token valid for 7 days (or 12 hours if `rememberMe=false`).
  - Refresh cookie uses `httpOnly: true`, `path: "/api/v1/auth"`.
- **Dependencies:** `bcrypt`, `jsonwebtoken`, `crypto`, `nodemailer`, `resend`.
- **Known Issues:** Bcrypt work factor is 12 (acceptable), but Argon2id is preferred for modern password storage.
- **Required Replacement Behavior:** Implement in `app.modules.identity_access` with Argon2id, Pydantic v2 schemas, and strict refresh token rotation with reuse detection.
- **Tests Needed:** Password hashing verification, token expiration, OTP expiration, invalid password lockout, refresh token replay detection.

---

### 2. Organization and Membership Management
- **Current Status:** Partially implemented / Operational for SuperAdmin.
- **Existing Endpoints:**
  - `GET /api/v1/organizations` (Public listing of organizations for registration dropdowns)
  - `GET /api/v1/super-admin/:password/organizations`
  - `POST /api/v1/super-admin/:password/organizations`
  - `PUT /api/v1/super-admin/:password/organizations/:id`
  - `DELETE /api/v1/super-admin/:password/organizations/:id`
- **Database Collections:** `organizations`.
- **Business Rules:**
  - Teachers must associate with an organization upon registration.
  - Organizations have name, code, contact information, and active status.
- **Dependencies:** `organizationModel.js`, `organizationController.js`.
- **Known Issues:** Organization context is not strictly enforced in database queries; queries often filter by `organization: ""` or rely solely on `teacherId`.
- **Required Replacement Behavior:** Standardize `organization_id` context on all educational entities; enforce multi-tenant isolation at repository level.
- **Tests Needed:** Tenant boundary tests, organization creation, cross-tenant query rejections.

---

### 3. Student and Teacher Management
- **Current Status:** Operational.
- **Existing Endpoints:**
  - `GET /api/v1/students/me/profile`
  - `PATCH /api/v1/students/me/profile`
  - `POST /api/v1/students/me/profile/email/request-otp`
  - `POST /api/v1/students/me/profile/email/verify-otp`
  - `PATCH /api/v1/students/me/profile/password`
  - `GET /api/v1/teacher/me/profile`
  - `PATCH /api/v1/teacher/me/profile`
  - `PATCH /api/v1/teacher/me/profile/password`
  - `GET /api/v1/teacher/students` (Directory with query filters)
  - `GET /api/v1/teacher/students/:studentId/attempts`
  - `GET /api/v1/teacher/students/:studentId/attempts/:attemptId`
  - `PATCH /api/v1/teacher/students/:studentId/phone-exemption`
- **Database Collections:** `users`, `studentprofiles`.
- **Business Rules:**
  - Student profile stores target scores (L, R, W, Overall), bio, phone exemption status (`isExempt`, `exemptUntil`, `exemptionType`).
  - Phone exemptions can be temporary or permanent, issued by teachers.
- **Dependencies:** `studentController.js`, `teacherStudentDirectoryController.js`.
- **Known Issues:** Student profile uses email as `studentId` in `studentprofiles` while `users` uses MongoDB `_id`. This ID inconsistency creates subtle joining friction.
- **Required Replacement Behavior:** Unify internal user referencing on `user_id` (ObjectId) while supporting email lookup.
- **Tests Needed:** Profile update validation, phone exemption granting/expiration, password modification audit.

---

### 4. Classrooms and Enrollment
- **Current Status:** Operational.
- **Existing Endpoints:**
  - `GET /api/v1/teacher/classes`
  - `POST /api/v1/teacher/classes`
  - `GET /api/v1/teacher/classes/:classId`
  - `PUT /api/v1/teacher/classes/:classId`
  - `DELETE /api/v1/teacher/classes/:classId`
  - `GET /api/v1/teacher/classes/:classId/overview`
  - `GET /api/v1/teacher/classes/:classId/students`
  - `POST /api/v1/teacher/classes/:classId/students/invite`
  - `DELETE /api/v1/teacher/classes/:classId/students/:studentId`
  - `POST /api/v1/teacher/classes/:classId/message`
  - `GET /api/v1/student/classes/memberships`
  - `POST /api/v1/student/class-join-requests/:requestId/respond`
  - `POST /api/v1/student/classes/:classId/leave`
- **Database Collections:** `classes`, `class_memberships`, `class_join_requests`, `notifications`.
- **Business Rules:**
  - Teachers create classes and send join invitations. Students receive a notification and can accept or decline.
  - Active memberships are unique per `(classId, studentId)`.
- **Dependencies:** `teacherClassModel.js`, `classMembershipModel.js`, `classJoinRequestModel.js`.
- **Known Issues:** Direct cross-collection lookups in controllers without domain boundary service abstraction.
- **Required Replacement Behavior:** Encapsulate in `app.modules.classroom` with clear event publishing (`StudentEnrolledEvent`).
- **Tests Needed:** Invite acceptance, membership removal, class deletion with cascading membership cleanup.

---

### 5. Assignments and Homework
- **Current Status:** Operational.
- **Existing Endpoints:**
  - `GET /api/v1/teacher/classes/:classId/homework-units`
  - `GET /api/v1/teacher/classes/:classId/units/:unitId/homework`
  - `GET /api/v1/students/me/daily-tasks`
  - `POST /api/v1/students/me/daily-tasks/attempts`
  - `POST /api/v1/students/me/daily-tasks/tasks/complete`
- **Database Collections:** `daily_task_units`, `student_unit_progress`, `student_task_attempts`.
- **Business Rules:**
  - Homework is delivered through `DailyTaskUnit` models composed of ordered tasks (Listening, Reading, Writing).
  - Students track completion progress (`pending`, `completed`, band score achieved).
- **Dependencies:** `teacherClassHomeworkService.js`, `dailyTaskProgressService.js`.
- **Known Issues:** Complex data denormalization between `student_unit_progress` and `student_task_attempts`.
- **Required Replacement Behavior:** Model assignment delivery cleanly with single-write ownership.
- **Tests Needed:** Homework completion tracking, multi-task unit progress calculation.

---

### 6. IELTS Content Management
- **Current Status:** Operational (Managed via SuperAdmin).
- **Existing Endpoints:**
  - `POST /api/v1/super-admin/:password/listening` (Audio upload)
  - `POST /api/v1/super-admin/:password/listening/blocks/extract` (Multimodal AI OCR)
  - `POST /api/v1/super-admin/:password/listening/blocks`
  - `POST /api/v1/super-admin/:password/listening/tests`
  - `POST /api/v1/super-admin/:password/reading/passages/extract`
  - `POST /api/v1/super-admin/:password/reading/blocks`
  - `POST /api/v1/super-admin/:password/reading/tests`
  - `POST /api/v1/super-admin/:password/writing-task1/extract`
  - `POST /api/v1/super-admin/:password/writing-task2/extract-image`
  - `POST /api/v1/super-admin/:password/daily-units`
- **Database Collections:** `listening_blocks`, `listening_tests`, `reading_passages`, `reading_blocks`, `reading_tests`, `writing_task1_items`, `writing_task2_items`, `writing_task2_opinions`.
- **Business Rules:**
  - Tests are composed of structured question blocks and passages. Content is immutable once published.
- **Dependencies:** `superAdminController.js`, `readingAdminPayloadService.js`, `listeningAdminPayloadService.js`.
- **Known Issues:** Authentication is protected only by URL route password parameter (`/:password`) rather than standard session tokens.
- **Required Replacement Behavior:** Standardize superadmin endpoints with proper RBAC `role == 'platform_admin'`.
- **Tests Needed:** Content extraction validation, block assembly, question range validation.

---

### 7. Reading Examinations
- **Current Status:** Operational.
- **Existing Endpoints:**
  - `GET /api/v1/reading/full-tests`
  - `GET /api/v1/reading/full-tests/:testId`
  - `POST /api/v1/reading/full-tests/:testId/submit`
  - `GET /api/v1/reading/passages-with-blocks`
  - `GET /api/v1/reading/practice`
- **Database Collections:** `reading_tests`, `reading_passages`, `reading_blocks`, `reading_full_test_attempts`.
- **Business Rules:**
  - 3 Passages, 40 Questions total (60 minutes).
  - Full test submission logs passage timing breakdown and attempt number.
- **Dependencies:** `readingController.js`, `readingFullTestAttemptModel.js`.
- **Critical Vulnerability Identified:** The submission endpoint accepts `req.body.evaluation` (client-graded band score, correct count, percentage) without verifying answers on the server against correct keys!
- **Required Replacement Behavior:** Implement **server-authoritative grading**: The client submits raw answers `{"q1": "True", "q2": "False"}`; the backend evaluates against stored answer keys and computes band score.
- **Tests Needed:** Server-side answer grading, band calculation tables (Academic/General), passage timing sanitization.

---

### 8. Listening Examinations
- **Current Status:** Operational.
- **Existing Endpoints:**
  - `GET /api/v1/listening-tests`
  - `GET /api/v1/listening-tests/:testId`
  - `GET /api/v1/listening-tests/:testId/parts/:partNumber`
  - `POST /api/v1/listening-tests/:testId/submit`
  - `GET /api/v1/listening-blocks/families`
  - `GET /api/v1/listening-blocks/practice`
  - `GET /api/v1/listening-blocks/:blockId`
  - `GET /api/v1/listening-blocks/:blockId/audio` (Streams MP3 with range support)
  - `POST /api/v1/listening-blocks/:blockId/submit`
- **Database Collections:** `listening_tests`, `listening_blocks`, `listening_audios`, `listening_attempts`.
- **Business Rules:**
  - 4 Parts, 40 Questions. Audio played sequentially.
  - Server grades answers with spelling tolerance and case insensitivity.
- **Dependencies:** `listeningTestController.js`, `listeningBlockController.js`, `audioStream.js`.
- **Known Issues:** Audio files stored directly in MongoDB BSON buffers (`listening_audios`).
- **Required Replacement Behavior:** Maintain audio streaming endpoint with HTTP 206 Partial Content support; migrate backend storage to S3/filesystem.
- **Tests Needed:** Audio range request headers (`206 Partial Content`), spelling tolerance evaluation, band score calculation.

---

### 9. Writing Examinations (Tasks 1 & 2)
- **Current Status:** Operational.
- **Existing Endpoints:**
  - `GET /api/v1/writing-task1/items`
  - `GET /api/v1/writing-task1/items/:itemId`
  - `GET /api/v1/writing-task1/visuals/:imageId`
  - `POST /api/v1/writing-task1/analyses`
  - `GET /api/v1/writing-task1/analyses/:analysisId`
  - `GET /api/v1/writing-task2/items`
  - `GET /api/v1/writing-task2/items/:itemId`
  - `POST /api/v1/writing-task2/analyses`
  - `GET /api/v1/writing-task2/analyses/:analysisId`
  - `GET /api/v1/writing-task2-opinion/sets`
  - `GET /api/v1/writing-task2-opinion/sets/:setId`
- **Database Collections:** `writing_task1_items`, `writing_task1_visuals`, `writing_task1_analyses`, `writing_task2_items`, `writing_task2_opinions`, `writing_task2_analyses`.
- **Business Rules:**
  - Task 1 requires visual prompt analysis (>= 150 words).
  - Task 2 requires essay writing (>= 250 words).
  - Real-time word counter and timer enforced.
- **Dependencies:** `writingTask1Controller.js`, `writingTask2Controller.js`, `writingAiEvaluationService.js`.
- **Known Issues:** Visual chart images stored as BSON Buffer in MongoDB.
- **Required Replacement Behavior:** Standardize Writing Task 1 and 2 under a unified `app.modules.examination.writing` sub-package.
- **Tests Needed:** Word count calculation, visual prompt retrieval, submission payload validation.

---

### 10. Examination Sessions and Timers
- **Current Status:** Split across client and server.
- **Existing Endpoints:**
  - WebSocket: `/ws/exam-phone-lock`
- **Business Rules:**
  - Client calculates countdown, but server verifies start and completion timestamps.
  - Expiration triggers auto-submission (`submitReason: "auto"`).
- **Known Issues:** No persistent `ExamSession` document in MongoDB tracking active in-flight states (`IN_PROGRESS`). Attempts are only written upon completion. If a student disconnects, draft answers reside solely in client LocalStorage.
- **Required Replacement Behavior:** Introduce explicit `ExamSession` state with heartbeat persistence and server-authoritative expiration timestamps.
- **Tests Needed:** Session recovery after network loss, expired session auto-close, timer tamper resistance.

---

### 11. Answer Persistence and Submission
- **Current Status:** Operational upon final submit; in-flight autosave is client-side.
- **Database Collections:** `student_task_attempts`, `listening_attempts`, `reading_full_test_attempts`.
- **Business Rules:**
  - Submissions update sequential unlock order (`assertAdditionalTaskUnlocked`).
  - Idempotent submission is required to prevent double-grading.
- **Known Issues:** Three separate attempt collections exist (`student_task_attempts`, `listening_attempts`, `reading_full_test_attempts`).
- **Required Replacement Behavior:** Unify attempt records in `student_task_attempts` with polymorphic section payloads while retaining legacy collections for read parity.
- **Tests Needed:** Submission idempotency, simultaneous submission attempts, sequential unlocking checks.

---

### 12. AI Evaluation Engine
- **Current Status:** Operational.
- **Existing Endpoints:** `/api/v1/writing-task1/analyses`, `/api/v1/writing-task2/analyses`.
- **Service:** `writingAiEvaluationService.js`.
- **Integration:** OpenRouter API (`https://openrouter.ai/api/v1/chat/completions`) using `openai/gpt-4.1-mini`.
- **Business Rules:**
  - Evaluates Task Achievement / Response, Coherence & Cohesion, Lexical Resource, Grammatical Range & Accuracy.
  - Generates summary, strengths, weaknesses, and improvement suggestions.
  - Detects off-topic essays and AI-generated text markers.
- **Known Issues:** Evaluation is synchronous; client waits up to 30 seconds for HTTP response.
- **Required Replacement Behavior:** Offload AI evaluations to background Celery tasks with status polling or WebSocket event notification.
- **Tests Needed:** OpenRouter mock evaluation, schema parser resilience, retry with backoff on HTTP 429.

---

### 13. Analytics and Progress Tracking
- **Current Status:** Operational.
- **Existing Endpoints:**
  - `GET /api/v1/students/me/analytics?period=week|month|lifetime`
  - `GET /api/v1/students/me/study-activity/heatmap`
  - `POST /api/v1/students/me/study-activity/visit`
  - `POST /api/v1/students/me/study-activity/task-time`
  - `GET /api/v1/students/me/dashboard`
- **Database Collections:** `studentanalytics`, `student_task_attempts`, `users.studyHeatmap`.
- **Business Rules:**
  - Computes band score trends, minutes studied, subskill error tables, and 12-month GitHub-style study heatmap.
- **Dependencies:** `studentAnalyticsService.js`, `studentPerformanceSummaryService.js`, `studyHeatmap.js`.
- **Required Replacement Behavior:** Implement high-performance aggregation pipelines in `app.modules.analytics`.
- **Tests Needed:** Period filtering (week/month/lifetime), heatmap entry aggregation, mistake frequency calculation.

---

### 14. Notifications
- **Current Status:** Operational.
- **Existing Endpoints:**
  - `GET /api/v1/student/notifications`
  - `PATCH /api/v1/student/notifications/:id/read`
  - `GET /api/v1/teacher/notifications`
  - `PATCH /api/v1/teacher/notifications/:id/read`
- **Database Collections:** `notifications`.
- **Business Rules:**
  - Notifications triggered on class invitations, student submissions, and announcements.
- **Dependencies:** `notificationModel.js`.
- **Required Replacement Behavior:** Implement in `app.modules.notifications` with event-driven triggers.
- **Tests Needed:** Unread counter, mark as read, event-based notification dispatch.

---

### 15. Payment and Subscription Functionality
- **Current Status:** Mocked / Schema-Only.
- **Existing Endpoints:** None (Mock data embedded in `studentProfileModel.js` and `studentController.js`).
- **Database Collections:** `studentprofiles.subscription`, `studentprofiles.billingHistory`.
- **Audit Finding:** Subscriptions are currently represented as static profile fields ($19/student, $39/teacher) without an active payment gateway integration (Stripe/Payme/Click).
- **Required Replacement Behavior:** Keep data structures intact; design clean billing interfaces for future payment gateway webhooks.

---

### 16. Background Jobs
- **Current Status:** Not implemented in legacy Node.js (handled in-process via intervals and async promises).
- **Audit Finding:** The legacy codebase has no Celery or BullMQ worker. Stale WebSocket sessions are purged via `setInterval` in `server.js`.
- **Required Replacement Behavior:** Implement Celery with Redis for AI grading tasks, email reminders, and analytics rollups.

---

### 17. WebSockets & Exam Phone Lock
- **Current Status:** Operational.
- **Existing Endpoints:** `GET /ws/exam-phone-lock` (HTTP upgrade to WebSocket).
- **Service:** `examPhoneLockWs.js`.
- **Business Rules:**
  - Generates 15-minute pairing session with QR code.
  - PC connects with `role="pc"`, Phone connects with `role="phone"`.
  - Phone sends `PAGE_HIDE`, `PHONE_UNLOCKED`, or socket disconnects -> Server dispatches `BREACH_EVENT` to PC.
- **Dependencies:** `ws` package.
- **Required Replacement Behavior:** Implement native FastAPI WebSocket endpoint (`@app.websocket("/ws/exam-phone-lock")`) preserving exact message protocols.
- **Tests Needed:** Connection handshake, pairing lifecycle, phone breach dispatch, stale session cleanup.

---

### 18. Database Indexes and Query Patterns
- **Current Status:** Basic Mongoose indexes defined on `_id`, `email`, `studentId`, `teacherId`.
- **Audit Finding:** Several high-frequency queries lack compound indexes:
  - `student_task_attempts`: Queries filter by `{ studentUserId: 1, attemptCategory: 1 }` and sort by `submittedAt: -1`.
  - `classes`: Queries filter by `{ teacherId: 1 }` and sort by `updatedAt: -1`.
- **Required Replacement Behavior:** Define explicit compound indexes following the ESR rule in Python repository initialization.

---

### 19. Deployment and Environment Configuration
- **Current Status:** Docker Compose available (`docker-compose.yml`), Node.js `Dockerfile`, `.env` configuration.
- **Audit Finding:** Node.js server container and Nginx client container defined. Local development runs on ports 5000 (server) and 5173 (client).
- **Required Replacement Behavior:** Create multi-stage `Dockerfile` for FastAPI (Uvicorn), configure `docker-compose.yml` with Redis and backend services.

---

## Conclusion & Transition to Phase 2
Phase 1 audit is complete. All 19 functional areas are cataloged with verified behaviors, dependencies, and identified vulnerabilities.
We now proceed directly to **Phase 2 — Backend Foundation**.
