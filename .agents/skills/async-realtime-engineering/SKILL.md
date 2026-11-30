---
name: async-realtime-engineering
description: Use when building, testing, debugging, or refactoring real-time communications, WebSockets, background task workers (Celery, Redis), event loops, concurrent state handling, and connection lifecycle management in the IELTS platform.
---

# Asynchronous & Real-Time Engineering

This skill provides architectural rules, connection management patterns, and concurrency safeguards for real-time WebSocket communication and asynchronous background task processing across the IELTS educational platform.

---

## 1. Domain Responsibilities & Scope
The real-time and asynchronous subsystem coordinates:
- **Exam Phone Lock Protocol:** WebSocket server managing paired PC and smartphone sessions during active exams.
- **Security Breach Telemetry:** Instant push notifications when mobile screen lock is broken or browser is hidden.
- **Background Worker Queues:** Celery + Redis pipelines for asynchronous AI evaluation, email dispatching, and aggregated analytics computation.
- **Heartbeat & Connection Resilience:** Ping/pong keep-alives, graceful reconnects, and connection teardown.

---

## 2. WebSocket Architecture: Exam Phone Lock

The Exam Phone Lock mechanism ensures test integrity by pairing a student's desktop examination screen with their smartphone:

```mermaid
sequenceDiagram
    autonumber
    actor PC as Desktop Browser (PC)
    participant WS as WebSocket Server (/ws/exam-phone-lock)
    actor Mobile as Mobile Device (Smartphone)

    PC->>WS: Connect & Register (role="pc", sessionId="session_123")
    WS-->>PC: SYNC_STATUS (phoneConnected=false, isLocked=false)
    PC->>PC: Displays Pairing QR Code
    Mobile->>WS: Connect & Register (role="phone", sessionId="session_123")
    WS->>PC: PHONE_CONNECTED (phoneConnected=true)
    Mobile->>WS: PHONE_LOCKED (isLocked=true, wakeLockActive=true)
    WS->>PC: PHONE_LOCKED
    PC->>PC: Exam Questions Unlocked; Timer Starts

    Note over PC,Mobile: Ongoing Heartbeats (Ping/Pong every 30s)

    alt Mobile Minimizes or Leaves Page
        Mobile->>WS: PAGE_HIDE / BREACH
        WS->>PC: BREACH_EVENT (type="PHONE_UNLOCKED", timestamp)
        PC->>PC: Displays Security Breach Modal & Records Risk Flag
    else Mobile Network Drops
        WS->>WS: Detects dead connection after missing 2 heartbeats
        WS->>PC: BREACH_EVENT (type="PHONE_DISCONNECTED")
    end
```

---

## 3. WebSocket Connection Management & Safety Rules

1. **Heartbeat Protocol:**
   - Client sends ping every 25–30 seconds.
   - Server responds with pong and marks `ws.is_alive = True`.
   - Stale socket reaper checks connections every 60 seconds; terminated sockets must be cleaned up to prevent memory leaks.
2. **Session TTL & Cleanup:**
   - Ephemeral pairing sessions expire after 15 minutes (`SESSION_TTL_MS = 15 * 60 * 1000`) if the mobile device does not pair.
   - On exam submission or cancellation, session entries must be explicitly purged from in-memory maps or Redis hashes.
3. **Multi-Tab / Multi-Socket Handling:**
   - Maintain a `Set` of PC sockets per session ID (`session.pcSockets`) so page refreshes or dual monitors do not drop active pairing state.
   - Only allow one authorized phone socket per session to prevent identity spoofing.

---

## 4. Background Worker Architecture (Celery + Redis)

Use asynchronous worker queues for tasks that take > 200ms or rely on external APIs:

```
[ FastAPI App ] ──► [ Redis Broker ] ──► [ Celery Workers ] ──► [ MongoDB Persistence ]
```

### Task Allocations:
- **`evaluate_writing_essay_task`:** Submits essay to OpenRouter LLM, parses 4-criteria band scores, and writes report to `writing_analyses`.
- **`send_notification_email_task`:** Sends OTP verification, password resets, and homework reminders via Resend / SMTP.
- **`aggregate_daily_analytics_task`:** Nightly cron worker compiling class completion averages, student study heatmaps, and subskill mistake frequencies.

### Worker Safety Rules:
- **Task Idempotency:** Background tasks must be idempotent. Re-running a task with the same arguments must not result in duplicate emails, duplicate attempts, or inflated study minutes.
- **Dead Letter Queue (DLQ):** Failed tasks must retry up to 3 times with exponential backoff before being pushed to a dead-letter queue for operator inspection.
- **Time Limits:** Set hard limits on Celery tasks:
  - `time_limit = 120` (kill task if running > 120 seconds).
  - `soft_time_limit = 90` (raise exception to allow graceful cleanup).

---

## 5. Concurrency & Race Condition Prevention

- **Optimistic Locking:**
  - When mutating an active exam session from real-time events, match on both `_id` and `version` number.
- **Distributed Locks with Redis:**
  - When processing multiple rapid updates (e.g., student spamming answer auto-save), acquire an ephemeral Redis lock (`SET lock:<attempt_id> <token> NX PX 3000`).
  - If lock is held, buffer the update or drop intermediate keystrokes, ensuring only the latest state is persisted.

---

## 6. Review Checklist
Before approving real-time or asynchronous code:
- [ ] Are WebSocket connections authenticated before receiving sensitive payloads?
- [ ] Is there an active heartbeat ping/pong mechanism to detect broken connections?
- [ ] Are in-memory WebSocket sessions protected against unbounded memory growth?
- [ ] Are background Celery tasks strictly idempotent?
- [ ] Are timeouts explicitly declared on all asynchronous operations?
- [ ] Is concurrency protected using atomic database updates or distributed Redis locks?
