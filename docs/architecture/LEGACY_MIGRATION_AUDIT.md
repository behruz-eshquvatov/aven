# Phase 5.3: Complete Express-to-FastAPI Legacy Migration Audit

> **Audit Date:** November 17, 2026  
> **Auditors:** Antigravity Senior Engineering Team  
> **Status:** READ-ONLY Architectural Audit Completed  
> **Subject Systems:** Legacy Express.js Backend (`server/`), React Frontend (`client/`), and Modern FastAPI Modular Monolith (`backend/`)  

---

## Executive Summary

Following the completion of **Phase 5.2 Examination Hardening**, this comprehensive, read-only audit establishes the exact migration progress from the legacy Express.js backend to the new FastAPI Modular Monolith.

Every legacy route, controller, service, Mongoose model, database query, WebSocket handler, and frontend consumer was inspected.

**Key Findings:**
- Core system pillars—**Identity & Authentication, Multi-Tenant Organizations, Classroom Management, Student Enrollment, Homework Assignments, Study Activity Tracking, and Objective Examination Sessions (Listening & Reading)**—are fully migrated, hardened, and verified with **46 passing automated Pytest tests**.
- However, **100 legacy HTTP endpoints and 1 real-time WebSocket endpoint remain unmigrated in FastAPI**.
- The frontend currently cannot function solely on FastAPI because essential features—specifically **AI Writing Evaluation (Task 1 & Task 2), Test Catalog Browsing, the Student Dashboard & 30-Day Daily Tasks Curriculum, the Results Center, Writing Visual Media Streaming, and Anti-Cheating Phone Lock WebSockets**—still reside exclusively in Express.js.
- **Express cannot be retired at this time.** A staged, capability-driven roadmap is established below.

---

## 1. Migration Metrics & Reconciled Endpoint Counts

> **Denominator Clarification:**  
> - **Total Legacy HTTP Endpoints in Express:** **155** (100.0% of HTTP scope)  
> - **Total Legacy WebSocket Endpoints in Express:** **1** (`WS /ws/exam-phone-lock`)  
> - **Total Legacy Network Endpoints:** **156** (155 HTTP + 1 WebSocket)  
> 
> *Net-new modern endpoints implemented in FastAPI (such as tenant member CRUD, invitation tokens, and homework aggregate results) do NOT inflate the legacy denominator and are cataloged separately.*

### 1.1 Reconciled Network Endpoint Status Summary

| Status Category | Legacy HTTP Endpoints | Legacy WebSocket Endpoints | Total Network Endpoints | Percentage of Legacy Scope |
| :--- | :---: | :---: | :---: | :---: |
| **1. Fully Migrated and Verified** | 36 | 0 | **36** | **23.08%** |
| **2. Migrated but Not Verified** | 3 | 0 | **3** | **1.92%** |
| **3. Partially Migrated** | 16 | 0 | **16** | **10.26%** |
| **4. Not Migrated** | 98 | 1 | **99** | **63.46%** |
| **5. Intentionally Retired / Obsolete** | 2 | 0 | **2** | **1.28%** |
| **RECONCILED TOTAL** | **155** | **1** | **156** | **100.00%** |

---

## 2. Breakdown of Migrated vs. Missing Capabilities

### Fully Migrated & Verified (36 Endpoints)
Every endpoint in this category is backed by real MongoDB database operations, has a dedicated use case, and is confirmed by automated Pytest integration tests:
- **Identity & Authentication (8):** `check-email`, direct `register`, `login` with legacy Bcrypt transparent upgrade, `refresh` with SHA-256 rotation and reuse revocation, `logout` with cookie clearing, `auth/me`, and password reset verify & commit (`/reset-password/verify`, `/reset-password`).
- **System & Health (2):** Root endpoint (`/`) and real MongoDB/Redis connection health ping (`/system/health`).
- **Organizations (1):** Prefix/text organization search (`/organizations/search`).
- **Teacher Classrooms & Cohorts (10):** Full CRUD for classes, overview metrics, homework units, student enrollment lists, student invites, ejections, and student exam attempt reviews.
- **Teacher Profile & Controls (4):** Profile view/edit, student attempt inspection, and mobile phone exemption toggling.
- **Student Classrooms & Enrollment (3):** Active membership queries, responding to class join requests, and voluntary class leaving.
- **Student Profile & Study Heatmaps (6):** Profile viewing/editing, study activity event recording, and multi-year study heatmaps.
- **Objective Examination Lifecycle (2):** Full Listening test submission with band conversion, and byte-range audio streaming (`HTTP 206 Partial Content`).

### Migrated but Not Verified (3 Endpoints)
The following endpoints are fully implemented in FastAPI routers and application use cases, but were downgraded from "Verified" because they currently lack explicit test execution in the Pytest suite:
1. `POST /api/v1/auth/register/start`: Implemented via `StartRegisterUseCase` (OTP generation & Resend dispatch), but tests used direct registration fallback.
2. `POST /api/v1/auth/register/verify-otp`: Implemented via `VerifyRegisterOtpUseCase`, but not explicitly exercised in automated test runs.
3. `POST /api/v1/auth/forgot-password`: Implemented via `RequestPasswordResetUseCase`, but integration tests seeded the reset token directly in the database rather than making an HTTP call.

### Partially Migrated (16 Endpoints)
- **API Root Prefix:** Express mounted `GET /api/v1/` returning version info; FastAPI superseded this with `GET /api/v1/system/info`, leaving the bare `/api/v1` path returning 404.
- **Examination Initiation & Content Hydration:** Content for Listening and Reading tests is loaded into immutable candidate attempt snapshots via `POST /api/v1/examinations/attempts/start`, but direct public `GET /listening-tests/:id`, `GET /listening-blocks/:id`, and `GET /reading/full-tests/:id` catalog endpoints are missing.
- **Exam Submission Route Aliases:** Handled centrally by `POST /examinations/attempts/{id}/submit`, but legacy URLs `POST /listening-blocks/:blockId/submit` and `POST /reading/full-tests/:testId/submit` are unmounted.
- **Password Updates:** Consolidated into `POST /api/v1/auth/change-password`, but legacy aliases `PATCH /teacher/me/profile/password` and `PATCH /students/me/profile/password` are missing.
- **Results Center Details:** Handled by UUID via `GET /examinations/attempts/{id}/result`, but legacy compound route `GET /students/me/results/:taskGroupId/attempts/:attemptRef` is missing.

### Intentionally Retired (2 Endpoints)
1. `POST /api/v1/students/:studentId/seed`: Insecure test fixture route in production routing. Retired.
2. `POST /api/v1/writing-task2-opinion/initialize`: Exposed raw MongoDB collection creation via public HTTP. Replaced by FastAPI lifespan startup index management.

---

## 3. Non-HTTP Capabilities Inventory

| Non-HTTP Capability | Legacy Express Implementation | Modern FastAPI Target | Migration Status |
| :--- | :--- | :--- | :--- |
| **Exam Phone-Lock WebSocket** | `ws` package mounted on Node `http.Server` at `/ws/exam-phone-lock`. Pairs PC desktop and candidate phone camera lock; syncs heartbeats and breach alerts. | FastAPI WebSocket endpoint with Redis pub/sub and state backing. | **NOT_MIGRATED** |
| **Phone-Lock Session Purge** | In-memory `setInterval(..., 60000)` checking 15-minute TTL. | Managed via native Redis key TTL (`EXPIRE`). | **NOT_MIGRATED** |
| **Email Dispatch** | `emailService.js` calling Resend API. | `app.modules.identity.infrastructure.email_service` (supports Resend API and local logging fallback). | **MIGRATED_AND_VERIFIED** |
| **Multimodal AI OCR Ingestion** | `superAdminController.js` calling OpenRouter vision models to extract questions from book photos. | Celery background task with OpenRouter multimodal client. | **NOT_MIGRATED** |
| **Visual Asset Storage** | Binary PNG/JPEG stored in MongoDB BSON `$binary` (`writing_task1_visuals`). | Cloudflare R2 / MinIO / S3 object storage with pre-signed URLs. | **NOT_MIGRATED** |
| **Audio Asset Storage** | Binary MP3 stored in MongoDB BSON `$binary` (`listening_audios`). | S3 object storage with CDN edge streaming (Phase 7). | **PARTIALLY_MIGRATED** (Streaming works from MongoDB). |

---

## 4. Database Compatibility Analysis

The audit compared the 28 MongoDB collections used in Express against the collections owned by FastAPI:

### 4.1 Shared Collections in Active Use
1. **`users`:**
   - *Express:* Used Mongoose schema with `password` (bcrypt), `role`, `organizationId`, and `studyHeatmap`.
   - *FastAPI:* Pure PyMongo Async mapping with `hashed_password` (supports both Argon2id and legacy Bcrypt), `role`, `organization_id`, and `studyHeatmap`.
   - *Risk:* **LOW.** FastAPI transparently handles legacy document formats and upgrades passwords on login.
2. **`classes`:**
   - *Express:* Model `TeacherClass`, collection `"classes"`.
   - *FastAPI:* Module `classrooms`, collection `"classes"`.
   - *Risk:* **ZERO.** Identical collection name, schemas, and query filters.
3. **`class_memberships` & `class_join_requests`:**
   - *Express:* Mongoose models `ClassMembership`, `ClassJoinRequest`.
   - *FastAPI:* Module `enrollment`.
   - *Risk:* **ZERO.** Document structures are identical.
4. **`studentprofiles`:**
   - *Express:* Model `StudentProfile`, collection `"studentprofiles"`.
   - *FastAPI:* Module `profiles`.
   - *Risk:* **ZERO.** Identical fields and query access.
5. **`listening_tests`, `listening_blocks`, `listening_audios`, `reading_tests`, `reading_passages`, `reading_blocks`:**
   - *Express:* Read directly by controllers.
   - *FastAPI:* Read by `content_repository.py` and `router.py`.
   - *Risk:* **ZERO.** PyMongo Async reads legacy documents seamlessly.

### 4.2 Divergent / Modernized Collections
- **Examination Attempts:**
  - *Express:* Fragmented across `listening_attempts`, `reading_full_test_attempts`, and `student_task_attempts`.
  - *FastAPI:* Consolidated into `examination_attempts` with query-driven compound indexes.
  - *Risk:* **MEDIUM.** Historic attempts generated in Express remain in the old collections. A one-time data migration script must backfill past attempts into `examination_attempts` before Express is decommissioned.

---

## 5. Frontend Compatibility & Critical Blockers

The React frontend (`client/src/`) relies on `client/src/lib/apiClient.js` for all HTTP traffic. Auditing all frontend pages revealed five critical blockers preventing a cutover to FastAPI:

1. **Student Dashboard & 30-Day Tasks Failure:**
   - Navigating to `/student/dashboard` immediately requests `GET /students/me/dashboard` and `GET /students/me/daily-tasks`.
   - In FastAPI, both return `404 Not Found`, rendering the student landing page unusable.
2. **Test Catalog Browsing Failure:**
   - The test library pages (`/student/listening`, `/student/reading`) request `GET /listening-tests?status=published` and `GET /reading/full-tests?status=published`.
   - In FastAPI, these routes do not exist. Students cannot browse or select exams.
3. **AI Writing Evaluation Missing (Phase 6):**
   - Submitting essays on `/student/writing-task1` or `/student/writing-task2` calls `POST /writing-task1/analyses` and `POST /writing-task2/analyses`.
   - These routes are not mounted in FastAPI.
4. **Writing Visual Images Missing:**
   - Writing Task 1 runner fetches `/api/v1/writing-task1/visuals/:imageId`. Returns 404 in FastAPI.
5. **Anti-Cheating Phone Lock Disconnected:**
   - Exam runner attempts to connect to `WS /ws/exam-phone-lock`. Connection fails under FastAPI.

---

## 6. Security and Authorization Audit

1. **Super Admin URL Credentials Vulnerability (Legacy):**
   - The legacy Express app passes credentials in the URL: `/api/v1/super-admin/:password/*`.
   - This leaks passwords into browser histories, server access logs, and reverse proxy logs.
   - **Recommendation:** Do not port this insecure pattern. Replace it in FastAPI with JWT-authenticated `platform_admin` RBAC routes.
2. **Insecure Client-Side Scoring Eliminated (FastAPI):**
   - Express accepted `req.body.evaluation` directly from student browsers for Listening and Reading exams.
   - FastAPI completely eliminates this IDOR vulnerability by calculating all scores objectively on the server from raw answers.
3. **Multi-Tenant Context Enforcement (FastAPI):**
   - FastAPI enforces tenant boundaries on all organization-scoped operations (`organization_id`), preventing cross-tenant data leakage.

---

## 7. Recommended Implementation Sequence (Prioritized by MVP Impact)

To achieve a functional MVP and systematically retire the legacy Express backend, the remaining work is organized into four prioritized tiers:

```
┌─────────────────────────────────────────────────────────────┐
│ Tier 1: Functional MVP (Immediate Next Priority)            │
│ • Milestone 5.4: Content Library & Test Catalog Browsing    │
│   (Restores /listening-tests, /reading/full-tests, practice)│
│ • Milestone 5.5: Student Dashboard & Daily Tasks Baseline   │
│   (Unblocks /students/me/dashboard and 30-day task units)   │
└──────────────────────────────┬──────────────────────────────┘
                               │
┌──────────────────────────────▼──────────────────────────────┐
│ Tier 2: Required for Full Production                        │
│ • Milestone 6: AI Evaluation Engine (Writing Task 1 & 2)    │
│ • Milestone 6.1: Results Center & Historical Review         │
│ • Milestone 6.2: Dynamic Analytics & Weakness Engine        │
│ • Milestone 6.3: Task 1 Visual Media Streaming              │
└──────────────────────────────┬──────────────────────────────┘
                               │
┌──────────────────────────────▼──────────────────────────────┐
│ Tier 3: Advanced Functionality                              │
│ • Milestone 7.1: Exam Phone-Lock WebSocket (Redis state)    │
│ • Milestone 7.2: Authenticated Admin Operations (RBAC)      │
│ • Milestone 7.3: S3 Object Storage Transition               │
└──────────────────────────────┬──────────────────────────────┘
                               │
┌──────────────────────────────▼──────────────────────────────┐
│ Tier 4: Decommissioning & Retirement                        │
│ • Milestone 8: Historical Attempt Data Backfill             │
│ • Final Regression Verification & Express Server Shutdown   │
└─────────────────────────────────────────────────────────────┘
```

---

## 8. Final Verdict: Can Express.js Be Retired?

> [!CAUTION]
> ### FINAL AUDIT VERDICT: **NO**
> 
> The Express.js backend **cannot** be retired at this time.
> 
> **Evidence:**
> 1. Out of 155 legacy HTTP endpoints, only **36 (23.2%) are fully migrated & verified**, **3 (1.9%) are unverified**, **16 (10.3%) are partially migrated**, and **98 (63.2%) are not migrated**.
> 2. The 1 legacy WebSocket endpoint (`WS /ws/exam-phone-lock`) is completely unmigrated.
> 3. The React frontend crashes on the student dashboard, test catalog browsing, and essay submissions when connected to FastAPI alone.
> 
> **Recommended Next Step:**
> Proceed immediately to **Milestone 5.4 (Content Library & Test Catalogs)** and **Milestone 5.5 (Student Dashboard & Daily Tasks)** to deliver a 100% functional Listening & Reading MVP before embarking on the asynchronous AI Evaluation engine.
