# MVP Workflow Completeness Assessment

> **Audit Date:** November 17, 2026  
> **Scope:** End-to-end evaluation of business workflows across Student, Teacher, and Organization Administrator personas.  
> **Evaluation Engine:** FastAPI Modular Monolith (`backend/`) vs. Legacy Express Backend (`server/`) against the React Frontend Client (`client/`).  
> **Classification Key:**  
> - `COMPLETE_AND_VERIFIED`: Every required backend endpoint and business workflow is implemented in FastAPI, backed by real database operations, verified by automated tests, and fully compatible with the React frontend.  
> - `PARTIALLY_AVAILABLE`: Core backend capability exists, but secondary sub-routes, catalog discovery, or specific frontend screen integrations are incomplete.  
> - `BLOCKED`: Capability cannot be completed because a prerequisite upstream endpoint returns 404 or throws a fatal network error.  
> - `NOT_IMPLEMENTED`: Backend business capability has zero implementation in FastAPI.  

---

## 1. Executive Summary & Persona Verdicts

| Persona | Overall Workflow Readiness | Can Persona Complete Primary Job Stories on FastAPI Alone? | Critical Blockers in FastAPI |
| :--- | :---: | :---: | :--- |
| **Student** | **33.3% Functional** (4/12 complete) | **NO — BLOCKED** | Cannot load home dashboard (`404`), cannot browse test catalog (`404`), cannot submit writing essays (`404`), cannot view results center (`404`). |
| **Teacher** | **62.5% Functional** (5/8 complete) | **PARTIALLY (Cohorts & Exams Work)** | Can manage cohorts, invite students, assign homework, and review exam attempts. Cannot broadcast messages (`404`), view org student directory (`404`), or review writing evaluations. |
| **Study Center Admin** | **80.0% Functional** (4/5 complete) | **YES (for Tenant Operations)** | Can manage organizations, issue invitation tokens, configure memberships, and verify system health. Content authoring (SuperAdmin OCR/ingestion) remains unmigrated. |

---

## 2. Comprehensive Workflow Completeness Matrix

```mermaid
flowchart TD
    classDef complete fill:#d4edda,stroke:#28a745,color:#155724;
    classDef partial fill:#fff3cd,stroke:#ffc107,color:#856404;
    classDef blocked fill:#f8d7da,stroke:#dc3545,color:#721c24;

    subgraph Student["Student Workflows"]
        S_Auth["Auth & Profile"]:::complete
        S_Dash["Dashboard"]:::blocked
        S_Tasks["Daily Tasks"]:::blocked
        S_Cat["Content Catalog"]:::blocked
        S_Read["Reading Practice"]:::partial
        S_List["Listening Practice"]:::partial
        S_W1["Writing Task 1"]:::blocked
        S_W2["Writing Task 2"]:::blocked
        S_Asg["Assignment Completion"]:::complete
        S_Exam["Exam Submission"]:::complete
        S_Res["Results Center"]:::blocked
        S_Prog["Progress & Analytics"]:::partial
    end

    subgraph Teacher["Teacher Workflows"]
        T_Auth["Auth & Profile"]:::complete
        T_Class["Classroom Management"]:::complete
        T_Stud["Student Management"]:::partial
        T_AsgC["Assignment Creation"]:::complete
        T_AsgD["Assignment Distribution"]:::complete
        T_Prog["Student Progress"]:::blocked
        T_Res["Exam Review"]:::complete
        T_Writ["Writing Review"]:::blocked
    end

    subgraph Admin["Administrator Workflows"]
        A_Org["Org Management"]:::complete
        A_Inv["Invitations & Tokens"]:::complete
        A_Users["Tenant Users"]:::complete
        A_Health["System Health"]:::complete
        A_Author["Content Authoring"]:::blocked
    end
```

---

## 3. Student Workflows Assessment (12 Workflows)

### 3.1 Authentication and Profile
- **Status:** **`COMPLETE_AND_VERIFIED`**
- **Capabilities:** Direct signup, email availability check, login with Argon2id / legacy Bcrypt auto-upgrade, cryptographic refresh rotation via HttpOnly cookies, session revocation on logout, `/auth/me` identity resolution, profile bio and target band updates.
- **Backend Endpoints:** `POST /api/v1/auth/check-email`, `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `POST /api/v1/auth/refresh`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me`, `GET /api/v1/students/me/profile`, `PATCH /api/v1/students/me/profile`.
- **Test Evidence:** Real MongoDB integration tests in `test_auth_endpoints.py` and `test_educational_management.py`.
- **Frontend Verification:** Works with `LoginPage.jsx`, `RegisterPage.jsx`, `StudentProfilePage.jsx`, and `authSession.js`.

### 3.2 Student Dashboard
- **Status:** **`BLOCKED`**
- **Capabilities Required:** Composite dashboard payload containing candidate overall progress, active classroom cohort summary, today's pending daily tasks, and quick resume actions.
- **Missing Backend Route:** `GET /api/v1/students/me/dashboard`.
- **Impact:** When a student logs in, the browser navigates to `/student/dashboard` which immediately calls `studentService.getDashboardData()`. FastAPI returns `404 Not Found`, rendering an empty state or error toast.

### 3.3 30-Day Daily Tasks Curriculum
- **Status:** **`BLOCKED`**
- **Capabilities Required:** 30-day structured syllabus units, task progress tracking, marking tasks as completed, recording daily task attempts.
- **Missing Backend Routes:** `GET /api/v1/students/me/daily-tasks`, `GET /api/v1/students/me/task-attempts/recent-completed`, `POST /api/v1/students/me/daily-tasks/attempts`, `POST /api/v1/students/me/daily-tasks/tasks/complete`.
- **Impact:** Student cannot track daily task assignments or progress through the 30-day curriculum.

### 3.4 Content Catalog (Test & Practice Discovery)
- **Status:** **`BLOCKED`**
- **Capabilities Required:** Enumerating published tests and practice blocks for student selection.
- **Missing Backend Routes:**
  - `GET /api/v1/listening-tests?status=published&limit=100`
  - `GET /api/v1/listening-tests/part-groups?status=published`
  - `GET /api/v1/listening-blocks/practice`
  - `GET /api/v1/listening-blocks/families`
  - `GET /api/v1/reading/full-tests?status=published`
  - `GET /api/v1/reading/passages-with-blocks?status=published`
  - `GET /api/v1/reading/practice`
- **Impact:** Students navigating to `/student/listening` or `/student/reading` encounter empty test lists because the discovery catalog routes return `404`.

### 3.5 Reading Practice & Examination Runner
- **Status:** **`PARTIALLY_AVAILABLE`**
- **Working in FastAPI:**
  - Full Reading exam session start (`POST /api/v1/examinations/attempts/start`).
  - Deterministic multi-collection hydration (`reading_tests` $\to$ `reading_passages` $\to$ `reading_blocks`) preserving passage sequence and question numbers.
  - Server-authoritative timer with disconnect recovery.
  - Periodic answer saving via `$set` (`PUT /api/v1/examinations/attempts/{id}/answers`).
  - Objective scoring engine with Cambridge band conversion (Academic & GT).
- **Missing Gap:** Test discovery catalog (Workflow 3.4) and single-block submission alias `POST /reading/full-tests/:testId/submit`. If a candidate knows the `testId`, the exam session runs completely on FastAPI.

### 3.6 Listening Practice & Audio Player
- **Status:** **`PARTIALLY_AVAILABLE`**
- **Working in FastAPI:**
  - Byte-range audio streaming with `HTTP 206 Partial Content` and `Content-Range` headers for HTML5 `<audio>` scrubbing (`GET /api/v1/listening-blocks/{block_id}/audio`).
  - Single-block and full-test session initiation, answer persistence, and server evaluation.
- **Missing Gap:** Listening catalog browsing and part-group progression status (`/listening-tests/part-groups`).

### 3.7 Writing Task 1
- **Status:** **`NOT_IMPLEMENTED`**
- **Capabilities Required:** Displaying visual chart/graph prompt, visual image streaming (`GET /writing-task1/visuals/:id`), essay submission, 4-criteria IELTS evaluation (Task Achievement, Coherence & Cohesion, Lexical Resource, Grammatical Range & Accuracy), and diagnostic feedback.
- **Missing Backend Routes:** `GET /api/v1/writing-task1/items`, `GET /api/v1/writing-task1/visuals/{id}`, `POST /api/v1/writing-task1/analyses`, `GET /api/v1/writing-task1/analyses/{id}`.
- **Impact:** Phase 6 AI Evaluation dependency.

### 3.8 Writing Task 2
- **Status:** **`NOT_IMPLEMENTED`**
- **Capabilities Required:** Essay prompt selection (opinion, discussion, problem-solution), essay submission, LLM evaluation, error spans, and band score computation.
- **Missing Backend Routes:** `GET /api/v1/writing-task2/items`, `POST /api/v1/writing-task2/analyses`, `GET /api/v1/writing-task2/analyses/{id}`, `GET /api/v1/writing-task2-opinion`.
- **Impact:** Phase 6 AI Evaluation dependency.

### 3.9 Homework Assignment Completion
- **Status:** **`COMPLETE_AND_VERIFIED`**
- **Working in FastAPI:** Student queries homework assigned to active cohort (`GET /api/v1/students/me/assignments`). Student starts exam attempt bound to assignment ID (`POST /api/v1/examinations/attempts/start`), enforcing deadline, classroom enrollment, and cross-tenant guardrails. Verified by integration test `test_assignment_examination_authorization_and_validation`.

### 3.10 Examination Submission & Objective Scoring
- **Status:** **`COMPLETE_AND_VERIFIED`**
- **Working in FastAPI:** Server evaluates raw student answers against accepted tokens using depleting pools for multi-select questions, applies text normalization, enforces word count limits, converts raw score to official IELTS Band Scores (0.0 to 9.0), updates `study_activities` and heatmap, and enforces submission idempotency (`POST /api/v1/examinations/attempts/{id}/submit`).

### 3.11 Results Center & Attempt History
- **Status:** **`BLOCKED`**
- **Capabilities Required:** Aggregated historical results grouped by skill (Listening, Reading, Writing), attempt timeline, and performance filtering.
- **Missing Backend Routes:** `GET /api/v1/students/me/results`, `GET /api/v1/students/me/results/:taskGroupId/attempts`, `GET /api/v1/students/me/results/history`.
- **Impact:** Results Center main page fails to load. Individual attempt results can be inspected via direct attempt UUID (`GET /api/v1/examinations/attempts/{id}/result`), but the student catalog index is unmigrated.

### 3.12 Progress & Analytics
- **Status:** **`PARTIALLY_AVAILABLE`**
- **Working in FastAPI:** Multi-year activity heatmap (`GET /api/v1/students/me/study-activity/heatmap` and `/users/me/heatmap`).
- **Missing Backend Routes:** Dynamic multi-skill analytics radar and weakness breakdown (`GET /api/v1/students/me/analytics`).

---

## 4. Teacher Workflows Assessment (8 Workflows)

### 4.1 Authentication and Profile
- **Status:** **`COMPLETE_AND_VERIFIED`**
- **Capabilities:** Teacher login, session management, viewing teacher bio/subject specialization, and updating profile settings.
- **Backend Endpoints:** `POST /api/v1/auth/login`, `GET /api/v1/teacher/me/profile`, `PATCH /api/v1/teacher/me/profile`.
- **Test Evidence:** Verified in `test_educational_management.py::test_teacher_profile_and_phone_exemption`.

### 4.2 Classroom Management
- **Status:** **`COMPLETE_AND_VERIFIED`**
- **Capabilities:** Creating classroom cohorts, updating schedules, archiving cohorts, inspecting cohort metrics, and viewing cohort overviews.
- **Backend Endpoints:** `POST /api/v1/teacher/classes`, `GET /api/v1/teacher/classes`, `GET /api/v1/teacher/classes/{id}`, `PUT /api/v1/teacher/classes/{id}`, `DELETE /api/v1/teacher/classes/{id}`, `GET /api/v1/teacher/classes/{id}/overview`.
- **Test Evidence:** Verified in `test_educational_management.py::test_classroom_crud_and_overview`.

### 4.3 Student Management within Cohort
- **Status:** **`PARTIALLY_AVAILABLE`**
- **Working in FastAPI:** Listing enrolled students in cohort (`GET /api/v1/teacher/classes/{id}/students`), sending invitations (`POST /api/v1/teacher/classes/{id}/students/invite`), ejecting students (`DELETE /api/v1/teacher/classes/{id}/students/{id}`), and toggling candidate mobile phone lock exemption (`PATCH /api/v1/teacher/students/{id}/phone-exemption`).
- **Missing Backend Routes:** Organization-wide student directory search (`GET /api/v1/teacher/students`) and cohort candidate search (`GET /api/v1/teacher/classes/{id}/students/search`).

### 4.4 Assignment Creation
- **Status:** **`COMPLETE_AND_VERIFIED`**
- **Capabilities:** Creating homework assignments targeting specific classroom cohorts with due dates and content references.
- **Backend Endpoints:** `POST /api/v1/teacher/classes/{class_id}/assignments`.
- **Test Evidence:** Verified in `test_educational_management.py::test_classroom_assignments_flow`.

### 4.5 Assignment Distribution & Cohort Results
- **Status:** **`COMPLETE_AND_VERIFIED`**
- **Capabilities:** Listing class assignments, inspecting cohort submission rates, completion metrics, and average raw/band scores.
- **Backend Endpoints:** `GET /api/v1/teacher/classes/{class_id}/assignments`, `GET /api/v1/teacher/classes/{class_id}/homework-units`, `GET /api/v1/examinations/teacher/classes/{class_id}/assignments/{assignment_id}/results`.
- **Test Evidence:** Verified in `test_examinations.py::test_teacher_examination_review_endpoints`.

### 4.6 Student Daily Task Progress
- **Status:** **`NOT_IMPLEMENTED`**
- **Capabilities Required:** Teacher inspection of student daily task unit progress within a classroom.
- **Missing Backend Route:** `GET /api/v1/teacher/classes/:classId/students/:studentId/progress`.

### 4.7 Examination Results Review
- **Status:** **`COMPLETE_AND_VERIFIED`**
- **Capabilities:** Teacher listing up to 120 past examination attempts for an enrolled student and inspecting detailed question-by-question student answers and scoring breakdowns.
- **Backend Endpoints:** `GET /api/v1/teacher/classes/{class_id}/students/{student_id}/attempts`, `GET /api/v1/teacher/students/{student_id}/attempts`, `GET /api/v1/teacher/students/{student_id}/attempts/{attempt_id}`.
- **Test Evidence:** Verified in `test_examinations.py::test_teacher_examination_review_endpoints`.

### 4.8 Writing Evaluation Review
- **Status:** **`NOT_IMPLEMENTED`**
- **Capabilities Required:** Teacher reviewing AI feedback, criteria scores, and essay diagnostics for student Writing Task 1 and 2 submissions.
- **Impact:** Phase 6 AI Evaluation dependency.

---

## 5. Organization & Platform Administration (5 Workflows)

### 5.1 Organization Creation and Management
- **Status:** **`COMPLETE_AND_VERIFIED`**
- **Capabilities:** Searching organizations, creating new tenant organizations, viewing organization details, updating settings, soft-deleting organizations with `platform_admin` authorization.
- **Backend Endpoints:** `GET /api/v1/organizations/search`, `GET /api/v1/organizations`, `POST /api/v1/organizations`, `GET /api/v1/organizations/{id}`, `PATCH /api/v1/organizations/{id}`, `DELETE /api/v1/organizations/{id}`.
- **Test Evidence:** Verified in `test_organization_endpoints.py`.

### 5.2 Tenant Invitations & Token Management
- **Status:** **`COMPLETE_AND_VERIFIED`**
- **Capabilities:** Generating secure invitation tokens for new teachers/students and accepting invitation tokens.
- **Backend Endpoints:** `POST /api/v1/organizations/{id}/invitations`, `POST /api/v1/organizations/invitations/accept`.
- **Test Evidence:** Verified in `test_organization_endpoints.py::test_tenant_access_control_and_invitations`.

### 5.3 Tenant User & Role Management
- **Status:** **`COMPLETE_AND_VERIFIED`**
- **Capabilities:** Listing all tenant members, assigning tenant roles (`student`, `teacher`, `admin`), removing tenant members, viewing current user memberships across tenants.
- **Backend Endpoints:** `GET /api/v1/organizations/{id}/members`, `POST /api/v1/organizations/{id}/members`, `DELETE /api/v1/organizations/{id}/members/{user_id}`, `GET /api/v1/organizations/my-memberships`.
- **Test Evidence:** Verified in `test_organization_endpoints.py::test_multi_tenancy_single_user_multiple_roles`.

### 5.4 Platform Content Authoring & Ingestion
- **Status:** **`NOT_IMPLEMENTED`**
- **Capabilities Required:** Admin audio uploads, listening block/test authoring, reading passage/test authoring, multimodal OCR extraction from image files, daily task curriculum editing.
- **Missing Backend Routes:** All 42 routes under legacy `/super-admin/:password/*`.
- **Modern Strategy:** Port into clean `app.modules.admin` with `platform_admin` RBAC.

### 5.5 Administrative System Health & Monitoring
- **Status:** **`COMPLETE_AND_VERIFIED`**
- **Capabilities:** Real database ping verification, Redis cache pool status, environment and version telemetry.
- **Backend Endpoints:** `GET /api/v1/system/health`, `GET /api/v1/system/info`.
- **Test Evidence:** Verified in `test_foundation.py`.

---

## 6. Functional MVP Definition & Strategic Sequencing

### What is the true Functional MVP?
A Functional MVP allows a student to log in, discover a test, take the exam, view their score, and allows their teacher to monitor progress.

### Strategic Sequencing Insight:
- Currently, **Milestone 5 (Objective Examination System)** is **100% complete and hardened**, but candidates **cannot reach it** because **Test Catalog Browsing (3.4)** and the **Student Dashboard (3.2)** return 404!
- Jumping immediately to **Phase 6 (AI Writing Evaluation)** before unblocking test discovery leaves the platform in an unusable state where even Listening and Reading cannot be browsed.
- **Recommended Next Step:** Implement **Phase 5.4 (Content Library & Catalog Discovery)** and **Phase 5.5 (Student Dashboard & Daily Tasks)** to achieve an end-to-end usable MVP for Listening and Reading *before* launching the heavy Celery/OpenRouter AI Writing evaluation pipeline.
