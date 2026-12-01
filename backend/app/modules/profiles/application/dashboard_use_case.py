from datetime import UTC, datetime, timedelta
from typing import Any

from pymongo.asynchronous.database import AsyncDatabase

from app.modules.assignments.public import AssignmentService, IAssignmentService
from app.modules.classrooms.public import ClassroomService, IClassroomService
from app.modules.enrollment.public import EnrollmentService, IEnrollmentService
from app.modules.examinations.public import (
    ExaminationCatalogService,
    ExaminationService,
    IExaminationService,
)
from app.modules.writing.public import WritingCatalogService
from app.modules.identity.public import IdentityService, IIdentityService
from app.modules.profiles.application.dashboard_dtos import (
    ActiveClassroomDTO,
    DailyTasksUnitDTO,
    DailyTasksWrapperDTO,
    RecentAttemptSummaryDTO,
    RecentAttemptsWrapperDTO,
    StudentDashboardDTO,
    StudentDashboardStatsDTO,
)
from app.modules.profiles.infrastructure.repositories import (
    PyMongoStudentProfileRepository,
)
from app.modules.study_activity.public import IStudyActivityService, StudyActivityService


def calculate_study_streak(heatmap_days: list[Any]) -> int:
    today = datetime.now(UTC).date()
    yesterday = today - timedelta(days=1)

    active_dates = set()
    for h in heatmap_days:
        try:
            d = datetime.strptime(h.date, "%Y-%m-%d").date()
            if getattr(h, "minutes_spent", 0) > 0:
                active_dates.add(d)
        except Exception:
            continue

    current_check = (
        today if today in active_dates else (yesterday if yesterday in active_dates else None)
    )
    if not current_check:
        return 0

    streak = 0
    while current_check in active_dates:
        streak += 1
        current_check -= timedelta(days=1)
    return streak


class GetStudentDashboardUseCase:
    """Orchestrates multi-module state into unified student dashboard contract via public contracts."""

    def __init__(
        self,
        db: AsyncDatabase,
        *,
        profile_repo: PyMongoStudentProfileRepository | None = None,
        enrollment_service: IEnrollmentService | None = None,
        classroom_service: IClassroomService | None = None,
        assignment_service: IAssignmentService | None = None,
        study_activity_service: IStudyActivityService | None = None,
        examination_service: IExaminationService | None = None,
        identity_service: IIdentityService | None = None,
    ):
        self.db = db
        self.profile_repo = profile_repo or PyMongoStudentProfileRepository(db)
        self.enrollment_service = enrollment_service or EnrollmentService(db)
        self.classroom_service = classroom_service or ClassroomService(db)
        self.assignment_service = assignment_service or AssignmentService(db)
        self.study_activity_service = study_activity_service or StudyActivityService(db)
        self.examination_service = examination_service or ExaminationService(db)
        self.identity_service = identity_service or IdentityService(db)

    async def execute(self, student_id: str, student_email: str) -> StudentDashboardDTO:
        # 1. Profile & Target Band
        profile = await self.profile_repo.get_by_student_id(student_email)
        if not profile:
            profile = await self.profile_repo.get_by_student_id(student_id)

        target_band = profile.target_band if profile and profile.target_band else 6.5
        full_name = profile.full_name if profile and profile.full_name else ""
        bio = profile.bio if profile and profile.bio else ""

        profile_payload = {
            "id": student_id,
            "email": student_email,
            "fullName": full_name,
            "bio": bio,
            "targetBandScore": target_band,
            "role": "student",
        }

        # 2. Active Classroom
        active_class_dto: ActiveClassroomDTO | None = None
        today_tasks: list[dict[str, Any]] = []
        active_class_id = await self.enrollment_service.get_student_active_class_id(student_id)
        if active_class_id:
            classroom = await self.classroom_service.get_classroom(active_class_id)
            if classroom:
                teacher_name = "Instructor"
                # Lookup teacher via public identity service (never query users collection directly)
                teacher_user = await self.identity_service.get_user_by_id(classroom.teacher_id)
                if teacher_user:
                    teacher_name = teacher_user.full_name or teacher_user.email or "Instructor"

                active_class_dto = ActiveClassroomDTO(
                    id=classroom.id,
                    name=classroom.name,
                    teacherName=teacher_name,
                )

                # Fetch classroom assignments
                assignments = await self.assignment_service.list_published_assignments(
                    active_class_id
                )
                for a in assignments:
                    today_tasks.append(
                        {
                            "id": a.id,
                            "title": a.title,
                            "assignmentType": a.assignment_type,
                            "contentRefId": a.content_ref_id,
                            "dueAt": a.due_at.isoformat() if a.due_at else None,
                            "status": a.status,
                        }
                    )

        # 3. Study Activity & Streak via public StudyActivityService
        heatmap_res = await self.study_activity_service.get_student_heatmap(
            student_id=student_id, days_back=365
        )
        streak_days = calculate_study_streak(heatmap_res.heatmap)
        total_minutes = heatmap_res.total_minutes

        heatmap_entries = [
            {
                "date": h.date,
                "minutesSpent": h.minutes_spent,
                "eventsCount": h.events_count,
            }
            for h in heatmap_res.heatmap
        ]

        # 4. Examination Attempts & Band Calculation via public ExaminationService
        # Filter completed attempts at database level to prevent in-flight starvation (DASH-01)
        completed_attempts = await self.examination_service.list_student_recent_attempts(
            student_id=student_id,
            limit=20,
            status=["submitted", "completed"],
        )
        tests_completed = len(completed_attempts)

        latest_band = 0.0
        for a in completed_attempts:
            if a.evaluation and a.evaluation.band_score is not None:
                latest_band = float(a.evaluation.band_score)
                break

        recent_items: list[RecentAttemptSummaryDTO] = []
        for a in completed_attempts[:11]:
            raw_score = a.evaluation.raw_score if a.evaluation else 0
            total_q = a.evaluation.total_questions if a.evaluation else 0
            band_val = a.evaluation.band_score if a.evaluation else None
            percentage = a.evaluation.percentage if a.evaluation else 0
            completed_at = (
                a.submitted_at.isoformat() if a.submitted_at else datetime.now(UTC).isoformat()
            )
            title = a.test_title or a.test_id
            detail = f"Band {band_val}" if band_val is not None else f"Score {raw_score}/{total_q}"
            to_link = f"/student/examinations/{a.id}/results"

            recent_items.append(
                RecentAttemptSummaryDTO(
                    id=a.id,
                    testId=a.test_id,
                    testTitle=title,
                    section=a.section if isinstance(a.section, str) else str(a.section),
                    score=raw_score,
                    totalQuestions=total_q,
                    band=band_val,
                    percentage=percentage,
                    completedAt=completed_at,
                    title=title,
                    detail=detail,
                    to=to_link,
                )
            )

        # 5. Build Daily Tasks Units from published 30-day curriculum (with classroom assignment fallback)
        daily_units: list[DailyTasksUnitDTO] = []
        student_user = await self.identity_service.get_user_by_id(student_id)
        try:
            curriculum = await AssignmentService.list_daily_curriculum(
                self.db,
                student_id=student_id,
                email=student_user.email if student_user else student_email,
                created_at=student_user.created_at if student_user else None,
                status_filter=None,
                examinations=ExaminationCatalogService(self.db),
                writing=WritingCatalogService(self.db),
            )
            for idx, unit in enumerate(curriculum.units, start=1):
                unit_dict = unit.model_dump(by_alias=True) if hasattr(unit, "model_dump") else dict(unit)
                unit_dict.setdefault("unitNumber", unit_dict.get("dayNumber") or unit_dict.get("order") or idx)
                unit_dict.setdefault("title", unit_dict.get("unitTitle") or "")
                unit_dict.setdefault("completed", False)
                daily_units.append(DailyTasksUnitDTO.model_validate(unit_dict))
        except Exception:
            daily_units = []

        if not daily_units and today_tasks:
            daily_units.append(
                DailyTasksUnitDTO(
                    unitId="unit_assignments",
                    unitNumber=1,
                    title="Class Assignments",
                    tasks=today_tasks,
                    completed=False,
                )
            )

        now_iso = datetime.now(UTC).isoformat()
        return StudentDashboardDTO(
            stats=StudentDashboardStatsDTO(
                studyStreakDays=streak_days,
                totalMinutesStudied=total_minutes,
                bandScore=latest_band,
                testsCompleted=tests_completed,
            ),
            activeClass=active_class_dto,
            todayTasks=today_tasks,
            recentAttempts=RecentAttemptsWrapperDTO(count=len(recent_items), items=recent_items),
            profile=profile_payload,
            dailyTasks=DailyTasksWrapperDTO(units=daily_units),
            heatmap={"entries": heatmap_entries},
            analyticsSummary={
                "streakDays": streak_days,
                "totalMinutes": total_minutes,
                "testsCompleted": tests_completed,
                "currentBand": latest_band,
            },
            fetchedAt=now_iso,
        )
