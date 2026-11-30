# Phase 7.1.2 — Authentication Security Remediation Report

**Date:** November 18, 2026  
**Role:** Senior Backend Security Engineer, Python/FastAPI Architect, MongoDB Specialist  
**Target:** Findings R-01 through R-05 from `PHASE_7_1_1_INDEPENDENT_SECURITY_AUDIT.md`  
**Status:** **IMPLEMENTATION COMPLETE — READY FOR INDEPENDENT AUDIT**

---

## 1. Executive Summary

Phase 7.1.2 addressed and resolved all five security and operational findings (R-01 through R-05) identified in the Phase 7.1.1 Independent Security Audit. The remediation preserves the modular monolith architecture, the existing Express.js compatibility bridge, the MongoDB standalone deployment model, and zero-downtime Strangler-Fig migration guarantees.

All **33 auth interoperability tests**, **8 auth endpoint tests**, and **139 full backend test suite scenarios** execute with a 100% pass rate. Static analysis checks via Ruff passed cleanly with zero warnings or formatting deviations.

---

## 2. Findings Resolution Matrix

| Finding ID | Severity | Category | Description | Resolution Summary | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **R-01** | **HIGH** | Configuration | Production startup allowed known defaults (`mysecretkey`, `myrefreshkey`), missing secrets, and keys shorter than 32 bytes (violating RFC 7518 Section 3.2). | Added Pydantic `@model_validator(mode="after")` to `Settings`. In production, startup fails closed if secrets are missing, default, shorter than 32 bytes, or identical. Development defaults preserved. | **RESOLVED** |
| **R-02** | **MEDIUM** | Lifecycle | `refresh_sessions` lacked a TTL index on `expires_at`, causing unbounded document accumulation in MongoDB. | Added compound TTL index `refresh_sessions_expires_at_ttl` with `expireAfterSeconds=0`. Hardened `RefreshSession.is_expired()` to treat malformed or missing timestamps as expired. | **RESOLVED** |
| **R-03** | **MEDIUM** | Security | `get_current_user` allowed synthetic non-ObjectId subjects (e.g. `usr_stu_123`) to bypass MongoDB database existence and suspension checks. | Restricted synthetic subject fallback strictly to non-production environments. In production, non-ObjectId tokens and nonexistent database records are rejected with HTTP 401. | **RESOLVED** |
| **R-04** | **LOW** | Atomicity | OTP verification utilized non-atomic `find_one` followed by `delete_one`, creating a race window for concurrent verification attempts. | Implemented atomic `find_one_and_delete` in `PyMongoEmailOtpRepository.consume_valid_otp()`. Verified with concurrent verification tests where exactly one attempt succeeds. | **RESOLVED** |
| **R-05** | **LOW** | Interoperability | Express logout did not revoke `refresh_sessions`; FastAPI logout did not clear legacy `users.refreshTokenHash`. | Implemented cross-invalidation: FastAPI logout wipes `users.refreshTokenHash`; Express logout marks corresponding `refresh_sessions` as revoked. Both endpoints remain idempotent. | **RESOLVED** |

---

## 3. Files Modified and Changes

### 3.1 Backend Application Core
1. **`backend/app/core/config.py`**
   - Added `from pydantic import model_validator` and `from typing import Self`.
   - Implemented `validate_jwt_secrets(self)` model validator.
   - Enforces fail-closed validation when `ENVIRONMENT in ("production", "prod")`:
     - Rejects empty, missing, or whitespace secrets.
     - Rejects known development defaults (`mysecretkey`, `myrefreshkey`, `dev-access-secret-change-me`, `dev-refresh-secret-change-me`, etc.).
     - Enforces `len(secret.encode("utf-8")) >= 32` bytes (256 bits) for HMAC-SHA256 compliance.
     - Rejects identical access and refresh secrets.
     - Zero secret exposure: Exception messages state the policy violation without echoing secret values.

2. **`backend/app/core/dependencies.py`**
   - Updated `get_current_user()` to enforce environment-aware subject resolution:
     - In production: validates `ObjectId.is_valid(user_id)`. Rejects malformed subjects with 401 (`"Malformed token subject."`). Requires user document in MongoDB; nonexistent or inactive accounts are rejected with 401.
     - In non-production: preserves stateless fallback for non-ObjectId synthetic test fixtures (e.g., `"usr_stu_123"`).
     - Resolves trusted role and organization directly from MongoDB `user_doc`.

3. **`backend/app/infrastructure/database.py`**
   - Added TTL index creation in `DatabaseManager.init_indexes()`:
     ```python
     await self.db["refresh_sessions"].create_index(
         [("expires_at", 1)],
         expireAfterSeconds=0,
         name="refresh_sessions_expires_at_ttl",
         background=True,
     )
     ```
   - Stable, explicit index name prevents duplicate or competing indexes.

### 3.2 Identity Module
4. **`backend/app/modules/identity/domain/entities.py`**
   - Hardened `RefreshSession.is_expired()` and `EmailOtp.is_expired()`:
     ```python
     if not self.expires_at or not isinstance(self.expires_at, datetime):
         return True
     ```
   - Guards against null, missing, or malformed expiration fields by treating them immediately as expired.

5. **`backend/app/modules/identity/application/interfaces.py`**
   - Added `consume_valid_otp(self, email: str, raw_code: str, purpose: str = "register") -> EmailOtp | None` to `IEmailOtpRepository`.

6. **`backend/app/modules/identity/infrastructure/repositories.py`**
   - Added `import hashlib`.
   - Implemented `PyMongoEmailOtpRepository.consume_valid_otp()` using MongoDB's atomic `find_one_and_delete()`.
   - Matches:
     - `email`: case-insensitive normalized string.
     - `purpose` / `type`: matching purpose variants (`register` / `registration`, `reset_password` / `password_reset`, `change_email` / `email_change`).
     - `otp_hash` / `codeHash`: matches SHA-256 hex digest of the raw code.
     - `expires_at` / `expiresAt`: strictly greater than current UTC time.
     - `is_consumed`: not equal to `True`.
     - `attempts`: strictly less than 5.
   - Deleted document is returned with `is_consumed = True`.

7. **`backend/app/modules/identity/application/use_cases.py`**
   - Updated `VerifyRegisterOtpUseCase.execute()`:
     - Calls `await self.otp_repo.consume_valid_otp(email, cmd.otp)`.
     - If consumption returns `None`: checks whether an active OTP exists to increment attempts and detect `max_attempts` exhaustion, or raises expired/invalid.
   - Updated `LogoutUseCase`:
     - Accepts optional `user_repo: IUserRepository | None = None`.
     - Revokes the active session family in `refresh_sessions`.
     - Clears `users.refreshTokenHash = ""` on the user record in MongoDB, invalidating any active legacy Express sessions.

8. **`backend/app/modules/identity/presentation/router.py`**
   - Wired `user_repo=PyMongoUserRepository(db)` into `LogoutUseCase` within `POST /api/v1/auth/logout`.

### 3.3 Legacy Express Backend
9. **`server/controllers/authController.js`**
   - Updated `logout(req, res)`:
     - Existing behavior: sets `users.refreshTokenHash = ""` for `payload.sub`.
     - Added cross-invalidation bridge: executes `mongoose.connection.collection("refresh_sessions").updateMany({ user_id: String(payload.sub), is_revoked: false }, { $set: { is_revoked: true, revoked_reason: "express_logout", updated_at: new Date() } })`.
     - Preserves graceful non-blocking behavior if token is invalid or expired.

### 3.4 Test Suites
10. **`backend/tests/test_auth_interoperability.py`**
    - Added Scenarios 29 through 33:
      - `test_scenario_29_r01_production_jwt_secret_validation`: Verifies production rejection of known defaults, missing keys, short keys (<32 bytes), and identical keys; verifies acceptance of valid 32-byte keys.
      - `test_scenario_30_r02_refresh_session_expiration_and_ttl_index`: Verifies TTL index properties and application-level expiration rejection.
      - `test_scenario_31_r03_production_synthetic_subject_rejection`: Verifies production rejection of non-ObjectId, nonexistent, and inactive users; verifies active user acceptance; verifies non-production test fallback.
      - `test_scenario_32_r04_atomic_otp_consumption_concurrency`: Executes two concurrent requests against the same OTP; verifies exactly one succeeds and the OTP is purged.
      - `test_scenario_33_r05_cross_backend_logout_invalidation`: Verifies mutual invalidation across Express and FastAPI, repeated logout idempotency, and invalid token handling.

---

## 4. Actual MongoDB Field Types and Index Definitions

### 4.1 `refresh_sessions` Collection

| Field Name | BSON Type | Python Type | Description |
| :--- | :--- | :--- | :--- |
| `_id` | `ObjectId` | `str` | MongoDB primary key |
| `user_id` | `String` | `str` | Subject user identifier (24-char hex string) |
| `session_family_id` | `String` | `str` | UUID v4 family identifier |
| `current_token_hash` | `String` | `str` | SHA-256 hex digest of active refresh token |
| `previous_token_hashes` | `Array[String]` | `list[str]` | Archived token hashes for replay detection |
| `is_revoked` | `Boolean` | `bool` | Revocation status flag |
| `revoked_reason` | `String` / `Null` | `str | None` | Reason for session termination |
| `expires_at` | `Date` (UTC) | `datetime` | Expiration timestamp |
| `created_at` | `Date` (UTC) | `datetime` | Creation timestamp |
| `updated_at` | `Date` (UTC) | `datetime` | Last rotation/revocation timestamp |

**Active Indexes:**
1. `_id_`: Default unique primary key index.
2. `session_family_id_1`: Compound lookup index for family revocation.
3. `current_token_hash_1`: Lookup index for token rotation and reuse detection.
4. `refresh_sessions_expires_at_ttl`: TTL index on `expires_at` with `expireAfterSeconds: 0`.

### 4.2 `emailotps` Collection

| Field Name | BSON Type | Python Type | Description |
| :--- | :--- | :--- | :--- |
| `_id` | `ObjectId` | `str` | MongoDB primary key |
| `email` | `String` | `str` | Lowercase normalized email |
| `codeHash` / `otp_hash` | `String` | `str` | SHA-256 hex digest of 6-digit OTP code |
| `type` / `purpose` | `String` | `str` | `registration` / `register`, `password_reset` |
| `registrationData` / `metadata` | `Object` / `Null` | `dict | None` | Pending registration payload |
| `attempts` | `Int32` | `int` | Failed verification attempt counter |
| `is_consumed` | `Boolean` | `bool` | Consumption status flag |
| `expiresAt` / `expires_at` | `Date` (UTC) | `datetime` | Expiration timestamp |
| `createdAt` / `created_at` | `Date` (UTC) | `datetime` | Creation timestamp |

**Active Indexes:**
1. `_id_`: Default unique primary key index.
2. `expiresAt_1`: TTL index with `expireAfterSeconds: 0`.
3. `email_1_type_1`: Query optimization index for pending verification lookups.

---

## 5. Security & Verification Guarantees

### 5.1 R-01 Production Secret Configuration Requirements
- Minimum length: 32 bytes (256 bits) for HMAC-SHA256 (`HS256`).
- Distinct key material: `JWT_ACCESS_SECRET != JWT_REFRESH_SECRET`.
- Generation recommendation: Use a cryptographically secure pseudo-random number generator (CSPRNG):
  ```bash
  python -c "import secrets; print(secrets.token_urlsafe(32))"
  ```
- Environment injection: Secrets must be supplied via secure container environment variables (`JWT_ACCESS_SECRET` and `JWT_REFRESH_SECRET`) or orchestration secret managers (AWS Secrets Manager, GCP Secret Manager, Railway Secrets).
- No deployment key rotation is triggered automatically on restart; tokens remain valid across server reboots.

### 5.2 R-03 Subject Validation Behavior
- **Production (`ENVIRONMENT=production`):**
  1. `ObjectId.is_valid(sub)` check prevents synthetic or forged subject strings.
  2. Database lookup against `users` collection enforces actual account existence.
  3. `isActive` check prevents suspended or deactivated accounts from using active tokens.
  4. Role and organization claims are enriched from the database, preventing token claim tampering.
- **Non-Production (`ENVIRONMENT=development` / `ENVIRONMENT=test`):**
  - Allows synthetic IDs (e.g. `usr_stu_123`) when not present in MongoDB, preserving unit test isolation.

### 5.3 R-04 OTP Single-Use and Atomicity
- `find_one_and_delete` executes as an atomic server-side operation in MongoDB.
- Under high concurrency (two simultaneous requests with identical OTPs):
  - Thread A receives the matching document and deletes it atomically.
  - Thread B evaluates against the updated collection state, finds no matching document, and receives `None`.
  - Exactly one user account is created. The second request is rejected with 400 or 409.

### 5.4 R-05 Cross-Backend Logout Invalidation
- **FastAPI Logout:**
  1. Marks `refresh_sessions` document `is_revoked = True`.
  2. Sets `users.refreshTokenHash = ""` in MongoDB.
  3. Clears HTTP-only refresh cookie.
  4. Subsequent refresh against Express fails with 401 (`"Session is no longer valid."`).
  5. Subsequent refresh against FastAPI fails with 401 (`"Session is revoked or expired."`).
- **Express Logout:**
  1. Sets `users.refreshTokenHash = ""` in MongoDB.
  2. Updates `refresh_sessions` setting `is_revoked = True` for `user_id == payload.sub`.
  3. Clears HTTP-only refresh cookie.
  4. Subsequent refresh against Express fails with 401.
  5. Subsequent refresh against FastAPI fails with 401.
- Both operations are idempotent and succeed cleanly on duplicate or expired requests.

---

## 6. Test Execution & Verification Results

### 6.1 Automated Test Execution

| Suite | Scope | Target | Result | Duration |
| :--- | :--- | :--- | :--- | :--- |
| **Auth Interoperability** | `test_auth_interoperability.py` | 33 scenarios (Scenarios 01–33) | **33 passed** (100%) | 70.70s |
| **Auth Endpoints** | `test_auth_endpoints.py` | 8 endpoint lifecycle tests | **8 passed** (100%) | 21.49s |
| **Full Monolith Suite** | `backend/tests/` | 139 total backend tests | **139 passed** (100%) | 292.20s |
| **Express Backend** | `server/` | `npm test` | No tests configured (`echo`) | N/A |

### 6.2 Code Quality & Static Analysis
- **Ruff Linter:** `ruff check backend` $\rightarrow$ **All checks passed!**
- **Ruff Formatter:** `ruff format --check backend` $\rightarrow$ **150 files already formatted!**
- **Pyright Static Type Checker:** **NOT EXECUTED** (pyright CLI is not installed in the Windows Python environment).

---

## 7. Remaining Risks & Deployment Considerations

1. **Production Secret Transition & Token Invalidation:**
   - When deploying to production with new 32-byte keys, all existing access and refresh tokens signed with development defaults (`mysecretkey`) will become invalid (`InvalidSignatureError`).
   - Frontend users will be required to log in once following deployment to receive new production-signed tokens.
2. **MongoDB Standalone vs Replica Set TTL Behavior:**
   - MongoDB TTL monitor threads run once every 60 seconds by default. Because application use cases strictly enforce `session.is_expired()` independently of database deletion, expired sessions are blocked instantly even before the background TTL thread cleans up the document.
3. **Rollback Considerations:**
   - All schema changes (`refresh_sessions` TTL index, atomic `find_one_and_delete`, cross-invalidation fields) are additive and backward-compatible.
   - If rolling back backend code, existing collections require no schema migration or document cleanup.

---

## 8. Final Status

**IMPLEMENTATION COMPLETE — READY FOR INDEPENDENT AUDIT**
