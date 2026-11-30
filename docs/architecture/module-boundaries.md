# Module Boundaries & Data Ownership

## 1. Bounded Contexts & Collection Ownership

| Bounded Context | Module Path | Owned Collections | Public Responsibilities & Interfaces |
| :--- | :--- | :--- | :--- |
| **Identity** | `app.modules.identity` | `users`, `refresh_sessions`, `email_otps` | User registration, authentication, Argon2id/Bcrypt hashing, refresh session rotation (`IIdentityService`). |
| **Organizations** | `app.modules.organizations` | `organizations`, `organization_memberships`, `organization_invitations` | Organization lifecycle, multi-tenant roles, tenant access verification (`IOrganizationsService`). |
| **Profiles** | `app.modules.profiles` | `studentprofiles`, `teacher_profiles` | Student learning bio, target band, subscription metadata, teacher specialization, phone lock exemptions (`IProfilesService`). |
| **Classrooms** | `app.modules.classrooms` | `classes` | Classroom cohort creation, scheduling, teacher ownership, cohort archiving (`IClassroomService`). |
| **Enrollment** | `app.modules.enrollment` | `class_memberships`, `class_join_requests` | Class invitations, join requests, active membership constraints, cross-tenant enrollment blocking (`IEnrollmentService`). |
| **Assignments** | `app.modules.assignments` | `classroom_assignments`, `daily_task_units`, `student_task_attempts` (legacy read access during migration) | Cohort-targeted homework, student task history, and assignment lookup for exam authorization (`IAssignmentService`). |
| **Notifications** | `app.modules.notifications` | `notifications` | Recipient-scoped inboxes, read status, and classroom announcements. Classroom authorization and recipient IDs come from public Classroom and Enrollment services. |
| **Study Activity** | `app.modules.study_activity` | `study_activities`, syncs to `users.studyHeatmap` | Activity event recording, 5-minute duplicate suppression window, multi-year learning heatmaps (`IStudyActivityService`). |
| **Examination** | `app.modules.examinations` | `examination_attempts` | Exam sessions, server timers, immutable question snapshots, objective scoring, multi-collection hydration, byte-range audio streaming, teacher review workflows (`IExaminationService`). |
| **AI Evaluation** | `app.modules.ai_evaluation` | `writing_analyses` | OpenRouter LLM grading, 4-criteria IELTS rubrics, diagnostic reporting (Phase 6). |
| **Analytics & Telemetry** | `app.modules.analytics` | `student_analytics`, `security_audit_logs` | Performance curves, error patterns, examination telemetry (Phase 7). |

---

## 2. Invariant Rules of Cross-Module Interaction

1. **Direct Repository Access Forbidden:** No module may import, instantiate, or query another module's private repository or collection.
2. **Contract Boundaries:** Cross-module communication must flow strictly through the public interfaces defined in each module's `public.py` (e.g. `IProfilesService`, `IClassroomService`, `IEnrollmentService`, `IAssignmentService`, `IStudyActivityService`, `IOrganizationsService`, `IIdentityService`).
3. **Data Ownership:** Only the owning module's repositories may write to or modify its assigned collections.
4. **Tenant Isolation:** All queries on organization-scoped entities must validate the tenant context (`organization_id`) using `IOrganizationsService.verify_tenant_access`.
5. **Pure Domain Logic:** Domain entities, value objects, and rules must remain pure Python. No framework dependencies (FastAPI, PyMongo, Redis, HTTPX) are allowed inside domain packages.
