# Phase 7.2 — Emergency Rollback Architecture & Runbook

## Student results cutover

The gateway defaults to `STUDENT_RESULTS_TARGET=express`. To persist a staging cutover, set `STUDENT_RESULTS_TARGET=fastapi` in the Compose environment and recreate the proxy service. The live setting is available as `routing.studentResultsTarget` at `GET /health`.

Use the authenticated `POST /proxy/config` route on the gateway's loopback port to switch at runtime. Set `studentResultsTarget` to `fastapi` for the cutover or `express` for rollback. The following PowerShell example rolls back immediately and uses the gateway secret from the environment.

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:8080/proxy/config' -Method Post `
  -Headers @{ Authorization = "Bearer $env:PROXY_ADMIN_SECRET" } `
  -ContentType 'application/json' -Body '{"studentResultsTarget":"express"}'
```

Verify `X-Upstream-Service` on an authenticated `GET /api/v1/students/me/results` request and on an attempt link with an encoded group ID. Check those responses before and after switching, using the same student token. Stage 1 traffic consists of nine GET routes for task attempts, recent completions, results history, results details, group attempts, and Writing redirects. Express continues serving authentication, writes, and routes outside this allowlist.

**Project:** IELTS Educational Modular Monolith  
**Architecture:** Legacy Express.js + New FastAPI Modular Monolith + Shared MongoDB  
**Milestone:** Phase 7.2 (Reverse Proxy & Strangler-Fig Routing Architecture)  
**Date:** 2026-11-18  

---

## 1. Rollback Architecture Overview

The Strangler-Fig reverse proxy is architected with a **dual-mechanism instant rollback switch**. If the Phase 7.2 Writing Evaluation migration pilot experiences anomalies, traffic can be redirected back to Express without rebuilding images, running database migrations, or incurring system downtime.

```
+-------------------------------------------------------------+
|                     Reverse Proxy                           |
|                                                             |
|   /api/v1/writing-task1/*                                   |
|   /api/v1/writing-task2/*                                   |
|   /api/v1/writing-task2-opinion/*                           |
|                                                             |
|           [ PILOT_WRITING_TARGET = "fastapi" ]              |
|                     /                     \                 |
|             NORMAL /                       \ ROLLBACK       |
|                   v                         v               |
|            +-------------+           +-------------+        |
|            |   FastAPI   |           |   Express   |        |
|            | (Port 8000) |           | (Port 5000) |        |
|            +-------------+           +-------------+        |
|                   \                         /               |
|                    \                       /                |
|                     v                     v                 |
|               +---------------------------------+           |
|               |        Shared MongoDB           |           |
|               +---------------------------------+           |
+-------------------------------------------------------------+
```

---

## 2. Rollback Trigger Criteria

Initiate immediate rollback if **ANY** of the following conditions occur:
1. **5xx Error Rate:** Error rate on Writing endpoints exceeds **1.0%** over a 5-minute rolling window.
2. **P95 Latency Spike:** P95 response time for essay submissions or analysis retrieval exceeds **3,000ms** (excluding LLM async worker polling).
3. **Data Loss / Parsing Failures:** Pydantic validation errors (`422 Unprocessable Entity`) indicating unexpected payload schema divergence between frontend and FastAPI.
4. **FastAPI Worker Crash Loop:** Evaluation worker failure causing job queue stalls.

---

## 3. Immediate Rollback Execution (Option A: Zero-Downtime HTTP Switch)

The reverse proxy supports dynamic runtime reconfiguration via `POST /proxy/config`:

```bash
# Execute instant rollback from any operations terminal:
curl -X POST http://localhost:8080/proxy/config \
  -H "Authorization: Bearer proxy-admin-secret-dev" \
  -H "Content-Type: application/json" \
  -d '{"pilotWritingTarget": "express"}'
```

**Expected Response (HTTP 200):**
```json
{
  "message": "Proxy configuration updated",
  "state": {
    "pilotWritingTarget": "express",
    "timeoutMs": 30000
  }
}
```

*Note on Control-Plane Security:*
- The administrative endpoint `/proxy/config` requires `Authorization: Bearer <PROXY_ADMIN_SECRET>`.
- In production, `PROXY_ADMIN_SECRET` must be set to a secure secret. If the default secret is present, the proxy fails closed on startup.
- Internal upstream URLs are never leaked in response payloads.

*Latency to take effect:* **< 5 milliseconds.**

---

## 4. Persistent Rollback Execution (Option B: Environment Variable Update)

To persist the rollback across service restarts:

1. In `proxy/.env` (or Docker Compose / Railway environment):
   ```env
   PILOT_WRITING_TARGET=express
   ```
2. Restart or reload the proxy container:
   ```bash
   docker compose restart proxy
   ```

---

## 5. Post-Rollback Verification Checklist

Within 3 minutes of executing the rollback:
- [ ] Confirm proxy status: `curl http://localhost:8080/health` reports `routing.pilotWritingTarget = "express"`.
- [ ] Send test request to `/api/v1/writing-task1/items`: verify `X-Upstream-Service: express` header is returned.
- [ ] Verify error rates return to baseline (< 0.1%).
- [ ] Verify Express logs confirm receipt of incoming writing traffic.

---

## 6. Data Integrity & Drainage Post-Rollback

Because both backends share the same MongoDB database:
1. **In-Flight Submissions:** Submissions already recorded in `writing_submissions` by FastAPI remain intact and readable by Express.
2. **Pending Jobs:** Any jobs pending in `writing_evaluation_jobs` can be processed by restarting FastAPI in read-only / draining mode once root cause is identified.
3. **No Split-Brain:** Submissions use immutable object IDs and consistent schemas across both backends.
