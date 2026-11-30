---
name: ielts-examination-domain
description: Use when implementing or reviewing IELTS exam sessions, Listening, Reading, Writing, timers, answer persistence, submissions, scoring, recovery, and examination integrity.
---

# IELTS Examination Domain Knowledge

This skill provides essential domain models, lifecycle states, business invariants, and assessment mechanics for building and reviewing the examination module of the IELTS platform.

---

## 1. Domain Responsibilities
The examination module owns:
- Examination sessions and active timers.
- Student attempt lifecycle and state transitions.
- Student answer persistence.
- Submission handling and idempotency.
- Scoring orchestration (raw marks to band conversions).
- Examination integrity monitoring (phone-lock state, focus loss, timing signals).

*Separation of Concerns:* Test content authoring/ingestion belongs to the Content/SuperAdmin module; LLM writing evaluation belongs to the AI Evaluation module.

---

## 2. Examination Lifecycle State Machine

An examination attempt must follow an explicit, unidirectional state machine:

```
[ CREATED ] ──► [ IN_PROGRESS ] ──► [ SUBMITTED ] ──► [ EVALUATING ] ──► [ COMPLETED ]
       │                │
       ▼                ▼
   [ EXPIRED ]      [ EXPIRED ]
```

### State Definitions:
- `CREATED`: Attempt initialized, server timer started, questions locked to initial version.
- `IN_PROGRESS`: Student answering questions; answer drafts actively persisted.
- `SUBMITTED`: Student explicitly completed the exam or auto-submitted upon timer expiration. State is immutable; no further answer changes permitted.
- `EVALUATING`: Objective sections (Listening/Reading) auto-graded; Writing tasks dispatched to AI evaluation engine.
- `COMPLETED`: All sections graded, criterion breakdown finalized, band scores recorded, and attempt summary published.
- `EXPIRED`: Student abandoned the session or failed to submit before total duration plus grace period elapsed.

---

## 3. Critical Invariants

1. **Server Time is Authoritative:**
   - The server clock determines start time, expiration time, and submission validity.
   - Client-reported times are treated as untrusted metadata.
2. **Strict Identity Isolation:**
   - A student can only initialize, view, update, or submit their own attempts.
   - Submissions must reject mismatched caller identities.
3. **Attempt Immutability Post-Submission:**
   - Once marked `SUBMITTED`, an attempt's answers and timestamps cannot be altered.
4. **Submission Idempotency:**
   - Multiple duplicate submission calls (due to double-clicks or network retries) must return the existing graded outcome without modifying state or creating duplicate attempts.
5. **Atomic Answer Persistence:**
   - Answer changes must be saved atomically without corrupting sibling questions or previous answers.
6. **Session Recovery Preserves Elapsed Time:**
   - Reopening an in-progress session after network disconnection must calculate remaining time as:
     $$\text{Remaining Time} = \max(0, \text{Expiration Time} - \text{Current Server Time})$$
   - Recovering an exam must never reset or extend the timer.
7. **Content Version Locking:**
   - An active attempt must be pinned to the exact version of the test that existed when the session was created.

---

## 4. Section Specifications & Scoring Mechanics

### 4.1 Listening
- **Structure:** 4 Parts, 40 Questions total (~30 minutes audio).
- **Rule:** Audio track plays once only. Answer spelling must be exact. Word count constraints (e.g. "NO MORE THAN ONE WORD") are strictly enforced.
- **Academic & General Training Band Table (Standard):**
  - 39–40 marks -> Band 9.0
  - 37–38 marks -> Band 8.5
  - 35–36 marks -> Band 8.0
  - 32–34 marks -> Band 7.5
  - 30–31 marks -> Band 7.0
  - 26–29 marks -> Band 6.5
  - 23–25 marks -> Band 6.0
  - 18–22 marks -> Band 5.5
  - 16–17 marks -> Band 5.0

### 4.2 Reading (Academic)
- **Structure:** 3 Passages, 40 Questions total (60 minutes).
- **Academic Band Table:**
  - 39–40 marks -> Band 9.0
  - 37–38 marks -> Band 8.5
  - 35–36 marks -> Band 8.0
  - 33–34 marks -> Band 7.5
  - 30–32 marks -> Band 7.0
  - 27–29 marks -> Band 6.5
  - 23–26 marks -> Band 6.0
  - 19–22 marks -> Band 5.5
  - 15–18 marks -> Band 5.0

### 4.3 Writing
- **Task 1:** >= 150 words (~20 minutes). Visual description.
  - Criteria: Task Achievement (TA), Coherence & Cohesion (CC), Lexical Resource (LR), Grammatical Range & Accuracy (GRA).
- **Task 2:** >= 250 words (~40 minutes). Discursive essay.
  - Criteria: Task Response (TR), Coherence & Cohesion (CC), Lexical Resource (LR), Grammatical Range & Accuracy (GRA).
- **Overall Writing Band Formula:**
  $$\text{Writing Band} = \left(\text{Task 1 Band} \times \frac{1}{3}\right) + \left(\text{Task 2 Band} \times \frac{2}{3}\right)$$

### 4.4 Overall Band Score Rounding Algorithm
Given section bands $L, R, W, S$:
$$\text{Average} = \frac{L + R + W + S}{4}$$
- Fraction ends in $.25 \longrightarrow$ rounds up to $.50$.
- Fraction ends in $.75 \longrightarrow$ rounds up to the next integer $.00$.
- Fraction ends in $.125 \longrightarrow$ rounds down to $.00$.
- Fraction ends in $.625 \longrightarrow$ rounds down to $.50$.
- Fraction ends in $.375 \longrightarrow$ rounds up to $.50$.
- Fraction ends in $.875 \longrightarrow$ rounds up to the next integer $.00$.

---

## 5. Integrity vs. Monitoring
- **Enforced Controls:** Fullscreen locks, server-side timers, Phone Lock WebSocket heartbeat pairing.
- **Monitoring & Telemetry:** Focus loss blur count, tab switches, typing velocity, and AI plagiarism flags.
- **Transparency:** The platform monitors integrity indicators to provide evidence to teachers rather than falsely claiming client-side scripts can completely prevent all offline cheating.
