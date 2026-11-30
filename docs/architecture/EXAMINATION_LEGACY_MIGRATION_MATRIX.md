# Examination Legacy Migration Matrix

> **Audit Date:** November 2026  
> **Scope:** Mapping of all legacy Express.js examination endpoints, controllers, services, and database queries to the new FastAPI Modular Monolith examination module.

---

## 1. Migration Status Key

- **`MIGRATED`**: Endpoint or functionality is fully implemented in FastAPI, enforces modern domain architecture, and is validated by automated integration tests.
- **`PARTIALLY_MIGRATED`**: Endpoint exists or is aliased, but does not support the full range of legacy query filters, sub-resources, or underlying multi-collection schemas.
- **`NOT_MIGRATED`**: Legacy route or capability still only exists in Express.js and has no corresponding FastAPI endpoint.
- **`SUPERSEDED_SECURE`**: Legacy capability intentionally replaced with a hardened, server-authoritative pattern (e.g. replacing client-supplied evaluation bodies with backend objective scoring).

---

## 2. Comprehensive Endpoint Migration Matrix

| Legacy Area | Legacy Route & Method | Legacy File & Function | New FastAPI Route | New Module / Use Case | Business Rule & Security Differences | Test Coverage | Migration Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Listening Tests** | `GET /api/v1/listening-tests` | `listeningTestController.js` $\to$ `listListeningTests` | *None* | *None* | Express supports pagination, status filters (`published`), and part summary calculation. Missing in FastAPI. | Untested | **NOT_MIGRATED** |
| **Listening Tests** | `GET /api/v1/listening-tests/part-groups` | `listeningTestController.js` $\to$ `listListeningPartGroups` | *None* | *None* | Groups listening tests by part number (Parts 1–4) with student progression status. Missing in FastAPI. | Untested | **NOT_MIGRATED** |
| **Listening Tests** | `GET /api/v1/listening-tests/:testId` | `listeningTestController.js` $\to$ `getListeningTestById` | *None* (only internal `content_repo.get_test_snapshot`) | *None* | Express delivered test parts, block IDs, and questions to student. In FastAPI, content is only accessible via `POST /examinations/attempts/start`. | Untested via public GET | **PARTIALLY_MIGRATED** |
| **Listening Tests** | `GET /api/v1/listening-tests/:testId/parts/:partNumber` | `listeningTestController.js` $\to$ `getListeningTestPartById` | *None* | *None* | Loads isolated part metadata and block references for by-part student practice. | Untested | **NOT_MIGRATED** |
| **Listening Tests** | `POST /api/v1/listening-tests/:testId/submit` | `listeningTestController.js` $\to$ `submitListeningTestAttempt` | `POST /api/v1/listening-tests/{test_id}/submit` (legacy alias) & `POST /api/v1/examinations/attempts/{id}/submit` | `examinations` $\to$ `SubmitExaminationAttemptUseCase` | **SUPERSEDED_SECURE:** Legacy accepted client-graded `req.body.evaluation`. FastAPI ignores client evaluation, grades objectively on backend, converts to Band score, and updates `study_activities`. | `test_legacy_listening_submit_endpoint_compatibility`, `test_authoritative_backend_scoring_and_band_conversion` | **MIGRATED** |
| **Listening Blocks** | `GET /api/v1/listening-blocks/families` | `listeningBlockController.js` $\to$ `listListeningQuestionFamilies` | *None* | *None* | Lists distinct question families available in listening blocks collection. | Untested | **NOT_MIGRATED** |
| **Listening Blocks** | `GET /api/v1/listening-blocks/practice` | `listeningBlockController.js` $\to$ `listListeningPracticeBlocks` | *None* | *None* | Filters practice blocks by question family and block type. | Untested | **NOT_MIGRATED** |
| **Listening Blocks** | `GET /api/v1/listening-blocks/:blockId` | `listeningBlockController.js` $\to$ `getListeningBlockById` | *None* (accessible as practice attempt via `POST /examinations/attempts/start`) | `content_repo._get_listening_snapshot` | Express returned raw block document with answers visible. FastAPI only loads block into sanitized attempt snapshot. | Untested via raw GET | **PARTIALLY_MIGRATED** |
| **Listening Blocks** | `POST /api/v1/listening-blocks/:blockId/submit` | `listeningBlockController.js` $\to$ `submitListeningBlockAttempt` | `POST /api/v1/examinations/attempts/{id}/submit` | `examinations` $\to$ `SubmitExaminationAttemptUseCase` | Express saved directly to `listening_attempts` with client evaluation. FastAPI records in `examination_attempts`. | Tested via examinations attempt lifecycle | **PARTIALLY_MIGRATED** |
| **Listening Blocks** | `GET /api/v1/listening-blocks/:blockId/attempts/latest` | `listeningBlockController.js` $\to$ `getLatestListeningBlockAttempt` | `GET /api/v1/examinations/attempts/active` | `examinations` $\to$ `GetActiveAttemptUseCase` | Express queried `listening_attempts` for completed blocks; FastAPI returns in-flight active session. | Tested via `test_session_recovery_and_timer_preservation` | **PARTIALLY_MIGRATED** |
| **Listening Audio** | `GET /api/v1/listening-blocks/:blockId/audio` | `listeningBlockController.js` $\to$ `streamListeningBlockAudio` | `GET /api/v1/listening-blocks/{block_id}/audio` & `GET /api/v1/examinations/audio/{audio_id}` | `examinations` $\to$ `stream_audio_response` | Implements HTTP 206 Partial Content, Content-Range, Accept-Ranges: bytes, and HTTP 416 Range Not Satisfiable from `listening_audios`. | `test_audio_delivery_compatibility_and_range_requests` | **MIGRATED** |
| **Reading Tests** | `GET /api/v1/reading/full-tests` | `readingController.js` $\to$ `listFullReadingTests` | *None* | *None* | Enumerates published 3-passage full reading tests with student progression status. Missing in FastAPI. | Untested | **NOT_MIGRATED** |
| **Reading Tests** | `GET /api/v1/reading/full-tests/:testId` | `readingController.js` $\to$ `getFullReadingTestById` | *None* | *None* | Hydrates full reading test with linked passages and question blocks. Missing in FastAPI. | Untested | **NOT_MIGRATED** |
| **Reading Tests** | `POST /api/v1/reading/full-tests/:testId/submit` | `readingController.js` $\to$ `submitFullReadingTestAttempt` | `POST /api/v1/examinations/attempts/{id}/submit` | `examinations` $\to$ `SubmitExaminationAttemptUseCase` | **SUPERSEDED_SECURE:** Express blindly accepted `req.body.evaluation`. FastAPI grades objectively on backend. Legacy alias route `POST /api/v1/reading/full-tests/{testId}/submit` is missing in FastAPI. | Tested in domain scoring, but route alias missing | **PARTIALLY_MIGRATED** |
| **Reading Passages** | `GET /api/v1/reading/passages-with-blocks` | `readingController.js` $\to$ `listReadingPassagesWithBlocks` | *None* | *None* | Aggregates passages with embedded blocks for by-passage student practice. Missing in FastAPI. | Untested | **NOT_MIGRATED** |
| **Reading Practice** | `GET /api/v1/reading/practice` | `readingController.js` $\to$ `listReadingPracticeGroups` | *None* | *None* | Family-level reading practice filtering. Missing in FastAPI. | Untested | **NOT_MIGRATED** |
| **Results Center** | `GET /api/v1/students/me/results` | `studentController.js` $\to$ `listMyResultsCenterGroups` | *None* | *None* | Returns student's historical results grouped by task type and test ID. | Untested | **NOT_MIGRATED** |
| **Results Center** | `GET /api/v1/students/me/results/:taskGroupId/attempts` | `studentController.js` $\to$ `listMyResultsCenterTaskAttempts` | *None* | *None* | Returns attempt history list for a specific exam or task group. | Untested | **NOT_MIGRATED** |
| **Results Center** | `GET /api/v1/students/me/results/:taskGroupId/attempts/:attemptRef` | `studentController.js` $\to$ `getMyResultsCenterAttemptDetail` | `GET /api/v1/examinations/attempts/{attempt_id}/result` | `examinations` $\to$ `GetAttemptResultUseCase` | Returns graded question review and band score. In FastAPI, access is via attempt UUID instead of compound taskGroupId + attemptRef. | Tested in `test_authoritative_backend_scoring_and_band_conversion` | **PARTIALLY_MIGRATED** |
| **Teacher Review** | `GET /api/v1/teacher/classes/:classId/students/:studentId/attempts` | `teacherClassController.js` $\to$ `getTeacherClassStudentAttempts` | `GET /api/v1/teacher/classes/{class_id}/students/{student_id}/attempts` | `examinations` $\to$ `GetTeacherStudentAttemptsUseCase` | Validates teacher classroom ownership; returns up to 120 past attempts with raw scores and bands. | `test_teacher_examination_review_endpoints` | **MIGRATED** |
| **Teacher Review** | `GET /api/v1/teacher/students/:studentId/attempts` | `teacherStudentDirectoryController.js` $\to$ `getTeacherStudentAttempts` | *None* | *None* | Organization-wide teacher directory attempt query. Missing in FastAPI. | Untested | **NOT_MIGRATED** |
| **Teacher Review** | `GET /api/v1/teacher/students/:studentId/attempts/:attemptId` | `teacherStudentDirectoryController.js` $\to$ `getTeacherStudentAttemptDetail` | `GET /api/v1/teacher/students/{student_id}/attempts/{attempt_id}` | `examinations` $\to$ `GetTeacherAttemptDetailUseCase` | Allows teacher to inspect full student attempt including questions, answers, and evaluation details. | `test_teacher_examination_review_endpoints` | **MIGRATED** |
| **Teacher Review** | `GET /api/v1/teacher/classes/:classId/assignments/:assignmentId/results` | `teacherClassController.js` $\to$ *aggregate assignment attempts* | `GET /api/v1/teacher/classes/{class_id}/assignments/{assignment_id}/results` | `examinations` $\to$ `GetTeacherAssignmentResultsUseCase` | Aggregates all student attempts for a homework assignment, including average score and per-student details. | `test_teacher_examination_review_endpoints` | **MIGRATED** |
| **Phone-Lock Guard** | `WS /ws/exam-phone-lock` | `examPhoneLockWs.js` $\to$ WebSocket Server | *None* | *None* | Real-time WebSocket pairing between student desktop exam window and mobile phone lock heartbeat. | Untested | **NOT_MIGRATED** |

---

## 3. Key Findings & Architectural Gaps

1. **Content Browsing Endpoints Not Ported:**
   - The new `examinations` module successfully handles session initiation, in-flight answer saving, timer expiration, objective scoring, and result retrieval.
   - However, the catalog/library browsing endpoints (`GET /listening-tests`, `GET /listening-blocks`, `GET /reading/full-tests`, `GET /reading/passages-with-blocks`) were not ported to FastAPI. The frontend currently relies on Express to populate test catalogs and practice lists.

2. **Audio Streaming Implemented in FastAPI (Phase 5.2):**
   - Listening tests require audio delivery via `GET /api/v1/listening-blocks/:blockId/audio`.
   - FastAPI now supports byte-range requests (`Range: bytes=start-end`, `206 Partial Content`, `Content-Range`) directly from `listening_audios` (and `/examinations/audio/{audio_id}`), enabling progressive playback and HTML5 audio player scrubbing.
   - Long-term storage plan (ADR-012) will transition binary MP3s from MongoDB BSON to S3-compatible object storage (Cloudflare R2/MinIO/AWS S3).

3. **Teacher Review Endpoints Implemented in FastAPI (Phase 5.2):**
   - Teachers can view student examination attempts via `GET /api/v1/teacher/classes/{classId}/students/{studentId}/attempts`.
   - Teachers can inspect detailed attempt breakdowns via `GET /api/v1/teacher/students/{studentId}/attempts/{attemptId}`.
   - Teachers can view assignment-wide cohort statistics via `GET /api/v1/teacher/classes/{classId}/assignments/{assignmentId}/results`.
