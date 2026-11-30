import asyncio
from collections import defaultdict
from dataclasses import dataclass
from typing import Protocol

from app.modules.classrooms.public import ClassroomDTO, ClassroomService
from app.modules.identity.public import IdentityService, StudentContact


class TeacherMemberships(Protocol):
    async def list_teacher_directory_memberships(
        self, teacher_id: str, class_id: str, *, student_id: str = ""
    ) -> list[tuple[str, str]]: ...


@dataclass(frozen=True)
class TeacherRosterStudent:
    contact: StudentContact
    classrooms: list[ClassroomDTO]


class TeacherRoster:
    def __init__(
        self,
        classrooms: ClassroomService,
        enrollment: TeacherMemberships,
        identity: IdentityService,
    ):
        self.classrooms = classrooms
        self.enrollment = enrollment
        self.identity = identity

    async def list_students(
        self,
        teacher_id: str,
        organization_id: str | None,
        *,
        class_id: str = "",
        student_id: str = "",
    ) -> dict[str, TeacherRosterStudent]:
        memberships = await self.enrollment.list_teacher_directory_memberships(
            teacher_id, class_id, student_id=student_id
        )
        if not memberships:
            return {}
        rooms = await self.classrooms.list_active_by_ids({room for room, _ in memberships})
        classrooms = {
            room.id: room
            for room in rooms
            if room.teacher_id == teacher_id
            and (
                not organization_id
                or not room.organization_id
                or room.organization_id == organization_id
            )
        }
        by_organization = defaultdict(dict)
        for room_id, member_id in memberships:
            room = classrooms.get(room_id)
            if room and member_id:
                by_organization[room.organization_id or organization_id].setdefault(member_id, {})[
                    room_id
                ] = room

        contacts = await asyncio.gather(
            *[
                self.identity.list_classroom_students(list(members), org, active_only=True)
                for org, members in by_organization.items()
            ]
        )
        roster: dict[str, TeacherRosterStudent] = {}
        for members, group in zip(by_organization.values(), contacts, strict=True):
            for member in group:
                existing = roster.get(member.id)
                merged = (existing.classrooms if existing else []) + list(
                    members[member.id].values()
                )
                roster[member.id] = TeacherRosterStudent(member, merged)
        return roster
