from abc import ABC, abstractmethod

from app.modules.profiles.domain.entities import StudentProfile, TeacherProfile


class IStudentProfileRepository(ABC):
    @abstractmethod
    async def get_by_student_id(self, student_id: str) -> StudentProfile | None: ...

    @abstractmethod
    async def save(self, profile: StudentProfile) -> StudentProfile: ...


class ITeacherProfileRepository(ABC):
    @abstractmethod
    async def get_by_teacher_id(self, teacher_id: str) -> TeacherProfile | None: ...

    @abstractmethod
    async def save(self, profile: TeacherProfile) -> TeacherProfile: ...
