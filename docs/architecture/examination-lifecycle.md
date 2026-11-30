# Examination Lifecycle & Integrity Architecture

## 1. Examination Lifecycle State Machine

```mermaid
stateDiagram-v2
    [*] --> CREATED: Start Exam Request
    CREATED --> IN_PROGRESS: Student Enters & Phone Lock Paired
    IN_PROGRESS --> SUBMITTED: Student Submits / Timer Expires
    IN_PROGRESS --> EXPIRED: Session Abandoned / Hard Timeout
    SUBMITTED --> EVALUATING: Objective Sections Auto-Graded
    EVALUATING --> COMPLETED: AI Evaluation Finalized
    COMPLETED --> [*]
    EXPIRED --> [*]
```

---

## 2. Examination Integrity Guarantees

1. **Authoritative Server Clock:**
   - Client clock timestamps are never used for determining elapsed time or grading validity.
   - The server records `started_at` and `expires_at`. Submissions received after `expires_at + grace_period` are automatically rejected or flagged as late.
2. **Submission Idempotency:**
   - The submission endpoint must accept an `idempotency_key` or use the `attempt_id`.
   - Repeated submission calls return the existing graded outcome without corrupting state or executing redundant grading workflows.
3. **Session Recovery:**
   - If a student's connection drops or browser crashes, reopening the exam fetches the active attempt with remaining time calculated relative to the server clock.
4. **Phone Lock Integration (`/ws/exam-phone-lock`):**
   - Paired smartphone screen must remain active throughout the test.
   - Screen minimization or lock events trigger `BREACH_EVENT` messages, logging risk points in the student's attempt.
