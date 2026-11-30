# Remaining Migration Roadmap: Express to FastAPI Retirement

> **Audit & Planning Date:** November 17, 2026  
> **Target Architecture:** Python 3.11+, FastAPI Modular Monolith, PyMongo Async, MongoDB 7.0+, Redis 7.0+, Celery  
> **Goal:** Structured, dependency-aligned roadmap to achieve a complete functional MVP, complete production scope, and decommission Express.js safely.  

---

## 1. Prioritized Dependency Graph

### Execution stages

| Stage | Scope | Status or initial work |
| --- | --- | --- |
| 1. Student task history | Task-attempt list, recent completions, results history and detail, and links to Writing analyses. | FastAPI implementation complete. Gateway cutover follows the Stage 5 rollout. |
| 2. Tasks and classrooms | Daily-task progress and writes, class enrollment, teacher student management, notifications, and student and teacher analytics. | In progress. Classroom search, the teacher student directory, notifications, daily curriculum, task submission and completion, saved analytics, classroom task-attempt history, and homework breakdowns are implemented. |
| 3. Exam and Writing workflows | Remaining Listening practice reads, Reading and Listening attempt compatibility, Writing submissions and analyses, media, and the exam phone-lock WebSocket. | In progress. Listening practice-by-part is implemented in FastAPI. |
| 4. Platform administration | Move legacy admin content and curriculum tools to authenticated Python endpoints, including authoring and import workflows. | In progress. FastAPI provides administrator status and curriculum catalog reads. |
| 5. Cutover and retirement | Reconcile partial routes, verify auth and data compatibility, move remaining gateway traffic, backfill historical data where required, and retire Express. | In progress. The gateway has an opt-in switch and rollback for the nine Stage 1 routes. |

Stage 1 reads legacy `student_task_attempts` by authenticated `studentUserId`. The FastAPI task-attempt list preserves the existing filters, pagination, and summary fields. The `/api/v1/students/me/daily-tasks/recent-completed` route preserves completion filters and links to Reading, Listening, and Writing results. The `/api/v1/students/me/results/history` route preserves category counts, grouped history, and the latest five attempts per task. The `/api/v1/students/me/results/task-detail` route preserves task source filters, attempt selection, and the question review summary. The `/api/v1/students/me/results` route preserves Results Center category counts, group IDs, stable attempt numbering, and navigation links. The `/api/v1/students/me/results/{taskGroupId}/attempts` route shares that numbering and accepts ascending or descending order. Profiles exposes the results routes, Assignments reads the attempt records, and public Examination and Writing catalog services supply display titles and metadata. The gateway continues to serve these routes from Express pending staging comparison with shared historical data.

The compound attempt detail route at `/api/v1/students/me/results/{taskGroupId}/attempts/{attemptRef}` adds the selected attempt's review details and weak areas. Writing owns the legacy analysis lookup and returns feedback when the stored student ID matches, or when an older report with no owner ID has the student's email. Reports without a matching owner return a null analysis alongside the attempt detail. The Writing redirect at `/api/v1/students/me/results/{taskGroupId}/writing-redirect` uses the same attempt selection as the detail route and returns the frontend route. The dashboard's `/api/v1/students/me/task-attempts/recent-completed` alias returns legacy task completions and falls back to native exam records when no legacy completions are available and no category filter applies.

Stage 2 includes `GET /api/v1/teacher/classes/{classId}/students/search`, the teacher and student notification inboxes and mark-as-read routes, and `POST /api/v1/teacher/classes/{classId}/message`. Search checks classroom ownership and organization access before returning invite candidates. The Notifications module owns legacy notification persistence and delivers classroom messages to active members. `GET /api/v1/teacher/classes/{classId}/students/{studentId}/progress` verifies classroom ownership, organization access, and active enrollment before Assignments reads the student's progress from `student_unit_progress`. The sibling `/analytics` route uses the same access check and reads saved snapshots from `studentanalytics` by the enrolled student's normalized email. The `/attempts` route reads completed legacy task attempts through the Assignments public interface and falls back to native exam history when there are no completed legacy attempts. The classroom homework overview and selected-unit breakdown combine published units, active enrollment, and homework activity. Assignments requests ownership-checked risk flags through Writing's public interface. Student daily-task reads calculate calendar and prerequisite locks and unit attempt history from completed attempts. The email-based daily-task route also supports authorized classroom teachers. The completion endpoint records an unlocked task once. General submissions check daily and additional-task progression, use verified Writing bands, and support safe retries. Both daily writes rebuild the teacher-facing progress projection. `GET /api/v1/teacher/students` returns the scoped directory with class filters, sorting, pagination, performance metrics, and the leading weakness. Its attempt list and detail routes share the active-enrollment check and return legacy Results Center details with a native exam fallback. The student analytics route calculates band trends, study activity, unit scores, and weak areas from the authenticated student's data. Remaining Stage 2 work includes legacy student plan edits and manual status overrides.

Stage 3 starts with `GET /api/v1/listening-tests/{testId}/parts/{partNumber}`. Examinations reads block and audio metadata, and Assignments supplies the signed-in student's completed practice attempts. The response preserves progression and omits answer fields. The gateway continues to serve the route from Express.

Stage 4 starts with `GET /api/v1/admin/status`, `GET /api/v1/admin/daily-units`, and `GET /api/v1/admin/daily-units/sources`. These endpoints require an active account with the persisted `platform_admin` role. Assignments owns curriculum units, while Examinations and Writing supply catalog metadata through their public interfaces. Curriculum writes, content authoring and imports, and integration with the admin UI are pending.

Stage 5 starts with the `STUDENT_RESULTS_TARGET` gateway setting for the nine Stage 1 GET routes. The default is `express`. The local HTTP run verified all nine responses through Express and FastAPI using an Express-issued token, a shared test database, and a Results Center group ID with an encoded slash. Runtime rollback returned all nine routes to Express. Remaining implementation in Stages 2–4, containerized verification, and rollout are pending.

The revised roadmap prioritizes unblocking user workflows over arbitrary folder structures. Because the **Objective Examination Engine** is already complete and hardened, opening **Content Library Browsing** and the **Student Dashboard** immediately yields a functional, end-to-end usable MVP for Listening and Reading tests.

```mermaid
flowchart TD
    classDef complete fill:#d4edda,stroke:#28a745,color:#155724;
    classDef mvp fill:#cce5ff,stroke:#007bff,color:#004085;
    classDef prod fill:#fff3cd,stroke:#ffc107,color:#856404;
    classDef adv fill:#e2e3e5,stroke:#6c757d,color:#383d41;
    classDef final fill:#f8d7da,stroke:#dc3545,color:#721c24;

    subgraph Foundation["Completed Monolith Core & Functional MVP"]
        M1["Foundation & Identity Auth"]:::complete
        M2["Organizations & Educational Cohorts"]:::complete
        M3["Objective Exam Engine (L/R) & Audio"]:::complete
        M5_4["Milestone 5.4: Content Library & Test Catalogs"]:::complete
        M5_5["Milestone 5.5: Student Dashboard & Daily Tasks"]:::complete
    end

    subgraph Tier2["Tier 2: Required for Full Production (Immediate Next Priority)"]
        M6["Milestone 6: AI Evaluation Engine (Writing 1 & 2)"]:::prod
        M6_1["Milestone 6.1: Results Center & History"]:::prod
        M6_2["Milestone 6.2: Analytics & Weakness Engine"]:::prod
        M6_3["Milestone 6.3: Visual Media Streaming (Task 1)"]:::prod
    end

    subgraph Tier3["Tier 3: Advanced Functionality"]
        M7_1["Milestone 7.1: Exam Phone-Lock WebSocket"]:::adv
        M7_2["Milestone 7.2: Authenticated Admin Operations (RBAC)"]:::adv
        M7_3["Milestone 7.3: S3 Object Storage Transition"]:::adv
    end

    subgraph Tier4["Tier 4: Decommissioning"]
        M8["Milestone 8: Data Backfill & Express Retirement"]:::final
    end

    M3 --> M5_4
    M1 & M2 --> M5_5
    M5_4 & M5_5 --> M6
    M5_4 --> M6_3
    M5_5 & M6 --> M6_1
    M6_1 --> M6_2
    M3 --> M7_1
    M2 --> M7_2
    M6_3 --> M7_3
    M6_2 & M7_1 & M7_2 & M7_3 --> M8
```

---

## 2. Tier 1: Functional MVP (COMPLETED & HARDENED)

### Milestone 5.4: Content Library & Test Catalog Discovery (**COMPLETED**)
- **Delivered & Verified:**
  - `GET /api/v1/listening-tests` & `GET /api/v1/listening-tests/part-groups`
  - `GET /api/v1/listening-blocks/families` & `GET /api/v1/listening-blocks/practice`
  - `GET /api/v1/reading/full-tests` & `GET /api/v1/reading/passages-with-blocks` & `GET /api/v1/reading/practice`
  - Legacy submission aliases: `POST /api/v1/listening-blocks/{id}/submit` and `POST /api/v1/reading/full-tests/{id}/submit`.
  - Secure plain-text answer key sanitization (SEC-01) and modal score enrichment (COMPAT-02, COMPAT-03).

### Milestone 5.5: Student Dashboard & Daily Tasks Baseline (**COMPLETED**)
- **Delivered & Verified:**
  - `GET /api/v1/students/me/dashboard` (composite payload: active class, hero statistics, today's pending assignments, study activity).
  - `GET /api/v1/students/me/daily-tasks` (30-day curriculum unit view).
  - `GET /api/v1/students/me/task-attempts/recent-completed` (sub-resource endpoint with DB-level status filtering).
  - Clean modular monolith contracts without cross-module repository imports (ARCH-01, ARCH-02).

---

## 3. Tier 2: Required for Full Production (Immediate Next Priority)

### Milestone 6: AI Evaluation Engine (Writing Task 1 & Task 2)
- **Business Rationale:** Essential for full IELTS preparation; grades subjective essays across official Cambridge rubrics.
- **Dependencies:** Identity, Profiles, Study Activity.
- **Scope:**
  - Asynchronous OpenRouter / OpenAI client with prompt chaining.
  - Celery background workers with Redis broker for asynchronous evaluation.
  - IELTS 4-criteria assessment:
    - Task Achievement (Task 1) / Task Response (Task 2).
    - Coherence & Cohesion.
    - Lexical Resource.
    - Grammatical Range & Accuracy.
  - Band score computation, structured diagnostic feedback, and error spans.
  - Endpoints:
    - `POST /api/v1/writing-task1/analyses`
    - `GET /api/v1/writing-task1/analyses/{id}`
    - `POST /api/v1/writing-task2/analyses`
    - `GET /api/v1/writing-task2/analyses/{id}`
    - Legacy alias: `POST /api/v1/writing-task2-opinion/analyses`

### Milestone 6.1: Results Center & Historical Progress
- **Business Rationale:** Provides students and teachers with historical test review, score trends, and past attempt drill-downs.
- **Dependencies:** Examinations, Milestone 6 (Writing Analyses).
- **Required Endpoints:**
  - `GET /api/v1/students/me/results` (summary grouped by skill).
  - `GET /api/v1/students/me/results/{task_group_id}/attempts` (attempt list for test).
  - `GET /api/v1/students/me/results/{task_group_id}/attempts/{attempt_ref}` (compound reference alias).
  - `GET /api/v1/students/me/results/{task_group_id}/writing-redirect` (redirect to writing analysis).
  - `GET /api/v1/students/me/results/history` (timeline view).

### Milestone 6.2: Student Analytics & Weakness Engine
- **Business Rationale:** Powers student analytics advisor, radar breakdown, and personalized study recommendations.
- **Dependencies:** Milestone 6.1.
- **Required Endpoints:**
  - `GET /api/v1/students/me/analytics?period=week|month|lifetime` is implemented in FastAPI. It also accepts `all` for the lifetime view and `range` as the legacy parameter. The gateway still serves the route from Express.
  - `GET /api/v1/teacher/classes/{class_id}/students/{student_id}/analytics`

The frontend's heatmap flow is also implemented in FastAPI. The yearly reads expose calendar visibility and normalized entries. The day write keeps the highest reported value for the selected day, and explicit `daysBack` requests keep the native response shape. Students can record visits and study time, and teachers can record activity and read the yearly heatmap for active students on their classroom rosters. Visits preserve recorded time. Study-time writes add minutes atomically and support keyed retries. Existing teacher analytics snapshots read live study activity from the same source. Gateway rollout is pending.

### Milestone 6.3: Visual Media Streaming (Task 1)
- **Business Rationale:** Writing Task 1 requires visual charts, diagrams, and maps to be rendered for students.
- **Dependencies:** Writing Task 1 items.
- **Required Endpoints:**
  - `GET /api/v1/writing-task1/visuals/{image_id}` (streaming image binary with caching headers).

---

## 4. Tier 3: Advanced Functionality

### Milestone 7.1: Real-Time Exam Phone-Lock WebSocket Engine
- **Business Rationale:** Mobile phone camera lock and anti-cheating breach detection.
- **Dependencies:** Examinations module.
- **Scope:**
  - FastAPI WebSocket endpoint at `/ws/exam-phone-lock`.
  - Redis-backed connection state and session pairing (replaces Node in-memory Map).
  - Heartbeat monitor and automatic Redis TTL expiration.

### Milestone 7.2: Authenticated Platform Administration (RBAC)
- **Business Rationale:** Replaces insecure legacy `/:password` URLs with JWT-authenticated `platform_admin` RBAC.
- **Dependencies:** Organizations, Content.
- **Scope:**
  - Content authoring (Listening tests/blocks, Reading passages/blocks, Writing items).
  - 30-day curriculum daily task units CRUD.
  - Multimodal AI OCR question extraction from photos.

### Milestone 7.3: S3-Compatible Object Storage Transition
- **Business Rationale:** Migrates binary audio (`listening_audios`) and visual images (`writing_task1_visuals`) from MongoDB BSON `$binary` to Cloudflare R2 / MinIO / AWS S3 with CDN edge delivery.

---

## 5. Tier 4: Intentionally Deferred & Express Decommissioning

### Milestone 8: Data Backfill & Express.js Shutdown
- **Prerequisites:** All Tier 1, Tier 2, and Tier 3 milestones completed and verified.
- **Scope:**
  1. One-time data backfill script migrating historic attempts from `listening_attempts` and `reading_full_test_attempts` into `examination_attempts`.
  2. Final regression verification against the React frontend.
  3. Decommission Express server processes and retire `server/`.
