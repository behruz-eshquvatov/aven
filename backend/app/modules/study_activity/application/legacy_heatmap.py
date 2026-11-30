import math
from datetime import UTC, date, datetime, timedelta
from hashlib import sha256
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from app.modules.identity.public import IdentityService
from app.modules.study_activity.domain.heatmap import (
    HEATMAP_RETENTION_DAYS,
    MONTHS,
    heatmap_date,
    heatmap_level,
    heatmap_minutes,
    normalize_heatmap_entries,
)


class HeatmapModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class HeatmapEntry(HeatmapModel):
    date: str
    minutes_spent: float


class HeatmapMonth(HeatmapModel):
    label: str
    column: int


class YearlyHeatmap(HeatmapModel):
    calendar_year: int
    months: list[str]
    month_ticks: list[HeatmapMonth]
    activity_data: list[int]
    visibility_data: list[bool]
    start_date_key: str
    end_date_key: str


class LegacyHeatmapResponse(HeatmapModel):
    user_id: str | None = None
    student_id: str | None = None
    heatmap: YearlyHeatmap
    entries: list[HeatmapEntry]
    todays_study_time_minutes: float
    today_study_time: str = Field(serialization_alias="today's study time")
    today_study_time_with_colon: str = Field(serialization_alias="today's study time :")
    today_study_level: int
    total_minutes: int
    active_days_count: int


class HeatmapDayRequest(HeatmapModel):
    date: str | None = None
    minutes_spent: float | None = None


class HeatmapDayResponse(HeatmapModel):
    message: str = "Heatmap day updated."
    date: str
    minutes_spent: float
    entries: list[HeatmapEntry]
    today_study_level: int


class StudyTimeRequest(HeatmapDayRequest):
    seconds_spent: float | None = None


class StudyActivityUpdateResponse(HeatmapModel):
    message: str
    student_id: str
    date: str
    entries: list[HeatmapEntry]
    todays_study_time_minutes: float
    today_study_time: str = Field(serialization_alias="today's study time")
    today_study_time_with_colon: str = Field(serialization_alias="today's study time :")
    level: int
    tracked_minutes: float | None = None


class HeatmapUpdateError(Exception):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code


def _serialize_entries(entries: dict[date, float]) -> list[HeatmapEntry]:
    return [
        HeatmapEntry(date=day.isoformat(), minutes_spent=minutes)
        for day, minutes in entries.items()
    ]


def build_yearly_heatmap(entries: dict[date, float], year: int) -> YearlyHeatmap:
    first, last = date(year, 1, 1), date(year, 12, 31)
    start = first.toordinal() - (first.weekday() + 1) % 7
    end = last.toordinal() + (5 - last.weekday()) % 7
    activity, visibility = [], []
    for ordinal in range(start, end + 1):
        visible = first.toordinal() <= ordinal <= last.toordinal()
        visibility.append(visible)
        activity.append(heatmap_level(entries.get(date.fromordinal(ordinal))) if visible else 0)
    end_key = (
        date.fromordinal(end).isoformat()
        if end <= date.max.toordinal()
        else f"10000-01-{end - date.max.toordinal():02d}"
    )
    return YearlyHeatmap(
        calendar_year=year,
        months=list(MONTHS),
        activity_data=activity,
        visibility_data=visibility,
        month_ticks=[
            HeatmapMonth(label=label, column=(date(year, index, 1).toordinal() - start) // 7)
            for index, label in enumerate(MONTHS, 1)
        ],
        start_date_key=date.fromordinal(start).isoformat(),
        end_date_key=end_key,
    )


def legacy_heatmap_response(
    entries: dict[date, float],
    year: int,
    today: date,
    total_minutes: int,
    active_days_count: int,
    *,
    user_id: str | None = None,
    student_id: str | None = None,
) -> LegacyHeatmapResponse:
    minutes = entries.get(today)
    text = f"{minutes or 0:g} minutes"
    identifier = {"user_id": user_id} if user_id is not None else {"student_id": student_id}
    return LegacyHeatmapResponse(
        **identifier,
        heatmap=build_yearly_heatmap(entries, year),
        entries=_serialize_entries(entries),
        todays_study_time_minutes=minutes or 0,
        today_study_time=text,
        today_study_time_with_colon=text,
        today_study_level=heatmap_level(minutes),
        total_minutes=total_minutes,
        active_days_count=active_days_count,
    )


class UpdateMyHeatmapDay:
    def __init__(self, identity: IdentityService):
        self.identity = identity

    async def execute(self, user_id: str, payload: HeatmapDayRequest) -> HeatmapDayResponse:
        day = heatmap_date(payload.date)
        if day is None:
            raise HeatmapUpdateError(400, "Provide a valid `date` in YYYY-MM-DD format.")
        minutes = heatmap_minutes(payload.minutes_spent)
        if minutes is None:
            raise HeatmapUpdateError(400, "Provide non-negative `minutesSpent`.")
        _, entries = await self._save(user_id, day, minutes)
        return HeatmapDayResponse(
            date=day.isoformat(),
            minutes_spent=entries.get(day, 0),
            entries=_serialize_entries(entries),
            today_study_level=heatmap_level(entries.get(day)),
        )

    async def visit(self, student_id: str, email: str) -> StudyActivityUpdateResponse:
        day, entries = await self._save(student_id, datetime.now(UTC).date(), 0)
        return _study_activity_response("Visit tracked.", email, day, entries)

    async def add_time(
        self,
        student_id: str,
        email: str,
        payload: StudyTimeRequest,
        actor_id: str,
        key: str | None,
    ) -> StudyActivityUpdateResponse:
        minutes = payload.minutes_spent
        if not minutes or not math.isfinite(minutes) or minutes <= 0:
            seconds = payload.seconds_spent
            minutes = seconds / 60 if seconds and math.isfinite(seconds) and seconds > 0 else 0
        if minutes <= 0:
            raise HeatmapUpdateError(400, "Provide positive `minutesSpent` or `secondsSpent`.")
        tracked = heatmap_minutes(minutes)
        if tracked is None:
            raise HeatmapUpdateError(400, "Provide positive `minutesSpent` or `secondsSpent`.")
        requested_date = heatmap_date(payload.date)
        day = requested_date or datetime.now(UTC).date()
        receipt = None
        if key and key.strip():
            identity = sha256(f"{len(actor_id)}:{actor_id}:{key.strip()}".encode()).hexdigest()
            receipt = {
                "key": identity,
                "requestedDate": requested_date.isoformat() if requested_date else None,
                "day": day.isoformat(),
                "minutes": tracked,
            }
        day, entries = await self._save(student_id, day, tracked, increment=True, receipt=receipt)
        return _study_activity_response(
            "Task study time tracked.", email, day, entries, tracked=tracked
        )

    async def _save(
        self,
        user_id: str,
        day: date,
        minutes: float,
        *,
        increment: bool = False,
        receipt: dict[str, Any] | None = None,
    ) -> tuple[date, dict[date, float]]:
        cutoff = datetime.now(UTC).date() - timedelta(days=HEATMAP_RETENTION_DAYS)
        for _ in range(20):
            snapshot = await self.identity.get_study_heatmap_snapshot(user_id)
            if snapshot is None:
                raise HeatmapUpdateError(404, "User not found.")
            entries = normalize_heatmap_entries(snapshot.get("studyHeatmap"))
            receipts = None
            if receipt:
                stored = snapshot.get("studyTimeReceipts")
                receipts = (
                    [item for item in stored if isinstance(item, dict)]
                    if isinstance(stored, list)
                    else []
                )
                existing = next(
                    (item for item in receipts if item.get("key") == receipt["key"]), None
                )
                if existing:
                    if any(
                        existing.get(field) != receipt[field]
                        for field in ("requestedDate", "minutes")
                    ):
                        raise HeatmapUpdateError(
                            409, "This idempotency key was already used for different study time."
                        )
                    return heatmap_date(existing.get("day")) or day, entries
                receipts = [*receipts[-127:], receipt]
            current = entries.get(day, 0)
            total = heatmap_minutes(current + minutes) if increment else max(current, minutes)
            if total is None:
                raise HeatmapUpdateError(400, "The study time total is too large.")
            entries[day] = total
            entries = {key: entries[key] for key in sorted(entries) if key >= cutoff}
            saved = await self.identity.compare_and_set_study_heatmap(
                user_id,
                snapshot,
                [entry.model_dump(by_alias=True) for entry in _serialize_entries(entries)],
                receipts=receipts,
            )
            if saved:
                return day, entries
        raise HeatmapUpdateError(409, "Study activity changed. Retry the heatmap update.")


def _study_activity_response(
    message: str,
    email: str,
    day: date,
    entries: dict[date, float],
    *,
    tracked: float | None = None,
) -> StudyActivityUpdateResponse:
    minutes = entries.get(day)
    text = f"{minutes or 0:g} minutes"
    response = StudyActivityUpdateResponse(
        message=message,
        student_id=email,
        date=day.isoformat(),
        entries=_serialize_entries(entries),
        todays_study_time_minutes=minutes or 0,
        today_study_time=text,
        today_study_time_with_colon=text,
        level=heatmap_level(minutes),
    )
    if tracked is not None:
        response.tracked_minutes = tracked
    return response
