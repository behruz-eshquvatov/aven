# Milestone 6.0.1 — Independent Verification & Audit Report
## Writing Evaluation Architecture & Integration Foundation

> **Audit Date:** November 17, 2026  
> **Auditor:** Independent Senior Backend Architect, MongoDB Specialist & Security Auditor  
> **Verification Target:** Phase 6.0 (`backend/app/modules/writing/`, `docs/architecture/WRITING_AI_INTEGRATION_CONTRACT.md`, `backend/tests/test_writing_evaluation.py`)  
> **Repository Context:** IELTS Educational Modular Monolith (Python 3.11+, FastAPI, PyMongo Async API, MongoDB 7.0+)  
> **Audit Status:** COMPLETED (Read-Only Strict Inspection)  

---

## Executive Summary & Verdict

### Final Verdict: **PASS WITH CONDITIONS**

The foundation established in **Phase 6.0 (Writing Evaluation Architecture & Integration Foundation)** successfully delivers a clean, modular architecture, domain-pure Cambridge IELTS scoring algorithms, and a comprehensive, decoupled integration contract ([`WRITING_AI_INTEGRATION_CONTRACT.md`](file:///c:/Users/user/Desktop/english/docs/architecture/WRITING_AI_INTEGRATION_CONTRACT.md)). The external AI developer can begin developing the independent inference service immediately without requiring backend architectural restructuring.

However, the independent audit identified **four critical and high-severity technical issues** that must be remediated before this module can safely accept real student submissions or be deployed to production:
1. **Idempotency Key Conflation:** The default idempotency key locks a student to exactly one submission per task, permanently blocking legitimate subsequent attempts or practice repetitions.
2. **Worker Durability & In-Memory Execution:** Background dispatching relies on in-memory `asyncio.create_task()` without atomic job claiming, crash recovery, or orphaned job reconciliation.
3. **Missing Production Safeguards on Mock Evaluator:** `MockWritingEvaluator` is hardcoded as the default fallback in the presentation layer without environment guards (`settings.ENVIRONMENT`).
4. **Uninitialized MongoDB Indexes:** Repository index creation methods (`ensure_indexes()`) are defined but never invoked during the application lifespan.

---

## 1. Scope of Changes & Baseline Verification

### 1.1 Files Inspected
The independent audit conducted a line-by-line inspection of all newly introduced and modified files:
- **Domain Layer:**
  - [`backend/app/modules/writing/domain/entities.py`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/domain/entities.py) (Pure Pydantic/Enum domain models)
  - [`backend/app/modules/writing/domain/scoring.py`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/domain/scoring.py) (Cambridge rounding & criterion aggregation)
  - [`backend/app/modules/writing/domain/exceptions.py`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/domain/exceptions.py) (Domain error taxonomy)
  - [`backend/app/modules/writing/domain/sanitization.py`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/domain/sanitization.py) (Tokenization & word counts)
  - [`backend/app/modules/writing/domain/__init__.py`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/domain/__init__.py)
- **Application Layer:**
  - [`backend/app/modules/writing/application/dtos.py`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/application/dtos.py) (Commands, Evaluation DTOs, Envelopes)
  - [`backend/app/modules/writing/application/interfaces.py`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/application/interfaces.py) (Ports: Repositories, AI Provider, Dispatcher)
  - [`backend/app/modules/writing/application/use_cases.py`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/application/use_cases.py) (5 core business workflows)
  - [`backend/app/modules/writing/application/__init__.py`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/application/__init__.py)
- **Infrastructure Layer:**
  - [`backend/app/modules/writing/infrastructure/repositories.py`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/infrastructure/repositories.py) (PyMongo Async implementations)
  - [`backend/app/modules/writing/infrastructure/catalog_repository.py`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/infrastructure/catalog_repository.py) (Task 1 & 2 prompt and visual read queries)
  - [`backend/app/modules/writing/infrastructure/job_dispatcher.py`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/infrastructure/job_dispatcher.py) (Immediate & Asyncio dispatchers)
  - [`backend/app/modules/writing/infrastructure/evaluators/mock_evaluator.py`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/infrastructure/evaluators/mock_evaluator.py) (Deterministic mock provider)
  - [`backend/app/modules/writing/infrastructure/__init__.py`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/infrastructure/__init__.py)
- **Presentation & Integration Layer:**
  - [`backend/app/modules/writing/presentation/requests.py`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/presentation/requests.py) (Pydantic v2 aliases for frontend compatibility)
  - [`backend/app/modules/writing/presentation/responses.py`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/presentation/responses.py) (Response envelopes)
  - [`backend/app/modules/writing/presentation/router.py`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/presentation/router.py) (14 legacy-compatible & 3 management endpoints)
  - [`backend/app/modules/writing/public.py`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/public.py) (Cross-module service contract)
  - [`backend/app/main.py`](file:///c:/Users/user/Desktop/english/backend/app/main.py) (Router mount registration)
- **Tests & Documentation:**
  - [`backend/tests/test_writing_evaluation.py`](file:///c:/Users/user/Desktop/english/backend/tests/test_writing_evaluation.py) (19 integration & unit tests)
  - [`docs/architecture/WRITING_AI_INTEGRATION_CONTRACT.md`](file:///c:/Users/user/Desktop/english/docs/architecture/WRITING_AI_INTEGRATION_CONTRACT.md) (Contract for external AI developer)
  - [`docs/architecture/LEGACY_MIGRATION_MATRIX.md`](file:///c:/Users/user/Desktop/english/docs/architecture/LEGACY_MIGRATION_MATRIX.md)
  - [`docs/architecture/FRONTEND_API_COMPATIBILITY_MATRIX.md`](file:///c:/Users/user/Desktop/english/docs/architecture/FRONTEND_API_COMPATIBILITY_MATRIX.md)

### 1.2 Independent Test Suite Verification
All automated tests were independently executed in the environment:
- **Writing Module Tests:**
  `pytest backend/tests/test_writing_evaluation.py -v`
  **Outcome:** 19 passed, 0 failed, 1 warning in 21.20s (**Exit Code: 0**).
- **Full Backend Test Suite:**
  `pytest backend/tests`
  **Outcome:** 73 passed, 0 failed, 6 warnings in 131.91s (**Exit Code: 0**).
  - `test_auth_endpoints.py`: 8 passed
  - `test_content_library.py`: 4 passed
  - `test_educational_management.py`: 8 passed
  - `test_examinations.py`: 18 passed
  - `test_foundation.py`: 3 passed
  - `test_organization_endpoints.py`: 4 passed
  - `test_security_core.py`: 5 passed
  - `test_student_dashboard.py`: 4 passed
  - `test_writing_evaluation.py`: 19 passed

### 1.3 Static Analysis & Tooling Status
- **Ruff Linting:** `ruff check backend` $\longrightarrow$ **Passed with 0 errors** (Exit Code: 0).
- **Ruff Format Check:** `ruff format --check backend` $\longrightarrow$ **Failed** with Exit Code 1 (6 files have minor line-length/formatting adjustments).
- **Pyright / Static Type Checker:** In the prior implementation logs, `pyright` exited with code 1. Independent investigation verified that `pyright` is specified in `pyproject.toml` dev dependencies, but is **not installed** in the active Python environment (`No module named pyright`). This represents an environment provisioning gap, not a type failure.
- **Application Startup Check:** `python -c "import sys; sys.path.insert(0, 'backend'); import app.main; print('App loaded successfully!')"` $\longrightarrow$ **Succeeded** (Exit Code: 0).

---

## 2. In-Depth Architectural & Code Verification

### 2.1 Domain Purity & Boundary Encapsulation
- **Rule Verification:** Domain models in [`entities.py`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/domain/entities.py) and scoring in [`scoring.py`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/domain/scoring.py) contain pure Python logic.
- **Foreign Imports:** Verified zero imports of `fastapi`, `pymongo`, `redis`, `httpx`, or external AI SDKs in the domain layer.
- **Cross-Module Imports:** Grep verification across `backend/app/modules/writing/` confirmed **zero private repository or cross-module database imports**.
- **Collection Boundaries:** The writing module exclusively accesses its assigned collections: `writing_submissions`, `writing_evaluation_jobs`, `writing_evaluation_results`, `writing_teacher_reviews`, and read-only catalog prompt collections (`writing_task1_items`, `writing_task1_visuals`, `writing_task2_items`, `writing_task2_opinions`).

### 2.2 Submission Immutability Analysis
- **Repository Methods:** Inspected [`PyMongoWritingSubmissionRepository`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/infrastructure/repositories.py). The repository exposes only `create`, `get_by_id`, `list_by_student`, and `list_by_organization`. **It contains zero update, replace, or delete methods.**
- **Snapshot Integrity:** When an essay is submitted, [`SubmitWritingEssayUseCase`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/application/use_cases.py) snapshots:
  - Raw essay text.
  - Calculated word count.
  - Question prompt, question topic, and prompt metadata (`question_meta`).
  - Visual asset references (`imageId`, `url`).
  - Candidate identity (`student_id`, `student_email`) and tenant context (`organization_id`).
  - Timing telemetry (`duration_seconds`, `remaining_seconds_at_submit`, `time_spent_seconds`, `source`).
- **Audit Finding:** Because prompt topic and visual metadata are snapshopped directly inside the submission document, subsequent edits or deletions in the SuperAdmin CMS cannot corrupt historical examination submissions. Immutability is securely enforced at the application and repository boundary.

---

## 3. Critical Findings & Vulnerability Analysis

```
+---------------------------------------------------------------------------------------------------------+
|                                    SUMMARY OF AUDIT FINDINGS                                            |
+------------+----------+-------------------------------------------------------------------+-------------+
| Finding ID | Severity | Title                                                             | Blocks Prod |
+------------+----------+-------------------------------------------------------------------+-------------+
| F-01       | CRITICAL | Idempotency Key Conflation Prevents Legitimate Re-attempts        | YES         |
| F-02       | HIGH     | Worker Execution Lacks Durability, Distributed Locking & Recovery | YES         |
| F-03       | HIGH     | Missing Production Environment Safeguards on Mock Evaluator       | YES         |
| F-04       | HIGH     | MongoDB Indexes Are Never Created at Application Startup          | YES         |
| F-05       | MEDIUM   | Migration Matrix Overstatement: 8 Endpoints Migrated Not Verified | NO          |
| F-06       | MEDIUM   | Ruff Format Check Exits with Code 1 on 6 Files                    | NO          |
| F-07       | MEDIUM   | Unbounded Essay Text Size and Lack of Ingestion Rate Limiting     | NO          |
| F-08       | LOW      | Organization Isolation Leak for Unaffiliated Students             | NO          |
| F-09       | LOW      | Pyright Not Installed in Active Python Environment                | NO          |
+------------+----------+-------------------------------------------------------------------+-------------+
```

---

### Finding F-01: Idempotency Key Conflation Prevents Legitimate Re-attempts
- **Severity:** **CRITICAL**
- **Location:** [`backend/app/modules/writing/application/use_cases.py#L70-L80`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/application/use_cases.py#L70-L80)
- **Description:**  
  When an essay submission is received without an explicit client-supplied `idempotency_key`, `SubmitWritingEssayUseCase` synthesizes a fallback key:
  ```python
  idempotency_key = (
      cmd.idempotency_key
      or f"{cmd.student_id}:{cmd.task_ref_id}:{cmd.source.value}:{cmd.task_type.value}"
  )
  ```
  The use case then queries `job_repo.get_by_idempotency_key(idempotency_key)`. If a match is found, it immediately returns the historical submission and job.
- **Impact:**  
  Because the key contains only the student ID, task reference, submission source (`"manual"`), and task type, **any student attempting to practice or re-submit a task a second time in the future will have their new essay discarded**. The system will silently return Attempt #1. This completely breaks pedagogical practice repetition.
- **Required Remediation:**  
  1. Scope idempotency keys to a client-generated attempt session token (e.g. `examSessionId` generated by React state) or an HTTP header `Idempotency-Key`.
  2. If a fallback is generated on the server, include a bounded time window (e.g., within 5 minutes) or require an attempt sequence identifier rather than static lifelong uniqueness.

---

### Finding F-02: Worker Execution Lacks Durability, Distributed Locking & Recovery
- **Severity:** **HIGH**
- **Location:** [`backend/app/modules/writing/infrastructure/job_dispatcher.py#L12-L34`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/infrastructure/job_dispatcher.py#L12-L34), [`backend/app/modules/writing/application/use_cases.py#L137-L142`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/application/use_cases.py#L137-L142)
- **Description:**  
  1. **In-Memory Fire-and-Forget:** `AsyncioEvaluationJobDispatcher` launches background jobs using `asyncio.create_task()`. These tasks exist only in the volatile RAM of the current Python process. If the server restarts, crashes, or is deployed while an evaluation is running, the in-flight task is killed.
  2. **No Crash Recovery / Poller:** Although `list_pending()` is defined in `PyMongoEvaluationJobRepository`, **it is never called anywhere in the codebase**. There is no background worker loop, poller, or startup reconciliation hook to identify and resume orphaned `PENDING` or `PROCESSING` jobs.
  3. **Non-Atomic Job Claiming:** In `ProcessEvaluationJobUseCase.execute()`, the transition to `PROCESSING` occurs via a read followed by an update:
     ```python
     job = await self.job_repo.get_by_id(job_id)
     ...
     job.mark_processing(...)
     await self.job_repo.update(job)
     ```
     This introduces a race condition. If two worker instances attempt to process the same job, both will read `status == PENDING` and both will execute AI inference concurrently.
- **Impact:**  
  Submitted essays will become permanently stuck in `PENDING` or `PROCESSING` whenever a worker process restarts or an external AI provider times out.
- **Required Remediation:**  
  1. Implement atomic claiming using MongoDB `find_one_and_update({"_id": job_id, "status": "pending"}, {"$set": {"status": "processing", "locked_at": now}})` with lock timeout expiration.
  2. Implement an application startup recovery hook or standing worker reconciler to re-queue stuck jobs whose lock has expired.

---

### Finding F-03: Missing Production Environment Safeguards on Mock Evaluator
- **Severity:** **HIGH**
- **Location:** [`backend/app/modules/writing/presentation/router.py#L70-L75`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/presentation/router.py#L70-L75)
- **Description:**  
  The dependency injector in `router.py` initializes the evaluation provider as:
  ```python
  eval_provider = provider or MockWritingEvaluator()
  ```
  There is no check on `settings.ENVIRONMENT`, no configuration setting `WRITING_EVALUATOR_PROVIDER` in `app.core.config.Settings`, and no safeguard preventing mock evaluations from executing in production.
- **Impact:**  
  If this service is deployed to production before the real AI model is integrated, real students will receive synthetic mock band scores and fake diagnostic feedback without any error or restriction.
- **Required Remediation:**  
  Introduce `WRITING_EVALUATOR_PROVIDER: str = "mock"` in `Settings`. If `ENVIRONMENT == "production"` and `WRITING_EVALUATOR_PROVIDER == "mock"`, the system must fail to start or raise a `ConfigurationError` unless an explicit `ALLOW_MOCK_EVALUATION=true` override is set.

---

### Finding F-04: MongoDB Indexes Are Never Created at Application Startup
- **Severity:** **HIGH**
- **Location:** [`backend/app/modules/writing/infrastructure/repositories.py#L27, L85, L142, L198`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/infrastructure/repositories.py)
- **Description:**  
  Each writing repository defines an `ensure_indexes()` asynchronous method to create compound indexes and unique constraints on `idempotency_key` and `submission_id`. However, **`ensure_indexes()` is never invoked anywhere in `backend/app/main.py` lifespan context or during startup**.
- **Impact:**  
  In a production database or fresh environment, none of the compound indexes exist. Queries execute via collection scans, and database-level uniqueness for idempotency and evaluation results is completely unenforced.
- **Required Remediation:**  
  Register `ensure_indexes()` calls within the `lifespan` context manager in `backend/app/main.py` alongside database connection initialization.

---

### Finding F-05: Migration Matrix Overstatement: 8 Endpoints Migrated Not Verified
- **Severity:** **MEDIUM**
- **Location:** [`docs/architecture/LEGACY_MIGRATION_MATRIX.md#L51, L241-L255`](file:///c:/Users/user/Desktop/english/docs/architecture/LEGACY_MIGRATION_MATRIX.md#L51-L255)
- **Description:**  
  The implementation report updated the migration status of 14 endpoints from `NOT_MIGRATED` to `MIGRATED`, raising the verified tally from 52 to 66.
  Inspection of [`test_writing_evaluation.py`](file:///c:/Users/user/Desktop/english/backend/tests/test_writing_evaluation.py) reveals that tests only exercise the 6 analysis submission and result routes. The 8 catalog and visual streaming endpoints (`GET /writing-task1/items`, `GET /writing-task1/items/{id}`, `GET /writing-task1/visuals/{id}`, `GET /writing-task2/items`, `GET /writing-task2/items/{id}`, `GET /writing-task2-opinion/`, `GET /writing-task2-opinion/structure`, `GET /writing-task2-opinion/{id}`) have **zero automated tests**.
- **Impact:**  
  According to project governance guidelines, endpoints implemented in code but lacking Pytest execution must be classified as `MIGRATED_BUT_NOT_VERIFIED`. The reported count of 66 verified endpoints is an overstatement (the true count of verified endpoints is 58).
- **Required Remediation:**  
  Add automated tests in `test_writing_evaluation.py` for catalog browsing and visual streaming, or reclassify the 8 endpoints as `MIGRATED_BUT_NOT_VERIFIED`.

---

### Finding F-06: Ruff Format Check Exits with Code 1 on 6 Files
- **Severity:** **MEDIUM**
- **Location:** `backend/app/modules/writing/application/use_cases.py`, `infrastructure/catalog_repository.py`, `public.py`, `presentation/router.py`, `presentation/requests.py`, `tests/test_writing_evaluation.py`
- **Description:**  
  Running `ruff format --check backend` outputs `6 files would be reformatted, 142 files already formatted` and exits with **code 1**.
- **Impact:**  
  CI/CD linting gates that enforce strict formatting verification will fail.
- **Required Remediation:**  
  Execute `ruff format backend`.

---

### Finding F-07: Unbounded Essay Text Size and Lack of Ingestion Rate Limiting
- **Severity:** **MEDIUM**
- **Location:** [`backend/app/modules/writing/presentation/requests.py#L14`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/presentation/requests.py#L14)
- **Description:**  
  `SubmitWritingAnalysisRequest.essay_text` has no Pydantic `max_length` validation, and `SubmitWritingEssayUseCase` does not enforce an upper bound on submitted text.
- **Impact:**  
  An attacker or misconfigured client could submit an arbitrary payload (e.g., 50MB string) that is saved into MongoDB, risking working-set memory exhaustion and BSON document limit errors.
- **Required Remediation:**  
  Add `Field(max_length=25000)` to `essay_text` in `requests.py`.

---

### Finding F-08: Organization Isolation Leak for Unaffiliated Students
- **Severity:** **LOW**
- **Location:** [`backend/app/modules/writing/application/use_cases.py#L421-L425`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/application/use_cases.py#L421-L425)
- **Description:**  
  In `ReviewWritingEvaluationUseCase`:
  ```python
  if cmd.organization_id and submission.organization_id:
      if submission.organization_id != cmd.organization_id:
          raise TeacherReviewForbiddenException(...)
  ```
  If a student is self-registered without an educational organization (`submission.organization_id is None`), the check is bypassed, allowing teachers from any school to submit reviews or overrides.
- **Required Remediation:**  
  Enforce that an unaffiliated student's submission can only be reviewed if the reviewer is a `platform_admin`.

---

### Finding F-09: Pyright Not Installed in Active Python Environment
- **Severity:** **LOW**
- **Location:** `backend/pyproject.toml#L29`
- **Description:**  
  `pyproject.toml` declares `pyright>=1.1.390` in optional dev dependencies, but `python -m pyright` fails because the binary/package is not present in the environment.
- **Required Remediation:**  
  Install `pyright` in the virtual environment (`pip install pyright`) to enable automated type-checking passes.

---

## 4. Detailed Component Verification

### 4.1 IELTS Scoring Engine & Cambridge Rounding
- **Verification:** Inspected [`backend/app/modules/writing/domain/scoring.py`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/domain/scoring.py).
- **Criterion Logic:**
  - Task 1 strictly requires `task_achievement`, `coherence_cohesion`, `lexical_resource`, `grammatical_range_accuracy`.
  - Task 2 strictly requires `task_response`, `coherence_cohesion`, `lexical_resource`, `grammatical_range_accuracy`.
  - Validates that scores fall within $[0.0, 9.0]$ in exact increments of $0.5$.
- **Rounding Algorithm:**
  The implementation tests all fractional intervals against official Cambridge rules:
  $$\text{Remainder } F < 0.25 \longrightarrow .00$$
  $$0.25 \le F < 0.75 \longrightarrow .50$$
  $$F \ge 0.75 \longrightarrow \text{Next Whole Integer .00}$$
  Verified with tests:
  - $6.125 \to 6.0$
  - $6.25 \to 6.5$
  - $6.375 \to 6.5$
  - $6.625 \to 6.5$
  - $6.75 \to 7.0$
  - $6.875 \to 7.0$
- **Semantic Ambiguity:**
  In individual task evaluations, the field is returned as `overallBand`. In official IELTS examinations, an overall Writing band score is only awarded when Task 1 (weighted 1/3) and Task 2 (weighted 2/3) are combined. In single task practice, this score represents an "Estimated Task Band". While compatible with the existing React frontend, documentation must clarify this distinction.

### 4.2 AI Integration Contract Assessment
- **Verification:** Inspected [`docs/architecture/WRITING_AI_INTEGRATION_CONTRACT.md`](file:///c:/Users/user/Desktop/english/docs/architecture/WRITING_AI_INTEGRATION_CONTRACT.md).
- **Readiness for AI Developer:** The document is completely self-contained. It details:
  - Communication protocol (HTTP POST).
  - Explicit JSON schema with types, optionality, and constraints.
  - Task type mapping (`writing_task1`, `writing_task1_gt`, `writing_task2`).
  - Strict 4-criteria output expectations and sentence-level diagnostic span format.
  - Explicit questions for the AI developer regarding visual ingestion, inference latency budgets, and model versioning.
- **Conclusion:** The AI developer has everything needed to develop and serve the inference model.

### 4.3 Frontend & Legacy Parity
- **Payload & Response Compatibility:**
  - `POST /writing-task1/analyses` and `POST /writing-task2/analyses` accept all camelCase fields sent by `StudentWritingTask1TaskPage.jsx` and `StudentWritingTask2TaskPage.jsx`.
  - The response envelope `{ "analysis": ... }` preserves exact field names expected by `StudentWritingTask2ResultPage.jsx` (`overallBand`, `criteriaScores`, `criteriaFeedback`, `summary`, `strengths`, `weaknesses`, `suggestions`, `diagnosis`, `detections`).
  - Visual streaming via `GET /writing-task1/visuals/{imageId}` returns raw binary with `image/png` / `image/jpeg` content types and HTTP caching headers (`Cache-Control: public, max-age=86400`).

---

## 5. Verification Matrix

| Area | Status | Evidence / Notes |
| :--- | :---: | :--- |
| **Modular Architecture** | **PASS** | Clean dependency flow: Presentation $\to$ Application $\to$ Domain. Zero cross-module repository imports. |
| **Domain Purity** | **PASS** | Domain entities and scoring logic are pure Python with zero database or framework coupling. |
| **Submission Immutability** | **PASS** | Repository contains no update methods; essay snapshots are permanently frozen upon submission. |
| **Idempotency** | **FAIL** | Conflates request deduping with task uniqueness; blocks legitimate subsequent student attempts (Finding F-01). |
| **Background Processing** | **FAIL** | Relies on in-memory `asyncio.create_task`; lacks durability, recovery, and atomic claiming (Finding F-02). |
| **IELTS Scoring Rules** | **PASS** | Exact Cambridge rounding algorithm implemented and verified against all fractional boundary cases. |
| **Provider Abstraction** | **PASS** | `IAIEvaluationProvider` is completely generic and independent of vendor SDKs. |
| **Mock Evaluator Safety** | **FAIL** | Mock evaluator is hardcoded as default with zero production environment safeguards (Finding F-03). |
| **MongoDB Design** | **PASS WITH CONDITIONS** | Schema and compound indexes are sound, but index creation is never invoked at startup (Finding F-04). |
| **Security & Tenancy** | **PASS WITH CONDITIONS** | Student ownership and teacher roles verified; unaffiliated student edge case noted (Finding F-08). |
| **Frontend Compatibility** | **PASS** | 100% field parity with existing React pages and visual streaming. |
| **Legacy Endpoint Parity** | **PASS WITH CONDITIONS** | 6 evaluation endpoints verified; 8 catalog endpoints implemented but lack tests (Finding F-05). |
| **Automated Testing** | **PASS** | 19 Writing tests and 73 total backend tests passing with Exit Code 0. |

---

## 6. Answers to Mandated Verification Questions

### 1. Can the AI developer begin implementing against the current integration contract?
**YES.** The contract in [`WRITING_AI_INTEGRATION_CONTRACT.md`](file:///c:/Users/user/Desktop/english/docs/architecture/WRITING_AI_INTEGRATION_CONTRACT.md) is comprehensive, decoupled, and mathematically unambiguous. The AI developer does not need access to the backend repository.

### 2. Can the backend integrate a real model without architectural restructuring?
**YES.** Integrating the real model requires only creating an adapter class that implements [`IAIEvaluationProvider`](file:///c:/Users/user/Desktop/english/backend/app/modules/writing/application/interfaces.py). No use cases, domain entities, or presentation schemas need to change.

### 3. Can the Writing module safely accept real student submissions?
**NO.** Real submissions cannot be accepted until Finding **F-01 (Idempotency Key Conflation)** is resolved; otherwise, students cannot submit more than one attempt per task.

### 4. Can evaluations reliably survive backend restarts?
**NO.** Background execution currently uses volatile in-memory `asyncio.create_task()` without database claiming or crash recovery (Finding **F-02**). A server restart during evaluation permanently strands the job.

### 5. Can the current system be deployed to production?
**NO.** It is blocked by Findings **F-01** (attempt lockout), **F-02** (in-memory execution), **F-03** (mock evaluator leakage), and **F-04** (uninitialized indexes).

### 6. What must be fixed before Milestone 6.1?
1. Remediate **F-01**: Scope the default idempotency key to an attempt session ID or request UUID.
2. Remediate **F-04**: Call `ensure_indexes()` in `backend/app/main.py` lifespan context.
3. Remediate **F-06**: Format backend files with `ruff format`.
4. Update migration documentation to classify untested catalog routes as `MIGRATED_BUT_NOT_VERIFIED` or add test fixtures.

### 7. What can be deferred until real AI integration?
- Implementing the external inference HTTP adapter.
- Full Celery / Redis background worker distributed queues (for now, an atomic MongoDB job claiming reconciler is sufficient for local development).
- Advanced OCR visual prompt ingestion.
