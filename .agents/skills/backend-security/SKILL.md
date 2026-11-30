---
name: backend-security
description: Use when reviewing or implementing authentication, authorization, JWT, refresh tokens, tenant isolation, permissions, sensitive data handling, and API security in the IELTS platform.
---

# Backend Security & Tenant Isolation

This skill provides comprehensive defensive engineering guidelines for securing authentication, access control, multi-tenancy, examination integrity, and data protection in the IELTS platform.

---

## 1. Authentication Architecture

- **Password Hashing:**
  - Use **Argon2id** (configured with memory cost >= 64MB, time cost >= 3, parallelism >= 1) or **bcrypt** (cost >= 12).
  - Verify password hashes using constant-time comparison to prevent timing side-channel attacks.
- **JWT Access Tokens:**
  - Maximum lifespan: 15 minutes.
  - Claims must include `sub` (user_id), `role`, `org_id`, `exp`, `iat`.
  - Validate signatures using standard crypto libraries with algorithms explicitly set (e.g. `HS256` or `RS256`). Never allow `algorithm="none"`.
- **Refresh Token Lifecycle & Rotation:**
  - Deliver refresh tokens exclusively via `HttpOnly`, `SameSite=Strict`, `Secure` cookies.
  - Store salted SHA-256 hashes of valid refresh tokens in the database.
  - On every refresh request:
    1. Validate the presented token against the stored hash.
    2. Revoke the presented token.
    3. Issue a fresh access token and a new rotated refresh token.
    4. If an invalid or previously consumed token is presented, trigger **Replay Detection** and revoke all active refresh tokens for that account.

---

## 2. Multi-Tenancy & Authorization (RBAC + Resource Authorization)

- **Platform Roles:**
  - `platform_admin`: System-wide maintenance and organization management.
  - `organization_admin`: Organization-wide settings, teacher rosters, class oversight.
  - `teacher`: Classroom management, student performance audits, homework assignment.
  - `student`: Task completion, exam sessions, personal analytics review.
- **Object-Level Authorization (IDOR Defense):**
  - A valid role alone never confers permission to a resource.
  - Every resource access must verify:
    $$\text{HasPermission}(\text{user}, \text{role}) \land \text{BelongsTo}(\text{resource}, \text{user.organization\_id}) \land \text{IsAuthorized}(\text{user}, \text{resource})$$
  - Example: Prevent students from accessing attempts submitted by other students, and prevent teachers from viewing students outside their assigned classes or organization.

---

## 3. Examination Security & Fraud Prevention

- **Exam Phone Lock Protocol:**
  - To prevent mobile device cheating during PC mock tests, an active session requires pairing a smartphone via `/ws/exam-phone-lock`.
  - Ephemeral pairing sessions expire after 15 minutes if unconsumed.
  - WebSocket heartbeats monitor mobile device state:
    - Screen lock engagement.
    - Page hide / browser minimization.
    - Socket disconnection.
  - If a breach is detected, the server dispatches a `BREACH_EVENT` and marks the attempt with a security flag.
- **Behavioral Signal Tracking:**
  - Record:
    - `tabSwitchCount` (tab blur/visibility events).
    - Completion duration vs. minimum reasonable threshold.
    - Auto-submissions triggered by page leave.
  - Risk Heuristic Engine categorizes attempts: `clean`, `low`, `medium`, `high`.

---

## 4. API & Transport Security

- **Strict Input Validation:**
  - Reject malformed payloads with Pydantic v2 `extra="forbid"`.
  - Sanitize string inputs to neutralize XSS and script injection.
- **Rate Limiting:**
  - Enforce token-bucket rate limits per IP and user account on auth, OTP, and AI submission endpoints.
- **CORS & Headers:**
  - Whitelist explicit origins (e.g. `http://localhost:5173`, production domains).
  - Include security headers: `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Strict-Transport-Security`.
- **Sensitive Data Redaction:**
  - Never include passwords, tokens, API keys, or full PII in server logs or unhandled error traces.

---

## 5. Security Audit Checklist
During code and PR reviews, inspect for:
- [ ] Are passwords hashed using Argon2id or bcrypt?
- [ ] Is token refresh rotation active with replay revocation?
- [ ] Is tenant isolation enforced on every database query?
- [ ] Are client-supplied organization IDs rejected without authorization checks?
- [ ] Are resource IDs verified for object-level ownership (no IDOR)?
- [ ] Are WebSocket connections authenticated before processing messages?
- [ ] Is rate limiting configured on public and sensitive routes?
- [ ] Are all error messages sanitized to prevent internal information leakage?
