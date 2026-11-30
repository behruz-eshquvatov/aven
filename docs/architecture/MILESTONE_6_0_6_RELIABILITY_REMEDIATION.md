# Milestone 6.0.6 — Result Fencing, Lease Heartbeats & Recovery Hardening

**Milestone:** Phase 6.0.6  
**Date:** November 2026  
**Status:** **COMPLETED & VERIFIED**  
**Role:** Principal Backend Architect, MongoDB Concurrency Specialist, Distributed Systems Engineer, Python AsyncIO Engineer  

---

## 1. Executive Summary

Phase 6.0.6 resolved the operational and distributed edge cases identified during the independent Phase 6.0.5 audit:
1. **F-10 (Authoritative Result Fencing & Lease Guarding):**
   - In `ProcessEvaluationJobUseCase`, the evaluation job is authoritatively marked `COMPLETED` with its `evaluation_result_id` using atomic lease fencing (`update_with_fencing`) *before* the result projection is written.
   - If another worker reclaimed the job or the lease expired, the completion update fails, raising `EvaluationJobLeaseLostException` and preventing result projection.
   - In `WritingEvaluationResultRepository`, a monotonic lease-version guard (`result.lease_version >= existing.lease_version`) prevents an older lease version from overwriting a newer result.
   - In `GetWritingAnalysisUseCase`, results are only presented as authoritative if the parent evaluation job has reached `COMPLETED` status.
2. **F-11 (AsyncIO Lease Heartbeat & Evaluator Timeout):**
   - An asynchronous heartbeat task runs concurrently while `provider.evaluate()` executes.
   - The heartbeat periodically calls `job_repo.renew_lease` using the configured `WRITING_EVALUATION_HEARTBEAT_INTERVAL_SECONDS` (default: 15s) to extend the lease by `WRITING_JOB_LOCK_TIMEOUT_SECONDS` (default: 300s).
   - If lease renewal fails (e.g. lease superseded), a `heartbeat_lost` flag is raised, terminating the worker's processing and preventing result publication.
   - A configurable timeout (`WRITING_EVALUATION_PROVIDER_TIMEOUT_SECONDS`, default: 120s) guarantees that stalled AI provider calls terminate cleanly without hanging workers, marking the job `FAILED` with `EvaluationJobTimeoutException`.
3. **Orphaned Submission Reconciliation:**
   - Implemented `ReconcileOrphanedSubmissionsUseCase` and `IWritingSubmissionRepository.list_unlinked_submissions`.
   - Uses an aggregation pipeline with `$lookup` against `writing_evaluation_jobs` to safely identify submissions older than `WRITING_ORPHANED_SUBMISSION_RECONCILIATION_AGE_SECONDS` (default: 300s) that lack evaluation jobs.
   - Creates replacement `PENDING` jobs using derived reconciliation idempotency keys (`recon:{student_id}:{task_ref_id}:{attempt_number}:{sub_id}`) and dispatches them for processing.
   - Integrated into the background polling worker loop (`WritingEvaluationWorkerService`) every ~60 seconds.

---

## 2. Concurrency & Reliability Architecture

### 2.1 Result Authority & Publication Semantics (F-10)
- **Problem Solved:** Previously, a stale worker could write to `writing_evaluation_results` before failing its subsequent job status update.
- **Architectural Solution:**
  1. The `writing_evaluation_jobs` document is the single source of truth for evaluation completion.
  2. Workers must atomically commit `COMPLETED` status and link the generated `result_id` using `update_with_fencing` matching on `{"_id": job.id, "lease_token": expected_lease_token}`.
  3. Stale workers whose lease token has changed receive `matched_count == 0` and are rejected with `EvaluationJobLeaseLostException`.
  4. Only after the authoritative job record is fenced and saved is the projection written to `writing_evaluation_results`.
  5. The API read use case (`GetWritingAnalysisUseCase`) checks `job.status == COMPLETED` before exposing the result payload.

### 2.2 Lease Heartbeat & Timeout Handling (F-11)
- **Heartbeat Coordination:**
  - An `asyncio.Event` (`heartbeat_stop`) controls heartbeat lifecycle.
  - An `asyncio.Event` (`heartbeat_lost`) signals lease loss.
  - The heartbeat task is guaranteed to be cancelled/awaited inside the `finally` block of `ProcessEvaluationJobUseCase.execute`.
  - Stalled provider calls raise `TimeoutError` via `asyncio.wait_for()`, triggering clean task cleanup, job failure transition, and `EvaluationJobTimeoutException`.

### 2.3 Orphaned Submission Recovery
- **Reconciliation Invariants:**
  - Submissions younger than 300s are never touched (allowing legitimate in-flight submissions to complete normally).
  - Uses derived deterministic keys (`recon:...`) to prevent duplicate job insertion if multiple worker processes reconcile simultaneously.
  - Safe, idempotent, and non-destructive: never deletes student submissions.

---

## 3. Verification & Test Evidence

### Automated Pytest Execution
- **Writing Evaluation Suite:** `pytest backend/tests/test_writing_evaluation.py`
  - **38 passed**, 2 deprecation warnings in 63.32s (increased from 34 tests).
  - Tests covering F-10, F-11, and reconciliation:
    - `test_f10_stale_worker_cannot_publish_authoritative_result`
    - `test_f11_asyncio_heartbeat_renews_lease_during_long_evaluation`
    - `test_f11_provider_timeout_terminates_evaluation`
    - `test_orphaned_submission_reconciliation`
- **Full Platform Regression Suite:** `pytest backend/tests`
  - **92 passed**, 7 deprecation warnings in 179.11s (0:02:59). Zero regressions across all modules.

### Static Analysis & Types
- `ruff check backend`: Clean, 0 errors.
- `ruff format --check backend`: 149 files clean.
- `pyright -p backend backend/app/modules/writing`: **0 errors, 0 warnings, 0 informations**.
- Lifespan startup and clean shutdown verified.

---

## 4. Remaining Limitations & Distributed Scaling Notes
1. **At-Least-Once Execution:** The system guarantees at-least-once execution with idempotent result publication. It does not provide exactly-once processing (a worker crash during inference will result in a subsequent retry).
2. **Distributed Queue Offloading:** The MongoDB worker polling model is lightweight and production-safe for single-node or low-concurrency multi-worker monolith deployments. For horizontal multi-node clusters with heavy load, migrating queue management to Celery/Redis remains an optional future enhancement.
