# Architecture Decision Records (ADRs)

This document tracks all significant architectural decisions made during the IELTS Platform backend transformation.

---

## ADR-001: Modular Monolith Architecture
- **Status:** Accepted
- **Context:** The legacy Express.js backend was organized by controllers/services with mixed domain boundaries and direct cross-collection access. A decision was needed whether to extract microservices or retain a single deployable unit.
- **Decision:** Implement a **Modular Monolith** using Clean Architecture and selective Domain-Driven Design in Python (FastAPI).
- **Consequences:**
  - *Positive:* High cohesion, zero distributed network latency, single deployment pipeline, simplified data transactions in MongoDB.
  - *Negative:* Requires strict linting and module boundary checks to prevent accidental coupling.
- **Alternatives Considered:** Distributed microservices (rejected: unnecessary complexity, operational overhead, eventual consistency problems for an educational SaaS of this scale).

---

## ADR-002: Technology Stack Selection (Python 3.11+ / FastAPI / Pydantic v2)
- **Status:** Accepted
- **Context:** The platform requires high-performance asynchronous I/O, rigorous schema validation, rich OpenAPI documentation, and native alignment with AI/ML evaluation ecosystems (OpenRouter, Whisper, OCR).
- **Decision:** Adopt Python 3.11+, FastAPI, Pydantic v2, and Uvicorn.
- **Consequences:**
  - *Positive:* Native async/await event loop, automatic request validation and serialization, first-class OpenAPI generation, seamless integration with AI SDKs.
  - *Negative:* Need to replace Express.js middleware and Node.js-specific modules (e.g. `express.raw` uploads).
- **Alternatives Considered:** Remaining on Express.js (rejected: lacks strong type safety and clean architecture boundaries); NestJS (rejected: Python preferred for AI evaluation pipelines and data modeling).

---

## ADR-003: Database Persistence — Official PyMongo Async API (`AsyncMongoClient`)
- **Status:** Accepted
- **Context:** MongoDB is the authoritative database with 24 existing collections and active documents. Motor was historically used in older FastAPI projects, but Motor is now considered legacy compared to the official `pymongo.asynchronous` driver released in PyMongo 4.9+.
- **Decision:** Use `pymongo.asynchronous.AsyncMongoClient` exclusively. **Do not introduce Motor.** Do not migrate to PostgreSQL.
- **Consequences:**
  - *Positive:* Official, first-party asynchronous driver with direct support from MongoDB; full compatibility with existing MongoDB BSON document models.
  - *Negative:* Third-party ODM libraries (like Beanie) which depend on Motor cannot be used; repositories must directly use PyMongo Async API.
- **Alternatives Considered:** Motor (rejected: non-standard third-party wrapper); PostgreSQL (rejected: violates project requirement to maintain existing MongoDB data and document structures).

---

## ADR-004: Preservation of Legacy Express Server during Migration
- **Status:** Accepted
- **Context:** The platform is in active development with a live React frontend. Rewriting everything at once in a single "big bang" switch would break frontend functionality.
- **Decision:** Keep the existing `server/` directory fully functional and intact. Build the new Python/FastAPI backend in `backend/`. Introduce an incremental migration strategy where endpoints are tested and verified before routing traffic.
- **Consequences:**
  - *Positive:* Zero disruption to current frontend and ongoing practice sessions; allows side-by-side contract testing and parity verification.
  - *Negative:* Temporarily maintaining two codebases in the repository.

---

## ADR-005: Server-Authoritative Exam Timing & Integrity Protocols
- **Status:** Accepted
- **Context:** In the legacy code, client-submitted evaluation payloads for Reading full tests were accepted without server-side verification, and client timestamps could be manipulated.
- **Decision:** Enforce that the server clock is the absolute authority for test start times, elapsed duration, expiration times, and answer evaluation. WebSocket Phone Lock pairing is required to enforce active exam conditions.
- **Consequences:**
  - *Positive:* Eliminates client-side score falsification and ensures authentic IELTS exam integrity.
  - *Negative:* Requires server-side grading algorithms for all objective question blocks (Listening & Reading).

---

## ADR-006: Asynchronous Background Processing with Celery & Redis
- **Status:** Accepted
- **Context:** AI Writing evaluation (via OpenRouter LLM) and email dispatches (via Resend/SMTP) can take 5–30 seconds. In the legacy backend, some HTTP requests blocked until LLM completions finished.
- **Decision:** Offload long-running AI evaluations, notification dispatches, and daily analytics rollups to Celery background workers backed by Redis.
- **Consequences:**
  - *Positive:* Fast HTTP response times (< 200ms) for exam submissions; automatic retries with exponential backoff on AI provider rate limits.
  - *Negative:* Requires running Redis and Celery worker processes alongside the web server.

---

## ADR-007: Object Storage Strategy for Examination Media
- **Status:** Accepted
- **Context:** The legacy Express backend stored up to 50MB audio buffers and image bytes directly inside MongoDB collections (`listening_audios`, `writing_task1_visuals`). This risks breaching MongoDB's 16MB document limit and causes RAM working-set bloat.
- **Decision:** Introduce an abstract storage service (`IObjectStorageService`) with an S3-compatible backend (MinIO/AWS S3) and local filesystem adapter for development. In the interim, provide backward-compatible streaming from the existing MongoDB buffer collections.
- **Consequences:**
  - *Positive:* Scalable media streaming with standard HTTP 206 Partial Content range requests; preserves MongoDB RAM for indexing and document queries.

---

## ADR-008: Multi-Tenant Role Architecture & Multi-Organization Memberships
- **Status:** Accepted
- **Context:** In this educational platform, users may participate in multiple educational centers or schools simultaneously (e.g., teaching at one academy while studying IELTS in another). Hardcoding a permanent single role or organization on the user document limits SaaS expansion and causes privilege conflation.
- **Decision:** Decouple platform-level identity from organization-level tenancy. The `Identity` module manages credentials and global accounts. The `Organizations` module manages tenants and `OrganizationMembership` records (`user_id`, `organization_id`, `role`, `status`). System authorization validates authenticated user, active tenant context, and membership status dynamically.
- **Consequences:**
  - *Positive:* Supports multi-school operations, distinct roles per organization, seamless switching, and strict zero-trust tenant isolation.
  - *Negative:* Multi-tenant operations require querying organization membership records rather than reading static claims on a single user record.

---

## ADR-009: Hybrid Password Hashing (Argon2id + Bcrypt Transparent Upgrade) & Session Family Reuse Detection
- **Status:** Accepted
- **Context:** Existing users in MongoDB have passwords hashed with Bcrypt (`$2b$12$...`). Storing plaintext or forcing mass password resets damages user experience. Simultaneously, token theft risks require hardened refresh token lifecycles.
- **Decision:** 
  1. Default to Argon2id (`time_cost=3`, `memory_cost=64MB`) for all new user registrations and password changes.
  2. Implement backward-compatible verification for legacy Bcrypt hashes; upon successful login, automatically and transparently upgrade the stored hash to Argon2id.
  3. Store refresh token sessions in `refresh_sessions` with session family tracking and cryptographic SHA-256 hashing.
  4. Implement strict token rotation with reuse detection: replaying an already rotated refresh token triggers instant revocation of the entire session family.
- **Consequences:**
  - *Positive:* Zero disruption for existing students/teachers; automatic security upgrade over time; robust protection against replay and token leakage attacks.

---

## ADR-010: Educational Cohort Isolation, Multi-Tenant Enrollment, and Sliding-Window Study Activity Deduplication
- **Status:** Accepted
- **Context:** Core educational workflows (classrooms, enrollment, homework assignments, and study activity tracking) require strict boundaries:
  1. Cross-tenant leakage: teachers from Organization A must never view or enroll students belonging to Organization B.
  2. Single active cohort policy: legacy business rules specify that an enrolled student can only be active in one classroom cohort at any given time.
  3. Client activity spam: automated clients or network retries frequently submit redundant learning event pings, which would artificially inflate student study heatmaps.
- **Decision:**
  1. **Decoupled Educational Modules:** Separate educational responsibilities into dedicated bounded contexts: `profiles` (learning bios and phone exemptions), `classrooms` (cohort lifecycles), `enrollment` (memberships and join requests), `assignments` (homework distribution), and `study_activity` (learning events and heatmaps).
  2. **Cross-Tenant Guardrails:** `InviteStudentToClassUseCase` verifies that the invited student belongs to the same organization as the classroom. Cross-tenant enrollment attempts are rejected with `403 Forbidden` (`CROSS_TENANT_ENROLLMENT_DENIED`).
  3. **Teacher Ownership Enforcement:** All cohort updates, assignment publications, and student ejections verify that the requesting teacher is the authoritative owner of the classroom or holds platform/organization admin privileges.
  4. **Sliding-Window Activity Deduplication:** `RecordStudyActivityUseCase` enforces a 5-minute sliding window check for identical `(student_id, event_type, source_resource_id)`. Re-submissions within the window return the existing event without re-incrementing active minutes.
  5. **Dual-Model Serialization Compatibility:** Use Pydantic v2 wrap serializers on responses (e.g., `ClassroomDetailResponse`) to emit both legacy `{ "class": ... }` and standard `{ "classroom": ... }` JSON structures, ensuring zero regressions for both legacy frontend code and clean API consumers.
- **Consequences:**
  - *Positive:* Guarantees multi-tenant isolation; eliminates double-counting in analytics; maintains 100% backward compatibility with existing frontend calls.

---

## ADR-011: Examination Lifecycle, Server-Authoritative Timers, Immutable Content Snapshots, and Objective Scoring
- **Status:** Accepted
- **Context:**
  1. The legacy Express implementation allowed client browsers to grade themselves and submit raw score payloads (`req.body.evaluation`), creating a critical academic integrity vulnerability where students could forge band scores.
  2. Client-side timers were vulnerable to local clock manipulation and page refreshes, which could reset countdown timers.
  3. Dynamic tests edited by teachers or admins during active examinations risked altering questions mid-flight for enrolled candidates.
  4. Network flakiness or student panic often leads to repeated submit button presses, which risked duplicate records or state corruption.
- **Decision:**
  1. **Authoritative Server Clock:** Start times (`started_at`), durations, expiration times (`expires_at = started_at + duration + grace_period`), and remaining seconds are strictly computed by the backend using UTC timestamps. Client clocks are untrusted.
  2. **Session Recovery Preserves Elapsed Time:** Resuming an in-progress session (`/attempts/active` or `/attempts/start`) recalculates exact remaining server time ($\max(0, \text{expires\_at} - \text{now})$) without resetting or extending the timer.
  3. **Immutable Content Snapshots:** When an attempt starts, the examination module snapshots test metadata, sections, parts, and questions into `examination_attempts.question_snapshot`. The public snapshot DTO strictly strips correct answer keys (`acceptedAnswers`), completely eliminating client-side inspection.
  4. **Atomic Answer Persistence:** In-flight answer updates are persisted atomically to MongoDB via `$set` operations, ensuring continuous crash recoverability without risking data loss.
  5. **Objective Scoring Engine:** Backend evaluation evaluates student answers against accepted alternatives, supporting whitespace normalization, case-insensitivity, word limit constraints (`maxWords`), and binary judgement abbreviations (`T`/`F`/`NG`). Scores are converted to official IELTS Band Scores (0.0 to 9.0) using standardized Cambridge conversion tables.
  6. **Idempotent Finalization:** Submitting an already finalized or expired attempt idempotently returns the existing graded result without modifying timestamps or re-running scoring. Attempts post-finalization cannot be modified (`409 Conflict`).
- **Consequences:**
  - *Positive:* Eliminates client-side score falsification; guarantees academic fairness and timer integrity; ensures continuous attempt recoverability.
  - *Negative:* Increases storage per attempt due to snapshotting questions; requires server-side time synchronization (UTC).

---

## ADR-012: Examination Hardening, Multi-Select Scoring Pools, Multi-Collection Content Hydration, Byte-Range Audio Streaming, and Teacher Review Contracts
- **Status:** Accepted
- **Context:**
  1. **Multi-Select Scoring Exploit:** The legacy scoring engine and naive matching allowed repeated identical tokens (e.g., submitting "A" for both questions in a 2-choice question group) to be credited multiple times if "A" was in the accepted answer list.
  2. **Multi-Collection Reading Content:** Unlike single-document test schemas, legacy Reading content is partitioned across three collections (`reading_tests` -> `reading_passages` -> `reading_blocks`). Starting a reading exam required hydrating these into an immutable question snapshot while strictly preserving passage sequence, block order, and question numbers, while stripping answer keys.
  3. **Assignment Boundary Enforcement:** Exam attempts launched in the context of homework assignments (`assignment_id`) lacked server-side verification of assignment existence, classroom enrollment, active publishing status, submission due dates, and cross-organization tenancy.
  4. **Audio Media Delivery:** Listening examinations require progressive HTML5 `<audio>` playback and scrubbing. The backend needed to stream audio binaries with HTTP `206 Partial Content`, `Range`, and `Content-Range` headers to replace legacy Express endpoints.
  5. **General Training Reading Band Scales:** IELTS defines distinct band score conversion scales for Academic Reading and General Training Reading. Defaulting or silently assuming Academic Reading distorts scores for General Training candidates.
  6. **Teacher Examination Review:** Teachers require authorized access to student examination attempts, historical progress, assignment cohort distributions, and detailed per-question answer breakdowns without bypassing organization or classroom boundaries.
- **Decision:**
  1. **Multi-Select Depleting Pool Matching:** Group multi-select questions within each question block, extract all accepted tokens into a depleting pool, and score student answers using a 2-pass matching algorithm so repeated choices only match once.
  2. **Deterministic Reading Hydration:** Hydrate Reading tests via `reading_tests` -> `reading_passages` -> `reading_blocks` preserving passage numbers, block order, and question numbers. Support single-block reading practice (1200s timeout) and full tests (3600s timeout). Sanitize questions server-side.
  3. **Strict Assignment Boundary Validation:** Integrated with `IAssignmentService` and `IEnrollmentService` via public module interfaces. Enforce assignment existence (404), draft/archived status rejection (409), deadline expiration rejection (409), student classroom enrollment verification (403), content test ID matching (400), and cross-organization tenant isolation (403). Allow independent practice attempts when `assignment_id` is omitted.
  4. **Byte-Range Audio Streaming:** Implemented `stream_audio_response()` with full HTTP 206 Partial Content, Content-Range, Accept-Ranges, and HTTP 416 Range Not Satisfiable handling for both `/listening-blocks/{block_id}/audio` (legacy compatibility) and `/examinations/audio/{audio_id}`.
  5. **Explicit Academic vs. General Training Band Conversion:** Extended Cambridge conversion engine with `GENERAL_TRAINING_READING_BAND_THRESHOLDS` and explicit `exam_module` validation (`academic` vs `general_training`), rejecting invalid modules with `ValueError`.
  6. **Secure Teacher Review Workflows:** Added teacher review endpoints (`GET /teacher/classes/{class_id}/students/{student_id}/attempts`, `GET /teacher/students/{student_id}/attempts/{attempt_id}`, and assignment aggregates `GET /teacher/classes/{class_id}/assignments/{assignment_id}/results`) verifying classroom ownership and teacher role authorization.
- **Consequences:**
  - *Positive:* Eliminates duplicate-token scoring exploits; provides complete Reading and Listening feature parity; ensures strict multi-tenant assignment integrity; supports smooth audio playback for browser clients; enables rich teacher analytics.
  - *Negative:* Multi-collection hydration adds database read operations on attempt creation (mitigated by snapshot caching in the attempt document).

---

## ADR-013: Content Library, Test Catalog Discovery, and Student Dashboard Baseline

- **Status:** Accepted
- **Context:**
  1. **Catalog & Discovery Endpoints:** The React client (`client/src/services/studentService.js`, `StudentListeningFullTestsPage.jsx`, `StudentReadingFullTestsPage.jsx`, `StudentReadingByPassagePage.jsx`, `StudentListeningFamilyPage.jsx`) relies on discovery endpoints (`GET /api/v1/listening-tests`, `GET /api/v1/listening-tests/part-groups`, `GET /api/v1/listening-blocks/practice`, `GET /api/v1/listening-blocks/families`, `GET /api/v1/reading/full-tests`, `GET /api/v1/reading/passages-with-blocks`, `GET /api/v1/reading/practice`) to list tests, part breakdowns, practice question families, and passages with linked blocks.
  2. **Legacy Submission Aliases:** Client exam flows submit attempts via legacy URLs (`POST /api/v1/listening-blocks/{id}/submit` and `POST /api/v1/reading/full-tests/{id}/submit`), requiring authoritative backend grading, activity tracking, and backwards-compatible response payloads.
  3. **Composite Student Dashboard Baseline:** The student dashboard (`GET /api/v1/students/me/dashboard`) aggregates data from multiple modules: active classroom and teacher metadata (`enrollment`, `classrooms`), target band and profile (`profiles`), learning streak and study time (`study_activity`), completed test count and recent attempt breakdowns (`examinations`), and assigned tasks (`assignments`).
- **Decision:**
  1. **Modular Catalog Repository & Use Cases:** Implemented `PyMongoCatalogRepository` and dedicated use cases in `app.modules.examinations` querying `listening_tests`, `listening_blocks`, `listening_audios`, `reading_tests`, `reading_passages`, and `reading_blocks`. Structured response models matching React frontend expectations with status filtering, pagination, block enrichment, and progression indicators.
  2. **Authoritative Submission Aliases:** Implemented legacy submission routes (`POST /api/v1/listening-blocks/{id}/submit` and `POST /api/v1/reading/full-tests/{id}/submit`) that dynamically start attempts if in-flight sessions do not exist, grade via `SubmitExaminationAttemptUseCase` with the objective Python scoring engine, record study activity, and return the legacy outcome contract (`{ success, attempt, evaluation }`).
  3. **Composite Dashboard Orchestrator:** Implemented `GetStudentDashboardUseCase` in `app.modules.profiles` coordinating `IEnrollmentService`, `IClassroomService`, `IAssignmentService`, `PyMongoExaminationAttemptRepository`, and `IStudyActivityService`. Returns a dual-compatible schema containing both modern baseline metrics (`stats`, `activeClass`, `todayTasks`, `recentAttempts`) and legacy client structures (`profile`, `dailyTasks`, `heatmap`, `analyticsSummary`). Sub-resource endpoints `GET /api/v1/students/me/daily-tasks` and `GET /api/v1/students/me/task-attempts/recent-completed` were also mounted to provide full compatibility with `studentService.js`.
- **Consequences:**
  - *Positive:* Restores 100% frontend compatibility for catalog browsing, test initiation, legacy submission, and student dashboard landing without modifying frontend code or compromising domain boundaries.
  - *Negative:* Additional aggregation queries on dashboard load (optimized with indexed queries and limiting recent attempts to 11/20 items).





