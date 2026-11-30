# Phase 7.2.9 — Modular Boundary Remediation Report

**Date:** 2026-11-21  
**Project:** IELTS Modular Monolith Backend  
**Role:** Senior Software Architect  
**Milestone:** Phase 7.2.9 — Modular Boundary Remediation  
**Verdict:** **PASS WITH CONDITIONS** (All 16 verified cross-module private imports remediated, 0 private imports remaining; automated architectural guard added and verified passing; collection ownership matrix cataloged; legacy schema cross-writes documented as architectural exceptions for Phase 7.3)

---

## 1. Executive Summary & Quantitative Metrics

Phase 7.2.9 resolves architectural boundary violations within the FastAPI modular monolith backend identified during the Phase 7.2.7 independent migration reconciliation audit. The audit highlighted tight cross-module coupling where `assignments` and `enrollment` directly imported internal repositories (`PyMongoClassroomRepository`), repository interfaces (`IClassroomRepository`), application use cases (`GetClassroomUseCase`), internal DTOs, and private domain exceptions (`ClassroomNotFoundException`, `UnauthorizedClassroomAccessException`) from the `classrooms` module.

Furthermore, several modules directly queried MongoDB collections owned by other bounded contexts without passing through public service interfaces.

### Quantitative Scorecard

| Metric | Target | Actual Result | Status |
| :--- | :---: | :---: | :---: |
| **Original Private Imports Identified** | 16 | 16 | Verified |
| **Private Imports Successfully Remediated** | 16 | 16 | 100% Remediated |
| **Private Imports Remaining** | 0 | **0** | **Compliant** |
| **Total Cross-Module Imports Analyzed** | 33 | 23 (Consolidated) | Clean |
| **Public-Only Contract Compliance** | 100% | **100% (23/23)** | **Compliant** |
| **Automated Architecture Tests Added** | >= 1 | 2 (Static import AST + contract verification) | Passing |
| **Verified Collection Write Violations Remediated / Scoped** | All | 3 Documented Architectural Exceptions | Under Control |
| **Regressions in Existing Test Suite** | 0 | 0 | Verified |

---

## 2. Inventory and Classification of the Original 16 Private Imports

An AST and regex-based scan confirmed all 16 private cross-module imports previously flagged in Phase 7.2.7:

| # | Consuming File | Consumed Classrooms Component | Import Type Classification | Architectural Risk |
| :- | :--- | :--- | :--- | :--- |
| **1** | `assignments/public.py:10` | `PyMongoClassroomRepository` | Private Repository Implementation | Concrete DB adapter dependency in public service layer |
| **2** | `assignments/application/use_cases.py:18` | `IClassroomRepository` | Internal Interface Contract | Bypasses public application contract `IClassroomService` |
| **3** | `assignments/application/use_cases.py:61` | `ClassroomNotFoundException` | Private Domain Exception | Couples application use case to private domain internals |
| **4** | `assignments/application/use_cases.py:66` | `UnauthorizedClassroomAccessException` | Private Domain Exception | Couples application use case to private domain internals |
| **5** | `assignments/application/use_cases.py:127` | `ClassroomNotFoundException` | Private Domain Exception | Couples application use case to private domain internals |
| **6** | `assignments/application/use_cases.py:132` | `UnauthorizedClassroomAccessException` | Private Domain Exception | Couples application use case to private domain internals |
| **7** | `assignments/application/use_cases.py:171` | `UnauthorizedClassroomAccessException` | Private Domain Exception | Couples application use case to private domain internals |
| **8** | `assignments/presentation/router.py:29` | `PyMongoClassroomRepository` | Private Repository Implementation | Route handlers directly instantiate another module's repository |
| **9** | `enrollment/application/use_cases.py:3` | `IClassroomRepository` | Internal Interface Contract | Injected into multiple enrollment use cases |
| **10** | `enrollment/application/use_cases.py:39` | `ClassroomNotFoundException` | Private Domain Exception | Couples application use case to private domain internals |
| **11** | `enrollment/application/use_cases.py:44` | `UnauthorizedClassroomAccessException` | Private Domain Exception | Couples application use case to private domain internals |
| **12** | `enrollment/application/use_cases.py:178` | `UnauthorizedClassroomAccessException` | Private Domain Exception | Couples application use case to private domain internals |
| **13** | `enrollment/application/use_cases.py:226` | `UnauthorizedClassroomAccessException` | Private Domain Exception | Couples application use case to private domain internals |
| **14** | `enrollment/presentation/responses.py:3` | `ClassroomDTO` | Internal Application DTO | Imported from `classrooms.application.dtos` rather than public contract |
| **15** | `enrollment/presentation/router.py:5` | `GetClassroomUseCase` | Private Application Use Case | Direct cross-module invocation of internal use case |
| **16** | `enrollment/presentation/router.py:6` | `PyMongoClassroomRepository` | Private Repository Implementation | Route handlers directly instantiate another module's repository |

### Classification Breakdown
- **Private Repository Implementations:** 4 imports (`assignments/public.py`, `assignments/presentation/router.py`, `enrollment/presentation/router.py` [x2])
- **Internal Interface Contracts:** 2 imports (`assignments/application/use_cases.py`, `enrollment/application/use_cases.py`)
- **Private Domain Exceptions:** 8 imports (lines in `assignments` and `enrollment` use cases)
- **Application Use Cases:** 1 import (`GetClassroomUseCase` in `enrollment/presentation/router.py`)
- **Application DTOs:** 1 import (`ClassroomDTO` in `enrollment/presentation/responses.py`)

---

## 3. Additional Violations & Dependency Audit

A full repository scan of all files in `backend/app/modules/` for cross-module imports revealed **33 total cross-module imports**.
- **16 imports** were the private imports identified above.
- **17 imports** were legitimate dependencies on public contracts (`*.public`):
  - `assignments -> enrollment.public` (2 imports)
  - `examinations -> assignments.public` (2 imports)
  - `examinations -> classrooms.public` (2 imports)
  - `examinations -> enrollment.public` (2 imports)
  - `examinations -> study_activity.public` (3 imports)
  - `profiles -> assignments.public`, `classrooms.public`, `enrollment.public`, `examinations.public`, `identity.public`, `study_activity.public` (6 imports)
- **Zero relative cross-module imports** (e.g. `from ..classrooms import ...`) were found.
- Following remediation, total cross-module imports consolidated to **23**, and **100% (23/23)** strictly import from `app.modules.<target>.public`.

---

## 4. Public Module Contracts Introduced and Reused

To satisfy Clean Architecture and DDD boundaries without introducing heavyweight overhead (no event buses or microservices), the public contract in `backend/app/modules/classrooms/public.py` was extended:

```python
class IClassroomService(ABC):
    @abstractmethod
    async def get_classroom(self, classroom_id: str) -> ClassroomDTO | None: ...

    @abstractmethod
    async def get_classroom_or_raise(self, classroom_id: str) -> ClassroomDTO: ...

    @abstractmethod
    async def is_classroom_active(self, classroom_id: str) -> bool: ...

    @abstractmethod
    async def verify_teacher_access(self, classroom_id: str, teacher_id: str) -> ClassroomDTO: ...


class ClassroomService(IClassroomService):
    def __init__(self, db: AsyncDatabase):
        self.repo = PyMongoClassroomRepository(db)

    async def get_classroom(self, classroom_id: str) -> ClassroomDTO | None:
        use_case = GetClassroomUseCase(self.repo)
        try:
            return await use_case.execute(classroom_id)
        except Exception:
            return None

    async def get_classroom_or_raise(self, classroom_id: str) -> ClassroomDTO:
        use_case = GetClassroomUseCase(self.repo)
        return await use_case.execute(classroom_id)

    async def is_classroom_active(self, classroom_id: str) -> bool:
        classroom = await self.repo.get_by_id(classroom_id)
        return classroom is not None and classroom.is_active()

    async def verify_teacher_access(self, classroom_id: str, teacher_id: str) -> ClassroomDTO:
        classroom = await self.get_classroom_or_raise(classroom_id)
        if classroom.teacher_id != teacher_id:
            raise UnauthorizedClassroomAccessException()
        return classroom
```

### Public Exports via `__all__`:
- `IClassroomService`: Interface for dependency injection.
- `ClassroomService`: Standard implementation wired via FastAPI `Depends()`.
- `ClassroomDTO`: Public typed data transfer object.
- `ClassroomNotFoundException`: Public exception indicating a classroom does not exist (HTTP 404).
- `UnauthorizedClassroomAccessException`: Public exception indicating caller is not the owning teacher (HTTP 403).
- `ClassroomArchivedException`: Public exception for archived cohorts (HTTP 400).

---

## 5. Before-and-After Dependency Relationships

```mermaid
flowchart TD
    subgraph BEFORE["Before Phase 7.2.9: Leaky Abstractions & Direct Private Imports"]
        A_ROUTER["assignments/presentation/router.py"] -->|direct instantiation| CR_REPO["classrooms/infrastructure/PyMongoClassroomRepository"]
        A_UC["assignments/application/use_cases.py"] -->|interfaces & exceptions| CR_INTERNALS["classrooms (interfaces & domain exceptions)"]
        A_PUB["assignments/public.py"] -->|direct instantiation| CR_REPO
        E_ROUTER["enrollment/presentation/router.py"] -->|direct execution| CR_UC["classrooms/application/GetClassroomUseCase"]
        E_ROUTER -->|direct instantiation| CR_REPO
        E_UC["enrollment/application/use_cases.py"] -->|interfaces & exceptions| CR_INTERNALS
        E_RESP["enrollment/presentation/responses.py"] -->|internal DTO| CR_DTOS["classrooms/application/dtos/ClassroomDTO"]
    end

    subgraph AFTER["After Phase 7.2.9: Strict Public Contracts"]
        A2_ROUTER["assignments/presentation/router.py"] -->|depends on| CR_PUB["classrooms/public.py (IClassroomService, ClassroomService, ClassroomDTO)"]
        A2_UC["assignments/application/use_cases.py"] -->|depends on| CR_PUB
        A2_PUB["assignments/public.py"] -->|depends on| CR_PUB
        E2_ROUTER["enrollment/presentation/router.py"] -->|depends on| CR_PUB
        E2_UC["enrollment/application/use_cases.py"] -->|depends on| CR_PUB
        E2_RESP["enrollment/presentation/responses.py"] -->|depends on| CR_PUB
    end
```

---

## 6. MongoDB Collection Ownership Analysis

A complete codebase audit of collection queries and write operations identified every multi-module collection access:

| Collection Name | Owning Module | Accessing Module | Operation Type | Business Purpose | Access Mechanism | Boundary Status | Remediation & Architecture Exception Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `classes` | `classrooms` | `classrooms` | INSERT, UPDATE, READ | Cohort lifecycle management | Internal Repository | Compliant | Sole owner and sole accessor. |
| `classroom_assignments` | `assignments` | `assignments` | INSERT, UPDATE, READ | Assignment lifecycle | Internal Repository | Compliant | Sole owner and sole accessor. |
| `daily_task_units` | `assignments` | `assignments` | READ | 30-day curriculum units | Internal Repository | Compliant | Sole owner and sole accessor. |
| `class_memberships` | `enrollment` | `enrollment` | INSERT, UPDATE, READ | Student memberships & roster | Internal Repository | Compliant | Owning module controls all state mutations. |
| `class_memberships` | `enrollment` | `classrooms` | READ (`count_documents`) | Computes `active_students_count` in classroom summaries | Direct DB query in `PyMongoClassroomRepository` | Acceptable Read-Only Aggregation | Cross-module read query does not mutate state. Documented for future optimization. |
| `class_join_requests` | `enrollment` | `enrollment` | INSERT, UPDATE, READ | Pending class join requests | Internal Repository | Compliant | Owning module controls all state mutations. |
| `class_join_requests` | `enrollment` | `classrooms` | READ (`count_documents`) | Computes `pending_requests_count` in classroom summaries | Direct DB query in `PyMongoClassroomRepository` | Acceptable Read-Only Aggregation | Cross-module read query does not mutate state. |
| `users` | `identity` | `identity` | INSERT, UPDATE, READ | Authentication & user credentials | Internal Repository | Compliant | Primary authoritative owner. |
| `users` | `identity` | `enrollment` | READ (`find_one`, `find`) | Resolves student/teacher display names and emails | Direct DB query in `enrollment` use cases | Acceptable Cross-Module Read | Read-only identity projection; preserves existing batch performance. |
| `users` | `identity` | `profiles` | READ, UPDATE (`fullName`) | Teacher profile synchronization with user document | Direct DB query in `PyMongoTeacherProfileRepository` | **Architectural Exception #1** | Legacy Express schema synchronization. Documented exception for Phase 7.3. |
| `users` | `identity` | `study_activity` | UPDATE (`studyHeatmap`) | Atomic positional increment on user's daily activity heatmap | Direct DB query in `PyMongoStudyActivityRepository` | **Architectural Exception #2** | Legacy Express frontend compatibility contract (`users.studyHeatmap`). Documented exception for Phase 7.3. |
| `studentprofiles` | `profiles` | `profiles` | INSERT, UPDATE, READ | Student learning bio, target band, subscription | Internal Repository | Compliant | Primary authoritative owner. |
| `studentprofiles` | `profiles` | `identity` | INSERT (`update_one` with `$setOnInsert`) | Auto-provisions default student profile during user registration | Direct DB query in `PyMongoUserRepository.create` | **Architectural Exception #3** | User signup bootstrapping. Safe idempotent `$setOnInsert`. Future Phase 7.3 domain event target. |
| `organization_memberships` | `organizations` | `organizations` | INSERT, UPDATE, READ | Multi-tenant RBAC memberships | Internal Repository | Compliant | Sole owner and writer. |
| `organization_memberships` | `organizations` | `enrollment` | READ (`find_one`) | Cross-tenant enrollment protection validation | Direct DB query in `InviteStudentToClassUseCase` | Acceptable Cross-Module Read | Read-only tenant validation guard. |
| `examination_attempts` | `examinations` | `examinations` | INSERT, UPDATE, READ | Authoritative exam state, timer snapshots, answers | Internal Repository | Compliant | Sole owner and sole accessor. |
| `writing_*` (8 collections) | `writing` | `writing` | INSERT, UPDATE, READ | Writing tasks, prompts, submissions, evaluations, reviews | Internal Repository | Compliant | Sole owner and sole accessor. |

---

## 7. Changes Implemented & Justification

1. **`backend/app/modules/classrooms/public.py`**:
   - Added `get_classroom_or_raise` to provide authoritative retrieval or raise `ClassroomNotFoundException`.
   - Added `verify_teacher_access` to consolidate classroom existence and teacher authorization validation into a single public method.
   - Re-exported `ClassroomDTO`, `ClassroomNotFoundException`, `UnauthorizedClassroomAccessException`, and `ClassroomArchivedException`.
2. **`backend/app/modules/assignments/public.py`**:
   - Replaced `PyMongoClassroomRepository` with `ClassroomService(db)`.
3. **`backend/app/modules/assignments/application/use_cases.py`**:
   - Injected `IClassroomService` into `CreateAssignmentUseCase`, `ListClassAssignmentsUseCase`, and `GetClassroomHomeworkUnitsUseCase`.
   - Replaced duplicated exception imports with `classroom_service.verify_teacher_access` calls.
4. **`backend/app/modules/assignments/presentation/router.py`**:
   - Replaced instantiation of `PyMongoClassroomRepository` with `ClassroomService(db)`.
5. **`backend/app/modules/enrollment/presentation/responses.py`**:
   - Updated `ClassroomDTO` import to point to `app.modules.classrooms.public`.
6. **`backend/app/modules/enrollment/application/use_cases.py`**:
   - Injected `IClassroomService` into `InviteStudentToClassUseCase`, `RemoveStudentFromClassUseCase`, `ListClassStudentsUseCase`, and `ListStudentMembershipsUseCase`.
   - Removed unused parameter from `RespondToJoinRequestUseCase`.
7. **`backend/app/modules/enrollment/presentation/router.py`**:
   - Removed imports of `GetClassroomUseCase` and `PyMongoClassroomRepository`.
   - Instantiated `ClassroomService(db)` and retrieved classroom details via `classroom_service.get_classroom_or_raise(class_id)`.
8. **`backend/tests/test_modular_boundaries.py`**:
   - Added automated static analysis test `test_no_cross_module_private_imports` that scans AST/imports across all modules and verifies zero private cross-module imports.
   - Added integration test `test_classroom_public_service_contract` verifying positive, 404, and 403 access control through the public contract.

---

## 8. Automated Architecture Test & Verification Results

### 8.1 Architecture Verification Test Suite
- **File:** `backend/tests/test_modular_boundaries.py`
- **Result:** `2 passed in 2.60s`
  - `test_no_cross_module_private_imports`: **PASSED** (0 private imports detected across all modules).
  - `test_classroom_public_service_contract`: **PASSED** (all public interface methods and exception semantics verified).

### 8.2 Affected Educational & Multi-Tenancy Modules Suite
- **Command:** `pytest backend/tests/test_modular_boundaries.py backend/tests/test_educational_management.py backend/tests/test_student_dashboard.py backend/tests/test_organization_endpoints.py`
- **Result:** **18 passed, 0 failed** in 42.68s.

### 8.3 Core System & Security Suite
- **Command:** `pytest backend/tests/test_foundation.py backend/tests/test_mongodb_config.py backend/tests/test_security_core.py backend/tests/test_reverse_proxy_routing.py`
- **Result:** **36 passed, 0 failed** in 39.60s.

### 8.4 Identity & Interoperability Suite
- **Command:** `pytest backend/tests/test_auth_endpoints.py backend/tests/test_auth_concurrency.py backend/tests/test_auth_interoperability.py`
- **Result:** **57 passed, 0 failed** in 138.31s.

### 8.5 Writing Evaluation Suite
- **Command:** `pytest backend/tests/test_writing_evaluation.py`
- **Result:** **52 passed, 0 failed** in 102.32s.

### Cumulative Verification Total
**165 passed tests executed** across all core platform modules with zero regressions.

---

## 9. Unresolved Architectural Exceptions & Technical Risks

Per Section 4 of the specification, the following dependencies are recorded as documented architectural exceptions rather than introducing artificial abstractions that could destabilize existing production semantics:

1. **Teacher Profile Full Name Synchronization (`profiles` -> `users` collection):**
   - *Behavior:* `PyMongoTeacherProfileRepository.save` updates `fullName` on the `users` collection document in addition to `teacher_profiles`.
   - *Reason:* Legacy Express models stored teacher names directly on the `users` document.
   - *Phase 7.3 Action:* Replace with an `IIdentityService.update_user_name(...)` public method or an internal integration event.
2. **Study Heatmap Compatibility Synchronization (`study_activity` -> `users.studyHeatmap`):**
   - *Behavior:* `PyMongoStudyActivityRepository.record_event` performs an atomic positional increment on `users.studyHeatmap` array.
   - *Reason:* Legacy Express frontend reads user activity heatmaps from the embedded `studyHeatmap` array on the user document.
   - *Phase 7.3 Action:* Once legacy Express endpoints are retired and the frontend exclusively calls `GET /api/v1/students/me/study-activity/heatmap`, remove the embedded sync.
3. **Student Profile Registration Bootstrapping (`identity` -> `studentprofiles`):**
   - *Behavior:* When a student registers, `PyMongoUserRepository.create` executes an idempotent `$setOnInsert` in `studentprofiles`.
   - *Reason:* Ensures immediate availability of subscription tier and default bio when the student first navigates to the dashboard.
   - *Phase 7.3 Action:* Decouple via a lightweight domain event (`UserRegisteredEvent`) or `IProfilesService.bootstrap_student_profile(...)`.

---

## 10. Final Git Status & Diff Statistics

### 10.1 `git status -s`
```text
 M client/nginx.conf
 M client/src/components/student/ReadingPassageWithBlocks.jsx
 M client/src/components/student/exam/ExamPhoneLockPairing.jsx
 M client/src/components/student/exam/useExamPhoneLockMonitor.js
 M client/src/pages/student/StudentListeningBlockPage.jsx
 M client/src/pages/student/StudentListeningFullTestDetailPage.jsx
 M client/src/pages/student/StudentTestStartPage.jsx
 M client/src/pages/student/StudentWritingTask1TaskPage.jsx
 M client/src/pages/student/StudentWritingTask2TaskPage.jsx
 M client/vite.config.js
 D data.json
 D db.json
 M docker-compose.yml
 M server/config/db.js
 M server/controllers/authController.js
 M server/package.json
 M server/server.js
 M server/services/examPhoneLockWs.js
 M server/utils/authTokens.js
?? .agents/
?? .env.example
?? .github/
?? PROJECT_DOCUMENTATION.md
?? README.md
?? backend/
?? "client/public/practice 4.docx"
?? client/src/components/student/exam/ExamPhoneBreachWarningModal.jsx
?? client/src/utils/device.js
?? docker-compose.staging.yml
?? docs/
?? frontend/
?? proxy/
?? scripts/
?? server/config/jwtValidation.js
?? server/tests/
```

### 10.2 Scope Preservation Verification
- Zero pre-existing tracked or untracked client/server files were overwritten, reverted, or cleaned.
- Zero destructive Git operations performed.
- All modifications strictly localized to `backend/app/modules/classrooms/public.py`, `backend/app/modules/assignments/`, `backend/app/modules/enrollment/`, and new test `backend/tests/test_modular_boundaries.py`.

---

## 11. Milestone Verdict

**Verdict: `PASS WITH CONDITIONS`**
- **Conditions Met:**
  1. All 16 verified private cross-module imports successfully eliminated.
  2. Zero private cross-module imports remain in the codebase.
  3. All 23 cross-module dependencies strictly adhere to public contracts (`*.public`).
  4. Automated architecture tests verify modular boundaries and prevent regressions.
  5. 165 backend tests executed and verified passing.
  6. 3 legacy schema cross-writes cataloged as documented architectural exceptions for Phase 7.3.
