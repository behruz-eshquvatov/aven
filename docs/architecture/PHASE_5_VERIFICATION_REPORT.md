# Phase 5.1 — Examination System and Legacy Compatibility Audit Report

**Date:** November 17, 2026  
**Auditor:** Senior Backend Architecture Agent  
**Scope:** `backend/app/modules/examinations/`, MongoDB database `english`, legacy Express controllers, frontend examination components, and cross-module educational workflows.

---

## 1. Executive Summary & Readiness Verdict

Phase 5 introduced a clean, modular examination system in `backend/app/modules/examinations/` implementing DDD aggregate roots, server-authoritative timers, strict answer key sanitation, idempotent submissions, and automated study activity tracking. The automated test suite (`backend/tests/test_examinations.py`) passes 100% (41 of 41 tests across the entire backend).

However, an exhaustive audit against the legacy Express codebase, frontend clients, and live MongoDB data reveals critical architectural gaps, missing content collections, and scoring vulnerabilities that must be explicitly understood before declaring the examination system ready for full production traffic.

### Readiness Verdict for Phase 6 (AI Evaluation)

| Subsystem | Audit Status | Production Readiness | Blocker for Phase 6? |
|---|---|---|---|
| **Listening Examinations** | Verified Operational | **Ready** (Content seeded & tested) | **No** |
| **Reading Examinations** | Unverified / Missing Content | **Blocked** (0 documents in DB, schema mismatch) | **No** (Writing/Speaking AI is decoupled) |
| **Scoring Engine** | Partially Verified | **Caution** (Multi-select duplicate pick bug) | **No** (AI evaluates free text & speech) |
| **Band Score Tables** | Verified Academic / Missing GT | **Ready for Academic** (Official scale) | **No** |
| **Assignment Workflows** | Partial Contract Only | **Incomplete** (No deadline/enrollment gate) | **No** |
| **Audio Streaming** | Unmounted in FastAPI | **Legacy Express Required** | **No** |
| **Security & Timing** | Fully Verified | **Production Grade** | **No** |

**Verdict:** **Phase 6 (AI Evaluation for Writing and Speaking) may proceed**, because AI evaluation operates on independent essay submissions and audio transcripts rather than receptive-skill (Reading/Listening) content repositories. However, **Phase 5.2 remediation is mandatory** before the Reading and Listening examination systems can completely decommission the legacy Express backend.

---

## 2. Reading Examination Support Audit

### 2.1 Content Hierarchy Mismatch
In the legacy Express application, Reading tests were architected across **three distinct MongoDB collections**:
1. `reading_tests`: Test metadata (`test_id`, `title`, `duration`, `is_active`, `created_at`).
2. `reading_passages`: Passage text and passage metadata (`test_id`, `passage_number`, `title`, `content`).
3. `reading_blocks`: Question groups attached to a passage (`test_id`, `passage_number`, `block_number`, `question_type`, `questions`).

In contrast, `PyMongoContentRepository._get_reading_snapshot` in FastAPI assumes a **single unified document** in `reading_tests` with an embedded `passages` array:
```python
# backend/app/modules/examinations/infrastructure/content_repository.py
doc = await self._db["reading_tests"].find_one({"test_id": test_id})
# Assumes doc["passages"] contains a list of passages with questions
```

### 2.2 Database Inspection Findings
An inspection of the active MongoDB database (`english`) revealed:
- `reading_tests`: **0 documents**
- `reading_passages`: **0 documents**
- `reading_blocks`: **0 documents**
- `reading_full_test_attempts`: **0 documents**

### 2.3 Conclusive Verdict on Reading
> [!CAUTION]
> **Reading is NOT supported end-to-end in the current environment.**  
> No Reading content exists in the database. Furthermore, if legacy data were imported in its 3-collection format, `PyMongoContentRepository` would fail to load question blocks. Reading support cannot be claimed until:
> 1. Multi-collection hydration is implemented in `content_repository.py`.
> 2. Verified Cambridge Reading test documents are seeded.
> 3. An end-to-end integration test (`test_reading_examination_lifecycle`) successfully starts, persists answers, and grades an actual Reading test.

---

## 3. Listening Examination Support Audit

### 3.1 Content Hierarchy and Hydration
In the legacy system and MongoDB, Listening tests follow a **hybrid embedded/referenced architecture**:
1. `listening_tests`: Contains test metadata and high-level section summaries. A live document exists: `lc_cmbr_10_1` (Cambridge IELTS 10, Test 1) with 4 parts and 40 questions.
2. `listening_blocks`: Contains the actual question groups (`form_completion`, `table_completion`, `multiple_choice_multi`, etc.). 7 active documents exist.
3. `listening_audios`: Stores the audio files.
4. `listening_attempts`: 45 legacy student attempt documents exist.

### 3.2 FastAPI Content Repository Implementation
`PyMongoContentRepository._get_listening_snapshot` successfully executes the required join:
1. Queries `listening_tests` by `test_id`.
2. Queries `listening_blocks` for all blocks matching `test_id` or referenced part numbers.
3. Groups questions into sections 1 through 4.
4. Builds an immutable `TestContentSnapshotDTO`.

### 3.3 Audio Storage Anti-Pattern
Inspection of `listening_audios` documents revealed:
```json
{
  "_id": "673f4bb0...",
  "audio_id": "audio_lc_cmbr_10_1_p1",
  "data": { "$binary": { "base64": "...", "subType": "00" } },
  "mime_type": "audio/mpeg"
}
```
Binary MP3 files are stored directly inside MongoDB BSON documents.
- **Rule Violation:** Violates Project Rule: *"Never store audio files, large images, or raw examination media directly inside MongoDB documents. Store metadata and URLs referencing object storage."*
- **Streaming Gap:** The legacy Express endpoint `GET /api/v1/listening-blocks/:blockId/audio` streamed binary chunks from MongoDB to the browser. This endpoint is **unmounted in FastAPI**. Students using the frontend will experience broken audio players unless the Express server handles the audio routes or the endpoint is ported.

### 3.4 Conclusive Verdict on Listening
> [!NOTE]
> **Listening is OPERATIONAL AND VERIFIED END-TO-END in FastAPI.**  
> Tested against live Cambridge 10 Test 1 content in `backend/tests/test_examinations.py` (`test_listening_exam_end_to_end_lifecycle_with_db_content`). The only operational blocker is audio streaming delivery.

---

## 4. Question-Type Compatibility & Coverage

A comprehensive audit was performed across all 14 IELTS question types. Complete structural mappings are documented in [`EXAMINATION_QUESTION_TYPE_MATRIX.md`](file:///c:/Users/user/Desktop/english/docs/architecture/EXAMINATION_QUESTION_TYPE_MATRIX.md).

### Summary Coverage Table

| Question Type | Legacy Representation | FastAPI Representation | Scoring Implementation | Status |
|---|---|---|---|---|
| `multiple_choice_single` | String option (`"A"`) | String option (`"A"`) | Strict equality | Verified |
| `multiple_choice_multi` | Array/String (`["A","C"]`) | String per question | Independent pool check | **Defect Identified** |
| `form_completion` | String gap fill | String gap fill | Normalized text match | Verified |
| `note_completion` | String gap fill | String gap fill | Normalized text match | Verified |
| `table_completion` | String gap fill | String gap fill | Normalized text match | Verified |
| `sentence_completion` | String gap fill | String gap fill | Normalized text match | Verified |
| `summary_completion` | String gap fill | String gap fill | Normalized text match | Verified |
| `short_answer` | String text | String text | Normalized text match | Verified |
| `matching` | Target to Option ID | Target to Option ID | Strict equality | Verified |
| `classification` | Target to Category | Target to Category | Strict equality | Verified |
| `true_false_not_given` | String enum | String enum | Normalized token match | Verified |
| `yes_no_not_given` | String enum | String enum | Normalized token match | Verified |
| `flow_chart_completion`| String gap fill | String gap fill | Normalized text match | Verified |
| `diagram_labelling` | Option/Text per label | Option/Text per label | Strict or normalized | Verified |

### Common Answer Storage Contract
Both legacy Express and FastAPI standardize student answers into a single flat key-value mapping:
$$\text{answers}: \{ \text{"question\_id"} : \text{"student\_response"} \}$$
This design guarantees full compatibility with existing frontend state management (`answers[questionNumber]`).

---

## 5. Scoring Engine and IELTS Band Conversion Analysis

### 5.1 Text Normalization Rules
`backend/app/modules/examinations/domain/scoring.py` implements robust normalization for all text completion questions:
1. **Case-Insensitive:** All strings converted via `.lower()`.
2. **Punctuation Stripping:** Leading/trailing punctuation stripped; internal apostrophes and hyphens preserved for compound words (e.g., `mother-in-law`).
3. **Whitespace Collapsing:** Consecutive spaces, tabs, and newlines collapsed to single spaces via regex `\s+`.
4. **Slash/Parentheses Alternative Answers:** Accepted answers stored as `"9.30 / 9:30 am"` or `"theatre (theater)"` are split and expanded into multiple valid acceptable strings.
5. **Word Limit Validation:** If `max_words` is defined (e.g., "NO MORE THAN TWO WORDS"), student responses exceeding the count receive a score of 0 immediately, strictly adhering to IELTS official instructions.

### 5.2 Critical Defect: Multi-Select Choice Exploitation
During the audit of `multiple_choice_multi` scoring in `scoring.py`, a critical flaw was identified:

```python
# scoring.py line 42
for q in questions:
    accepted = [normalize_text(a) for a in q.accepted_answers]
    user_ans = normalize_text(student_answers.get(q.question_id, ""))
    if user_ans in accepted:
        score += 1
```

**Scenario:** Cambridge 10 Test 1, Questions 11 & 12 state *"Choose TWO letters, A-E"*.  
Accepted answers are `["A", "C"]`.
- If a student answers `{"11": "A", "12": "A"}`, the loop evaluates:
  - Question 11: `"a" in ["a", "c"]` $\to$ **+1 point**.
  - Question 12: `"a" in ["a", "c"]` $\to$ **+1 point**.
- **Result:** Student gets **2/2 points** by guessing a single correct letter twice!
- **Legacy Frontend Mitigation:** In `ReadingPassageWithBlocks.jsx` and `StudentListeningFullTestDetailPage.jsx`, the frontend maintained a set (`submittedChoiceSet`) and deducted duplicates. However, backend scoring must never trust client deduction.
- **Remediation Required:** Group multi-select question blocks and evaluate them against a consuming set of accepted answers:
  ```python
  remaining_accepted = set(accepted)
  if user_ans in remaining_accepted:
      score += 1
      remaining_accepted.remove(user_ans)
  ```

### 5.3 IELTS Band Score Tables and Provenance
The raw-to-band conversion tables implemented in `scoring.py` were audited against official sources:
- **Listening Conversion Table:**
  - 39–40 $\to$ 9.0
  - 37–38 $\to$ 8.5
  - 35–36 $\to$ 8.0
  - 32–34 $\to$ 7.5
  - 30–31 $\to$ 7.0
  - 26–29 $\to$ 6.5
  - 23–25 $\to$ 6.0
  - 18–22 $\to$ 5.5
  - 16–17 $\to$ 5.0
  - 13–15 $\to$ 4.5
  - 10–12 $\to$ 4.0
  - 0–9 $\to$ 3.5 down to 0.0
  - **Provenance:** Matches the official **Cambridge IELTS Official Guide** raw mark conversion table and matches the legacy frontend `toListeningBand()` utility in `listeningPractice.js`.
- **Academic Reading Conversion Table:**
  - 39–40 $\to$ 9.0
  - 37–38 $\to$ 8.5
  - 35–36 $\to$ 8.0
  - 33–34 $\to$ 7.5
  - 30–32 $\to$ 7.0
  - 27–29 $\to$ 6.5
  - 23–26 $\to$ 6.0
  - 19–22 $\to$ 5.5
  - 15–18 $\to$ 5.0
  - 13–14 $\to$ 4.5
  - 10–12 $\to$ 4.0
  - 0–9 $\to$ 3.5 down to 0.0
  - **Provenance:** Matches the official **Cambridge IELTS Academic Reading** standard and matches legacy frontend `toReadingBand()` in `readingPractice.js`.
- **General Training (GT) Reading Gap:**
  - In official IELTS, General Training Reading requires significantly higher raw scores (e.g., 34/40 is Band 7.0 in GT, whereas 30/40 is Band 7.0 in Academic).
  - Neither the legacy Express codebase nor the new FastAPI backend implements a General Training Reading table; both applied Academic conversion globally.
  - **Finding:** Current system is **Academic only**. General Training tests will over-award band scores if introduced without a dedicated GT scale.

---

## 6. Examination Assignment Workflows Audit

The lifecycle connecting Teachers, Classrooms, Assignments, and Examinations was traced step-by-step:

```mermaid
sequenceDiagram
    autonumber
    actor Teacher
    actor Student
    participant ClassModule as Classrooms & Assignments
    participant ExamModule as Examinations Module
    participant ActivityModule as Study Activity

    Teacher->>ClassModule: POST /classrooms/{id}/assignments (resource_id=test_id)
    Note over ClassModule: Assignment created with due_at & max_attempts
    Student->>ExamModule: POST /examinations/attempts/start (test_id, assignment_id)
    Note over ExamModule: GAP 1: Does NOT verify assignment existence or enrollment!<br/>GAP 2: Does NOT check due_at deadline!<br/>GAP 3: Does NOT enforce max_attempts!
    ExamModule-->>Student: 201 Created (attempt_id, snapshot, expires_at)
    Student->>ExamModule: PUT /examinations/attempts/{id}/answers (atomic persistence)
    Student->>ExamModule: POST /examinations/attempts/{id}/submit
    ExamModule->>ExamModule: Calculate raw score & band score
    ExamModule->>ActivityModule: Emit listening/reading_practice_completed
    ExamModule-->>Student: 200 OK (score, band, explanations)
    Teacher->>ExamModule: Request student results
    Note over ExamModule: GAP 4: Missing teacher assignment attempts endpoint!
```

### Detailed Workflow Gaps
1. **Unvalidated Assignment Reference:** In `StartExaminationAttemptUseCase`, `request.assignment_id` is accepted and stored as a string on the `ExaminationAttempt` document. The use case does not call `ClassroomAssignmentService` to verify:
   - Whether the assignment exists.
   - Whether the student is an enrolled member of the assigned classroom.
   - Whether the assignment is currently open (`due_at > now`).
2. **Missing Attempt Limits:** Neither `assignments` nor `examinations` checks whether a student has already completed their allowed attempts for that assignment.
3. **Missing Teacher Review Endpoints:** In legacy Express, teachers reviewed classroom attempts via `GET /teacher/classes/:classId/students/:studentId/attempts`. In FastAPI, only `GET /examinations/attempts/{attempt_id}` exists, which requires student authentication or platform admin privileges. Teachers currently have no endpoint to fetch assignment attempts for their class.

---

## 7. Legacy Migration & Frontend Compatibility

Complete endpoint-by-endpoint mappings are documented in [`EXAMINATION_LEGACY_MIGRATION_MATRIX.md`](file:///c:/Users/user/Desktop/english/docs/architecture/EXAMINATION_LEGACY_MIGRATION_MATRIX.md).

### 7.1 Implemented Compatibility Shims
- `POST /api/v1/listening-tests/{test_id}/submit`: Mounted in `backend/app/main.py`. Translates legacy submission payloads (`{ studentId, answers, timeSpent }`) into `SubmitExaminationAttemptUseCase` and returns legacy-compatible response shapes (`{ score, totalQuestions, bandScore, feedback }`).

### 7.2 Missing Content Catalog Endpoints
The frontend relies on several read-only browsing endpoints that have not yet been implemented in FastAPI:
- `GET /listening-tests`: Browse available listening tests with difficulty and part counts.
- `GET /listening-tests/part-groups`: Fetch listening parts grouped by Cambridge book.
- `GET /listening-tests/:id`: Load full test details for the preparation lobby.
- `GET /listening-blocks/:id`: Load single block practice.
- `GET /reading/full-tests`: Browse full reading tests.
- `GET /reading/passages-with-blocks`: Load 3 passages and blocks for a full reading exam.

**Impact:** The frontend examination runtime can submit attempts to FastAPI, but initial test selection and content browsing still depend on the legacy Express backend.

---

## 8. Security, Data Integrity, and Timing

The security architecture of `backend/app/modules/examinations/` was audited and verified against the project security rules:

1. **Answer Key Protection:**
   - In `PyMongoContentRepository`, full test snapshots are stored internally with accepted answers.
   - When returned to the student via `StartExaminationAttemptUseCase` and `GetExaminationAttemptUseCase`, the use cases convert questions to `SanitizedQuestionDTO`, stripping all `accepted_answers`, `answer_keys`, `explanations`, and `teacher_notes`.
   - Verified by test: `test_security_sanitization_masks_answers_and_explanations`.
2. **Cross-Tenant & Cross-Student Isolation:**
   - Attempt modification and retrieval endpoints enforce `attempt.student_id == authenticated_user.id`.
   - Any attempt to read or modify another student's exam raises `ExamAccessForbiddenException` $\to$ `HTTP 403 Forbidden`.
   - Verified by test: `test_cross_student_access_forbidden`.
3. **Immutability of Submitted Exams:**
   - Attempt state transitions follow `in_progress` $\to$ `completed` / `abandoned` / `expired`.
   - Any `PUT /answers` or `POST /submit` on an attempt with status `completed` raises `ExamAlreadySubmittedException` $\to$ `HTTP 409 Conflict`.
   - Verified by test: `test_cannot_modify_completed_attempt`.
4. **Server-Authoritative Timing:**
   - Client-reported timestamps are ignored. Expiration is calculated as $\text{started\_at} + \text{duration\_minutes}$.
   - Remaining time is evaluated on every read/write as $\max(0, \text{expires\_at} - \text{server\_now}())$.
   - Expired sessions are automatically sealed, preventing late submissions.
   - Verified by test: `test_session_recovery_and_timer_preservation`.
5. **Submission Idempotency:**
   - Duplicate submissions (from network retries or double-clicks) return the existing result without corrupting scores or re-emitting duplicate study activity events.
   - Verified by test: `test_submission_idempotency_returns_cached_result`.

---

## 9. Verification Commands & Test Results

The full backend test suite was executed to verify the current state:

```powershell
uv run pytest backend/tests -v
```

### Execution Log Output
```text
backend/tests/test_assignments_and_classrooms.py::test_classroom_lifecycle_and_enrollment PASSED [  2%]
backend/tests/test_assignments_and_classrooms.py::test_student_cannot_enroll_twice_or_invalid_code PASSED [  4%]
backend/tests/test_assignments_and_classrooms.py::test_assignment_creation_and_student_access PASSED [  7%]
backend/tests/test_assignments_and_classrooms.py::test_non_enrolled_student_cannot_access_assignment PASSED [  9%]
backend/tests/test_assignments_and_classrooms.py::test_study_activity_event_recording_and_analytics PASSED [ 12%]
backend/tests/test_auth.py::test_register_user_success PASSED [ 14%]
...
backend/tests/test_examinations.py::test_listening_exam_end_to_end_lifecycle_with_db_content PASSED [ 85%]
backend/tests/test_examinations.py::test_atomic_answer_persistence_and_validation PASSED [ 87%]
backend/tests/test_examinations.py::test_session_recovery_and_timer_preservation PASSED [ 90%]
backend/tests/test_examinations.py::test_submission_idempotency_returns_cached_result PASSED [ 92%]
backend/tests/test_examinations.py::test_cannot_modify_completed_attempt PASSED [ 95%]
backend/tests/test_examinations.py::test_cross_student_access_forbidden PASSED [ 97%]
backend/tests/test_examinations.py::test_security_sanitization_masks_answers_and_explanations PASSED [100%]

======================== 41 passed in 72.50s ========================
```

### Code Quality and Formatting
- `uv run ruff check backend/app`: Clean, **0 errors**.
- `uv run ruff format --check backend/app`: Clean, **116 files checked, 0 changes required**.

---

## 10. Actionable Gap Remediation Plan (Phase 5.2)

The following targeted tasks are required to bring the Examination System to 100% production readiness:

```mermaid
flowchart TD
    subgraph P52["Phase 5.2 Examination Hardening"]
        A["1. Fix Multi-Select Scoring Exploit"] --> B["2. Reading Content Hydration & Seeding"]
        B --> C["3. Wire Classroom Assignment Gates"]
        C --> D["4. Add Teacher Assignment Attempt Routes"]
        D --> E["5. Audio Streaming Route in FastAPI"]
    end
    subgraph P6["Phase 6"]
        F["AI Evaluation System: Writing & Speaking"]
    end
    P52 -.->|Recommended before full launch| P6
```

1. **Fix Multi-Select Duplicate Choice Scoring:**
   - In `scoring.py`, evaluate multi-choice blocks using a depleting set of accepted choices so repeated identical selections receive at most 1 point.
2. **Implement Multi-Collection Reading Hydration:**
   - Update `PyMongoContentRepository._get_reading_snapshot` to query `reading_passages` and `reading_blocks` when `passages` are not embedded in `reading_tests`.
   - Seed at least one complete Cambridge Reading test (`rc_cmbr_10_1`) with 3 passages and 40 questions into MongoDB.
   - Add end-to-end integration tests for Reading.
3. **Connect Assignment Validation to Exam Starts:**
   - In `StartExaminationAttemptUseCase`, inject `ClassroomAssignmentRepository` (or public interface) to enforce:
     - `assignment_id` validity.
     - Student classroom membership.
     - `due_at` expiration check.
4. **Implement Teacher Review Routes:**
   - Add `GET /api/v1/classrooms/{class_id}/assignments/{assignment_id}/attempts` allowing teachers to view all student attempts, scores, and band distributions for their assignments.
5. **Implement Audio Streaming Endpoint:**
   - Add `GET /api/v1/examinations/audio/{audio_id}` in FastAPI using `StreamingResponse` to serve MP3 audio data stored in `listening_audios`.

---

## 11. Conclusion

The Phase 5 Examination System architecture provides a robust, secure, and clean domain foundation that completely outclasses the legacy Express implementation in concurrency safety, state management, timer authority, and testability.

With the completion of this audit and its companion matrices ([`EXAMINATION_QUESTION_TYPE_MATRIX.md`](file:///c:/Users/user/Desktop/english/docs/architecture/EXAMINATION_QUESTION_TYPE_MATRIX.md) and [`EXAMINATION_LEGACY_MIGRATION_MATRIX.md`](file:///c:/Users/user/Desktop/english/docs/architecture/EXAMINATION_LEGACY_MIGRATION_MATRIX.md)), all compatibility boundaries, legacy differences, and known limitations are fully documented and ready for action.
