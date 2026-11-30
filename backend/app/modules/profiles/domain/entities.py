from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any


@dataclass
class PhoneExemption:
    is_exempt: bool = False
    exempt_until: datetime | None = None
    exemption_type: str = "none"  # 'none', 'temporary', 'permanent'
    granted_by_teacher_id: str | None = None
    granted_at: datetime | None = None

    def is_currently_exempt(self, now: datetime | None = None) -> bool:
        if not self.is_exempt:
            return False
        if self.exemption_type == "permanent":
            return True
        if self.exempt_until:
            current_time = now or datetime.now(UTC)
            expires = self.exempt_until
            if expires.tzinfo is None:
                expires = expires.replace(tzinfo=UTC)
            if current_time.tzinfo is None:
                current_time = current_time.replace(tzinfo=UTC)
            return current_time <= expires
        return False


@dataclass
class StudentProfile:
    id: str
    student_id: str  # email or identifier
    full_name: str
    email: str
    bio: str = ""
    member_since: str = "April 2026"
    target_band: float | None = None
    current_estimated_band: float | None = None
    subscription: dict[str, Any] = field(
        default_factory=lambda: {
            "planName": "Student subscription",
            "monthlyPrice": 19,
            "status": "Active subscription",
            "benefits": [
                "Skill-based Listening, Reading, and Writing practice",
                "Structured feedback with weak-pattern visibility",
                "Progress tracking, timing behavior, and retry history",
            ],
        }
    )
    payment_method: dict[str, Any] = field(
        default_factory=lambda: {
            "cardMasked": "**** **** **** 4821",
            "label": "Primary payment method",
        }
    )
    security: dict[str, Any] = field(
        default_factory=lambda: {
            "passwordMasked": "************",
            "lastUpdatedLabel": "Recently updated",
        }
    )
    phone_exemption: PhoneExemption = field(default_factory=PhoneExemption)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass
class TeacherProfile:
    id: str
    teacher_id: str
    full_name: str
    email: str
    bio: str = ""
    specialization: str = "IELTS Preparation"
    teaching_experience_years: int = 5
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))
