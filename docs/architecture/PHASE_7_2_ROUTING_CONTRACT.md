# Phase 7.2 — Reverse Proxy Architecture & Routing Contract
**Project:** IELTS Educational Modular Monolith  
**Architecture:** Legacy Express.js + New FastAPI Modular Monolith + Shared MongoDB  
**Milestone:** Phase 7.2.2 (Reverse Proxy Routing, API Contract & Persistence Remediation)  
**Date:** 2026-11-18  

---

## 1. Architectural Strategy & Proxy Technology Selection

The migration from Express.js to FastAPI follows the **Strangler-Fig pattern**. A reverse proxy intercepts all inbound client traffic, routing legacy endpoints to Express.js while selectively routing migrated endpoints to FastAPI.

### 1.1 Selected Proxy Architecture (Option B: Authoritative Node Gateway)

To eliminate split-brain routing divergences between containerized environments and local development:

1. **Authoritative Routing Gateway: Node.js Zero-Dependency Gateway (`proxy/gateway.js`)**
   - The Node.js Gateway running on port `8080` is the **single authoritative routing decision point**.
   - Built exclusively with Node.js core libraries (`node:http`, `node:crypto`, `node:url`).
   - Runs cross-platform on Windows, macOS, and Linux without installing third-party proxy binaries.
   - Used identically in production Docker Compose (`ielts-proxy`), local development, and CI test pipelines.
   - Employs zero-buffer streaming pipelines (`req.pipe(proxyReq); proxyRes.pipe(res)`), guaranteeing zero corruption or truncation of large essay submissions or visual image streaming.

2. **Frontend Ingress & Static Asset Server: Nginx (`client/nginx.conf`)**
   - In containerized production, Nginx serves static client assets on port `80`.
   - It proxies **all** `/api/` traffic cleanly to `http://proxy:8080/api/` without performing subpath route branching.
   - It proxies WebSocket `/ws/` connections to `http://proxy:8080/ws/`.
   - It does NOT inject conflicting or hardcoded `X-Upstream-Service` headers; the genuine upstream service header is attached solely by the Node Gateway.

3. **Archived Reference: `proxy/nginx.conf`**
   - Retained as a reference standalone Nginx specification. It is NOT active in the Docker Compose topology.

---

## 2. Route Ownership Matrix (Phase 7.2.2 Scoped Pilot)

The routing table enforces a **prefix-priority** evaluation with strict regex boundary checks:

| Inbound Path | Target Upstream | Justification / Migration Status |
| :--- | :--- | :--- |
| `/api/v1/writing-task1/items*` | **FastAPI** (`:8000`) for `GET`/`HEAD`; **Express** (`:5000`) for write methods | **Pilot Catalog Route** — Prompt listing and item details (read-only pilot). Any write methods fall back to Express. |
| `/api/v1/writing-task1/visuals*` | **FastAPI** (`:8000`) for `GET`/`HEAD`; **Express** (`:5000`) for write methods | **Pilot Catalog Route** — Chart/graph image streaming. |
| `/api/v1/writing-task2/items*` | **FastAPI** (`:8000`) for `GET`/`HEAD`; **Express** (`:5000`) for write methods | **Pilot Catalog Route** — Task 2 prompt catalog. |
| `/api/v1/writing-task2/structure*`| **FastAPI** (`:8000`) for `GET`/`HEAD`; **Express** (`:5000`) for write methods | **Pilot Content Route** — Essay structure guidance. |
| `/api/v1/writing-task2-opinion` (non-analysis) | **FastAPI** (`:8000`) for `GET`/`HEAD`; **Express** (`:5000`) for write methods | **Pilot Catalog Route** — Opinion essay prompt catalog and prompt details (`{prompt: ..., item: ...}`). |
| `/api/v1/writing-task1/analyses*` | **Express** (`:5000`) | **Submission/Persistence Owner** — Kept on Express to prevent collection divergence and ensure rollback data safety. |
| `/api/v1/writing-task2/analyses*` | **Express** (`:5000`) | **Submission/Persistence Owner** — Kept on Express. |
| `/api/v1/writing-task2-opinion/analyses*` | **Express** (`:5000`) | **Submission/Persistence Owner** — Kept on Express. |
| `/api/v1/writing-task2-opinion/initialize*` | **Express** (`:5000`) | **Submission/Persistence Owner** — Kept on Express. |
| `/api/v1/examinations/*` (approved read allowlist) | **FastAPI** (`:8000`) for approved `GET`/`HEAD`; **Express** (`:5000`) for all writes & unapproved subpaths | **Method-Aware Allowlist & Persistence Guard (Phase 7.2.8)** — Audio streaming and read-only attempt inspection. All writes (`POST /start`, `PUT /answers`, `POST /submit`) strictly fall back to Express. |
| `/api/v1/system/info` | **FastAPI** (`:8000`) for `GET`/`HEAD`; **Express** (`:5000`) for write methods | **Net-New Administrative Endpoint** — Monolith build metadata & git commit info. Not an Express legacy route (Express 404s); does not affect the 156 legacy denominator. |
| `/api/v1/auth*` | **Express** (`:5000`) | **Authoritative Auth Owner** — Token issuance, CAS refresh rotation. |
| `/api/v1/system/health` | **Reverse Proxy** | Synthesizes reachability of Express and FastAPI. |
| `/api/v1/*` (All other routes) | **Express** (`:5000`) | **Default Fallback** — Preserves all unmigrated student, teacher, reading, listening, and super-admin routes. |
| `/ws/*` | **Express** (via Proxy) | WebSocket server for exam phone-lock telemetry. |
| `/health` | **Reverse Proxy** | Proxy liveness and upstream reachability check. |

### 2.1 HTTP Method-Aware Gateway Routing Rules (Phase 7.2.4 Hardening)

To prevent write operations or mutations from reaching FastAPI under the read-only pilot:
1. `resolveUpstream(pathname, method)` accepts both URI pathname and HTTP method.
2. Pilot routes (`/writing-task1/items`, `/writing-task1/visuals`, `/writing-task2/items`, `/writing-task2/structure`, `/writing-task2-opinion`) only route to FastAPI when the method is `GET` or `HEAD`.
3. Non-GET methods (`POST`, `PUT`, `PATCH`, `DELETE`) on Writing catalog endpoints automatically fall back to Express (`serviceName: "express"`, `isPilot: false`).
4. Path traversal protection: Pathnames containing directory traversal sequences (`..`) or invalid percent encodings safely default to Express without crashing or leaking routing rules.

### 2.2 Configured FastAPI Routing Coverage Metric
In accordance with platform architectural standards, **Configured FastAPI Routing Coverage** is defined as:
> *The percentage of legacy endpoints whose requests are explicitly configured to route through the gateway to FastAPI. This metric describes repository routing configuration, not verified live production traffic.*

- **Configured Legacy Endpoints:** 8 / 156 (5.13%), strictly comprising the 8 read-only Writing catalog routes.
- **Distinction from Live Deployment Verification:** Live deployment verification remains `0/156` (unconfirmed/blocked) due to host Docker daemon unavailability. This reflects the absence of independent multi-container runtime verification, not a lack of operational code.
- **Verification Decoupling:** Automated test suite executions (e.g. the 81 reverse proxy and config test cases) verify routing contracts and security guards; endpoint-level verification coverage continues to be governed by the evidence standards in `LEGACY_MIGRATION_MATRIX.md`.

---

## 3. Control-Plane Security Specification (`/proxy/config`)

To remediate FINDING-7.2.1-05:

1. **Authentication Requirement:**
   - Both `GET /proxy/config` and `POST /proxy/config` require `Authorization: Bearer <PROXY_ADMIN_SECRET>`. Unauthenticated requests receive `403 Forbidden`.
2. **Timing-Safe Validation:**
   - Secrets are compared using `crypto.timingSafeEqual` after computing SHA-256 digests of both strings. This prevents timing attacks and buffer length leakage.
3. **Fail-Closed in Production:**
   - If `NODE_ENV === "production"` and `PROXY_ADMIN_SECRET` is unset or set to `"proxy-admin-secret-dev"`, the proxy server throws a fatal startup exception:
     `SECURITY FAULT: PROXY_ADMIN_SECRET must be explicitly set to a non-default value in production.`
4. **Input Range Validation:**
   - In `POST /proxy/config`, `timeoutMs` is strictly validated to be an integer between `1000` and `60000` ms. Payloads outside this range return `400 Bad Request`.
5. **State Sanitization:**
   - Responses from `GET /proxy/config` and `POST /proxy/config` return only `{ pilotWritingTarget, pilotExaminationsTarget, timeoutMs }`. Internal upstream URLs and network topology are NEVER exposed.

### 3.1 Rollback Truth Table & Runtime Dynamic Configuration (Phase 7.2.8 Hardening)

The gateway supports dynamic in-memory configuration updates via `POST /proxy/config` without restarting the gateway process. The routing behavior for all four combinations of `pilotWritingTarget` and `pilotExaminationsTarget` is defined as follows:

| State Combination | `pilotWritingTarget` | `pilotExaminationsTarget` | Writing Catalog Requests (`GET /api/v1/writing-*`) | Approved Exam Requests (`GET /api/v1/examinations/*` allowlist) | Exam Writes / Fallbacks (`POST /start`, `PUT /answers`, `POST /submit`) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Combo 1** | `fastapi` | `fastapi` | **FastAPI** (`:8000`) | **FastAPI** (`:8000`) | **Express** (`:5000`) |
| **Combo 2** | `fastapi` | `express` | **FastAPI** (`:8000`) | **Express** (`:5000`) | **Express** (`:5000`) |
| **Combo 3** | `express` | `fastapi` | **Express** (`:5000`) | **Express** (`:5000`) *(gated by writing pilot)* | **Express** (`:5000`) |
| **Combo 4** | `express` | `express` | **Express** (`:5000`) | **Express** (`:5000`) | **Express** (`:5000`) |

**Key Cross-Impact and Runtime Properties:**
1. **Pilot Gating Hierarchy (Cross-Impact):** Examination pilot routing to FastAPI is hierarchically dependent on `pilotWritingTarget === "fastapi" && pilotExaminationsTarget === "fastapi"`. Setting `pilotWritingTarget: "express"` disables ALL FastAPI pilots (both Writing and Examinations fall back to Express).
2. **Independent Exam Rollback:** Setting `pilotExaminationsTarget: "express"` rolls back ONLY examination routes to Express while leaving the Writing catalog pilot on FastAPI (Combo 2).
3. **Zero Downtime / Dynamic Updates:** `POST /proxy/config` mutates the in-memory `state` atomically. Subsequent incoming HTTP requests evaluate the new state immediately without socket drops, connection resets, or process restarts.

---

## 4. Authentication Routing Contract

### 4.1 Unbroken Session Invariants
1. **Authentication Route Authority:** All requests to `/api/v1/auth/*` (login, register, OTP verification, refresh, logout, me) are forwarded strictly to **Express.js**.
2. **Access Token Interoperability:**
   - Express issues signed HMAC SHA-256 JWT access tokens containing `id`, `email`, `role`, and `organizationId`.
   - FastAPI decodes these tokens using the shared `JWT_ACCESS_SECRET` via the interoperability bridge implemented in Phase 7.1.
   - When the frontend calls `/api/v1/writing-task1/items`, FastAPI validates the Express-issued token without contacting Express.
3. **Refresh Token Cookie Isolation:**
   - Refresh tokens are stored in an `HttpOnly`, `SameSite=Strict` cookie named `refreshToken`.
   - When the frontend encounters a 401 error, it automatically calls `POST /api/v1/auth/refresh`. The proxy routes this to Express. Express rotates the token using CAS locking, sets a new cookie, and returns a new access token.
   - Neither the reverse proxy nor FastAPI inspects or alters the refresh token cookie.

---

## 5. Request & Response Preservation Specification

The reverse proxy operates transparently:

### 5.1 Inbound Request Forwarding
- **HTTP Methods:** All methods (`GET`, `POST`, `PUT`, `PATCH`, `DELETE`, `OPTIONS`, `HEAD`) must be passed without alteration.
- **URI & Query String:** Complete query strings (e.g. `?page=1&limit=20&status=published`) must be preserved verbatim.
- **Headers Preserved:**
  - `Authorization`
  - `Cookie`
  - `Content-Type`
  - `Content-Length`
  - `Accept`, `Accept-Encoding`, `Accept-Language`
  - `User-Agent`
  - `If-None-Match`, `If-Modified-Since`
- **Forwarding Headers Injected:**
  - `X-Forwarded-For`: Appends client remote IP.
  - `X-Forwarded-Proto`: Client scheme (`http` or `https`).
  - `X-Forwarded-Host`: Client Host header.
  - `X-Request-ID`: Correlation UUIDv4 (preserved if sent by client).
  - `X-Routed-By`: `ielts-reverse-proxy`.

### 5.2 Outbound Response Forwarding
- **Headers Preserved:**
  - `Set-Cookie` (multiple cookies supported without joining or corrupting flags).
  - `Content-Type`
  - `Cache-Control`, `ETag`
- **Tracing Headers Injected:**
  - `X-Request-ID`: Matches request correlation ID.
  - `X-Upstream-Service`: `fastapi` or `express` (dynamically identifying target).

---

## 6. Error Payload Parity & Negative-Path Specification (Phase 7.2.4 Hardening)

To ensure frontend `client/src/lib/apiClient.js` correctly receives and displays user-friendly error messages across both backends:

### 6.1 Frontend Error Extraction Contract
In `apiClient.js`, errors are constructed using:
```javascript
const error = new Error(body?.message || "Request failed.");
```
If an upstream returns only `{ "detail": "..." }` without a `"message"` property, the UI displays the generic `"Request failed."` text instead of the informative failure reason.

### 6.2 Dual-Key Error Envelopes in FastAPI
The FastAPI exception handler (`app/core/error_handlers.py`) envelopes Starlette/FastAPI `HTTPException` responses with both fields:
```json
{
  "detail": "Error description",
  "message": "Error description"
}
```
This guarantees full backward and forward compatibility:
- FastAPI OpenAPI client generators reading `detail` work without modification.
- Existing React frontend components reading `body?.message` render the exact server error message.

### 6.3 Negative-Path Status Codes & Message Contracts
1. **Invalid MongoDB ObjectId format on Writing Catalog item endpoints:**
   - Status code: `400 Bad Request`
   - Payload: `{"detail": "Writing Task 1 item id '<id>' is invalid.", "message": "Writing Task 1 item id '<id>' is invalid."}`
   - (For Task 2: `"Writing Task 2 item id '<id>' is invalid."`)
2. **Missing/Non-existent Item ID (valid ObjectId not found):**
   - Status code: `404 Not Found`
   - Payload: `{"detail": "Writing Task 1 item '<id>' not found.", "message": "Writing Task 1 item '<id>' not found."}`
3. **Opinion Essay Prompt Not Found:**
   - Status code: `404 Not Found`
   - Payload: `{"detail": "Prompt not found for essayId '<id>'", "message": "Prompt not found for essayId '<id>'"}` matching Express message semantics.

