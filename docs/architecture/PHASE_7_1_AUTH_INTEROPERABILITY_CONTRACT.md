# Phase 7.1 — Authentication & Token Interoperability Contract
**Discovery, Architectural Contract & Compatibility Specifications**

- **Project:** IELTS Educational Modular Monolith
- **Date:** November 18, 2026
- **Status:** **APPROVED ARCHITECTURAL CONTRACT**
- **Target Systems:** Legacy Express.js Backend (`server/`) and Target FastAPI Backend (`backend/`)
- **Author:** Principal Backend Architect, Distributed Systems & Application Security Specialist

---

## 1. Current-State Authentication Inventory (Stage A)

An independent, exhaustive code and data inspection was performed across both backend implementations (`server/` and `backend/`) and the active client application (`client/`).

### 1.1 Access Token Inventory

| Dimension | Legacy Express Backend (`server/`) | New FastAPI Backend (`backend/`) | Interoperability Assessment |
|---|---|---|---|
| **Issuance Point** | `server/utils/authTokens.js:20` (`signAccessToken`) | `backend/app/core/security.py:54` (`create_access_token`) | Both generate HS256 signed JSON Web Tokens. |
| **Signing Algorithm** | `HS256` | `HS256` (`settings.JWT_ALGORITHM`) | Identical cryptographic algorithm. |
| **Signing Secret** | `process.env.JWT_ACCESS_SECRET` (`"mysecretkey"` in `server/.env`) | `settings.JWT_ACCESS_SECRET` (default `"ielts_dev_jwt_access_secret_key_..."`) | **MISMATCH:** FastAPI must read `server/.env` or shared environment variables to use identical key material. |
| **Token Type Claim** | **ABSENT** (`type` claim is not emitted in payload) | **REQUIRED** (`type: "access"`) | **CRITICAL INCOMPATIBILITY:** FastAPI `decode_access_token` rejects legacy tokens with `"Invalid token type."` |
| **Claims Emitted** | `sub` (str `_id`), `role`, `email`, `rmb` (bool), `iat`, `exp` | `jti` (uuid hex), `sub`, `email`, `role`, `org_id`, `rmb`, `iat`, `exp`, `type: "access"` | FastAPI adds `jti`, `org_id`, `type`. Express lacks `type` and `org_id`. |
| **User Identity Format** | `sub: String(user._id)` (24-char hex string) | `sub: user_id` (string representation) | Compatible: both represent user identifier as string. |
| **Role Claim** | `role: user.role` (`"student"`, `"teacher"`) | `role: user.role` (`"student"`, `"teacher"`, `"platform_admin"`) | Compatible string representation. |
| **Organization Claim** | **ABSENT** in JWT payload | `org_id: organization_id or ""` | Express queries user document per request; FastAPI expects `org_id` in token. |
| **Expiration Time** | `15m` (`process.env.JWT_ACCESS_EXPIRES_IN`) | `15` minutes (`settings.JWT_ACCESS_EXPIRES_MINUTES`) | Identical TTL. |
| **Issuer / Audience** | None set, none validated | None set, none validated | Compatible. |
| **Verification Logic** | `jwt.verify(token, ACCESS_TOKEN_SECRET)` followed by `User.findById(payload.sub).lean()` | `jwt.decode(token, secret, algorithms=["HS256"])`, checks `type == "access"` | Express verifies user in DB; FastAPI verifies claims statelessly. |
| **Disabled User Handling** | Express checks `if (!user || !user.isActive)` in middleware | FastAPI `get_current_user` previously trusted token claims statelessly | **GAP:** Disabled users must be rejected in FastAPI to match Express guarantees. |

### 1.2 Refresh Token & Session Inventory

| Dimension | Legacy Express Backend (`server/`) | New FastAPI Backend (`backend/`) | Interoperability Assessment |
|---|---|---|---|
| **Issuance Point** | `server/utils/authTokens.js:26` (`signRefreshToken`) | `backend/app/core/security.py:80` (`create_refresh_token`) | Both sign HS256 JWTs. |
| **Signing Secret** | `JWT_REFRESH_SECRET` (`"myrefreshkey"` in `server/.env`) | `settings.JWT_REFRESH_SECRET` (`"ielts_dev_jwt_refresh_..."`) | **MISMATCH:** Requires identical shared secret. |
| **Token Payload** | `sub`, `role`, `email`, `rmb`, `iat`, `exp` | `jti`, `sub`, `email`, `role`, `rmb`, `iat`, `exp`, `type: "refresh"` | Express lacks `type: "refresh"`. |
| **Storage Mechanism** | Single bcrypt hash stored directly on user: `users.refreshTokenHash` | Multi-session rotated records in collection `refresh_sessions` | **FUNDAMENTAL DIVERGENCE:** Incompatible storage engines. |
| **Hashing Algorithm** | `bcrypt.hash(refreshToken, 10)` | `hashlib.sha256(token.encode()).hexdigest()` | Express uses bcrypt; FastAPI uses SHA-256. |
| **Replay Detection** | **NONE:** Overwrites `refreshTokenHash` on every refresh; no replay audit | **ACTIVE:** Maintains `previous_token_hashes` history; revokes entire family on reuse | FastAPI provides hardened rotation security. |
| **Concurrent Sessions** | **UNSUPPORTED:** Logging in from a second device overwrites the previous refresh token | **SUPPORTED:** Each login allocates a distinct `session_family_id` | Express clobbers concurrent sessions. |
| **Delivery Mechanism** | Cookie `refreshToken`, `httpOnly: true`, `path: "/api/v1/auth"`, `sameSite: "lax"` | Cookie `refreshToken`, `httpOnly: true`, `path: "/api/v1/auth"`, `sameSite: "lax"` | **IDENTICAL COOKIE SPECIFICATION:** Matches frontend expectation. |
| **Cross-Backend Refresh** | Express cannot read `refresh_sessions` | FastAPI cannot verify `users.refreshTokenHash` without bridge | **CANNOT CURRENTLY REFRESH EACH OTHER.** |

### 1.3 Email OTP Inventory

| Dimension | Legacy Express Backend (`server/`) | New FastAPI Backend (`backend/`) | Interoperability Assessment |
|---|---|---|---|
| **Collection Name** | `emailotps` (Mongoose default for `"EmailOtp"`) | `email_otps` (`PyMongoEmailOtpRepository`) | **COLLECTION MISMATCH:** Two distinct collections. |
| **Hash Field** | `codeHash` (SHA-256 hex digest) | `otp_hash` (SHA-256 hex digest) | Same algorithm, different field name. |
| **Type / Purpose Field** | `type: "registration"` or `"email_change"` | `purpose: "register"` | Divergent field names and enum values. |
| **Payload Storage** | `registrationData` (stores bcrypt `passwordHash`) | `metadata` (stores raw `password` string) | Divergent structure; Express pre-hashes password. |
| **Expiration Field** | `expiresAt` (Date) with TTL index `{ expires: 0 }` | `expires_at` (datetime) | Express uses camelCase; FastAPI uses snake_case. |
| **Attempt Limits** | `attempts` (Number, max 5); deletes on $\ge 5$ | `attempts` (int, default max 5) | Identical threshold (5 attempts). |
| **Consumption** | Physical deletion (`deleteOne({ _id })`) | Logical update (`is_consumed = True`) | Express deletes; FastAPI updates flag. |

### 1.4 User Data & Persistence Inventory

| Field / Attribute | Legacy Express (`users`) | New FastAPI (`users`) | Compatibility |
|---|---|---|---|
| `_id` | BSON `ObjectId` | BSON `ObjectId` or string | FastAPI `_to_object_id_or_str` supports both. |
| `email` | String, lowercase, trim, unique | String, lowercase, trim, unique | 100% compatible. |
| `password` | Bcrypt hash (`$2b$12$...`) | Argon2id (`$argon2id$...`) with Bcrypt verify & auto-upgrade | 100% compatible; transparent upgrade in place. |
| `fullName` | `fullName: String` | Reads `fullName` / `full_name`; writes `fullName` | 100% compatible. |
| `role` | `"student"`, `"teacher"` | `"student"`, `"teacher"`, `"platform_admin"` | 100% compatible. |
| `organizationId` | BSON `ObjectId` (ref: `"Organization"`) | `_to_object_id_or_str` | 100% compatible. |
| `isActive` | `isActive: Boolean` (default true) | Reads `isActive` / `is_active`; writes `isActive` | 100% compatible. |
| `refreshTokenHash` | `refreshTokenHash: String` (bcrypt) | Ignored (uses `refresh_sessions`) | Divergent. |
| `studentprofiles` | Synchronized on registration (`studentId: email`) | Synchronized on registration (`studentId: email`) | 100% compatible. |

---

## 2. Express versus FastAPI Compatibility Matrix

| Scenario | Current State | Target Phase 7.1 State | Risk & Mitigation |
|---|---|---|---|
| **Express token sent to FastAPI** | **FAILS:** Missing `type: "access"`, secret mismatch | **SUCCEEDS:** Isolated legacy compatibility policy accepts valid Express access tokens | Legacy tokens accepted only with valid signature, expiration, and identity claims. |
| **FastAPI token sent to Express** | **SUCCEEDS** if secrets match; Express ignores extra claims | **SUCCEEDS:** Shared secret allows Express to verify FastAPI access tokens | Zero frontend friction. |
| **Client refresh on Express** | **SUCCEEDS** for Express sessions | **SUCCEEDS:** Express remains authoritative refresh provider during migration | Existing sessions remain 100% stable. |
| **Client refresh on FastAPI** | **FAILS** for Express sessions | **BRIDGED:** FastAPI can verify legacy `users.refreshTokenHash` or redirect | Express designated primary refresh authority. |
| **Registration OTP cross-verification** | **FAILS:** Split collections (`emailotps` vs `email_otps`) | **SUCCEEDS:** Both backends unify on `emailotps` with dual-field compatibility | Existing unexpired OTPs remain valid. |
| **User suspension enforcement** | Express blocks immediately; FastAPI only on `/me` | **UNIFIED:** FastAPI `get_current_user` verifies `isActive` in DB | Suspended users blocked instantly across all endpoints. |

---

## 3. Access-Token Interoperability Contract (Stage B)

### 3.1 Accepted Signing Algorithms & Keys
- **Algorithm:** `HS256` exclusively. Any other algorithm (`none`, `RS256`, `HS384`, `HS512`) is strictly rejected.
- **Key Material:** Both backends must use identical key material for `JWT_ACCESS_SECRET`.
  - In development: `server/.env` contains `JWT_ACCESS_SECRET=mysecretkey`.
  - FastAPI's configuration search path is updated to search `(".env", "server/.env", "../server/.env")` so the active local development secret is uniformly consumed.
  - In production: Environment variable `JWT_ACCESS_SECRET` overrides all `.env` files.

### 3.2 Dual-Mode Token Decoder Specification

FastAPI's access token validation in `backend/app/core/security.py` (`decode_access_token`) must adhere strictly to the following specification:

```mermaid
flowchart TD
    A["Incoming Bearer Token"] --> B["jwt.decode(token, JWT_ACCESS_SECRET, algorithms=['HS256'])"]
    B -- "Invalid Signature / Expired / Malformed" --> C["Raise AuthenticationException (401)"]
    B -- "Signature & Expiration Valid" --> D{"payload.get('type')"}
    D -- "type == 'access'" --> E["Validate Modern Claims (sub, email, role)"]
    E --> F["Return Payload (Standard Access Token)"]
    D -- "type is None" --> G{"AUTH_ALLOW_LEGACY_TOKENS is True?"}
    G -- "False" --> H["Raise AuthenticationException: Legacy tokens retired"]
    G -- "True" --> I["Validate Legacy Claims: sub != '', email valid, role in allowed roles"]
    I -- "Valid Identity Claims" --> J["Normalize Payload: type='access', is_legacy=True"]
    J --> F
    I -- "Invalid Identity Claims" --> C
    D -- "type == 'refresh' or other" --> K["Raise AuthenticationException: Invalid token type"]
```

### 3.3 Security Invariants of the Access-Token Contract
1. **Refresh Token Isolation:**
   - Because `JWT_ACCESS_SECRET` and `JWT_REFRESH_SECRET` are distinct, any refresh token (legacy Express or modern FastAPI) presented to `decode_access_token` fails signature verification with `jwt.InvalidSignatureError`.
   - Any token containing `type: "refresh"` is rejected regardless of key.
2. **Identity Integrity:**
   - `sub` must be a non-empty string representing a valid user ID.
   - `email` must be a valid email string.
   - `role` must be one of `["student", "teacher", "platform_admin"]`.
3. **Legacy Token Retirement Condition:**
   - Feature flag `AUTH_ALLOW_LEGACY_TOKENS: bool = True` governs legacy token acceptance.
   - Once all clients have transitioned to FastAPI login/refresh, `AUTH_ALLOW_LEGACY_TOKENS` can be toggled to `False` without code changes, permanently closing the legacy access token path.

### 3.4 Active User & Tenant Context Verification
In `backend/app/core/dependencies.py` (`get_current_user`):
- To satisfy security rule "Deleted or disabled user rejected according to the agreed policy", `get_current_user` resolves the user from MongoDB:
  - If user is not found: raises `AuthenticationException("User not found or deleted.")`.
  - If `isActive is False`: raises `AuthenticationException("User account is disabled.")`.
  - If `org_id` was not in the JWT (as in legacy Express tokens), it is populated from `user_doc.get("organizationId")`.
  - This guarantees consistent object-level authorization across both modern and legacy sessions.

---

## 4. Refresh-Session Ownership Contract

### 4.1 Authoritative Strategy: Express-Primary Refresh Ownership
During the Strangler-Fig migration:
1. **Authoritative Endpoint:**
   - `POST /api/v1/auth/refresh` on the Express backend remains the primary authoritative refresh endpoint for all active frontend sessions.
   - The React client `apiClient.js` continues targeting `/api/v1/auth/refresh` (routed via Express on port 5000 or the upstream reverse proxy).
2. **Session Invariant:**
   - Express manages `users.refreshTokenHash` and issues new access tokens (which FastAPI accepts via the legacy token policy).
3. **FastAPI Refresh Bridge:**
   - If a refresh request reaches FastAPI directly, FastAPI's `RefreshTokenUseCase` supports a dual-lookup bridge:
     1. Primary: Search `refresh_sessions` (for modern FastAPI sessions).
     2. Fallback: If not found, and token signature verifies against `JWT_REFRESH_SECRET`, verify against `users.refreshTokenHash` using `bcrypt.checkpw`.
     3. If valid: Rotate session, update `users.refreshTokenHash` with the new bcrypt hash, and record in `refresh_sessions`.
   - This prevents split-brain session divergence if the reverse proxy routes refresh requests to either backend during rolling deployment.

---

## 5. OTP Collection & Schema Contract

### 5.1 Canonical Collection: `emailotps`
Both backends must use the existing MongoDB collection `emailotps`:
- Express Mongoose model `EmailOtp` continues writing and reading `emailotps`.
- FastAPI's `PyMongoEmailOtpRepository` is redirected from `email_otps` to `emailotps`.

### 5.2 Dual-Schema Compatibility Layer
FastAPI's repository and entity models are updated to support bidirectional serialization:

```json
{
  "_id": "ObjectId(...)",
  "email": "student@example.com",
  "codeHash": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "otp_hash": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "type": "registration",
  "purpose": "register",
  "registrationData": {
    "fullName": "Student Jane",
    "email": "student@example.com",
    "passwordHash": "$2b$12$...",
    "role": "student",
    "organization": "",
    "organizationId": null,
    "organizationName": "",
    "rememberMe": true
  },
  "metadata": {
    "fullName": "Student Jane",
    "email": "student@example.com",
    "password": "RawOrHashedPassword",
    "role": "student"
  },
  "expiresAt": "2026-11-18T18:30:00.000Z",
  "expires_at": "2026-11-18T18:30:00.000Z",
  "attempts": 0,
  "max_attempts": 5,
  "is_consumed": false,
  "createdAt": "2026-11-18T18:20:00.000Z",
  "updatedAt": "2026-11-18T18:20:00.000Z"
}
```

### 5.3 OTP Invariants
1. **TTL Automatic Cleanup:** The MongoDB TTL index on `expiresAt` (`{ expireAfterSeconds: 0 }`) cleans up expired documents automatically.
2. **One-Time Consumption:** Upon successful verification, the document is immediately deleted or marked consumed atomically using `find_one_and_delete` or `find_one_and_update` on `is_consumed == False`.
3. **Attempt Limiting:** Max 5 attempts enforced; document deleted or invalidated upon exceeding 5 failed attempts.

---

## 6. Security Decisions & Rejected Alternatives

1. **Rejected: Globally Removing Token `type` Validation:**
   - *Alternative:* Simply remove `if payload.get("type") != "access"` from `decode_access_token`.
   - *Reason for Rejection:* Weakens JWT security by accepting refresh tokens as access tokens if secrets are misconfigured, violating zero-trust principles.
   - *Adopted:* Explicit Legacy Token Policy with claim shape validation and configurable retirement flag.
2. **Rejected: Migrating All Refresh Sessions to Redis:**
   - *Alternative:* Introduce Redis for centralized session storage.
   - *Reason for Rejection:* Violates architectural constraint: no new infrastructure (Redis/Celery) without authorization.
   - *Adopted:* MongoDB-backed authoritative session ownership with Express-primary authority.
3. **Rejected: Dropping `emailotps` in Favor of `email_otps`:**
   - *Alternative:* Force Express to migrate to `email_otps`.
   - *Reason for Rejection:* Requires modifying Express Mongoose models and risks dropping in-flight OTPs during deployment.
   - *Adopted:* Reconfigure FastAPI to target `emailotps` with backward-compatible schema duality.

---

## 7. Database Compatibility Considerations

1. **No Relational Cascades:**
   - MongoDB documents are updated with application-layer referential checks.
2. **Index Alignment:**
   - `users`: Unique index on `email` (lowercase, trim).
   - `emailotps`: TTL index on `expiresAt`, index on `email`.
   - `refresh_sessions`: Index on `session_family_id`, compound index on `current_token_hash` / `previous_token_hashes`.

---

## 8. Rollout & Rollback Plan

### 8.1 Phased Rollout
1. **Phase 7.1 (Current):**
   - Implement legacy token compatibility in FastAPI.
   - Align `JWT_ACCESS_SECRET` configuration between backends.
   - Unify OTP collection on `emailotps`.
   - Verify all security and compatibility tests.
2. **Phase 7.2:**
   - Deploy reverse proxy (Strangler-Fig) routing selected endpoints (e.g., `/writing/*`, `/examinations/*`) to FastAPI.
   - Existing Express tokens presented by the frontend work transparently on FastAPI.
3. **Phase 7.3:**
   - Route auth endpoints to FastAPI when full session migration is complete.
   - Disable `AUTH_ALLOW_LEGACY_TOKENS`.

### 8.2 Safe Rollback Procedure
If unexpected token validation anomalies occur:
1. Revert FastAPI `AUTH_ALLOW_LEGACY_TOKENS` configuration without database changes.
2. Because Express remains authoritative for login and refresh throughout this phase, active user sessions remain 100% functional on Express.
3. No user documents or passwords require rollback.

---

## 9. Known Limitations & Unresolved Risks

1. **Express Refresh Concurrency:** Express's single-slot `users.refreshTokenHash` cannot support concurrent refresh requests from multiple devices for the same user. This is an existing legacy limitation of Express, not introduced by Phase 7.1. It will be resolved when refresh ownership transitions fully to FastAPI's `refresh_sessions`.
2. **Standalone MongoDB Lack of Multi-Document Transactions:** As documented in Phase 6.0 audits, standalone MongoDB operations rely on atomic single-document updates (`find_one_and_update`, `$set`, `$inc`) rather than ACID transactions across multiple collections.

---

## 10. Conclusion & Acceptance Criteria

This contract defines the authoritative specification for Phase 7.1 implementation.
Implementation may proceed strictly according to these boundaries.
