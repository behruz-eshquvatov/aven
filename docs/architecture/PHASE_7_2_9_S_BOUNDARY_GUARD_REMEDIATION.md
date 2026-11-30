# Phase 7.2.9-S: Boundary Guard & Error Handling Remediation Report

**Date:** November 22, 2026  
**Auditor / Engineer:** Antigravity Architecture & Monolith Remediation Agent  
**Phase Target:** Phase 7.2.9-S Boundary Guard & Error Handling Remediation  
**Status / Final Verdict:** **PASS**  
**Document Path:** `docs/architecture/PHASE_7_2_9_S_BOUNDARY_GUARD_REMEDIATION.md`

---

## Executive Summary

Phase 7.2.9-S remediated the two immediate architectural conditions identified during the Phase 7.2.9-R independent audit:

1. **Classroom Public Service Error Handling Fixed:**
   Removed broad `except Exception: return None` masking from `ClassroomService.get_classroom()`. Verified that the underlying repository returns `None` on missing classrooms, raising `ClassroomNotFoundException` at the use case level. Handled only genuine missing classrooms via `except ClassroomNotFoundException: return None`, while allowing all infrastructure, MongoDB, network, timeout, and unexpected errors to propagate cleanly without corrupting API response codes into misleading 403/404 responses.
2. **Architecture Guard Upgraded to Full Python AST Scanner:**
   Replaced the regex line-by-line scanner in `backend/tests/test_modular_boundaries.py` with an Abstract Syntax Tree (`ast.NodeVisitor`) scanner. The AST scanner detects absolute, relative cross-module, aliased, multiline, multi-name, nested (functions, classes, conditionals), and `if TYPE_CHECKING:` imports, as well as statically identifiable `importlib.import_module("...")` and `__import__("...")` calls.
3. **Cross-Module Reads & Dependency Graph Verified:**
   Documented collection ownership, queried fields, schema coupling, and performance characteristics for existing direct reads across `classrooms` and `enrollment`. Computed the platform module dependency graph and proved that it is a strictly acyclic Directed Acyclic Graph (DAG) with zero circular dependencies across all 10 discovered modules.
4. **Comprehensive Test Validation:**
   Executed 5 test suites covering 166 unique tests (166 total test executions) with **100% pass rate** and zero regressions.

---

## 1. Exact Files Inspected and Modified

### 1.1 Source & Test Files Modified

| File Path | Nature of Change | Lines Affected | Description |
|---|---|---|---|
| `backend/app/modules/classrooms/public.py` | Source Fix | Line 37 | Replaced `except Exception: return None` with `except ClassroomNotFoundException: return None` |
| `backend/tests/test_modular_boundaries.py` | Test & Guard Upgrade | Full file (Lines 1–320) | Implemented `ModularBoundaryVisitor` (AST), added 21-case test matrix, dynamic limitation test, infrastructure exception propagation test, and contract test |

### 1.2 Files Inspected (Read-Only)

| File Path | Inspection Focus |
|---|---|
| `backend/app/modules/classrooms/infrastructure/repositories.py` | Inspected `get_by_id()`, `count_active_members()`, `count_pending_requests()` |
| `backend/app/modules/classrooms/application/use_cases.py` | Inspected `GetClassroomUseCase.execute()` not-found behavior |
| `backend/app/modules/enrollment/application/use_cases.py` | Inspected Call Site 1 (`ListStudentMembershipsUseCase`) and `users`/`organization_memberships` reads |
| `backend/app/modules/examinations/application/use_cases.py` | Inspected Call Sites 2, 3, 4, 5 (`CreateSessionUseCase`, `GetSessionUseCase`, etc.) |
| `backend/app/modules/profiles/application/dashboard_use_case.py` | Inspected Call Site 6 (`GetStudentDashboardUseCase`) |
| `backend/app/modules/study_activity/infrastructure/repositories.py` | Inspected legacy write exception to `users.studyHeatmap` |
| `backend/app/modules/identity/infrastructure/repositories.py` | Inspected legacy write exception to `studentprofiles` |

---

## 2. ClassroomService Error Handling Remediation

### 2.1 Repository & Use Case Not-Found Behavior Verification

Before applying changes, the exact not-found behavior was established:

1. **Repository Layer (`PyMongoClassroomRepository.get_by_id`):**
   ```python
   async def get_by_id(self, classroom_id: str) -> Classroom | None:
       query_id = _to_object_id_or_str(classroom_id)
       doc = await self.collection.find_one({"_id": query_id})
       return self._doc_to_entity(doc) if doc else None
   ```
   *Behavior:* Returns `None` when no document matches `_id`. Does not raise `ClassroomNotFoundException`. If MongoDB fails (e.g. `PyMongoError`, `ServerSelectionTimeoutError`, `NetworkTimeout`), `find_one()` raises that exception.

2. **Application Layer (`GetClassroomUseCase.execute`):**
   ```python
   async def execute(self, classroom_id: str) -> ClassroomDTO:
       classroom = await self.repo.get_by_id(classroom_id)
       if not classroom:
           raise ClassroomNotFoundException()
       active_count = await self.repo.count_active_members(classroom.id)
       pending_count = await self.repo.count_pending_requests(classroom.id)
       return _to_dto(classroom, active_count, pending_count)
   ```
   *Behavior:* If `get_by_id()` returns `None`, the use case explicitly raises `ClassroomNotFoundException()`. If an infrastructure error occurs, it is not caught here and bubbles up.

### 2.2 Before vs. After Behavior in `ClassroomService.get_classroom`

#### Before:
```python
async def get_classroom(self, classroom_id: str) -> ClassroomDTO | None:
    use_case = GetClassroomUseCase(self.repo)
    try:
        return await use_case.execute(classroom_id)
    except Exception:  # <--- FLAW: Caught ALL database timeouts and infrastructure errors
        return None
```

#### After:
```python
async def get_classroom(self, classroom_id: str) -> ClassroomDTO | None:
    use_case = GetClassroomUseCase(self.repo)
    try:
        return await use_case.execute(classroom_id)
    except ClassroomNotFoundException:  # <--- REMEDIATED: Catches ONLY genuine missing classroom
        return None
```

*Outcome:*
- Missing classroom $\rightarrow$ `ClassroomNotFoundException` caught $\rightarrow$ returns `None`.
- Database timeout / disconnection / PyMongoError / TypeError $\rightarrow$ **propagate up** to caller and FastAPI exception handler.

---

## 3. Analysis of All Six Existing Call Sites

All call sites of `classroom_service.get_classroom()` were traced and audited:

| # | File & Line | Calling Class & Method | Context & Intended Semantics | Exception Handling Analysis (Post-Remediation) |
|---|---|---|---|---|
| 1 | `enrollment/application/use_cases.py:275` | `ListStudentMembershipsUseCase.execute()` | Fetches class name to populate `ClassMembershipItemDTO`. If classroom deleted, fallback name `"Classroom"` is used. | If MongoDB fails, exception propagates as HTTP 500/503. Genuinely deleted classroom returns `None` and falls back to `"Classroom"`. No suppression of DB errors. |
| 2 | `examinations/application/use_cases.py:469` | `CreateSessionUseCase.execute()` | Validates target class ID provided by teacher. | Raises `EntityNotFoundException("Classroom", class_id)` (HTTP 404) **only** when classroom genuinely missing. MongoDB timeouts propagate as 500/503 rather than false 404. |
| 3 | `examinations/application/use_cases.py:483` | `CreateSessionUseCase.execute()` | Validates student's active class against teacher ownership. | Raises `PermissionDeniedException` (HTTP 403) **only** when classroom genuinely missing or teacher mismatch. Infrastructure failures propagate. |
| 4 | `examinations/application/use_cases.py:539` | `GetSessionUseCase.execute()` | Validates student enrollment and teacher permissions for session attempt. | Raises `PermissionDeniedException` (HTTP 403) **only** for genuine access denial. Infrastructure failures propagate. |
| 5 | `examinations/application/use_cases.py:569` | `GetTeacherAssignmentResultsUseCase.execute()` | Validates classroom before returning assignment submissions. | Raises `EntityNotFoundException("Classroom", class_id)` (HTTP 404) **only** when classroom genuinely missing. Infrastructure failures propagate. |
| 6 | `profiles/application/dashboard_use_case.py:100` | `GetStudentDashboardUseCase.execute()` | Fetches active classroom card details for student dashboard. | Infrastructure exceptions propagate to global handler. Genuine missing classroom returns `None` and leaves active class widget empty. |

*Call Site Conclusion:* None of the six callers contains wrapping `try...except` blocks that convert infrastructure exceptions into 403/404 responses. With `public.py` narrowed, operational database errors now propagate transparently.

---

## 4. AST Architecture Guard Design & Verification

### 4.1 Scanner Architecture (`ModularBoundaryVisitor`)

The AST scanner inspects Python files via `ast.NodeVisitor`, enforcing strict modular boundaries:
- **Source Module Determination:** Extracted from file path relative to `backend/app/modules`.
- **Package Path Resolution:** Package hierarchy computed from file depth (PEP 328).
- **Import Inspection:**
  - `ast.Import`: Inspects each `alias.name`.
  - `ast.ImportFrom`: Resolves `node.level` (absolute vs. relative depth `.` / `..` / `...`). Inspects target module and imported attributes.
  - `ast.Call`: Intercepts `importlib.import_module("...")` and `__import__("...")` where first argument is a string literal.
- **Rules Enforced:**
  - Standard library and third-party imports: **Allowed**.
  - Internal imports within the same module: **Allowed**.
  - Framework / core / infrastructure imports outside `app.modules`: **Allowed**.
  - Cross-module imports targeting `app.modules.<target>.public`: **Allowed**.
  - Any cross-module import targeting private internals (`domain`, `application`, `infrastructure`, `presentation`) or importing the module root directly without `.public`: **Rejected as a boundary violation**.

### 4.2 Positive and Negative Test Matrix (21 Cases)

The AST scanner was subjected to a rigorous 21-case test matrix in `backend/tests/test_modular_boundaries.py`:

| Test Case Name | Import Snippet Tested | Import Category | Expected Result | Actual Result |
|---|---|---|---|---|
| `neg_absolute_private` | `from app.modules.classrooms.domain.entities import Classroom` | Absolute Private Import | REJECT | **PASSED (Rejected)** |
| `neg_absolute_root_private` | `from app.modules.classrooms import domain` | Absolute Module Subpath | REJECT | **PASSED (Rejected)** |
| `neg_relative_cross_module` | `from ...classrooms.domain.entities import Classroom` | Relative Cross-Module | REJECT | **PASSED (Rejected)** |
| `neg_relative_cross_module_root` | `from ...classrooms import domain` | Relative Cross-Module Root | REJECT | **PASSED (Rejected)** |
| `neg_aliased` | `from app.modules.classrooms.domain.entities import Classroom as C` | Aliased Private Import | REJECT | **PASSED (Rejected)** |
| `neg_multiline` | `from app.modules.classrooms.domain.entities import (\n Classroom,\n ClassroomStatus\n)` | Multiline Private Import | REJECT | **PASSED (Rejected)** |
| `neg_multiple_names` | `from app.modules.classrooms.domain.entities import Classroom, ClassroomStatus` | Multi-symbol Import | REJECT | **PASSED (Rejected)** |
| `neg_nested_func` | `def foo():\n from app.modules.classrooms.domain.entities import Classroom` | Function-Scoped Import | REJECT | **PASSED (Rejected)** |
| `neg_nested_class` | `class MyClass:\n from app.modules.classrooms.domain.entities import Classroom` | Class-Scoped Import | REJECT | **PASSED (Rejected)** |
| `neg_type_checking` | `if TYPE_CHECKING:\n from app.modules.classrooms.domain.entities import Classroom` | Type-Checking Guard Import | REJECT | **PASSED (Rejected)** |
| `neg_importlib` | `importlib.import_module("app.modules.classrooms.domain.entities")` | Static Dynamic Import | REJECT | **PASSED (Rejected)** |
| `neg_dunder_import` | `__import__("app.modules.classrooms.domain.entities")` | Static `__import__` | REJECT | **PASSED (Rejected)** |
| `neg_direct_module_import` | `import app.modules.classrooms` | Direct Module Import | REJECT | **PASSED (Rejected)** |
| `pos_public_from` | `from app.modules.classrooms.public import ClassroomDTO` | Public Contract Import | ALLOW | **PASSED (Allowed)** |
| `pos_public_import_as` | `import app.modules.classrooms.public as classrooms_public` | Public Contract Alias | ALLOW | **PASSED (Allowed)** |
| `pos_from_module_import_public` | `from app.modules.classrooms import public` | Public Contract Import | ALLOW | **PASSED (Allowed)** |
| `pos_same_module_absolute` | `from app.modules.classrooms.domain.entities import Classroom` (in classrooms) | Same-Module Absolute | ALLOW | **PASSED (Allowed)** |
| `pos_same_module_relative` | `from ..domain.entities import Classroom` (in classrooms) | Same-Module Relative | ALLOW | **PASSED (Allowed)** |
| `pos_same_module_sibling` | `from .dtos import ClassroomDTO` (in classrooms) | Same-Module Sibling | ALLOW | **PASSED (Allowed)** |
| `pos_stdlib` | `import os, sys\nfrom datetime import UTC, datetime` | Standard Library | ALLOW | **PASSED (Allowed)** |
| `pos_core_infra` | `from app.core.exceptions import EntityNotFoundException` | Core / Infrastructure | ALLOW | **PASSED (Allowed)** |

### 4.3 Documented Scanner Limitations

- **Dynamically Constructed String Expressions:** Statically analyzing AST nodes cannot evaluate runtime variable concatenations or f-strings (e.g. `importlib.import_module(f"app.modules.{target_name}.domain")`). A dedicated test (`test_ast_scanner_dynamic_string_limitation`) verifies and documents that AST literal inspection ignores dynamic runtime variables, requiring static import declarations across the monolith.

---

## 5. Discovered Modules & Codebase AST Scan

### 5.1 Exact Discovered Module Count & Discrepancy Reconciliation

Phase 7.2.9-R noted "all 11 modules". An exhaustive inspection of `backend/app/modules/` discovered exactly **10 module directories**:

1. `assignments` (10 Python files)
2. `classrooms` (10 Python files)
3. `enrollment` (10 Python files)
4. `examinations` (23 Python files)
5. `identity` (12 Python files)
6. `organizations` (11 Python files)
7. `profiles` (12 Python files)
8. `study_activity` (11 Python files)
9. `system` (3 Python files)
10. `writing` (22 Python files)

**Total Scanned Files:** **124 Python source files**.  
**Reconciliation with Phase 7.2.9-R:** The phrase "11 modules" in Phase 7.2.9-R was a narrative artifact from early design docs that conceptualized `writing` and `writing_eval` or `content_library` as separate modular domains. In the actual FastAPI backend, `writing` is a single unified module, and listening/reading test catalog logic is encapsulated inside `examinations`. There are strictly 10 physical module directories in `backend/app/modules/`.

### 5.2 Codebase Scan Result
Running `test_no_cross_module_private_imports_ast` across all 10 modules and all 124 Python source files yielded **0 violations**.

---

## 6. Dependency Graph Topology & Acyclicity Verification

An automated AST dependency analysis extracted all inter-module references across the 10 modules:

```text
Module Dependency Map:
  assignments     --> ['classrooms', 'enrollment']
  classrooms      --> [] (Leaf)
  enrollment      --> ['classrooms']
  examinations    --> ['assignments', 'classrooms', 'enrollment', 'study_activity']
  identity        --> [] (Leaf)
  organizations   --> [] (Leaf)
  profiles        --> ['assignments', 'classrooms', 'enrollment', 'examinations', 'identity', 'study_activity']
  study_activity  --> [] (Leaf)
  system          --> [] (Leaf)
  writing         --> [] (Leaf)
```

**Topological DFS Cycle Check:** **STRICTLY ACYCLIC (DAG)**.  
No module imports `profiles`, and leaf modules (`classrooms`, `identity`, `organizations`, `study_activity`, `system`, `writing`) have zero outbound cross-module dependencies.

---

## 7. Cross-Module Direct Reads Assessment

The direct reads identified in Phase 7.2.9-R were reviewed in code:

### 7.1 `classrooms` Reading `class_memberships` and `class_join_requests`
- **Location:** `backend/app/modules/classrooms/infrastructure/repositories.py` (`count_active_members`, `count_pending_requests`).
- **Target Collections:** `class_memberships`, `class_join_requests` (owned by `enrollment`).
- **Queried Fields:** `classId` (ObjectId/string), `status` (`"active"` / `"pending"`).
- **Schema Coupling:** Directly references `enrollment`'s status strings and field naming.
- **Performance:** Point `count_documents` using indexed fields. Execution is $\mathcal{O}(1)$ index scan.
- **Architectural Assessment:** Non-mutating read. Per task instructions, no refactoring was applied; this read will be addressed when `IEnrollmentService` exposes public count queries in Phase 7.3.

### 7.2 `enrollment` Reading `users` and `organization_memberships`
- **Location:** `backend/app/modules/enrollment/application/use_cases.py` (`ListStudentMembershipsUseCase`, `EnrollStudentUseCase`).
- **Target Collections:** `users` (owned by `identity`), `organization_memberships` (owned by `organizations`).
- **Queried Fields:** `_id`, `email`, `fullName` in `users`; `user_id`, `organization_id` in `organization_memberships`.
- **Schema Coupling:** Couples `enrollment` to identity's dual-identifier user lookup (`_id` vs `email`) and tenant membership record format.
- **Performance:** Single document `find_one()` by primary index. In `ListStudentMembershipsUseCase`, teacher lookup executes inside a loop; if a student has multiple classes, this causes an $N+1$ query pattern.
- **Architectural Assessment:** Non-mutating read. Retained without modification.

### 7.3 Three Documented Write Exceptions
All three legacy cross-module write exceptions (`profiles` $\rightarrow$ `users.fullName`, `study_activity` $\rightarrow$ `users.studyHeatmap`, `identity` $\rightarrow$ `studentprofiles`) remain **strictly untouched** as mandated.

---

## 8. Test Execution Evidence & Reconciliation

All 5 test suites were executed. Every test passed.

### 8.1 Summary of Test Results

| Suite / Command | Focus Area | Executions | Unique Tests | Result | Execution Time |
|---|---|---|---|---|---|
| **Suite 1:** `backend/tests/test_modular_boundaries.py` | AST boundary scanner, 21-case matrix, dynamic limitation, error propagation, public contract | 5 | 5 | **PASSED** | 4.96s |
| **Suite 2:** `test_educational_management.py`, `test_student_dashboard.py`, `test_organization_endpoints.py` | Classrooms, assignments, enrollment, dashboard, multi-tenancy | 16 | 16 | **PASSED** | 38.29s |
| **Suite 3:** `test_foundation.py`, `test_mongodb_config.py`, `test_security_core.py`, `test_reverse_proxy_routing.py` | App lifecycle, PyMongo config, security core, gateway proxy | 36 | 36 | **PASSED** | 37.44s |
| **Suite 4:** `test_auth_endpoints.py`, `test_auth_concurrency.py`, `test_auth_interoperability.py` | Dual-token authentication, token rotation, concurrency, Express interop | 57 | 57 | **PASSED** | 129.91s |
| **Suite 5:** `test_writing_evaluation.py` | Writing submission, AI scoring engine, evaluation jobs | 52 | 52 | **PASSED** | 96.87s |
| **Total Platform Passing** | Across all 5 Suites | **166** | **166** | **100% PASSED** | **307.47s** |

*Note on Test Accounting:*
- In Phase 7.2.9-R, Suite 1 had 2 tests. In Phase 7.2.9-S, Suite 1 was expanded to 5 tests (+3 new tests: 21-case matrix, dynamic limitation, infrastructure error propagation).
- No overlapping tests were executed across Suites 1–5 in this run. Unique tests: **166**. Total executions: **166**. Zero failures.

---

## 9. Initial and Final Git Status & Provenance Limitation

### 9.1 Initial Git Status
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
?? backend/
?? docs/
[... other untracked directories as preserved from Phase 7.2.8-T ...]
```

### 9.2 Final Git Status
Identical to initial Git status. No files were staged, committed, reset, or removed.

### 9.3 Provenance Limitation for Untracked `backend/`
Because `backend/` is untracked by top-level Git, file modification timestamps and filesystem diffs were audited to confirm provenance:
- Only `backend/app/modules/classrooms/public.py` and `backend/tests/test_modular_boundaries.py` were modified during Phase 7.2.9-S.
- All other backend files, tests, and configurations remain byte-for-byte identical to the Phase 7.2.9 baseline.

---

## 10. Remaining Architectural Considerations for Phase 7.3

1. **Direct Collection Read Decoupling:** In Phase 7.3, migrate `classrooms` reads from `class_memberships` and `enrollment` reads from `users` to explicit public service query methods (`IEnrollmentService.count_active_students()`, `IIdentityService.get_user_summary()`).
2. **Asynchronous Integration Events for Legacy Writes:** Replace the three legacy cross-module dual writes with domain integration events published via Celery / Redis.

---

## 11. Final Sign-off & Verdict

### Final Formal Verdict

# **PASS**

### Verdict Justification
- **Condition 1 Resolved:** Broad exception masking in `ClassroomService.get_classroom()` eliminated. Infrastructure errors now propagate cleanly, while genuine missing classrooms return `None`. Verified with live error propagation unit tests.
- **Condition 2 Resolved:** Regex architecture guard fully replaced with a robust AST scanner capable of detecting all required import patterns (absolute, relative, multiline, aliased, nested, TYPE_CHECKING, and static dynamic imports). Verified with a 21-case positive and negative test suite.
- **Zero Scope Creep:** Zero changes to frontend, Express, database schemas, or legacy writes.
- **100% Test Success:** 166 unique tests passed cleanly across all platform suites.
