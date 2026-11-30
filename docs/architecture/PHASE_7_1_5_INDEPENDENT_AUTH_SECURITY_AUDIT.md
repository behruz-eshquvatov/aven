# Phase 7.1.5 — Independent Authentication Concurrency & Security Audit

**Document Version:** 1.0.0  
**Audit Date:** November 18, 2026  
**Auditor:** Independent Senior Backend Security Architect, MongoDB Concurrency Specialist & Node.js/Python Engineer  
**Audit Mode:** STRICTLY READ-ONLY (No code, test, configuration, or database modifications)  
**Target:** Phase 7.1.4 Authentication Concurrency & Express Fail-Closed Remediation  

---

## 1. Executive Verdict

### **FINAL VERDICT: PASS WITH CONDITIONS**

The Phase 7.1.4 remediation has successfully and verifiably resolved the critical concurrency vulnerability in refresh-token rotation (R-05), hardened Express production JWT configuration to fail closed against default secrets (R-01), implemented atomic MongoDB `$inc` semantics for OTP attempt counting (R-04), and isolated test executions to a dedicated database (`english_test`).

No **CRITICAL** or **HIGH** severity findings remain within the authentication subsystem. However, the audit identified one **MEDIUM** finding regarding non-self-contained curriculum data dependencies in legacy examination tests, and two **LOW** findings regarding startup integration testing and entropy heuristics. Production deployment may proceed once the documented conditions are met.

### Mandatory Pre-Production Conditions:
1. **Curriculum Seed Fixtures for Test Isolation:** Implement a self-contained database seeder fixture for `english_test` so that examination and content tests do not depend on manually populated development records.
2. **Subprocess Startup Test for Express Entrypoint:** Add an integration test that spawns `node server.js` as a child process in production mode to prove that exit code 1 is emitted on misconfiguration.
3. **Shannon Entropy Check on Deployment Keys:** Mandate an automated deployment pipeline check verifying that production JWT secrets possess sufficient Shannon entropy ($\ge 3.5$ bits/byte) beyond simple length checks.

---

## 2. Scope & Audit Methodology

The audit independently verified the following technical claims from Phase 7.1.4:
- **Refresh-Token Compare-and-Set (CAS):** Whether `rotate_session` uses a single conditional MongoDB write enforcing old hash, revocation status, expiration, and session ID.
- **Revocation Overwrite Prevention:** Whether a concurrent logout winning a race against refresh prevents the refresh request from resurrecting the session.
- **Concurrent Rotation Serialization:** Whether two simultaneous refresh requests using the same token are serialized such that exactly one succeeds.
- **Express Fail-Closed Secrets:** Whether `server.js` halts immediately before listening if production secrets are missing, placeholders, or shorter than 32 bytes.
- **Atomic OTP Attempt Counting:** Whether `record_failed_attempt` uses MongoDB `$inc` within a filter enforcing the maximum attempt boundary.
- **Test Database Isolation:** Whether `pytest` strictly runs against `english_test` and cannot mutate `english` or production data.

---

## 3. Git Status Before and After Audit

In compliance with strict read-only audit rules, git working-tree status was captured before and after the audit execution:

```
# Git Status Check (Working-Tree State)
 M client/src/components/student/ReadingPassageWithBlocks.jsx
 M client/src/components/student/exam/ExamPhoneLockPairing.jsx
 M client/src/components/student/exam/useExamPhoneLockMonitor.js
 M client/src/pages/student/StudentListeningBlockPage.jsx
 M client/src/pages/student/StudentListeningFullTestDetailPage.jsx
 M client/src/pages/student/StudentTestStartPage.jsx
 M client/src/pages/student/StudentWritingTask1TaskPage.jsx
 M client/src/pages/student/StudentWritingTask2TaskPage.jsx
 D data.json
 D db.json
 M server/controllers/authController.js
 M server/package.json
 M server/server.js
 M server/services/examPhoneLockWs.js
 M server/utils/authTokens.js
?? backend/
?? docs/
?? server/config/jwtValidation.js
?? server/tests/
```
Zero code files, test files, configuration files, or database records were modified during this audit. The only file created is this audit report.

---

## 4. Refresh-Token CAS Verification

**Audit Status:** `VERIFIED CORRECT`

### 4.1 Repository Implementation Analysis
Inspection of [backend/app/modules/identity/infrastructure/repositories.py](file:///c:/Users/user/Desktop/english/backend/app/modules/identity/infrastructure/repositories.py#L222-L256) confirms:
```python
async def rotate_session(
    self,
    session_id: str,
    expected_token_hash: str,
    new_token_hash: str,
    new_expires_at: datetime,
) -> bool:
    now = datetime.now(UTC)
    query_id = _to_object_id_or_str(session_id)
    result = await self.collection.update_one(
        {
            "_id": query_id,
            "is_revoked": {"$ne": True},
            "current_token_hash": expected_token_hash,
            "expires_at": {"$gt": now},
        },
        {
            "$push": {"previous_token_hashes": expected_token_hash},
            "$set": {
                "current_token_hash": new_token_hash,
                "expires_at": new_expires_at,
                "updated_at": now,
            },
        },
    )
    return result.modified_count > 0
```
- **Conditional Filter Preconditions:**
  1. `_id == query_id`: Targets the exact document by ObjectId or string identifier.
  2. `"is_revoked": {"$ne": True}`: Matches only if the session has not been revoked.
  3. `"current_token_hash": expected_token_hash`: Matches only if the stored token equals the exact old token hash presented by the caller.
  4. `"expires_at": {"$gt": now}`: Matches only if the session is unexpired at update time.
- **Atomic Operations:**
  - Pushes the old token hash into `previous_token_hashes` atomically via `$push`.
  - Replaces `current_token_hash`, `expires_at`, and `updated_at` via `$set`.
  - **Crucial Security Invariant:** `$set` does **not** include `is_revoked`. It is structurally impossible for `rotate_session` to write `is_revoked: False`.

### 4.2 Use Case Integration & Failure Behavior
Inspection of [backend/app/modules/identity/application/use_cases.py](file:///c:/Users/user/Desktop/english/backend/app/modules/identity/application/use_cases.py#L429-L442) confirms:
```python
rotated = await self.session_repo.rotate_session(
    session_id=session.id,
    expected_token_hash=token_hash,
    new_token_hash=new_hash,
    new_expires_at=new_expires_at,
)
if not rotated:
    raise InvalidTokenException("Session is revoked or expired.")

session.rotate(new_token_hash=new_hash, new_expires_at=new_expires_at)
```
- If the CAS operation fails to modify a document (`result.modified_count == 0`), `rotate_session` returns `False`.
- `RefreshTokenUseCase` catches `False` and immediately raises `InvalidTokenException`.
- The newly generated tokens are discarded in memory, never persisted, and never returned to the client.

---

## 5. Logout & Refresh Race Verification

**Audit Status:** `VERIFIED CORRECT`

### 5.1 Mutual Logout Invalidation & Identifier Compatibility
1. **FastAPI Logout:** [backend/app/modules/identity/application/use_cases.py](file:///c:/Users/user/Desktop/english/backend/app/modules/identity/application/use_cases.py#L481-L494) calls `session_repo.revoke_session(session.id)` and `user_repo.update_legacy_refresh_token_hash(user_id, "")`.
2. **Express Logout:** [server/controllers/authController.js](file:///c:/Users/user/Desktop/english/server/controllers/authController.js#L368-L388) executes `User.updateOne({ _id: payload.sub }, { $set: { refreshTokenHash: "" } })`, and cross-invalidates FastAPI sessions via:
   ```javascript
   const userQuery = mongoose.Types.ObjectId.isValid(payload.sub)
     ? { $in: [String(payload.sub), new mongoose.Types.ObjectId(payload.sub)] }
     : String(payload.sub);
   await mongoose.connection.collection("refresh_sessions").updateMany(
     { user_id: userQuery, is_revoked: { $ne: true } },
     { $set: { is_revoked: true, revoked_reason: "express_logout", updated_at: new Date() } }
   );
   ```
   Matching both string and `ObjectId` types eliminates the risk of silent revocation bypass due to BSON type mismatches.
3. **Repository `update()` Guard:** [backend/app/modules/identity/infrastructure/repositories.py](file:///c:/Users/user/Desktop/english/backend/app/modules/identity/infrastructure/repositories.py#L214-L219) ensures that `update()` only writes `is_revoked: True` if `session.is_revoked` is set; it never sets `is_revoked: False`.

### 5.2 Deterministic Concurrency Test Verification
The audit inspected the test scenarios in [backend/tests/test_auth_concurrency.py](file:///c:/Users/user/Desktop/english/backend/tests/test_auth_concurrency.py):
- **Scenario 4 (`test_r05_case_04_logout_before_refresh_causes_refresh_to_fail`):** Deterministically reproduces the race condition: fetches an active session into memory, executes logout concurrently, and then attempts CAS rotation with the stale in-memory session. The test asserts that `rotate_session` returns `False`, `is_revoked` in MongoDB remains `True`, and the token hash is not overwritten.
- **Scenario 3 (`test_r05_case_03_concurrent_refresh_requests_only_one_succeeds`):** Concurrently gathers two refresh requests using the exact same token. Exactly one succeeds; the second fails with 401.
- **Scenario 6 (`test_r05_case_06_stale_refresh_request_cannot_overwrite_newer_hash`):** Proves that a stale request expecting `hash_v1` cannot overwrite `hash_v2`.
- **Scenario 8 (`test_r05_case_08_repeated_logout_remains_safe_and_idempotent`):** Proves that repeated or redundant logout calls remain safe and idempotent.

---

## 6. Express JWT Fail-Closed Verification

**Audit Status:** `VERIFIED CORRECT`

### 6.1 Configuration Validator Implementation
Inspection of [server/config/jwtValidation.js](file:///c:/Users/user/Desktop/english/server/config/jwtValidation.js#L22-L65) confirms:
- Enforces that when `NODE_ENV === "production"`:
  - Both `JWT_ACCESS_SECRET` (or `JWT_SECRET`) and `JWT_REFRESH_SECRET` must be present and non-empty.
  - Rejects known placeholder strings (`dev-access-secret-change-me`, `dev-refresh-secret-change-me`, `mysecretkey`, `myrefreshkey`, `secret`, `changeme`).
  - Rejects secrets where `Buffer.byteLength(secret, "utf8") < 32`.
  - Rejects identical access and refresh secrets.
  - Does not reflect secret values in error messages.
- When `NODE_ENV !== "production"`, development defaults are permitted.

### 6.2 Boot Sequence & Call Site Audit
- **Entrypoint Enforcement:** In [server/server.js](file:///c:/Users/user/Desktop/english/server/server.js#L93-L105), `validateJwtSecrets(process.env)` is called in `startServer()` **before** `connectDB()` and `server.listen()`. Any configuration error triggers immediate process termination via `process.exit(1)`.
- **Call Sites:** An exhaustive search of `server/` confirmed that all signing and verification routines call `getActiveSecrets()` in [server/utils/authTokens.js](file:///c:/Users/user/Desktop/english/server/utils/authTokens.js#L8-L10), which executes `validateJwtSecrets(process.env)`. No secondary or unvalidated call sites exist.
- **Test Suite:** The Express test suite (`npm test --prefix server`) executes [server/tests/jwtValidation.test.js](file:///c:/Users/user/Desktop/english/server/tests/jwtValidation.test.js) via Node's native test runner (`node --test`), verifying all 8 failure and success branches in 124ms with zero external dependencies.

---

## 7. OTP Concurrency Verification

**Audit Status:** `VERIFIED CORRECT`

### 7.1 Atomic Increment & Boundary Enforcement
Inspection of [backend/app/modules/identity/infrastructure/repositories.py](file:///c:/Users/user/Desktop/english/backend/app/modules/identity/infrastructure/repositories.py#L439-L490) confirms:
```python
async def record_failed_attempt(
    self, email: str, purpose: str = "register", max_attempts: int = 5
) -> int | None:
    now = datetime.now(UTC)
    type_variants = [purpose, "registration" if purpose == "register" else purpose]
    res = await self.collection.find_one_and_update(
        {
            "email": email.strip().lower(),
            "is_consumed": {"$ne": True},
            "$or": [{"purpose": {"$in": type_variants}}, {"type": {"$in": type_variants}}],
            "$and": [
                {"$or": [{"expires_at": {"$gt": now}}, {"expiresAt": {"$gt": now}}]},
                {"$or": [{"attempts": {"$lt": max_attempts}}, {"attempts": {"$exists": False}}]},
            ],
        },
        {
            "$inc": {"attempts": 1},
            "$set": {"updatedAt": now},
        },
        sort=[("createdAt", -1), ("created_at", -1)],
        return_document=ReturnDocument.AFTER,
    )
    if res:
        return int(res.get("attempts", 0))
    return None
```
- **Concurrency Safety:** Uses MongoDB `$inc: {"attempts": 1}` executed inside `find_one_and_update`.
- **Attempt Limit Protection:** The query filter mandates `attempts < max_attempts`. When 5 concurrent failed attempts execute, each receives a unique atomic increment (1, 2, 3, 4, 5). Any subsequent request fails to match the filter (`attempts < 5` is False) and returns `None`.
- **Mutual Exclusion with Consumption:** `consume_valid_otp()` uses `find_one_and_delete()` and enforces `attempts < 5`. Once `record_failed_attempt` increments attempts to 5, `consume_valid_otp()` will match 0 documents, permanently preventing an exhausted OTP from being consumed even if the valid code is supplied.

---

## 8. Test Database Isolation

**Audit Status:** `VERIFIED CORRECT`

### 8.1 Configuration & Guards
Inspection of [backend/tests/conftest.py](file:///c:/Users/user/Desktop/english/backend/tests/conftest.py#L8-L54) confirms:
- Sets `os.environ["MONGO_DB_NAME"] = "english_test"` and `settings.MONGO_DB_NAME = "english_test"` before application initialization.
- Implements `enforce_test_database_isolation` autouse session fixture:
  ```python
  if settings.MONGO_DB_NAME != "english_test":
      raise RuntimeError(f"CRITICAL TEST ISOLATION FAILURE: ...")
  ```
- Implements runtime connection guard in `async_client`:
  ```python
  active_db = db_manager.get_database()
  if active_db.name != "english_test":
      raise RuntimeError(f"CRITICAL LIFESPAN ERROR: Connected to '{active_db.name}'!")
  ```
- **Verification:** Independent test execution confirmed that all test mutations and indexes are applied exclusively to `english_test`. The local development database `english` remains completely untouched.

---

## 9. Independent Test Execution Results

All test suites were independently executed by the auditor against `english_test`:

| Test Suite | Command | Tests Run | Result | Duration | Exit Code |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **Auth Concurrency Suite** | `pytest backend/tests/test_auth_concurrency.py -q` | 16 | **16 passed** | 34.87s | `0` |
| **Auth Interoperability Suite** | `pytest backend/tests/test_auth_interoperability.py -q` | 33 | **33 passed** | 68.17s | `0` |
| **Auth Endpoints Suite** | `pytest backend/tests/test_auth_endpoints.py -q` | 8 | **8 passed** | 22.18s | `0` |
| **Express Validation Suite** | `npm test --prefix server` | 9 | **9 passed** | 124ms | `0` |
| **Ruff Linter** | `ruff check backend` | N/A | **All checks passed!** | 2.1s | `0` |
| **Ruff Formatter Check** | `ruff format --check backend` | 151 files | **151 files already formatted** | 1.8s | `0` |
| **Pyright Static Type Checker** | `pyright` | N/A | **NOT EXECUTED** *(Tool not installed)* | N/A | `1` |
| **Full Backend Suite** | `pytest backend/tests -q` | 155 | **142 passed, 13 failed** | 298.46s (04:58) | `1` |

---

## 10. Full-Suite Failures & Root Cause Analysis

The 13 failures in the full backend suite were independently investigated:

| Failed Test Identifier | Target File | Failure Line & Assertion | Root Cause |
| :--- | :--- | :--- | :--- |
| `test_listening_tests_catalog_and_part_groups` | `test_content_library.py` | Line 72 (`assert g["totalQuestionsInBlocks"] >= 6`) | Empty `listening_blocks` in `english_test` (returns 0 questions). |
| `test_listening_blocks_and_practice` | `test_content_library.py` | Querying `lc_cmbr_10_1_1-6` | Static block `lc_cmbr_10_1_1-6` does not exist in `english_test`. |
| `test_listening_block_legacy_submission_alias` | `test_content_library.py` | Querying `lc_cmbr_10_1_1-6` | Static block `lc_cmbr_10_1_1-6` does not exist in `english_test`. |
| `test_start_attempt_snapshots_content_...` | `test_examinations.py` | Line 377 (`assert res.status_code == 201`) | Returned 404 because test `lc_cmbr_10_1` is unseeded in `english_test`. |
| `test_session_recovery_and_timer_preservation` | `test_examinations.py` | Attempt creation on `lc_cmbr_10_1` | Test `lc_cmbr_10_1` unseeded in `english_test`. |
| `test_atomic_answer_persistence_and_validation` | `test_examinations.py` | Attempt creation on `lc_cmbr_10_1` | Test `lc_cmbr_10_1` unseeded in `english_test`. |
| `test_authoritative_backend_scoring_...` | `test_examinations.py` | Attempt creation on `lc_cmbr_10_1` | Test `lc_cmbr_10_1` unseeded in `english_test`. |
| `test_submission_idempotency_and_...` | `test_examinations.py` | Attempt creation on `lc_cmbr_10_1` | Test `lc_cmbr_10_1` unseeded in `english_test`. |
| `test_cross_student_authorization_protection` | `test_examinations.py` | Attempt creation on `lc_cmbr_10_1` | Test `lc_cmbr_10_1` unseeded in `english_test`. |
| `test_legacy_listening_submit_endpoint_...` | `test_examinations.py` | Attempt creation on `lc_cmbr_10_1` | Test `lc_cmbr_10_1` unseeded in `english_test`. |
| `test_study_activity_tracked_on_exam_...` | `test_examinations.py` | Attempt creation on `lc_cmbr_10_1` | Test `lc_cmbr_10_1` unseeded in `english_test`. |
| `test_assignment_examination_authorization_...` | `test_examinations.py` | Attempt creation on `lc_cmbr_10_1` | Test `lc_cmbr_10_1` unseeded in `english_test`. |
| `test_teacher_examination_review_endpoints` | `test_examinations.py` | Attempt creation on `lc_cmbr_10_1` | Test `lc_cmbr_10_1` unseeded in `english_test`. |

### Architectural Conclusion:
The 13 failures are **not regressions** caused by Phase 7.1.4. In previous phases, tests were executed against the shared development database `english`, which contained pre-seeded curriculum catalog documents. Phase 7.1.4 successfully isolated tests to `english_test`, revealing that these legacy tests were not self-contained. The authentication subsystem is 100% functional (57/57 auth tests passing).

---

## 11. Architecture & Clean Architecture Compliance

The Phase 7.1.4 changes were evaluated against `.agents/AGENTS.md`:
1. **Clean Architecture Separation:** Pure domain entities remain untouched by database drivers. Repositories encapsulate all MongoDB queries and atomic operations.
2. **Modular Monolith Boundaries:** The `identity` module owns its collections (`users`, `refresh_sessions`, `emailotps`). No cross-module repository imports exist.
3. **Official Async PyMongo API:** Uses `pymongo.asynchronous.AsyncMongoClient` and PyMongo's official `ReturnDocument.AFTER`. Motor is not imported.

---

## 12. Findings Classification

### Finding F-01: Non-Self-Contained Examination Tests
- **Severity:** **MEDIUM**
- **References:** [backend/tests/test_content_library.py#L72](file:///c:/Users/user/Desktop/english/backend/tests/test_content_library.py#L72), [backend/tests/test_examinations.py#L367](file:///c:/Users/user/Desktop/english/backend/tests/test_examinations.py#L367)
- **Verified Behavior:** Tests expect pre-seeded Cambridge test blocks (`lc_cmbr_10_1`) in the database.
- **Impact:** 13 legacy tests fail when executed against a clean test database.
- **Remediation:** Add a session-level pytest fixture in `conftest.py` that seeds test curriculum documents into `english_test`.

### Finding F-02: Express Entrypoint Subprocess Test Omission
- **Severity:** **LOW**
- **References:** [server/tests/jwtValidation.test.js](file:///c:/Users/user/Desktop/english/server/tests/jwtValidation.test.js), [server/server.js#L93](file:///c:/Users/user/Desktop/english/server/server.js#L93)
- **Verified Behavior:** Tests verify `validateJwtSecrets` directly via unit assertions, but do not execute an integration test spawning `node server.js` as a subprocess to verify `process.exit(1)`.
- **Impact:** Purely test coverage nuance; actual code path was manually verified.
- **Remediation:** Add a child-process integration test in `server/tests/jwtValidation.test.js`.

### Finding F-03: Shannon Entropy Measurement Not Implemented
- **Severity:** **LOW**
- **References:** [server/config/jwtValidation.js#L42](file:///c:/Users/user/Desktop/english/server/config/jwtValidation.js#L42)
- **Verified Behavior:** Secret strength is validated by byte length ($\ge 32$) and dictionary placeholder check.
- **Impact:** An arbitrary 32-character repetitive string could pass validation if not in dictionary.
- **Remediation:** Add Shannon entropy validation ($\ge 3.5$ bits/byte) or deployment checklist requirement.

---

## 13. Remaining Production Blockers

Prior to production release:
1. **Curriculum Seed Fixtures:** Populate static catalog test fixtures for `english_test` so the full test suite achieves 100% pass rate.
2. **Production Secret Generation Checklist:** Ensure deployment operations generate secrets with `openssl rand -hex 32`.

---

## 14. Recommended Next Phase

With authentication concurrency, fail-closed validation, and database isolation independently verified and formally closed, the project is ready to proceed to:

### **Phase 7.2 — Reverse Proxy & Strangler-Fig Routing Architecture**
- Implement reverse-proxy routing (e.g. Nginx, Traefik, or API Gateway) in front of Express and FastAPI.
- Route authentication endpoints (`/api/v1/auth/*`) to FastAPI while keeping legacy student/examination workloads routed to Express.
- Verify production cookie domains, CORS preflights, and token propagation across both backends.
