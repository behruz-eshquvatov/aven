# Security Rules & Multi-Tenant Isolation

Apply these persistent security rules to all backend endpoints, data queries, and operational workflows.

---

## 1. Authentication & Token Management
- **Password Hashing:**
  - Hash all passwords using **Argon2id** (preferred) or **bcrypt** with a minimum work factor of 12.
  - Plaintext passwords must never be stored, logged, or serialized.
- **Access Tokens:**
  - Short-lived signed JWTs (maximum 15 minutes validity).
  - Contain user identifier, role, and authorized organization ID.
  - Signed using asymmetric keys or high-entropy secrets loaded from environment settings.
- **Refresh Tokens & Session Rotation:**
  - Stored in secure, `HttpOnly`, `SameSite=Strict`, `Secure` cookies.
  - Store cryptographically salted hashes of active refresh tokens in MongoDB.
  - When a refresh token is used, rotate both the access and refresh token.
  - Detect reuse: If a previously consumed refresh token is presented, immediately revoke all active sessions for that user account.

---

## 2. Multi-Tenancy & Authorization
- **Zero-Trust Client Scope:**
  - Never trust client-supplied `organization_id` or `tenant_id` parameters in request bodies or query strings.
  - Always extract and verify the user's active organization membership from authenticated session state.
- **Role-Based Access Control (RBAC):**
  - Roles: `platform_admin`, `organization_admin`, `teacher`, `student`.
  - Roles define capability boundaries; they do NOT automatically confer access to arbitrary resources.
- **Object-Level Authorization (IDOR Prevention):**
  - Before returning or mutating any document, verify that the authenticated caller owns the resource or has an authorized organizational relationship to it.
  - Example: A teacher can only inspect attempts submitted by students enrolled in classes owned by that teacher's organization.

---

## 3. Examination Security & Anti-Cheating
- **Phone Lock Integrity Protocol:**
  - Ephemeral pairing sessions via WebSockets (`/ws/exam-phone-lock`) expire after 15 minutes if not bound.
  - Screen focus loss, mobile browser backgrounding, or disconnections trigger immediate `BREACH_EVENT` alerts to the student workstation.
  - Log all phone lock events and disconnect intervals in the attempt security payload.
- **Browser & Environment Telemetry:**
  - Track `tabSwitchCount`, `blurCount`, fullscreen exits, and window resize events.
  - Automatically submit tests if security thresholds (e.g., continuous focus loss) are breached.
- **Risk Scoring Heuristics:**
  - Every attempt receives an automated risk level: `clean`, `low`, `medium`, or `high`.
  - Factors evaluated: anomalous completion speed, tab switches, focus loss, missing timing data, and AI/plagiarism markers.

---

## 4. API Hardening & Injection Defense
- **Input Sanitization:** Validate all incoming text against HTML injection, script execution, and regex denial of service (ReDoS).
- **Rate Limiting:** Enforce token-bucket or sliding-window rate limits on:
  - `/api/v1/auth/login` and `/api/v1/auth/register` (prevent brute force).
  - `/api/v1/auth/forgot-password` and OTP endpoints (prevent SMS/Email spamming).
  - AI evaluation submission endpoints (prevent quota exhaustion).
- **CORS Configuration:** Allow only explicit, verified frontend origins. Never use wildcard `*` with `AllowCredentials=True`.
- **Sensitive Data Redaction:** Sanitize logs; never write JWTs, OTPs, password hashes, or API secrets to console output or monitoring files.
