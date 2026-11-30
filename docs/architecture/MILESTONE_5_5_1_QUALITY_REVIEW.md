# Milestone 5.5.1 — Independent Quality Review of Milestones 5.4 and 5.5

> **Audit Type:** Independent Backend Architecture, QA & Security Review  
> **Review Date:** November 17, 2026  
> **Auditors:** Independent Senior Backend Engineer, Software Architect & QA Engineer  
> **Scope:** Content Library & Test Catalogs (Milestone 5.4) and Student Dashboard Baseline (Milestone 5.5)  
> **Review Mode:** READ-ONLY Verification and Audit (No application code or tests modified)

---

## 1. Executive Summary

Milestones 5.4 and 5.5 were reported complete with 53 passing automated tests and clean Ruff linting. This independent quality review was commissioned to rigorously audit the actual source code, automated test suite, MongoDB query patterns, legacy Express contracts, and React frontend consumer implementations.

### Summary of Verdicts

| Evaluation Dimension | Verdict | Summary Assessment |
| :--- | :---: | :--- |
| **Test Suite Execution** | **VERIFIED (PASS)** | Full test suite executed with exit code 0 (`53 passed, 6 warnings in 97.70s`). No skipped or excluded tests. |
| **Architectural Correctness** | **DEFECTIVE (HIGH)** | Boundary violations in `dashboard_use_case.py`: direct cross-module private repository imports (`PyMongoStudyActivityRepository`, `PyMongoExaminationAttemptRepository`) and raw DB access to `users` collection. |
| **Functional Correctness** | **PARTIALLY COMPLIANT (MEDIUM)** | Catalog browsing works as expected. However, `GET /api/v1/listening-blocks/{id}` fails to wrap output in `{ block, audio }`, and examination attempts query filters in dashboard drop historical completed attempts if 20 recent attempts are in-flight. |
| **Frontend Compatibility** | **NON-COMPLIANT (CRITICAL)** | Three severe frontend integration mismatches: 1) `GET /listening-blocks/:id` unwrapped payload breaks `StudentListeningBlockPage` (`setBlock(null)`); 2) `POST /listening-blocks/:id/submit` returns scores under `evaluation.rawScore` rather than `attempt.correctCount`, rendering `undefined/undefined` in the score modal; 3) `POST /reading/full-tests/:id/submit` ignores `evaluation.answerItems` sent by `StudentReadingFullPassagesPage`, resulting in 0/40 score. |
| **Security & Exam Integrity** | **VULNERABLE (CRITICAL)** | Severe answer key exposure: Catalog endpoints (`GET /listening-blocks/{id}`, `GET /reading/full-tests/{id}`, `GET /reading/passages-with-blocks`, `GET /reading/practice`) leak raw `answer` fields in HTTP responses to unauthenticated users. |
| **Test Quality** | **NEEDS IMPROVEMENT (HIGH)** | Tests in `test_content_library.py` passed because they asserted synthetic payloads designed around FastAPI implementation assumptions rather than real frontend contracts. Lacks negative/edge-case tests for answer leakage and unauthenticated access. |
| **Database Design & Indexing** | **SUB-OPTIMAL (HIGH)** | Missing critical compound indexes on `examination_attempts`, `reading_blocks`, and `reading_tests`. Unpaginated queries load entire collections (`reading_blocks`) into memory. |
| **Production Readiness** | **NOT PRODUCTION READY** | Must not be deployed or progressed to Phase 6 until the Critical and High-priority defects are remediated. |

---

## 2. Verified Test Results

An independent execution of the backend automated test suite was performed in the live environment:

- **Command Executed:** `python -m pytest backend/tests -v`
- **Platform:** Windows (Python 3.11.3, pytest-9.2.0, pluggy-1.7.0)
- **Exit Code:** `0`
- **Execution Time:** `97.70s` (0:01:37)
- **Total Tests Collected:** `53`
- **Total Tests Passed:** `53`
- **Tests Skipped / Xfailed / Excluded:** `0`
- **Observed Test Suite Output:**
  ```text
  backend\tests\test_auth_endpoints.py (8 passed)
  backend\tests\test_content_library.py (4 passed)
  backend\tests\test_educational_management.py (8 passed)
  backend\tests\test_examinations.py (18 passed)
  backend\tests\test_foundation.py (3 passed)
  backend\tests\test_organization_endpoints.py (4 passed)
  backend\tests\test_security_core.py (5 passed)
  backend\tests\test_student_dashboard.py (3 passed)
  ================== 53 passed, 6 warnings in 97.70s ==================
  ```
- **Code Linter / Formatter Verification:**
  - `python -m ruff check backend` $\to$ `All checks passed!` (0 lint errors).

**Conclusion:** The claim that 53 tests pass and Ruff checks are clean is verified as an empirical fact. However, as detailed in Section 8 and Section 9, passing tests do not guarantee functional correctness or frontend compatibility when test fixtures duplicate incorrect backend assumptions.

---

## 3. Architecture Findings

### 3.1 Strict Layering & Dependency Flow

- **Presentation $\to$ Application $\to$ Domain:**
  - `catalog_router.py` correctly delegates HTTP request handling to application use cases (`ListListeningTestsUseCase`, etc.).
  - `audio.py` is cleanly decoupled into presentation streaming without circular imports.
  - Domain models in `examinations/domain/` remain pure Python standard library without PyMongo or FastAPI imports.

### 3.2 Cross-Module Boundary Violations in Student Dashboard

While Clean Architecture is respected within each module, `backend/app/modules/profiles/application/dashboard_use_case.py` introduces serious modular monolith boundary violations:

#### Finding ARCH-01: Direct Import of Private Infrastructure Repositories Across Modules
- **Severity:** High
- **Confirmed or Risk:** Confirmed
- **Evidence:** `backend/app/modules/profiles/application/dashboard_use_case.py#L10-L12`, `L28-L30`, `L68-L70`
  ```python
  from app.modules.examinations.infrastructure.repositories import (
      PyMongoExaminationAttemptRepository,
  )
  from app.modules.study_activity.infrastructure.repositories import (
      PyMongoStudyActivityRepository,
  )
  ...
  self.study_repo = PyMongoStudyActivityRepository(db)
  self.attempt_repo = PyMongoExaminationAttemptRepository(db)
  ```
- **Problem:** AGENTS.md Rule 9 explicitly states: *"Never import or execute queries on another module's private repository or collection."* The `profiles` use case directly instantiates private repositories from `examinations` and `study_activity`.
- **Consequence:** Breaks module isolation and encapsulation. Internal schema or repository changes in `examinations` directly break `profiles`.
- **Correction:** `examinations` and `study_activity` must expose public application services (e.g., `ExaminationService.list_student_attempts()`) in their respective `public.py` files. `GetStudentDashboardUseCase` must consume these public interfaces.

#### Finding ARCH-02: Direct Cross-Module Database Query on Private Collection
- **Severity:** High
- **Confirmed or Risk:** Confirmed
- **Evidence:** `backend/app/modules/profiles/application/dashboard_use_case.py#L100`
  ```python
  teacher_doc = await self.db["users"].find_one({"_id": classroom.teacher_id})
  ```
- **Problem:** AGENTS.md Rule 8 states: *"Each module owns its specific MongoDB collections and is the sole authority for writing to them."* The `users` collection is strictly owned by the `identity` module. Executing raw queries against `db["users"]` inside the `profiles` use case bypasses the `identity` bounded context.
- **Consequence:** Leaks collection coupling across modules; violates DDD single-authority data ownership.
- **Correction:** Introduce a public method `get_user_summary(user_id)` in `app/modules/identity/public.py` (e.g., `IdentityService.get_user_summary`), and inject that service into `GetStudentDashboardUseCase`.

---

## 4. Content Catalog Correctness

### 4.1 Functional Inspection

- **Filtering & Pagination:**
  - `GET /api/v1/listening-tests`: Correctly enforces status filtering (`published`) and pagination (`page`, `limit`).
  - `GET /api/v1/listening-blocks/practice`: Correctly parses comma-separated `blockTypes` and validates at least one block type.
  - `GET /api/v1/listening-tests/part-groups`: Groups tests into parts 1–4, correctly extracting question ranges and audio presence.

### 4.2 Security Defect: Answer Key Exposure

#### Finding SEC-01: Plain-Text Answer Keys Exposed in Catalog Endpoints
- **Severity:** Critical
- **Confirmed or Risk:** Confirmed
- **Evidence:** 
  - `backend/app/modules/examinations/infrastructure/catalog_repository.py#L440`:
    ```python
    "questions": q_list,  # Raw questions array from listening_blocks collection
    ```
  - `backend/app/modules/examinations/infrastructure/catalog_repository.py#L507`, `#L591`:
    ```python
    blocks_for_p.append(b_doc if b_doc else {"_id": bid})  # Raw reading_blocks document
    ```
  - `backend/app/modules/examinations/infrastructure/catalog_repository.py#L671`:
    ```python
    "blocks": p_blocks,  # Raw reading_blocks cursor output
    ```
  - `backend/app/modules/examinations/infrastructure/catalog_repository.py#L720`:
    ```python
    groups_by_pid[pid]["blocks"].append(b)  # Raw reading_blocks document
    ```
  - Live MongoDB verification of documents:
    - `reading_blocks`: `{"id": "q1", "number": 1, "answer": ["solar"]}`
    - `listening_blocks`: `{"id": "q1", "number": 1, "answer": ["Ardleigh"]}`
- **Problem:** When an anonymous or authenticated user requests:
  - `GET /api/v1/listening-blocks/{block_id}`
  - `GET /api/v1/reading/full-tests/{test_id}`
  - `GET /api/v1/reading/passages-with-blocks`
  - `GET /api/v1/reading/practice`
  The endpoint serializes and returns the complete MongoDB document including the `answer` array for every question.
- **Consequence:** Students can open their browser developer tools network tab or call the API to inspect correct answer keys before starting or completing any test or practice block. This completely destroys examination integrity and anti-cheating mechanisms.
- **Correction:** Create an explicit question sanitization helper (e.g. `_sanitize_catalog_questions(questions)`) that strips `answer`, `answers`, `acceptedAnswers`, `evaluation`, and any scoring keys before returning blocks in catalog responses.

---

## 5. Dashboard Findings

### 5.1 Architecture & Contract Review

The composite endpoint `GET /api/v1/students/me/dashboard` was designed with dual-compatibility schemas to satisfy both the new modern metrics structure and legacy frontend widgets.

- **Tenant Isolation:** Enforced via `get_current_user` dependency. The student ID is derived strictly from the authenticated JWT claims (`current_user.id`), preventing insecure direct object references (IDOR).
- **Empty States:** Gracefully handled when a student is not enrolled in a classroom, has zero study activities, or has no completed examination attempts. Default stats return `0` streak days, `0` minutes studied, and `None` for active class.

### 5.2 Query Logic Flaw in Recent Attempts Retrieval

#### Finding DASH-01: In-Flight Exam Attempts Starve Completed Attempts in Dashboard
- **Severity:** High
- **Confirmed or Risk:** Confirmed
- **Evidence:** `backend/app/modules/profiles/application/dashboard_use_case.py#L143-L147`
  ```python
  attempts = await self.attempt_repo.list_by_student(student_id=student_id, limit=20)
  completed_attempts = [
      a for a in attempts if a.status in (AttemptStatus.SUBMITTED, "completed")
  ]
  tests_completed = len(completed_attempts)
  ```
- **Problem:** `self.attempt_repo.list_by_student(student_id, limit=20)` executes:
  `collection.find({"studentId": student_id}).sort("createdAt", -1).limit(20)`.
  It retrieves the 20 most recent attempts of ANY status (including `in_progress` or abandoned). If an active student has started 20 tests without submitting (e.g., browsing or practicing), `attempts` contains 20 `in_progress` items. In-memory filtering then yields `completed_attempts = []`.
- **Consequence:** The student dashboard displays `testsCompleted: 0`, `recentAttempts: []`, and `bandScore: 0.0`, even if the student previously completed dozens of valid examination attempts.
- **Correction:** The database query must filter by status at the MongoDB level:
  `collection.find({"studentId": student_id, "status": {"$in": ["submitted", "completed"]}}).sort("submittedAt", -1).limit(limit)`.

---

## 6. Legacy Compatibility Findings

### 6.1 Frontend Unwrapped Block Object Defect

#### Finding COMPAT-01: `GET /listening-blocks/:id` Response Shape Mismatch
- **Severity:** Critical
- **Confirmed or Risk:** Confirmed
- **Evidence:**
  - Frontend Consumer: `client/src/pages/student/StudentListeningBlockPage.jsx#L851-L863`:
    ```javascript
    const nextBlock = response?.block || null;
    ...
    setBlock(nextBlock);
    setAudio(response?.audio || null);
    ```
  - Frontend Consumer: `client/src/pages/student/StudentListeningFullTestDetailPage.jsx#L1136`:
    ```javascript
    block: response?.block || null,
    ```
  - Legacy Express Controller: `server/controllers/listeningBlockController.js#L467-L480`:
    ```javascript
    return res.json({ block: { ...block, ... }, audio: { exists, mimeType, streamPath, ... } });
    ```
  - FastAPI Route: `backend/app/modules/examinations/presentation/catalog_router.py#L219-L233`:
    ```python
    @legacy_listening_blocks_router.get("/{block_id}")
    async def get_listening_block_by_id(block_id: str, ...):
      ...
      return block  # Returns unwrapped block dictionary directly!
    ```
- **Problem:** FastAPI returns the block dictionary directly at the root level (`{"_id": "...", "blockType": "..."}`). The React components access `response?.block`.
- **Consequence:** In the frontend, `response?.block` evaluates to `undefined`. `nextBlock` becomes `null`. The block task page fails to render the listening task, leaving the student with an empty state or error.
- **Correction:** Wrap the response in `{ "block": block, "audio": { "exists": bool, "streamPath": f"/api/v1/listening-blocks/{block_id}/audio" } }`. For backward compatibility, also support root properties or provide dual keys.

---

### 6.2 Listening Block Submission Response Fields Defect

#### Finding COMPAT-02: `POST /listening-blocks/:id/submit` Score Field Mismatches
- **Severity:** High
- **Confirmed or Risk:** Confirmed
- **Evidence:**
  - Frontend Consumer: `client/src/pages/student/StudentListeningBlockPage.jsx#L1545-L1552`:
    ```jsx
    <p className="my-4 text-7xl font-black tracking-tight">
      {submissionResult.correctCount}/{submissionResult.totalQuestions}
    </p>
    ```
  - Legacy Express Controller: `server/controllers/listeningBlockController.js#L751`:
    ```javascript
    attempt: summarizeAttemptForClient(savedAttempt) // includes correctCount, totalQuestions, percentage
    ```
  - FastAPI Route: `backend/app/modules/examinations/presentation/catalog_router.py#L285-L308`:
    ```python
    return {
        "success": True,
        "attempt": {
            "id": res.id,
            "testId": res.test_id,
            "status": res.status,
            "attemptNumber": res.attempt_number,
        },
        "evaluation": {
            "rawScore": res.evaluation.raw_score,
            "totalQuestions": res.evaluation.total_questions,
            ...
        },
    }
    ```
- **Problem:** The frontend sets `submissionResult = response?.attempt`. It expects `submissionResult.correctCount` and `submissionResult.totalQuestions`. FastAPI places these values under `response.evaluation.rawScore` and `response.evaluation.totalQuestions`, leaving `response.attempt.correctCount` undefined.
- **Consequence:** The completion modal renders `undefined/undefined` in giant 7xl font instead of e.g. `8/10`.
- **Correction:** Include `correctCount: res.evaluation.raw_score`, `totalQuestions: res.evaluation.total_questions`, `percentage: res.evaluation.percentage`, and `score: res.evaluation.raw_score` directly inside the `attempt` payload object.

---

### 6.3 Reading Full Test Submission Contract Breakdown

#### Finding COMPAT-03: `POST /reading/full-tests/:id/submit` Ignores `evaluation.answerItems`
- **Severity:** Critical
- **Confirmed or Risk:** Confirmed
- **Evidence:**
  - Frontend Consumer: `client/src/pages/student/StudentReadingFullPassagesPage.jsx#L88-L101`:
    ```javascript
    const response = await apiRequest(`/reading/full-tests/${encodeURIComponent(resolvedTestId)}/submit`, {
      method: "POST",
      body: {
        attemptCategory,
        sourceType,
        submitReason: String(attemptPayload?.submitReason || "manual"),
        forceReason: String(attemptPayload?.forceReason || ""),
        evaluation: attemptPayload?.evaluation || {},
        passageTiming: ...
        totalTimeSpentSeconds: ...
      },
    });
    ```
  - FastAPI Route: `backend/app/modules/examinations/presentation/catalog_router.py#L394-L401`:
    ```python
    answers = body.get("answers") or {}  # body has NO "answers" field!
    submit_cmd = SubmitAttemptCommand(
        attempt_id=attempt_id,
        student_id=current_user.id,
        submit_reason=body.get("submitReason", "manual"),
        final_answers=answers if answers else None,  # passes None!
    )
    res = await submit_uc.execute(submit_cmd)
    ```
- **Problem:** The frontend `StudentReadingFullPassagesPage` does not send an `answers` dictionary. It sends `evaluation: { answerItems: [{ questionNumber, studentAnswer, ... }] }`. Because FastAPI only inspects `body.get("answers")`, it extracts an empty dictionary. It submits `final_answers=None`.
- **Consequence:** Any reading test submitted via `StudentReadingFullPassagesPage.jsx` is evaluated with 0 answers. The student receives 0/40 and Band 0.0 or 1.0 on every submission!
- **Correction:** The submission endpoint must support legacy reading payloads:
  ```python
  if not answers and "evaluation" in body and isinstance(body["evaluation"], dict):
    for item in body["evaluation"].get("answerItems", []):
      qid = item.get("questionId") or f"q{item.get('questionNumber')}"
      answers[qid] = item.get("studentAnswer", "")
```

---

## 7. MongoDB and Performance Findings

### 7.1 Missing Indexes

Inspection of live MongoDB index collections (`await db[coll].index_information()`) revealed severe missing indexes on high-frequency query paths:

| Collection | Existing Indexes | Access Pattern in Milestones 5.4 / 5.5 | Impact / Missing Index |
| :--- | :--- | :--- | :--- |
| `examination_attempts` | `['_id_']` only | `{"studentId": student_id, "createdAt": -1}` in dashboard and attempts listing | **Critical Missing Index:** Full collection scan on every dashboard hit. Needs `IndexModel([("studentId", 1), ("status", 1), ("createdAt", -1)])`. |
| `reading_blocks` | `['_id_']` only | `{"passageId": pid}`, `{"questionFamily": family}`, `{"blockType": type}` | **High Missing Index:** Full collection scan on catalog practice queries. Needs `IndexModel([("passageId", 1)]), IndexModel([("questionFamily", 1), ("blockType", 1)])`. |
| `reading_tests` | `['_id_']` only | `{"status": "published"}`, sort `[("updatedAt", -1), ("createdAt", -1)]` | **High Missing Index:** In-memory sort on every catalog fetch. Needs `IndexModel([("status", 1), ("updatedAt", -1)])`. |
| `reading_passages` | `['_id_']` only | `{"status": "published"}`, sort `[("passageNumber", 1)]` | **Medium Missing Index:** Needs `IndexModel([("status", 1), ("passageNumber", 1)])`. |
| `study_activities` | `['_id_']` only | Aggregation matching on `{"studentId": student_id, "date": {"$gte": ...}}` | **High Missing Index:** Unindexed aggregation scan for heatmap calculation. Needs `IndexModel([("studentId", 1), ("date", 1)])`. |

### 7.2 Unbounded In-Memory Collection Hydration

#### Finding PERF-01: Unbounded Query in `list_reading_passages_with_blocks`
- **Severity:** High
- **Confirmed or Risk:** Confirmed
- **Evidence:** `backend/app/modules/examinations/infrastructure/catalog_repository.py#L649-L654`:
  ```python
  blocks_query: dict[str, Any] = {}
  if status and status != "all":
    blocks_query["status"] = status
  blocks_cursor = blocks_col.find(blocks_query)
  blocks = [b async for b in blocks_cursor]
  ```
- **Problem:** When `test_id` is not provided (which is how `StudentReadingByPassagePage.jsx` calls `/reading/passages-with-blocks?status=published`), the repository queries the ENTIRE `reading_blocks` collection with zero limits and zero pagination, deserializing every reading block and question in the database into Python memory.
- **Consequence:** In a production database with hundreds or thousands of published passages and blocks, a single HTTP request will pull hundreds of megabytes into RAM, triggering garbage collection thrashing and potential OOM errors.
- **Correction:** Restrict passage queries with pagination (`page`, `limit`), and only load blocks for the paginated subset of passages via `{"passageId": {"$in": page_passage_ids}}`.

### 7.3 Sequential Database Calls in Dashboard

- In `GetStudentDashboardUseCase`, 7 distinct queries are executed in strict serial order:
  1. Profile lookup (`studentprofiles`)
  2. Active enrollment lookup (`class_memberships`)
  3. Classroom lookup (`classes`)
  4. Teacher name lookup (`users`)
  5. Assignments lookup (`assignments`)
  6. Heatmap aggregation (`study_activities`)
  7. Attempts query (`examination_attempts`)
- **Optimization:** Steps 1, 2, 6, and 7 are completely independent of each other and can be executed concurrently using `asyncio.gather()`, reducing dashboard latency by 50–60%.

---

## 8. Test Quality

Evaluation of `backend/tests/test_content_library.py` and `backend/tests/test_student_dashboard.py` revealed that while the tests run fast and pass, they exhibit significant QA coverage deficiencies:

1. **Synthetic Payload Assumption Mirroring:**
   - In `test_content_library.py` line 258:
     ```python
     submit_payload = {
         "submitReason": "manual",
         "timeSpentSeconds": 600,
         "answers": {"q1": "solar", "q2": "battery"},
     }
     ```
     The test constructed a payload matching the FastAPI author's implementation assumption (`answers` dict), rather than what the React frontend actually submits (`evaluation.answerItems`). This allowed a breaking production bug to pass CI undetected.
2. **Missing Answer-Key Exposure Assertions:**
   - None of the catalog tests in `test_content_library.py` assert that `answer`, `answers`, or `acceptedAnswers` are absent from catalog responses. The tests only asserted top-level properties like `passagesCount` and `groups`.
3. **Missing Legacy Wrapped Block Shape Assertion:**
   - The test for `GET /api/v1/listening-blocks/{block_id}` checked `res.json()["_id"] == block_id` directly, completely missing that the frontend expected `res.json()["block"]["_id"]`.
4. **Missing Concurrency & Authorization Negative Tests:**
   - No negative tests verify that an unauthenticated user cannot submit examination attempts through the legacy aliases.
   - No test verifies that student A cannot submit an attempt on behalf of student B using the legacy submission aliases.

---

## 9. Migration Matrix Accuracy

Review of `docs/architecture/LEGACY_MIGRATION_MATRIX.md` against audit findings:

### 9.1 Summary Statistics Reconciliation
- Total Legacy HTTP Endpoints: **155**
- Total Legacy WebSocket Endpoints: **1**
- Total Legacy Network Scope: **156**
- Sum of category counts: $52 + 3 + 11 + 88 + 2 = 156$ (**100.00%**).
- Denominator arithmetic is mathematically consistent and reconciled.

### 9.2 Audit of Newly Upgraded `MIGRATED_AND_VERIFIED` Endpoints

Of the 16 endpoints upgraded to `MIGRATED_AND_VERIFIED` during Milestone 5.4/5.5:

| Endpoint | Current Matrix Status | Verified Status | Evidence-Based Finding |
| :--- | :---: | :---: | :--- |
| `GET /api/v1/listening-tests` | `MIGRATED_AND_VERIFIED` | **SUBSTANTIATED** | Fully verified; matches frontend and passes automated tests. |
| `GET /api/v1/listening-tests/part-groups` | `MIGRATED_AND_VERIFIED` | **SUBSTANTIATED** | Fully verified; matches frontend. |
| `GET /api/v1/listening-tests/:testId` | `MIGRATED_AND_VERIFIED` | **SUBSTANTIATED** | Fully verified. |
| `GET /api/v1/listening-blocks/families` | `MIGRATED_AND_VERIFIED` | **SUBSTANTIATED** | Fully verified. |
| `GET /api/v1/listening-blocks/practice` | `MIGRATED_AND_VERIFIED` | **SUBSTANTIATED** | Fully verified. |
| `GET /api/v1/listening-blocks/:blockId` | `MIGRATED_AND_VERIFIED` | **DEFECTIVE / OVERSTATED** | **Unwrapped shape breaks frontend**; leaks answer keys. Should be `PARTIALLY_MIGRATED`. |
| `POST /api/v1/listening-blocks/:blockId/submit` | `MIGRATED_AND_VERIFIED` | **DEFECTIVE / OVERSTATED** | **Missing `attempt.correctCount` breaks score modal**. Should be `PARTIALLY_MIGRATED`. |
| `GET /api/v1/listening-blocks` | `MIGRATED_AND_VERIFIED` | **SUBSTANTIATED** | Fully verified catalog listing. |
| `GET /api/v1/reading/full-tests` | `MIGRATED_AND_VERIFIED` | **SUBSTANTIATED** | Fully verified. |
| `GET /api/v1/reading/full-tests/:testId` | `MIGRATED_AND_VERIFIED` | **DEFECTIVE / OVERSTATED** | Leaks answer keys in plain text. |
| `POST /api/v1/reading/full-tests/:testId/submit` | `MIGRATED_AND_VERIFIED` | **DEFECTIVE / OVERSTATED** | **Fails to parse frontend `evaluation.answerItems`**, scores 0 on real submissions. Should be `PARTIALLY_MIGRATED`. |
| `GET /api/v1/reading/passages-with-blocks` | `MIGRATED_AND_VERIFIED` | **DEFECTIVE / OVERSTATED** | Unpaginated memory risk; leaks answer keys. |
| `GET /api/v1/reading/practice` | `MIGRATED_AND_VERIFIED` | **DEFECTIVE / OVERSTATED** | Leaks answer keys in blocks. |
| `GET /api/v1/students/me/dashboard` | `MIGRATED_AND_VERIFIED` | **SUBSTANTIATED WITH DEFECTS** | Functional contract matches; architectural boundary violations and attempts filtering bug need remediation. |
| `GET /api/v1/students/me/daily-tasks` | `MIGRATED_AND_VERIFIED` | **SUBSTANTIATED** | Fully verified. |
| `GET /api/v1/students/me/task-attempts/recent-completed` | `MIGRATED_AND_VERIFIED` | **SUBSTANTIATED** | Fully verified. |

**Verdict:** At least **4 of the 16 newly marked endpoints** do not meet the strict criteria for `MIGRATED_AND_VERIFIED` due to breaking frontend contracts or critical security vulnerabilities.

---

## 10. Security Review

| Security Dimension | Status | Audit Evaluation |
| :--- | :---: | :--- |
| **Authentication Enforcement** | **SECURE** | Protected endpoints strictly enforce JWT authentication using `get_current_user`. Invalid tokens return 401. |
| **Role-Based Access Control** | **SECURE** | Student dashboard strictly requires `role == "student"`. Teachers receive 403 Forbidden. |
| **Tenant & User Isolation** | **SECURE** | The dashboard derives student identity strictly from JWT context (`current_user.id`, `current_user.email`). No client-supplied ID parameters accepted. |
| **Examination Integrity / Answer Leakage** | **VULNERABLE (CRITICAL)** | Catalog GET endpoints expose unstripped question answers (`answer: ['solar']`, `answer: ['Ardleigh']`) to students before examination attempts start. |
| **Submission Authorization** | **SECURE** | Submission aliases enforce authenticated student identity and verify user ownership of attempt. |

---

## 11. Critical and High-Priority Issues

### Critical Severity (Must fix before production deployment)
1. **[SEC-01] Answer Key Leakage in Catalog Responses:** `GET /listening-blocks/{id}`, `GET /reading/full-tests/{id}`, `GET /reading/passages-with-blocks`, and `GET /reading/practice` expose correct answer keys to clients.
2. **[COMPAT-01] Unwrapped Block Object in `GET /listening-blocks/:id`:** Response lacks `{ block, audio }` wrapper, setting frontend block to `null` and breaking the listening block runner.
3. **[COMPAT-03] Reading Submission Alias Answer Extraction Failure:** `POST /reading/full-tests/:id/submit` does not parse `evaluation.answerItems` from `StudentReadingFullPassagesPage.jsx`, resulting in 0/40 score on all frontend submissions.

### High Severity (Must fix before proceeding to Phase 6)
4. **[COMPAT-02] Missing Score Fields in `POST /listening-blocks/:id/submit`:** `response.attempt` lacks `correctCount` and `totalQuestions`, causing `undefined/undefined` in student result modal.
5. **[DASH-01] Exam Attempts Filter Starvation in Dashboard:** `list_by_student(limit=20)` without MongoDB-level status filter causes dashboard to report `0` completed tests when a student has 20 in-flight attempts.
6. **[ARCH-01] Cross-Module Private Repository Imports:** `GetStudentDashboardUseCase` directly instantiates private repositories from `examinations` and `study_activity`.
7. **[ARCH-02] Cross-Module Direct Collection Query on `users`:** `GetStudentDashboardUseCase` executes raw `find_one` on `db["users"]`.
8. **[PERF-01] Unbounded Collection Query in `list_reading_passages_with_blocks`:** Queries entire `reading_blocks` collection into memory when `testId` is omitted.
9. **[PERF-02] Missing Compound Index on `examination_attempts`:** Full collection scan on every student dashboard hit.

---

## 12. Medium and Low-Priority Improvements

### Medium Priority
10. **Sequential Dashboard Queries:** Refactor `GetStudentDashboardUseCase` to execute independent queries concurrently with `asyncio.gather()`.
11. **Missing Indexes on Reading Collections:** Add compound indexes on `reading_blocks`, `reading_tests`, and `study_activities`.
12. **Audio Streaming Memory Consumption:** `stream_audio_response` loads full 5MB BSON binary into RAM per range request. Long-term recommendation: Migrate binary audio out of MongoDB into S3/MinIO object storage with presigned URLs.

### Low Priority
13. **Audio Content Disposition Filename:** Add URL encoding to `originalFileName` in `stream_audio_response` header to handle special characters safely.
14. **Test Fixture Legacy Realism:** Replace synthetic minimal test fixtures with realistic Cambridge IELTS mock documents containing real question structures.

---

## 13. Recommended Remediation Order

To maintain strict system stability and clean architecture, execute remediations in the following sequence:

1. **Step 1: Sanitize Answer Keys in Catalog Responses (SEC-01)**
   - Add a pure domain/application sanitization function that strips `answer`, `answers`, and `acceptedAnswers` from all catalog block queries.
2. **Step 2: Correct Frontend Compatibility Shapes (COMPAT-01, COMPAT-02, COMPAT-03)**
   - In `catalog_router.py`, wrap `get_listening_block_by_id` in `{ "block": block, "audio": audio_info }`.
   - In `legacy_submit_listening_block`, populate `attempt.correctCount`, `attempt.totalQuestions`, and `attempt.percentage`.
   - In `legacy_submit_full_reading_test`, parse `body["evaluation"]["answerItems"]` to extract student answers when `body["answers"]` is absent.
3. **Step 3: Fix Dashboard Attempt Query Logic (DASH-01)**
   - Update `list_by_student` or add `list_completed_by_student` with `{"studentId": student_id, "status": {"$in": ["submitted", "completed"]}}`.
4. **Step 4: Refactor Dashboard Architecture Boundaries (ARCH-01, ARCH-02)**
   - Expose public service methods in `examinations` and `identity` to eliminate private repository imports and raw `db["users"]` access.
5. **Step 5: Add Missing MongoDB Indexes (PERF-02)**
   - Register indexes on `examination_attempts`, `reading_blocks`, and `study_activities`.
6. **Step 6: Update Automated Tests & Reconcile Migration Matrix**
   - Add tests specifically asserting answer key absence, `{ block, audio }` response structure, and `evaluation.answerItems` submission parsing.

---

---

## 14. Production Readiness Assessment (Pre-Remediation)

### Initial Verdict: **NOT PRODUCTION READY (BLOCKED)**

While the team achieved genuine progress in mounting endpoints and passing basic unit tests, the initial implementation contained **3 Critical** and **6 High-Priority** defects that would immediately manifest in production as:
- Student cheating via browser-exposed answer keys.
- Broken UI screens on student listening practice pages.
- Broken grading (0/40 scores) on student reading test submissions.
- Severe database bottlenecks from unindexed collection scans.

Phase 6 (AI Evaluation Engine) was blocked pending remediation.

---

## 15. Post-Audit Remediation Status (Phase 5.5.2 Verified)

Following the completion of **Phase 5.5.2 (Critical Security, Frontend Compatibility & Architecture Remediation)** on November 17, 2026:

1. **[SEC-01] RESOLVED:** Created pure domain sanitization helper `app/modules/examinations/domain/sanitization.py`. Catalog responses for `GET /listening-blocks/{id}`, `GET /reading/full-tests/{id}`, `GET /reading/passages-with-blocks`, and `GET /reading/practice` strictly strip all `answer`, `answers`, and `acceptedAnswers` fields. Verified with explicit assertion tests in `test_content_library.py`.
2. **[COMPAT-01] RESOLVED:** `GET /listening-blocks/{id}` now returns the `{ "block": ..., "audio": ... }` envelope expected by `StudentListeningBlockPage.jsx` and `StudentListeningFullTestDetailPage.jsx`, while retaining root properties for dual backward compatibility.
3. **[COMPAT-02] RESOLVED:** `POST /listening-blocks/{id}/submit` now maps `attempt.correctCount`, `attempt.totalQuestions`, and `attempt.percentage` to populate the student result modal without `undefined` errors.
4. **[COMPAT-03] RESOLVED:** `POST /reading/full-tests/{id}/submit` now parses `body.evaluation.answerItems` sent by `StudentReadingFullPassagesPage.jsx`. Evaluated with a real React frontend payload in `test_content_library.py`, scoring 2/2 correctly.
5. **[ARCH-01 & ARCH-02] RESOLVED:** `GetStudentDashboardUseCase` now relies exclusively on public contracts (`IIdentityService`, `IExaminationService`, `IStudyActivityService`, `IClassroomService`, `IEnrollmentService`, `IAssignmentService`). Removed all cross-module private repository imports and raw `db["users"]` collection queries.
6. **[DASH-01] RESOLVED:** `list_by_student` filters status at MongoDB query level (`status={"$in": ["submitted", "completed"]}`) before applying the limit. Verified by regression test with 25 in-flight attempts.
7. **[PERF-01 & PERF-02] RESOLVED:** Added compound indexes in `db_manager.init_indexes()` on `examination_attempts`, `reading_blocks`, `reading_tests`, and `study_activities`. Bounded passage block query to retrieved `passage_ids`.
8. **Final Suite Status:** **`54 passed, 6 warnings in 102.49s`** with clean Ruff formatting and linting. Full details documented in `MILESTONE_5_5_2_REMEDIATION_REPORT.md`.
