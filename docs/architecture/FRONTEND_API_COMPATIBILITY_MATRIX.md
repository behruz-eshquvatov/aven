# Frontend API Compatibility Matrix

> **Audit Date:** November 17, 2026  
> **Scope:** Full inventory of all network requests, endpoints, data payloads, headers, cookies, and response expectations across the React frontend (`client/src/`), audited against the FastAPI modular monolith backend.  

---

## 1. Global Frontend Networking & Protocol Contract

### 1.1 Base URL & Environment Configuration
- **Configuration:** `client/src/lib/apiClient.js` computes `API_BASE_URL` from `import.meta.env.VITE_API_BASE_URL || "/api/v1"`.
- **Target Port / Proxy:** In development, Vite dev server (`http://localhost:5173`) proxies `/api` and `/ws` to backend (`http://localhost:5000` or `http://127.0.0.1:8000`).
- **Compatibility Status:** Fully compatible with FastAPI which mounts all API routers under `/api/v1`.

### 1.2 Authentication Headers & Token Refresh Lifecycle
- **Access Tokens:** Signed Bearer JWT stored in browser memory/session via `client/src/lib/authSession.js`. Injected into `Authorization: Bearer <token>` on all authenticated calls.
- **Refresh Tokens:** Transmitted via secure `HttpOnly`, `SameSite=Strict` cookie (`refreshToken`).
- **Automatic Refresh Interceptor:** `apiClient.js` intercepts HTTP `401 Unauthorized`. If retried is false, it halts queued requests, calls `POST /api/v1/auth/refresh`, updates the in-memory access token, and retries the original request.
- **Compatibility Status:** **100% COMPATIBLE.** FastAPI's `app.modules.identity` matches this exact refresh token rotation cookie lifecycle, returning `{ "accessToken": "...", "user": { ... } }`.

### 1.3 Error Handling & Status Code Conventions
- The frontend `toApiError(response, body)` helper expects:
  - `status`: HTTP status code (e.g. 400, 401, 403, 404, 409, 422, 500).
  - `message`: Human-readable error description in `body.message` or `body.detail`.
  - `errors`: Array of validation error objects `{ field, message }` in `body.errors`.
- **Compatibility Status:** **100% COMPATIBLE.** FastAPI central error handlers in `app/core/error_handlers.py` normalize all standard exceptions into `{ "message": "...", "errors": [...], "status": ... }`.

---

## 2. Comprehensive Frontend Endpoint Compatibility Table

| Frontend Consumer File | Frontend Method / Function | HTTP Method & Path | Request Body / Query Params | Expected Response Structure | Current Backend Handling | Compatibility Status | Blockers & Action Required |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `authSession.js` | `checkEmail` | `POST /auth/check-email` | `{ "email": string }` | `{ "available": boolean }` | FastAPI `POST /api/v1/auth/check-email` | **COMPATIBLE** | None. Tested and verified. |
| `authSession.js` | `startRegister` | `POST /auth/register/start` | `{ "email": string, "fullName": string }` | `{ "message": string, "step": "verify_otp" }` | FastAPI `POST /api/v1/auth/register/start` | **COMPATIBLE** | None. Dispatches 6-digit email OTP. |
| `authSession.js` | `verifyRegisterOtp` | `POST /auth/register/verify-otp` | `{ "email": string, "otp": string, "password": string, "role": string, "organizationId"?: string }` | `{ "message": string, "accessToken": string, "user": UserDTO }` + Set-Cookie | FastAPI `POST /api/v1/auth/register/verify-otp` | **COMPATIBLE** | None. Sets cookie, returns JWT. |
| `authSession.js` | `login` | `POST /auth/login` | `{ "email": string, "password": string }` | `{ "message": string, "accessToken": string, "user": UserDTO }` + Set-Cookie | FastAPI `POST /api/v1/auth/login` | **COMPATIBLE** | None. Verified Argon2id & legacy Bcrypt. |
| `authSession.js` | `logout` | `POST /auth/logout` | None | `{ "message": "Logged out successfully" }` + Clear-Cookie | FastAPI `POST /api/v1/auth/logout` | **COMPATIBLE** | None. Clears cookie and revokes session. |
| `authSession.js` | `getCurrentUser` | `GET /auth/me` | None (Bearer JWT) | `{ "user": UserDTO }` | FastAPI `GET /api/v1/auth/me` | **COMPATIBLE** | None. Returns role and tenant context. |
| `authSession.js` | `forgotPassword` | `POST /auth/forgot-password` | `{ "email": string }` | `{ "message": string }` | FastAPI `POST /api/v1/auth/forgot-password` | **COMPATIBLE** | None. Verified. |
| `authSession.js` | `verifyResetToken` | `POST /auth/reset-password/verify` | `{ "email": string, "token": string }` | `{ "valid": boolean }` | FastAPI `POST /api/v1/auth/reset-password/verify` | **COMPATIBLE** | None. Verified. |
| `authSession.js` | `resetPassword` | `POST /auth/reset-password` | `{ "email": string, "token": string, "password": string }` | `{ "message": string }` | FastAPI `POST /api/v1/auth/reset-password` | **COMPATIBLE** | None. Verified. |
| `TeacherRegistrationPage.jsx` | `searchOrganizations` | `GET /organizations/search?q=...` | Query `q` (string) | `{ "organizations": [ { "_id", "name", "slug" } ] }` | FastAPI `GET /api/v1/organizations/search` | **COMPATIBLE** | None. Verified. |
| `studentService.js` | `getMyProfile` | `GET /students/me/profile` | None (Bearer JWT) | `{ "profile": { "id", "userId", "bio", "targetBand", "phoneExemption", ... } }` | FastAPI `GET /api/v1/students/me/profile` | **COMPATIBLE** | None. Verified. |
| `studentService.js` | `updateMyProfile` | `PATCH /students/me/profile` | `{ "bio"?: string, "targetBand"?: number }` | `{ "profile": StudentProfileDTO }` | FastAPI `PATCH /api/v1/students/me/profile` | **COMPATIBLE** | None. Verified. |
| `studentService.js` | `updateMyPassword` | `PATCH /students/me/profile/password` | `{ "currentPassword": string, "newPassword": string }` | `{ "message": string }` | *Express only* (FastAPI has `POST /api/v1/auth/change-password`) | **INCOMPATIBLE (ROUTE MISMATCH)** | Frontend expects `PATCH /students/me/profile/password`; FastAPI mounted `POST /auth/change-password`. Needs route alias. |
| `studentService.js` | `getMyHeatmap` | `GET /users/me/heatmap` & fallback `GET /students/me/study-activity/heatmap` | None | `{ "heatmap": { "2026-11-17": 45, ... } }` | FastAPI `GET /api/v1/users/me/heatmap` & `GET /api/v1/students/me/study-activity/heatmap` | **COMPATIBLE** | Both endpoints supported in FastAPI. |
| `studentService.js` | `upsertHeatmapDay` | `POST /users/me/heatmap/day` | `{ "date": "YYYY-MM-DD", "minutesSpent": number }` | `{ "heatmap": { ... } }` | *Express only* (FastAPI uses `POST /students/me/study-activity/events`) | **INCOMPATIBLE (PAYLOAD MISMATCH)** | Frontend sends manual day override; FastAPI expects event-based activity tracking. |
| `studentService.js` | `getDashboardData` | `GET /students/me/dashboard` | None | `{ "stats": { ... }, "activeClass": { ... }, "todayTasks": [ ... ] }` | FastAPI `GET /api/v1/students/me/dashboard` | **COMPATIBLE** | Verified in Milestone 5.5 & 5.5.2 (`test_student_dashboard`). Dual contract for modern and legacy clients. |
| `studentService.js` | `getDailyTasks` | `GET /students/me/daily-tasks` | None | `{ "tasks": [ { "unitId", "unitNumber", "tasks": [ ... ] } ] }` | FastAPI `GET /api/v1/students/me/daily-tasks` | **COMPATIBLE** | Verified in Milestone 5.5 (`test_student_dashboard`). Returns `{ "units": [...] }` and `{ "tasks": [...] }`. |
| `studentService.js` | `getRecentCompletedTasks` | `GET /students/me/task-attempts/recent-completed?limit=11` | Query `limit` | `{ "attempts": [ ... ] }` | FastAPI `GET /api/v1/students/me/task-attempts/recent-completed` | **COMPATIBLE** | Verified in Milestone 5.5 & 5.5.2 (`test_student_dashboard`). Filters completed attempts at DB level. |
| `studentService.js` | `getStudentAnalytics` | `GET /students/me/analytics?period=week` | Query `period` (`week`, `month`, `all`) | `{ "analytics": { "overallBand", "radarData", "timeline", "weaknesses": [ ... ] } }` | *Express only* | **BLOCKED (ENDPOINT MISSING)** | Student Analytics Page blocked (Milestone 6.2). |
| `studentService.js` | `getMyClassMemberships` | `GET /student/classes/memberships` | None | `{ "activeMembership": { "classId", "className", "teacherName" }, "pendingRequests": [ ... ] }` | FastAPI `GET /api/v1/student/classes/memberships` | **COMPATIBLE** | Verified. Returns dual-key serialization. |
| `studentService.js` | `respondToMyClassJoinRequest` | `POST /student/class-join-requests/:id/respond` | `{ "action": "accept" \| "reject" }` | `{ "message": string, "membership": { ... } }` | FastAPI `POST /api/v1/student/class-join-requests/{id}/respond` | **COMPATIBLE** | Verified. |
| `studentService.js` | `leaveMyClass` | `POST /student/classes/:id/leave` | `{ "reason"?: string }` | `{ "message": string }` | FastAPI `POST /api/v1/student/classes/{id}/leave` | **COMPATIBLE** | Verified. |
| `studentService.js` | `getMyNotifications` | `GET /student/notifications` | None | `{ "notifications": [ { "_id", "title", "message", "read", ... } ] }` | *Express only* | **BLOCKED (ENDPOINT MISSING)** | Notification bell & messages blocked. |
| `studentService.js` | `getListeningLibraryStats` | `GET /listening-tests?status=published&limit=1` & `GET /listening-tests/part-groups?status=published` | Query filters | `{ "testsCount": number, "partGroupsCount": number }` | FastAPI `GET /api/v1/listening-tests` & `GET /api/v1/listening-tests/part-groups` | **COMPATIBLE** | Verified in Milestone 5.4 (`test_content_library`). Supports pagination and part group breakdown. |
| `studentService.js` | `getListeningFullTests` | `GET /listening-tests?status=published&limit=100` | Query `status=published`, `limit=100` | `{ "tests": [ { "_id", "title", "testNumber", "parts": [ ... ] } ] }` | FastAPI `GET /api/v1/listening-tests` | **COMPATIBLE** | Verified in Milestone 5.4 (`test_content_library`). Hydrated tests with part counts. |
| `studentService.js` | `getReadingFullTests` | `GET /reading/full-tests?status=published` | Query `status=published` | `{ "tests": [ { "_id", "title", "passages": [ ... ] } ] }` | FastAPI `GET /api/v1/reading/full-tests` | **COMPATIBLE** | Verified in Milestone 5.4 (`test_content_library`). Hydrated passages and block counts. |
| `studentService.js` | `getReadingFullTestById` | `GET /reading/full-tests/:testId?status=published` | None | `{ "test": { "_id", "title", "passages": [ ... ] } }` | FastAPI `GET /api/v1/reading/full-tests/{test_id}` | **COMPATIBLE** | Verified in Milestone 5.4 & 5.5.2 (`test_content_library`). Multi-collection hydration with sanitized keys. |
| `StudentListeningBlockPage.jsx` | Audio streaming | `GET /listening-blocks/:blockId/audio` | `Range: bytes=start-end` | Audio binary (`audio/mpeg`), HTTP 206 Partial Content | FastAPI `GET /api/v1/listening-blocks/{block_id}/audio` | **COMPATIBLE** | Verified. Byte-range streaming fully supported. |
| `StudentListeningBlockPage.jsx` | Submit listening block | `POST /listening-blocks/:blockId/submit` | `{ "answers": { ... }, "evaluation"?: { ... } }` | `{ "message": string, "attempt": { "rawScore", "bandScore", ... } }` | FastAPI `POST /api/v1/listening-blocks/{block_id}/submit` | **COMPATIBLE** | Verified in Milestone 5.4 & 5.5.2 (`test_content_library`). Enriched with score modal metrics. |
| `StudentListeningFullTestDetailPage.jsx` | Submit full listening test | `POST /listening-tests/:testId/submit` | `{ "answers": { ... }, "evaluation"?: { ... } }` | `{ "message": string, "result": { "rawScore", "bandScore", ... } }` | FastAPI `POST /api/v1/listening-tests/{test_id}/submit` | **COMPATIBLE** | Verified legacy alias in FastAPI. |
| `StudentReadingPassageTaskPage.jsx` | Submit full reading test | `POST /reading/full-tests/:testId/submit` | `{ "answers": { ... }, "evaluation"?: { ... } }` | `{ "message": string, "result": { ... } }` | FastAPI `POST /api/v1/reading/full-tests/{test_id}/submit` | **COMPATIBLE** | Verified in Milestone 5.4 & 5.5.2 (`test_content_library`). Supports both `answers` and `evaluation.answerItems`. |
| `StudentResultsPage.jsx` | Results Center list | `GET /students/me/results` | None | `{ "results": [ { "taskGroupId", "title", "category", "attemptsCount", "highestBand" } ] }` | *Express only* | **BLOCKED (ENDPOINT MISSING)** | Results Center main list blocked. |
| `StudentResultsPage.jsx` | Results Center attempt list | `GET /students/me/results/:taskGroupId/attempts?sort=desc` | Query `sort` | `{ "attempts": [ { "attemptRef", "score", "bandScore", "completedAt" } ] }` | *Express only* | **BLOCKED (ENDPOINT MISSING)** | Drill-down into attempts for a test blocked. |
| `StudentResultsPage.jsx` | Results Center attempt detail | `GET /students/me/results/:taskGroupId/attempts/:attemptRef` | None | `{ "attempt": { "answers", "evaluation", "questions" } }` | FastAPI `GET /api/v1/examinations/attempts/{id}/result` | **INCOMPATIBLE (ID FORMAT)** | Frontend uses compound `taskGroupId + attemptRef`; FastAPI uses attempt UUID. |
| `teacherService.js` | `listTeacherClasses` | `GET /teacher/classes` | None | `{ "classes": [ { "_id", "name", "studentCount", "schedule" } ] }` | FastAPI `GET /api/v1/teacher/classes` | **COMPATIBLE** | Verified. Emits both `class` and `classroom` keys. |
| `teacherService.js` | `createTeacherClass` | `POST /teacher/classes` | `{ "name": string, "schedule": string, ... }` | `{ "class": ClassroomDTO }` | FastAPI `POST /api/v1/teacher/classes` | **COMPATIBLE** | Verified. |
| `teacherService.js` | `getTeacherClassOverview` | `GET /teacher/classes/:id/overview` | None | `{ "overview": { "classId", "className", "studentCount", ... } }` | FastAPI `GET /api/v1/teacher/classes/{id}/overview` | **COMPATIBLE** | Verified. |
| `teacherService.js` | `listTeacherClassStudents` | `GET /teacher/classes/:id/students` | None | `{ "students": [ { "studentId", "fullName", "email", "joinedAt" } ] }` | FastAPI `GET /api/v1/teacher/classes/{id}/students` | **COMPATIBLE** | Verified. |
| `teacherService.js` | `inviteStudentToTeacherClass` | `POST /teacher/classes/:id/students/invite` | `{ "studentId": string }` | `{ "message": string }` | FastAPI `POST /api/v1/teacher/classes/{id}/students/invite` | **COMPATIBLE** | Verified. |
| `teacherService.js` | `getTeacherStudentAttempts` | `GET /teacher/classes/:classId/students/:studentId/attempts` | None | `{ "attempts": [ { "id", "testId", "rawScore", "bandScore", ... } ] }` | FastAPI `GET /api/v1/teacher/classes/{class_id}/students/{student_id}/attempts` | **COMPATIBLE** | Verified. |
| `teacherService.js` | `getTeacherStudentAttemptDetail` | `GET /teacher/students/:studentId/attempts/:attemptId` | None | `{ "attempt": { "id", "studentId", "testId", "answers", "evaluation", ... } }` | FastAPI `GET /api/v1/teacher/students/{student_id}/attempts/{attempt_id}` | **COMPATIBLE** | Verified. |
| `teacherService.js` | `getTeacherProfile` | `GET /teacher/me/profile` | None | `{ "profile": { "bio", "subjectSpecialization", ... } }` | FastAPI `GET /api/v1/teacher/me/profile` | **COMPATIBLE** | Verified. |
| `teacherService.js` | `updateTeacherProfile` | `PATCH /teacher/me/profile` | `{ "bio"?: string, "subjectSpecialization"?: string }` | `{ "profile": TeacherProfileDTO }` | FastAPI `PATCH /api/v1/teacher/me/profile` | **COMPATIBLE** | Verified. |
| `teacherService.js` | `setStudentPhoneExemption` | `PATCH /teacher/students/:studentId/phone-exemption` | `{ "mode": "exempt" \| "enforce" }` | `{ "message": string, "phoneExemption": string }` | FastAPI `PATCH /api/v1/teacher/students/{student_id}/phone-exemption` | **COMPATIBLE** | Verified. |
| `ExamPhoneLockPairing.jsx` | WebSocket pairing | `WS /ws/exam-phone-lock` | JSON WebSocket messages (`REGISTER`, `HEARTBEAT`, `LOCK_CONFIRMED`, `BREACH`) | Real-time events | *Express only* | **BLOCKED (WEBSOCKET MISSING)** | Candidate mobile phone exam guard cannot pair. |
| `StudentWritingTask1TaskPage.jsx` | Submit Task 1 essay | `POST /writing-task1/analyses` | `{ "setId": string, "essayText": string, "timeSpentSeconds": number }` | `{ "analysis": { "overallBand", "criteriaScores", "feedback", "detections": [ ... ] } }` | FastAPI `POST /api/v1/writing-task1/analyses` | **COMPATIBLE** | Fully migrated & verified in `test_writing_evaluation.py`. |
| `StudentWritingTask2TaskPage.jsx` | Submit Task 2 essay | `POST /writing-task2/analyses` | `{ "setId": string, "essayText": string, "timeSpentSeconds": number }` | `{ "analysis": { "overallBand", "criteriaScores", "feedback", ... } }` | FastAPI `POST /api/v1/writing-task2/analyses` | **COMPATIBLE** | Fully migrated & verified in `test_writing_evaluation.py`. |
| `StudentWritingTask1TaskPage.jsx` | Visual image delivery | `GET /writing-task1/visuals/:imageId` | None | Image binary (`image/png` or `image/jpeg`) | FastAPI `GET /api/v1/writing-task1/visuals/{imageId}` | **COMPATIBLE** | Binary visual streaming with caching headers supported. |
| `SuperAdmin*.jsx` | Content administration | `ANY /super-admin/:password/*` | Multipart / Raw binary / JSON | Varies by content type | *Express only* | **BLOCKED (ADMIN MODULE MISSING)** | Superadmin content ingestion and OCR tools blocked. |

---

## 3. High-Priority Frontend Compatibility Risks & Remaining Gaps

1. **Resolved in Milestones 5.4, 5.5 & 5.5.2:**
   - **Content Library Browsing Endpoints:** Fully mounted and verified in FastAPI (`/api/v1/listening-tests`, `/api/v1/reading/full-tests`, `/api/v1/reading/passages-with-blocks`, `/api/v1/reading/practice`, etc.). Plain-text answer keys securely sanitized.
   - **Composite Student Dashboard:** Implemented and hardened (`GET /api/v1/students/me/dashboard`, `GET /api/v1/students/me/daily-tasks`, `GET /api/v1/students/me/task-attempts/recent-completed`). Provides full dual-key compatibility for modern and legacy clients.
   - **Legacy Exam Submission URL Aliases:** Implemented and tested (`POST /api/v1/listening-blocks/{id}/submit` and `POST /api/v1/reading/full-tests/{id}/submit`). Supports both `answers` dictionary and `evaluation.answerItems` runner formats with score modal metrics.
2. **Writing Task 1 & 2 AI Evaluation Engine (Milestone 6):**
   - `POST /writing-task1/analyses` and `POST /writing-task2/analyses` are required for student essay scoring.
3. **Writing Task 1 Visual Media Streaming (Milestone 6.3):**
   - `GET /writing-task1/visuals/:imageId` is absent in FastAPI. Student Writing Task 1 runner cannot display graph or chart images.
4. **Student Analytics & Weakness Engine (Milestone 6.2):**
   - `GET /students/me/analytics?period=week` is required for the dedicated Student Analytics page.
5. **Exam Phone Lock WebSocket (Milestone 7.1):**
   - `WS /ws/exam-phone-lock` is absent in FastAPI. Real-time candidate mobile phone exam locking remains on Express or requires FastAPI WebSocket porting.
