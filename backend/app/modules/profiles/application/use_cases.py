from datetime import UTC, datetime, timedelta

from app.modules.profiles.application.dtos import (
    PhoneExemptionDTO,
    SetPhoneExemptionCommand,
    StudentProfileDTO,
    TeacherProfileDTO,
    UpdateStudentProfileCommand,
    UpdateTeacherProfileCommand,
)
from app.modules.profiles.application.interfaces import (
    IStudentProfileRepository,
    ITeacherProfileRepository,
)
from app.modules.profiles.domain.entities import (
    PhoneExemption,
    StudentProfile,
    TeacherProfile,
)
from app.modules.profiles.domain.exceptions import ProfileNotFoundException


def _to_student_dto(sp: StudentProfile) -> StudentProfileDTO:
    pe = sp.phone_exemption
    return StudentProfileDTO(
        student_id=sp.student_id,
        full_name=sp.full_name,
        email=sp.email,
        bio=sp.bio,
        member_since=sp.member_since,
        target_band=sp.target_band,
        current_estimated_band=sp.current_estimated_band,
        subscription=sp.subscription,
        payment_method=sp.payment_method,
        security=sp.security,
        phone_exemption=PhoneExemptionDTO(
            is_exempt=pe.is_exempt,
            exempt_until=pe.exempt_until,
            exemption_type=pe.exemption_type,
            granted_by_teacher_id=pe.granted_by_teacher_id,
            granted_at=pe.granted_at,
        ),
        created_at=sp.created_at,
    )


def _to_teacher_dto(tp: TeacherProfile) -> TeacherProfileDTO:
    return TeacherProfileDTO(
        teacher_id=tp.teacher_id,
        full_name=tp.full_name,
        email=tp.email,
        bio=tp.bio,
        specialization=tp.specialization,
        teaching_experience_years=tp.teaching_experience_years,
        created_at=tp.created_at,
    )


class GetStudentProfileUseCase:
    def __init__(self, repo: IStudentProfileRepository):
        self.repo = repo

    async def execute(
        self, student_id: str, email: str | None = None, full_name: str | None = None
    ) -> StudentProfileDTO:
        profile = await self.repo.get_by_student_id(student_id)
        if not profile and email:
            # Auto-provision profile for existing user
            profile = StudentProfile(
                id="",
                student_id=email.lower().strip(),
                full_name=full_name or "Student",
                email=email.lower().strip(),
            )
            profile = await self.repo.save(profile)

        if not profile:
            raise ProfileNotFoundException("Student profile not found.")

        return _to_student_dto(profile)


class UpdateStudentProfileUseCase:
    def __init__(self, repo: IStudentProfileRepository):
        self.repo = repo

    async def execute(self, cmd: UpdateStudentProfileCommand) -> StudentProfileDTO:
        profile = await self.repo.get_by_student_id(cmd.student_id)
        if not profile:
            raise ProfileNotFoundException("Student profile not found.")

        if cmd.full_name is not None:
            profile.full_name = cmd.full_name.strip()
        if cmd.bio is not None:
            profile.bio = cmd.bio.strip()
        if cmd.target_band is not None:
            profile.target_band = cmd.target_band

        profile.updated_at = datetime.now(UTC)
        updated = await self.repo.save(profile)
        return _to_student_dto(updated)


class GetTeacherProfileUseCase:
    def __init__(self, repo: ITeacherProfileRepository):
        self.repo = repo

    async def execute(self, teacher_id: str) -> TeacherProfileDTO:
        profile = await self.repo.get_by_teacher_id(teacher_id)
        if not profile:
            raise ProfileNotFoundException("Teacher profile not found.")
        return _to_teacher_dto(profile)


class UpdateTeacherProfileUseCase:
    def __init__(self, repo: ITeacherProfileRepository):
        self.repo = repo

    async def execute(self, cmd: UpdateTeacherProfileCommand) -> TeacherProfileDTO:
        profile = await self.repo.get_by_teacher_id(cmd.teacher_id)
        if not profile:
            raise ProfileNotFoundException("Teacher profile not found.")

        if cmd.full_name is not None:
            profile.full_name = cmd.full_name.strip()
        if cmd.bio is not None:
            profile.bio = cmd.bio.strip()
        if cmd.specialization is not None:
            profile.specialization = cmd.specialization.strip()

        profile.updated_at = datetime.now(UTC)
        updated = await self.repo.save(profile)
        return _to_teacher_dto(updated)


class SetStudentPhoneExemptionUseCase:
    def __init__(self, repo: IStudentProfileRepository):
        self.repo = repo

    async def execute(self, cmd: SetPhoneExemptionCommand) -> StudentProfileDTO:
        profile = await self.repo.get_by_student_id(cmd.student_id)
        if not profile:
            raise ProfileNotFoundException("Student profile not found.")

        now = datetime.now(UTC)
        if cmd.mode == "temporary_4h":
            profile.phone_exemption = PhoneExemption(
                is_exempt=True,
                exempt_until=now + timedelta(hours=4),
                exemption_type="temporary",
                granted_by_teacher_id=cmd.teacher_id,
                granted_at=now,
            )
        elif cmd.mode == "permanent_7d":
            profile.phone_exemption = PhoneExemption(
                is_exempt=True,
                exempt_until=now + timedelta(days=7),
                exemption_type="permanent",
                granted_by_teacher_id=cmd.teacher_id,
                granted_at=now,
            )
        else:
            profile.phone_exemption = PhoneExemption(
                is_exempt=False,
                exempt_until=None,
                exemption_type="none",
                granted_by_teacher_id=cmd.teacher_id,
                granted_at=now,
            )

        profile.updated_at = now
        updated = await self.repo.save(profile)
        return _to_student_dto(updated)
