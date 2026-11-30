# Milestone 6.0.4 — Submission Atomicity, Worker Reliability & Production Safety

**Milestone:** Phase 6.0.4  
**Date:** November 2026  
**Status:** **COMPLETED & VERIFIED**  
**Role:** Senior Backend Architect, MongoDB Reliability Engineer, Python/FastAPI Engineer, Application Security Specialist  

---

## 1. Executive Summary

Phase 6.0.4 remediated the operational and concurrency defects identified during the independent Phase 6.0.3 audit:
1. **F-01 (Submission Atomicity & Attempt Semantics):** Concurrency-safe attempt allocation loop with collision retry on `(student_id, task_ref_id, attempt_number)` unique compound index; automatic cleanup of orphaned unlinked submissions upon idempotency key races.
2. **F-02 (Worker Fencing & Durable Background Processing):** Monotonic lease token fencing (`update_with_fencing`) preventing stale/superseded workers from overwriting reclaimed jobs; atomic lease renewal (`renew_lease`); MongoDB-backed `WritingEvaluationWorkerService` integrated into FastAPI lifespan to discover and auto-process pending/reclaimed jobs.
3. **F-03 (Strict Evaluator Configuration):** Fail-closed provider validation in `get_eval_provider()`; unrecognized providers immediately raise `ValueError`; `MockWritingEvaluator` in production strictly rejected unless `ALLOW_MOCK_EVALUATION=True`.
4. **F-04 (Mandatory Index Lifespan Initialization):** Critical indexes in `writing_submissions`, `writing_evaluation_jobs`, `writing_evaluation_results`, and `writing_teacher_reviews` are validated and initialized on startup; startup fails fast with `RuntimeError` rather than silently continuing unindexed.
5. **F-09 (Pyright Type Checking & CI):** Pyright configured and verified with 0 errors, 0 warnings across `app/modules/writing`; GitHub Actions CI workflow created (`.github/workflows/ci.yml`).

---

## 2. Architectural Decisions & Mechanics

### 2.1 Submission Operation Identity & Attempt Progression (F-01)
- **Deployment Constraint Verified:** The runtime MongoDB environment is a standalone deployment (`setName: None, isWritablePrimary: True`). Multi-document replica-set transactions are unavailable.
- **Recoverable Operation State Machine:**
  - Idempotency is decoupled from student attempt progression.
  - Operation idempotency key checks `writing_evaluation_jobs` unique index.
  - An atomic retry loop inspects `count_attempts()` and attempts to create the submission. If concurrent identical attempts collide on the unique compound index `student_task_attempt_unique_idx` (`student_id`, `task_ref_id`, `attempt_number`), it retries up to 5 times with refreshed counts.
  - If a concurrent duplicate operation races and collides on `idempotency_key` when inserting the evaluation job, the newly created unlinked submission is immediately cleaned up with `submission_repo.delete_by_id()`, preventing orphaned records.

### 2.2 Worker Fencing & Durable Background Poller (F-02)
- **Lease Token Fencing:**
  - `claim_job` atomically generates a unique `lease_token = f"lease_{uuid.uuid4().hex[:16]}"`, increments `lease_version`, and sets `lease_expires_at = now + lock_timeout_seconds`.
  - Worker state updates (`update_with_fencing`) match on `{"_id": job.id, "lease_token": expected_lease_token}`. If a worker takes too long and another worker reclaims the job, the stale worker's update matches 0 documents and raises `EvaluationJobLeaseLostException`.
- **Atomic Lease Renewal:**
  - Long evaluations can call `job_repo.renew_lease(job_id, lease_token, extension_seconds)` which verifies that `lease_expires_at > now` and matches the worker's lease token before extending.
- **Durable Lifespan Poller (`WritingEvaluationWorkerService`):**
  - Integrated into FastAPI `lifespan` in `app/main.py`.
  - Periodically polls MongoDB for `PENDING` jobs via `list_pending(limit=5)`.
  - Automatically executes jobs stranded during application restarts or recovered by `reclaim_stale_jobs()`.
  - Gracefully stops on application shutdown.

### 2.3 Strict Evaluator Provider Guards (F-03)
- `get_eval_provider()` validates `settings.WRITING_EVALUATOR_PROVIDER`.
- If set to `"mock"` in production without `settings.ALLOW_MOCK_EVALUATION=True`, raises `RuntimeError`.
- If set to any unknown, unconfigured, or mistyped string, raises `ValueError` immediately on startup, eliminating the silent fallback vulnerability.

### 2.4 Index Initialization & Startup Integrity (F-04)
- Added `student_task_attempt_unique_idx` on `writing_submissions`: `[("student_id", ASCENDING), ("task_ref_id", ASCENDING), ("attempt_number", ASCENDING)]`.
- `init_writing_module()` separates critical index creation from recovery. If index creation fails, it raises `RuntimeError` and terminates startup.

---

## 3. Verification & Test Evidence

### Automated Pytest Suites
- **Writing Evaluation Suite:** `pytest backend/tests/test_writing_evaluation.py`
  - **34 passed**, 2 deprecation warnings in 54.89s (increased from 28 to 34 tests).
  - Validates duplicate submission race, distinct concurrent attempt numbers, worker fencing, lease renewal, poller execution, and strict configuration.
- **Full Backend Suite:** `pytest backend/tests`
  - **88 passed**, 7 deprecation warnings in 168.90s (0:02:48). Zero regressions.

### Linting & Formatting
- `ruff check backend`: Clean, 0 errors.
- `ruff format --check backend`: 149 files clean.

### Type Checking
- Pyright: `pyright -p backend backend/app/modules/writing`
  - **0 errors, 0 warnings, 0 informations**.

---

## 4. Remaining Limitations
1. **Multi-Node Queue Scale:** For single-monolith horizontal scale across many servers, transitioning from MongoDB-backed worker polling to Celery/Redis can be done once Redis clustering is configured in production.
2. **AI Model Inference:** The mock evaluator remains in use until the independent AI developer's model and inference service are ready for integration.
