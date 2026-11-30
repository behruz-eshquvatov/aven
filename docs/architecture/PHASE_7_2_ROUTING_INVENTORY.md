# Phase 7.2 — Routing & Endpoint Inventory
**Project:** IELTS Educational Modular Monolith  
**Architecture:** Legacy Express.js + New FastAPI Modular Monolith + Shared MongoDB  
**Milestone:** Phase 7.2 (Reverse Proxy & Strangler-Fig Routing Architecture)  
**Date:** 2026-11-18  

---

## 1. Executive Summary

This inventory establishes the comprehensive routing baseline for transitioning API traffic from the legacy Express.js backend to the FastAPI modular monolith using the Strangler-Fig pattern.

During Phase 7.2:
- The reverse proxy acts as the **single authoritative public entry point** for all HTTP client traffic under `/api/v1`.
- **Express.js** remains the **default backend** for all unmigrated and legacy endpoints.
- **FastAPI** serves only explicitly approved and tested route groups (the initial migration pilot).
- **Authentication ownership** remains strictly on **Express.js** for `/api/v1/auth/*` during this phase.
- Frontend clients continue communicating with a single API origin without requiring knowledge of backend partitioning.

---

## 2. Complete Express Route Inventory

Legacy Express routes are mounted under `/api/v1` in [server/routes/index.js](file:///c:/Users/user/Desktop/english/server/routes/index.js). Express exposes 155 route declarations across 14 route modules:

| HTTP Method | Route Path | Source Module | Auth / Roles Required | Description |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/` | `server.js` | None | Service index and documentation link |
| `GET` | `/api/v1/` | `routes/index.js` | None | API root status index |
| `POST` | `/api/v1/auth/check-email` | `authRoutes.js` | None | Pre-registration email availability check |
| `POST` | `/api/v1/auth/register` | `authRoutes.js` | None | Single-step user registration |
| `POST` | `/api/v1/auth/register/start` | `authRoutes.js` | None | OTP-based registration initiation |
| `POST` | `/api/v1/auth/register/verify-otp` | `authRoutes.js` | None | OTP verification and account completion |
| `POST` | `/api/v1/auth/login` | `authRoutes.js` | None | User authentication; issues JWT access & refresh tokens |
| `POST` | `/api/v1/auth/forgot-password` | `authRoutes.js` | None | Password reset request; sends token/email |
| `POST` | `/api/v1/auth/reset-password/verify` | `authRoutes.js` | None | Password reset token verification |
| `POST` | `/api/v1/auth/reset-password` | `authRoutes.js` | None | Password reset execution |
| `POST` | `/api/v1/auth/refresh` | `authRoutes.js` | Refresh Token Cookie | Refresh token rotation; issues new access token |
| `POST` | `/api/v1/auth/logout` | `authRoutes.js` | Optional / Cookie | Revokes refresh token session and clears cookie |
| `GET` | `/api/v1/auth/me` | `authRoutes.js` | Bearer Token | Fetches authenticated user identity |
| `GET` | `/api/v1/system/health` | `systemRoutes.js` | None | Service health check |
| `GET` | `/api/v1/writing-task1/items` | `writingTask1Routes.js` | Optional Bearer | List published Writing Task 1 items |
| `GET` | `/api/v1/writing-task1/items/:itemId` | `writingTask1Routes.js` | Optional Bearer | Get Writing Task 1 prompt item by ID |
| `GET` | `/api/v1/writing-task1/visuals/:imageId`| `writingTask1Routes.js` | None | Stream visual chart/diagram image binary |
| `POST` | `/api/v1/writing-task1/analyses` | `writingTask1Routes.js` | Bearer (Student) | Submit Writing Task 1 essay for AI evaluation |
| `GET` | `/api/v1/writing-task1/analyses/:analysisId` | `writingTask1Routes.js` | Bearer (Student) | Fetch Writing Task 1 evaluation analysis |
| `GET` | `/api/v1/writing-task2/items` | `writingTask2Routes.js` | Optional Bearer | List published Writing Task 2 items |
| `GET` | `/api/v1/writing-task2/items/:itemId` | `writingTask2Routes.js` | Optional Bearer | Get Writing Task 2 prompt item by ID |
| `POST` | `/api/v1/writing-task2/analyses` | `writingTask2Routes.js` | Bearer (Student) | Submit Writing Task 2 essay for AI evaluation |
| `GET` | `/api/v1/writing-task2/analyses/:analysisId` | `writingTask2Routes.js` | Bearer (Student) | Fetch Writing Task 2 evaluation analysis |
| `GET` | `/api/v1/writing-task2-opinion` | `writingTask2OpinionRoutes.js` | None | List Writing Task 2 opinion essays |
| `GET` | `/api/v1/writing-task2-opinion/:essayId` | `writingTask2OpinionRoutes.js` | None | Get Writing Task 2 opinion essay by ID |
| `GET` | `/api/v1/writing-task2-opinion/structure`| `writingTask2OpinionRoutes.js` | None | Get essay structural guidance |
| `POST` | `/api/v1/writing-task2-opinion/initialize` | `writingTask2OpinionRoutes.js`| None | Seed default opinion essays |
| `POST` | `/api/v1/writing-task2-opinion/analyses` | `writingTask2OpinionRoutes.js`| Bearer (Student) | Submit Task 2 opinion essay for analysis |
| `GET` | `/api/v1/writing-task2-opinion/analyses/:analysisId` | `writingTask2OpinionRoutes.js` | Bearer (Student) | Fetch Task 2 opinion analysis by ID |
| `GET` | `/api/v1/listening-blocks` | `listeningBlockRoutes.js` | Optional Bearer | List listening blocks |
| `GET` | `/api/v1/listening-blocks/families` | `listeningBlockRoutes.js` | Optional Bearer | List question families |
| `GET` | `/api/v1/listening-blocks/practice` | `listeningBlockRoutes.js` | Optional Bearer | List practice listening blocks |
| `GET` | `/api/v1/listening-blocks/:blockId` | `listeningBlockRoutes.js` | Optional Bearer | Get listening block by ID |
| `GET` | `/api/v1/listening-blocks/:blockId/audio` | `listeningBlockRoutes.js` | None | Stream listening block audio binary |
| `GET` | `/api/v1/listening-blocks/:blockId/attempts/latest` | `listeningBlockRoutes.js` | Bearer (Student) | Get latest block attempt |
| `POST` | `/api/v1/listening-blocks/:blockId/submit` | `listeningBlockRoutes.js` | Bearer (Student) | Submit listening block answers |
| `GET` | `/api/v1/listening-tests` | `listeningTestRoutes.js` | Optional Bearer | List full listening tests |
| `GET` | `/api/v1/listening-tests/part-groups` | `listeningTestRoutes.js` | Optional Bearer | List listening part groups |
| `GET` | `/api/v1/listening-tests/:testId` | `listeningTestRoutes.js` | Optional Bearer | Get listening test by ID |
| `GET` | `/api/v1/listening-tests/:testId/parts/:partNumber` | `listeningTestRoutes.js` | Optional Bearer | Get specific part of listening test |
| `POST` | `/api/v1/listening-tests/:testId/submit` | `listeningTestRoutes.js` | Bearer (Student) | Submit full listening test answers |
| `GET` | `/api/v1/reading/full-tests` | `readingRoutes.js` | Optional Bearer | List reading tests |
| `GET` | `/api/v1/reading/full-tests/:testId` | `readingRoutes.js` | Optional Bearer | Get reading test by ID |
| `POST` | `/api/v1/reading/full-tests/:testId/submit` | `readingRoutes.js` | Bearer (Student) | Submit reading test answers |
| `GET` | `/api/v1/reading/passages-with-blocks` | `readingRoutes.js` | Optional Bearer | List passages with question blocks |
| `GET` | `/api/v1/reading/practice` | `readingRoutes.js` | Optional Bearer | List reading practice groups |
| `GET` | `/api/v1/organizations/search` | `organizationsRoutes.js` | None | Search registered educational organizations |
| `GET` | `/api/v1/student/notifications` | `studentClassRoutes.js` | Bearer (Student) | List student notifications |
| `PATCH` | `/api/v1/student/notifications/:notificationId/read` | `studentClassRoutes.js` | Bearer (Student) | Mark notification read |
| `GET` | `/api/v1/student/classes/memberships` | `studentClassRoutes.js` | Bearer (Student) | List student classroom memberships |
| `POST` | `/api/v1/student/classes/:classId/leave` | `studentClassRoutes.js` | Bearer (Student) | Leave joined classroom |
| `POST` | `/api/v1/student/class-join-requests/:requestId/respond` | `studentClassRoutes.js` | Bearer (Student) | Respond to teacher class invitation |
| `GET` | `/api/v1/students` | `studentRoutes.js` | Bearer (Teacher) | List students for teacher |
| `GET` | `/api/v1/students/me/profile` | `studentRoutes.js` | Bearer (Student) | Get authenticated student profile |
| `PATCH` | `/api/v1/students/me/profile` | `studentRoutes.js` | Bearer (Student) | Update student profile |
| `POST` | `/api/v1/students/me/profile/email/request-otp` | `studentRoutes.js` | Bearer | Request email change OTP |
| `POST` | `/api/v1/students/me/profile/email/verify-otp` | `studentRoutes.js` | Bearer | Verify email change OTP |
| `PATCH` | `/api/v1/students/me/profile/password` | `studentRoutes.js` | Bearer (Student) | Update student password |
| `GET` | `/api/v1/students/me/dashboard` | `studentRoutes.js` | Bearer (Student) | Get student dashboard summary |
| `GET` | `/api/v1/students/me/daily-tasks` | `studentRoutes.js` | Bearer (Student) | List daily practice tasks |
| `GET` | `/api/v1/students/me/daily-tasks/recent-completed` | `studentRoutes.js` | Bearer (Student) | Get recent completed daily tasks |
| `POST` | `/api/v1/students/me/daily-tasks/attempts` | `studentRoutes.js` | Bearer (Student) | Record daily task attempt |
| `POST` | `/api/v1/students/me/daily-tasks/tasks/complete` | `studentRoutes.js` | Bearer (Student) | Mark daily task completed |
| `GET` | `/api/v1/students/me/task-attempts` | `studentRoutes.js` | Bearer (Student) | List task attempts |
| `GET` | `/api/v1/students/me/task-attempts/recent-completed` | `studentRoutes.js` | Bearer (Student) | Alias for recent completed tasks |
| `GET` | `/api/v1/students/me/results` | `studentRoutes.js` | Bearer (Student) | Get student results groups |
| `GET` | `/api/v1/students/me/results/:taskGroupId/attempts` | `studentRoutes.js` | Bearer (Student) | Get attempts for result group |
| `GET` | `/api/v1/students/me/results/history` | `studentRoutes.js` | Bearer (Student) | Get complete result history |
| `GET` | `/api/v1/students/me/results/task-detail` | `studentRoutes.js` | Bearer (Student) | Get detailed result breakdown |
| `GET` | `/api/v1/students/me/analytics` | `studentRoutes.js` | Bearer (Student) | Get aggregate student performance |
| `GET` | `/api/v1/students/:studentId/profile` | `studentRoutes.js` | Bearer (Teacher) | Inspect student profile |
| `PUT` | `/api/v1/students/:studentId/profile` | `studentRoutes.js` | Bearer (Teacher) | Update student profile |
| `GET` | `/api/v1/students/:studentId/daily-tasks` | `studentRoutes.js` | Bearer (Teacher) | Inspect student daily tasks |
| `PUT` | `/api/v1/students/:studentId/daily-tasks` | `studentRoutes.js` | Bearer (Teacher) | Update student daily tasks |
| `PATCH` | `/api/v1/students/:studentId/daily-tasks/units/:unitId/tasks/:taskId/status` | `studentRoutes.js` | Bearer (Teacher) | Update task status |
| `GET` | `/api/v1/students/:studentId/study-activity/heatmap` | `studentRoutes.js` | Bearer (Teacher) | Get student activity heatmap |
| `POST` | `/api/v1/students/:studentId/study-activity/task-time` | `studentRoutes.js` | Bearer | Record task active duration |
| `POST` | `/api/v1/students/:studentId/study-activity/visit` | `studentRoutes.js` | Bearer | Record page visit |
| `GET` | `/api/v1/students/:studentId/analytics` | `studentRoutes.js` | Bearer (Teacher) | Get student analytics |
| `PUT` | `/api/v1/students/:studentId/analytics` | `studentRoutes.js` | Bearer (Teacher) | Update student analytics |
| `POST` | `/api/v1/students/:studentId/seed` | `studentRoutes.js` | None | Dev seed utility |
| `GET` | `/api/v1/teacher/classes` | `teacherRoutes.js` | Bearer (Teacher) | List classes owned by teacher |
| `POST` | `/api/v1/teacher/classes` | `teacherRoutes.js` | Bearer (Teacher) | Create new class |
| `GET` | `/api/v1/teacher/classes/:classId` | `teacherRoutes.js` | Bearer (Teacher) | Get class details |
| `PUT` | `/api/v1/teacher/classes/:classId` | `teacherRoutes.js` | Bearer (Teacher) | Update class details |
| `DELETE` | `/api/v1/teacher/classes/:classId` | `teacherRoutes.js` | Bearer (Teacher) | Delete class |
| `GET` | `/api/v1/teacher/classes/:classId/overview` | `teacherRoutes.js` | Bearer (Teacher) | Get class performance overview |
| `GET` | `/api/v1/teacher/classes/:classId/homework-units` | `teacherRoutes.js` | Bearer (Teacher) | List class homework units |
| `GET` | `/api/v1/teacher/classes/:classId/units/:unitId/homework` | `teacherRoutes.js` | Bearer (Teacher) | Get unit homework detail |
| `GET` | `/api/v1/teacher/classes/:classId/students` | `teacherRoutes.js` | Bearer (Teacher) | List enrolled students |
| `GET` | `/api/v1/teacher/classes/:classId/students/search` | `teacherRoutes.js` | Bearer (Teacher) | Search students to invite |
| `POST` | `/api/v1/teacher/classes/:classId/students/invite` | `teacherRoutes.js` | Bearer (Teacher) | Invite student to class |
| `DELETE` | `/api/v1/teacher/classes/:classId/students/:studentId` | `teacherRoutes.js` | Bearer (Teacher) | Remove student from class |
| `POST` | `/api/v1/teacher/classes/:classId/message` | `teacherRoutes.js` | Bearer (Teacher) | Send broadcast message to class |
| `GET` | `/api/v1/teacher/classes/:classId/students/:studentId/progress` | `teacherRoutes.js` | Bearer (Teacher) | Inspect student syllabus progress |
| `GET` | `/api/v1/teacher/classes/:classId/students/:studentId/attempts` | `teacherRoutes.js` | Bearer (Teacher) | Inspect student class attempts |
| `GET` | `/api/v1/teacher/classes/:classId/students/:studentId/analytics` | `teacherRoutes.js` | Bearer (Teacher) | Inspect student class analytics |
| `GET` | `/api/v1/teacher/students` | `teacherRoutes.js` | Bearer (Teacher) | List all students across teacher classes |
| `GET` | `/api/v1/teacher/students/:studentId/attempts` | `teacherRoutes.js` | Bearer (Teacher) | List student examination attempts |
| `GET` | `/api/v1/teacher/students/:studentId/attempts/:attemptId` | `teacherRoutes.js` | Bearer (Teacher) | Get detailed examination attempt |
| `PATCH` | `/api/v1/teacher/students/:studentId/phone-exemption` | `teacherRoutes.js` | Bearer (Teacher) | Toggle student exam phone exemption |
| `GET` | `/api/v1/teacher/notifications` | `teacherRoutes.js` | Bearer (Teacher) | List teacher notifications |
| `PATCH` | `/api/v1/teacher/notifications/:notificationId/read` | `teacherRoutes.js` | Bearer (Teacher) | Mark teacher notification read |
| `GET` | `/api/v1/teacher/me/profile` | `teacherRoutes.js` | Bearer (Teacher) | Get teacher profile |
| `PATCH` | `/api/v1/teacher/me/profile` | `teacherRoutes.js` | Bearer (Teacher) | Update teacher profile |
| `PATCH` | `/api/v1/teacher/me/profile/password` | `teacherRoutes.js` | Bearer (Teacher) | Update teacher password |
| `GET` | `/api/v1/users/me/heatmap` | `userRoutes.js` | Bearer | Get user activity heatmap |
| `POST` | `/api/v1/users/me/heatmap/day` | `userRoutes.js` | Bearer | Upsert activity for a specific day |
| `*` | `/api/v1/super-admin/:password/*` (52 routes) | `superAdminRoutes.js` | Password URL Param | Content ingestion, OCR extraction, unit CRUD |

---

## 3. Complete FastAPI Route Inventory

FastAPI routes are defined in clean architecture modules under [backend/app/modules/](file:///c:/Users/user/Desktop/english/backend/app/modules/) and mounted in [backend/app/main.py](file:///c:/Users/user/Desktop/english/backend/app/main.py):

| HTTP Method | Route Path | Module / Router | Auth / Dependency | Description |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/` | `main.py` | None | Root service descriptor |
| `GET` | `/api/v1/system/health` | `system` | None | FastAPI health check (db, redis status) |
| `GET` | `/api/v1/system/info` | `system` | None | Backend environment and version info |
| `POST` | `/api/v1/auth/check-email` | `identity` | None | Pre-registration email validation |
| `POST` | `/api/v1/auth/register` | `identity` | None | Direct registration endpoint |
| `POST` | `/api/v1/auth/register/start` | `identity` | None | OTP registration initiation |
| `POST` | `/api/v1/auth/register/verify-otp` | `identity` | None | OTP verification and user creation |
| `POST` | `/api/v1/auth/login` | `identity` | None | Credential authentication |
| `POST` | `/api/v1/auth/forgot-password` | `identity` | None | Password reset request |
| `POST` | `/api/v1/auth/reset-password/verify`| `identity` | None | Password reset token verification |
| `POST` | `/api/v1/auth/reset-password` | `identity` | None | Password reset execution |
| `POST` | `/api/v1/auth/change-password` | `identity` | Bearer | Authenticated password change |
| `POST` | `/api/v1/auth/refresh` | `identity` | Cookie / Body | Refresh token rotation |
| `POST` | `/api/v1/auth/logout` | `identity` | Cookie / Body | Session revocation |
| `GET` | `/api/v1/auth/me` | `identity` | Bearer | Authenticated profile retrieval |
| `GET` | `/api/v1/organizations` | `organizations` | Bearer (Admin) | List organizations |
| `POST` | `/api/v1/organizations` | `organizations` | Bearer | Create organization |
| `GET` | `/api/v1/organizations/search` | `organizations` | None | Public search for organizations |
| `GET` | `/api/v1/organizations/my-memberships` | `organizations` | Bearer | Current user's organization memberships |
| `POST` | `/api/v1/organizations/invitations/accept` | `organizations` | Bearer | Accept organization invite |
| `GET` | `/api/v1/organizations/{organization_id}` | `organizations` | Bearer | Get organization details |
| `PATCH` | `/api/v1/organizations/{organization_id}` | `organizations` | Bearer (Org Admin) | Update organization details |
| `DELETE` | `/api/v1/organizations/{organization_id}` | `organizations` | Bearer (Org Admin) | Delete organization |
| `GET` | `/api/v1/organizations/{organization_id}/members` | `organizations` | Bearer | List organization members |
| `POST` | `/api/v1/organizations/{organization_id}/members` | `organizations` | Bearer (Org Admin) | Add organization member |
| `DELETE` | `/api/v1/organizations/{organization_id}/members/{user_id}` | `organizations` | Bearer (Org Admin) | Remove organization member |
| `POST` | `/api/v1/organizations/{organization_id}/invitations` | `organizations` | Bearer (Org Admin) | Issue organization invite |
| `GET` | `/api/v1/students/me/profile` | `profiles` | Bearer (Student) | Get student profile |
| `PATCH` | `/api/v1/students/me/profile` | `profiles` | Bearer (Student) | Update student profile |
| `GET` | `/api/v1/students/me/dashboard` | `profiles` | Bearer (Student) | Get student dashboard |
| `GET` | `/api/v1/students/me/daily-tasks` | `profiles` | Bearer (Student) | Get student daily tasks |
| `GET` | `/api/v1/students/me/task-attempts/recent-completed` | `profiles` | Bearer (Student) | Get recent completed tasks |
| `GET` | `/api/v1/students/me/assignments` | `assignments` | Bearer (Student) | List student assignments |
| `POST` | `/api/v1/students/me/study-activity/events` | `study_activity` | Bearer (Student) | Ingest study telemetry events |
| `GET` | `/api/v1/students/me/study-activity/heatmap` | `study_activity` | Bearer (Student) | Get study activity heatmap |
| `GET` | `/api/v1/users/me/heatmap` | `profiles` | Bearer | User activity heatmap alias |
| `GET` | `/api/v1/teacher/me/profile` | `profiles` | Bearer (Teacher) | Get teacher profile |
| `PATCH` | `/api/v1/teacher/me/profile` | `profiles` | Bearer (Teacher) | Update teacher profile |
| `GET` | `/api/v1/teacher/classes` | `classrooms` | Bearer (Teacher) | List teacher classrooms |
| `POST` | `/api/v1/teacher/classes` | `classrooms` | Bearer (Teacher) | Create classroom |
| `GET` | `/api/v1/teacher/classes/{class_id}` | `classrooms` | Bearer (Teacher) | Get classroom detail |
| `PUT` | `/api/v1/teacher/classes/{class_id}` | `classrooms` | Bearer (Teacher) | Update classroom |
| `DELETE` | `/api/v1/teacher/classes/{class_id}` | `classrooms` | Bearer (Teacher) | Delete classroom |
| `GET` | `/api/v1/teacher/classes/{class_id}/overview` | `classrooms` | Bearer (Teacher) | Classroom overview |
| `GET` | `/api/v1/teacher/classes/{class_id}/homework-units` | `classrooms` | Bearer (Teacher) | Classroom homework units |
| `GET` | `/api/v1/teacher/classes/{class_id}/students` | `enrollment` | Bearer (Teacher) | List classroom students |
| `POST` | `/api/v1/teacher/classes/{class_id}/invite` | `enrollment` | Bearer (Teacher) | Invite student to classroom |
| `POST` | `/api/v1/teacher/classes/{class_id}/students/invite` | `enrollment` | Bearer (Teacher) | Invite student alias |
| `DELETE` | `/api/v1/teacher/classes/{class_id}/students/{student_id}` | `enrollment` | Bearer (Teacher) | Remove student from class |
| `GET` | `/api/v1/teacher/classes/{class_id}/assignments` | `assignments` | Bearer (Teacher) | List classroom assignments |
| `POST` | `/api/v1/teacher/classes/{class_id}/assignments` | `assignments` | Bearer (Teacher) | Create classroom assignment |
| `PATCH` | `/api/v1/teacher/classes/{class_id}/assignments/{assignment_id}` | `assignments` | Bearer (Teacher) | Update assignment |
| `GET` | `/api/v1/teacher/classes/{class_id}/students/{student_id}/attempts` | `examinations` | Bearer (Teacher) | Get student class attempts |
| `GET` | `/api/v1/teacher/students/{student_id}/attempts` | `examinations` | Bearer (Teacher) | Get student attempts |
| `GET` | `/api/v1/teacher/students/{student_id}/attempts/{attempt_id}` | `examinations` | Bearer (Teacher) | Get attempt detail |
| `PATCH` | `/api/v1/teacher/students/{student_id}/phone-exemption` | `examinations` | Bearer (Teacher) | Set exam phone exemption |
| `GET` | `/api/v1/student/classes/memberships` | `enrollment` | Bearer (Student) | Get enrolled classes |
| `POST` | `/api/v1/student/classes/{class_id}/leave` | `enrollment` | Bearer (Student) | Leave class |
| `POST` | `/api/v1/student/class-join-requests/{request_id}/respond` | `enrollment` | Bearer (Student) | Respond to invite |
| `GET` | `/api/v1/examinations/attempts/active` | `examinations` | Bearer (Student) | Get current active attempt |
| `POST` | `/api/v1/examinations/attempts/start` | `examinations` | Bearer (Student) | Start new exam attempt |
| `GET` | `/api/v1/examinations/attempts/{attempt_id}` | `examinations` | Bearer (Student) | Get attempt status and clock |
| `PUT` | `/api/v1/examinations/attempts/{attempt_id}/answers` | `examinations` | Bearer (Student) | Save progress answers |
| `POST` | `/api/v1/examinations/attempts/{attempt_id}/submit` | `examinations` | Bearer (Student) | Submit exam attempt |
| `GET` | `/api/v1/examinations/attempts/{attempt_id}/result` | `examinations` | Bearer (Student) | Get graded result |
| `GET` | `/api/v1/examinations/audio/{audio_id}` | `examinations` | Bearer | Stream exam audio |
| `GET` | `/api/v1/examinations/students/me/history` | `examinations` | Bearer (Student) | Examination history |
| `GET` | `/api/v1/examinations/teacher/attempts/{attempt_id}` | `examinations` | Bearer (Teacher) | Teacher inspect attempt |
| `GET` | `/api/v1/examinations/teacher/classes/{class_id}/students/{student_id}/attempts` | `examinations` | Bearer (Teacher) | Class student attempts |
| `GET` | `/api/v1/examinations/teacher/classes/{class_id}/assignments/{assignment_id}/results` | `examinations` | Bearer (Teacher) | Assignment results |
| `GET` | `/api/v1/listening-blocks` | `examinations` | Optional Bearer | Legacy listening blocks |
| `GET` | `/api/v1/listening-blocks/families` | `examinations` | Optional Bearer | Legacy listening families |
| `GET` | `/api/v1/listening-blocks/practice` | `examinations` | Optional Bearer | Legacy listening practice |
| `GET` | `/api/v1/listening-blocks/{block_id}` | `examinations` | Optional Bearer | Legacy block detail |
| `GET` | `/api/v1/listening-blocks/{block_id}/audio` | `examinations` | None | Legacy block audio stream |
| `POST` | `/api/v1/listening-blocks/{block_id}/submit` | `examinations` | Bearer (Student) | Legacy block submit |
| `GET` | `/api/v1/listening-tests` | `examinations` | Optional Bearer | Legacy listening tests |
| `GET` | `/api/v1/listening-tests/part-groups` | `examinations` | Optional Bearer | Legacy part groups |
| `GET` | `/api/v1/listening-tests/{test_id}` | `examinations` | Optional Bearer | Legacy test detail |
| `POST` | `/api/v1/listening-tests/{test_id}/submit` | `examinations` | Bearer (Student) | Legacy test submit |
| `GET` | `/api/v1/reading/full-tests` | `examinations` | Optional Bearer | Legacy reading tests |
| `GET` | `/api/v1/reading/full-tests/{test_id}` | `examinations` | Optional Bearer | Legacy reading test detail |
| `POST` | `/api/v1/reading/full-tests/{test_id}/submit` | `examinations` | Bearer (Student) | Legacy reading submit |
| `GET` | `/api/v1/reading/passages-with-blocks` | `examinations` | Optional Bearer | Legacy reading passages |
| `GET` | `/api/v1/reading/practice` | `examinations` | Optional Bearer | Legacy reading practice |
| `POST` | `/api/v1/writing-task1/analyses` | `writing` | Bearer (Student) | Submit Task 1 essay |
| `GET` | `/api/v1/writing-task1/analyses/{analysis_id}` | `writing` | Bearer (Student/Teacher) | Get Task 1 analysis |
| `GET` | `/api/v1/writing-task1/items` | `writing` | None | List Task 1 catalog items |
| `GET` | `/api/v1/writing-task1/items/{item_id}` | `writing` | None | Get Task 1 catalog item |
| `GET` | `/api/v1/writing-task1/visuals/{image_id}` | `writing` | None | Stream Task 1 chart image |
| `POST` | `/api/v1/writing-task2/analyses` | `writing` | Bearer (Student) | Submit Task 2 essay |
| `GET` | `/api/v1/writing-task2/analyses/{analysis_id}` | `writing` | Bearer (Student/Teacher) | Get Task 2 analysis |
| `GET` | `/api/v1/writing-task2/items` | `writing` | None | List Task 2 catalog items |
| `GET` | `/api/v1/writing-task2/items/{item_id}` | `writing` | None | Get Task 2 catalog item |
| `GET` | `/api/v1/writing-task2-opinion/` | `writing` | None | List Task 2 opinion essays |
| `POST` | `/api/v1/writing-task2-opinion/analyses` | `writing` | Bearer (Student) | Submit Task 2 opinion essay |
| `GET` | `/api/v1/writing-task2-opinion/analyses/{analysis_id}` | `writing` | Bearer (Student/Teacher) | Get Task 2 opinion analysis |
| `GET` | `/api/v1/writing-task2-opinion/structure` | `writing` | None | Get essay structural guide |
| `GET` | `/api/v1/writing-task2-opinion/{essay_id}` | `writing` | None | Get opinion essay by ID |
| `POST` | `/api/v1/writing/evaluations/{job_id}/retry` | `writing` | Bearer (Teacher/Admin) | Retry evaluation job |
| `POST` | `/api/v1/writing/submissions/{submission_id}/review` | `writing` | Bearer (Teacher/Admin) | Submit teacher review |

---

## 4. Route Overlap Matrix

The following table categorizes routes present in both Express and FastAPI:

| Endpoint Path Pattern | Express Status | FastAPI Status | Overlap Category | Phase 7.2 Routing Authority |
| :--- | :--- | :--- | :--- | :--- |
| `/api/v1/auth/*` | Authoritative | Interoperable | **Active Auth Provider** | **Express** (Retains authority) |
| `/api/v1/system/health` | Authoritative | Implemented | System Health | **Proxy Health Aggregator** |
| `/api/v1/writing-task1/*` | Authoritative | Production-Hardened (Phase 6) | **Migration Candidate** | **FastAPI** (Pilot Target) |
| `/api/v1/writing-task2/*` | Authoritative | Production-Hardened (Phase 6) | **Migration Candidate** | **FastAPI** (Pilot Target) |
| `/api/v1/writing-task2-opinion/*` | Authoritative | Production-Hardened (Phase 6) | **Migration Candidate** | **FastAPI** (Pilot Target) |
| `/api/v1/listening-blocks/*` | Authoritative | Compatibility Bridge | Examination Practice | **Express** (Deferred) |
| `/api/v1/listening-tests/*` | Authoritative | Compatibility Bridge | Examination Practice | **Express** (Deferred) |
| `/api/v1/reading/*` | Authoritative | Compatibility Bridge | Examination Practice | **Express** (Deferred) |
| `/api/v1/students/me/*` | Authoritative | Implemented | Profile / Dashboard | **Express** (Deferred) |
| `/api/v1/teacher/*` | Authoritative | Partially Implemented | Classroom / Teacher Ops | **Express** (Deferred) |
| `/api/v1/student/*` | Authoritative | Implemented | Classroom Membership | **Express** (Deferred) |
| `/api/v1/organizations/search` | Authoritative | Implemented | Organization Search | **Express** (Deferred) |

---

## 5. Express-Only Routes (Unmigrated)

The following routes are implemented exclusively in Express and **must route to Express**:
1. **Super Admin API:** `/api/v1/super-admin/:password/*` (52 endpoints for OCR, batch question ingestion, daily unit management).
2. **Student Analytics & Legacy Result Center:**
   - `/api/v1/students/me/analytics`
   - `/api/v1/students/me/results/*` (results grouping, task attempt history, task details)
   - `/api/v1/students/me/daily-tasks/attempts`
   - `/api/v1/students/me/daily-tasks/tasks/complete`
3. **Student Notification Management:**
   - `/api/v1/student/notifications`
   - `/api/v1/student/notifications/:notificationId/read`
4. **Teacher Notification & Messaging:**
   - `/api/v1/teacher/notifications`
   - `/api/v1/teacher/notifications/:notificationId/read`
   - `/api/v1/teacher/classes/:classId/message`
   - `/api/v1/teacher/classes/:classId/units/:unitId/homework`
5. **WebSocket Telemetry:**
   - `/ws/` (Phone-lock breach detection and session monitoring via `ws://`).

---

## 6. FastAPI-Only Routes (Modern Architecture)

The following routes exist exclusively in FastAPI:
1. **Full Examination State Machine:**
   - `/api/v1/examinations/attempts/start`
   - `/api/v1/examinations/attempts/active`
   - `/api/v1/examinations/attempts/{attempt_id}`
   - `/api/v1/examinations/attempts/{attempt_id}/answers`
   - `/api/v1/examinations/attempts/{attempt_id}/submit`
   - `/api/v1/examinations/attempts/{attempt_id}/result`
   - `/api/v1/examinations/audio/{audio_id}`
   - `/api/v1/examinations/students/me/history`
   - `/api/v1/examinations/teacher/*`
2. **Multi-Tenant Organization Management:**
   - `/api/v1/organizations` (CRUD, membership, invitations, role binding)
3. **Modern Assignment Workflow:**
   - `/api/v1/teacher/classes/{class_id}/assignments`
   - `/api/v1/students/me/assignments`
4. **Writing Evaluation Administrative Retries & Reviews:**
   - `/api/v1/writing/evaluations/{job_id}/retry`
   - `/api/v1/writing/submissions/{submission_id}/review`
5. **System Info & Metrics:**
   - `/api/v1/system/info`

---

## 7. Frontend Client Routing Analysis

### 7.1 URL Construction & Base URL
In [client/src/lib/apiClient.js](file:///c:/Users/user/Desktop/english/client/src/lib/apiClient.js):
```javascript
export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, "") || "/api/v1";

function buildUrl(path) {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  return `${API_BASE_URL}${normalizedPath}`;
}
```
All API requests use relative paths formatted as `/api/v1/<endpoint>`. The client is unaware of backend partitioning.

### 7.2 Credentials & Token Lifecycle
1. Access token is stored in memory or client storage and sent as `Authorization: Bearer <token>`.
2. Refresh token is delivered via an `HttpOnly`, `SameSite=Strict` cookie (`refreshToken`).
3. Requests pass `credentials: "include"`.
4. When a 401 is received, `apiClient.js` invokes `/auth/refresh` with credentials included, updates the in-memory access token, and transparently retries the failed request once.

### 7.3 Development vs. Production Traffic Flow
- **Current Development Flow:**
  `Browser -> Vite Dev Server (port 5173) -> proxy: /api -> Express (port 5000)`
- **Current Production Flow (Docker Compose):**
  `Browser -> Nginx Container (port 80) -> proxy: /api/ -> Express (port 5000)`
- **Strangler-Fig Target Flow:**
  `Browser -> Reverse Proxy Gateway (port 8080 or port 80) -> Routing Rules -> [Express (5000) | FastAPI (8000)]`

---

## 8. Deployment Topology

| Component | Container / Host Service | Internal Port | External Exposure | Health Endpoint |
| :--- | :--- | :--- | :--- | :--- |
| **Reverse Proxy** | `proxy` (Nginx / Gateway) | `8080` (or `80`) | Public entry (`/api/v1`, `/health`) | `http://proxy:8080/health` |
| **Legacy Express** | `ielts-server` | `5000` | Internal (`app-network`) | `http://server:5000/api/v1/system/health` |
| **FastAPI Backend** | `ielts-backend` | `8000` | Internal (`app-network`) | `http://backend:8000/api/v1/system/health` |
| **Frontend Web** | `ielts-client` | `80` (or `5173` dev) | Public HTTP | `http://client:80/` |
| **MongoDB** | `mongodb` | `27017` | Internal (`app-network`) | `mongosh --eval 'db.runCommand({ping:1})'` |

---

## 9. Authentication Route Ownership Determination

**Decision:** **Express.js retains exclusive ownership of `/api/v1/auth/*` during Phase 7.2.**

### Rationale:
1. **Safety & Zero Disruption:** Express has been hardened in Phase 7.1.4 and verified in Phase 7.1.5 with CAS-protected refresh token rotation, fail-closed JWT secrets, and atomic OTP validation.
2. **Cross-Backend Interoperability:** FastAPI already validates Express-issued JWT access tokens seamlessly using the shared `JWT_ACCESS_SECRET` established in Phase 7.1.
3. **Cookie Scoping:** Refresh tokens reside in `HttpOnly` cookies scoped to the root or `/api/v1`. Keeping authentication requests routed to Express guarantees zero regression in token issuance, rotation, and logout revocation.
4. **Strangler-Fig Sequencing:** Strangler-Fig architecture strictly mandates migrating business capabilities **before** migrating authentication infrastructure. Migrating auth first introduces maximum blast radius without delivering migration benefits.

---

## 10. CORS, Cookie, and Header Requirements

1. **Host & Origin Headers:**
   - Reverse proxy must forward `Host`, `X-Forwarded-Host`, `X-Forwarded-Proto`, and client IP via `X-Forwarded-For` and `X-Real-IP`.
2. **Authorization Header:**
   - `Authorization: Bearer <token>` must be passed verbatim without stripping or modification.
3. **Cookie Preservation:**
   - The reverse proxy must preserve incoming `Cookie` headers (specifically `refreshToken`) and outgoing `Set-Cookie` response headers verbatim.
4. **Correlation & Tracing Headers:**
   - `X-Request-ID` or `X-Correlation-ID`: Generated by the reverse proxy if absent, forwarded to both backends, and echoed in client responses.
5. **CORS:**
   - In production topology where frontend and API share the proxy entry point, CORS preflights are avoided entirely.
   - For separate local dev ports, standard CORS headers (`Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials: true`, `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`) must be preserved.

---

## 11. Risk Analysis & Mitigation Strategies

| Risk | Impact | Likelihood | Mitigation Strategy |
| :--- | :--- | :--- | :--- |
| **Incorrect Route Matching** (subpath shadowing) | Requests route to wrong backend | Medium | Strict prefix matching order: specific prefixes (`/api/v1/writing-task1`) evaluated before generic defaults (`/api/v1/`). |
| **Cookie / Header Stripping** | 401 Unauthorized loops on token refresh | High | Automated proxy tests asserting `Cookie` and `Set-Cookie` fidelity across both backends. |
| **FastAPI Upstream Downtime** | 502/504 Bad Gateway for pilot routes | Low | Standalone health aggregation endpoint, automated circuit breaking / fast failover runbook. |
| **WebSocket Disruption** (`/ws/`) | Phone lock monitoring failure | Low | Explicit proxy routing of `/ws/` directly to Express port 5000 with WebSocket Upgrade headers preserved. |
| **Request Body Truncation / Mangling** | Corrupted essay submissions or JSON syntax errors | Medium | Streaming proxy implementation without manual JSON re-encoding; end-to-end payload integrity tests. |
