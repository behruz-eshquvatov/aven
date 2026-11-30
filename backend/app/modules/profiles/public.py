from abc import ABC, abstractmethod

from pymongo.asynchronous.database import AsyncDatabase

from app.modules.profiles.application.dtos import StudentProfileDTO
from app.modules.profiles.application.use_cases import GetStudentProfileUseCase
from app.modules.profiles.infrastructure.repositories import PyMongoStudentProfileRepository


class IProfilesService(ABC):
    @abstractmethod
    async def get_student_profile(self, student_id: str) -> StudentProfileDTO | None: ...

    @abstractmethod
    async def is_student_phone_exempt(self, student_id: str) -> bool: ...


class ProfilesService(IProfilesService):
    def __init__(self, db: AsyncDatabase):
        self.repo = PyMongoStudentProfileRepository(db)

    async def get_student_profile(self, student_id: str) -> StudentProfileDTO | None:
        use_case = GetStudentProfileUseCase(self.repo)
        try:
            return await use_case.execute(student_id=student_id)
        except Exception:
            return None

    async def is_student_phone_exempt(self, student_id: str) -> bool:
        profile = await self.repo.get_by_student_id(student_id)
        if not profile:
            return False
        return profile.phone_exemption.is_currently_exempt()
