import asyncio
import math
import re
from collections import defaultdict
from datetime import UTC, date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from app.modules.analytics.application.student_weaknesses import _items, _object
from app.modules.assignments.public import DailyTaskUnit, StudentPerformanceService
from app.modules.identity.public import IdentityService
from app.modules.study_activity.public import normalize_heatmap_entries

Period = Literal["week", "month", "lifetime"]
SECTIONS = {
    "all": "",
    "reading": "Reading",
    "listening": "Listening",
    "writing_task1": "Writing T1",
    "writing_task2": "Writing T2",
}
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


class AnalyticsModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class AnalyticsSummary(AnalyticsModel):
    total_study_minutes: int
    tasks_completed: int
    average_band: float | None
    average_accuracy: int | None
    current_streak: int


class AnalyticsInsight(AnalyticsModel):
    title: str
    text: str
    recommendations: list[str]


class BandPoint(AnalyticsModel):
    label: str
    value: float | None
    band: float | None


class TimePoint(AnalyticsModel):
    label: str
    minutes: float


class ConsistencyEntry(AnalyticsModel):
    date: str
    minutes_spent: float


class WeakArea(AnalyticsModel):
    section: str
    section_label: str
    question_family: str
    block_type: str
    label: str
    mistakes: float = 0
    percentage: int = 0


class DailyUnitScore(AnalyticsModel):
    unit_id: str
    unit_label: str
    unit_order: int
    task_type: str
    section: str
    section_label: str
    task_ref_id: str
    score: float | None
    band: float | None
    correct_count: float | None
    total_questions: float | None
    attempt_number: float | None
    submitted_at: str | None
    has_attempt: bool


class SectionFilter(AnalyticsModel):
    value: str
    label: str


class StudentAnalyticsResponse(AnalyticsModel):
    period: Period
    summary: AnalyticsSummary
    ai_insight: AnalyticsInsight
    band_by_day: list[BandPoint]
    time_spent: list[TimePoint]
    daily_unit_scores: list[DailyUnitScore]
    practice_consistency: list[ConsistencyEntry]
    weak_sections: dict[str, list[WeakArea]]
    section_filters: list[SectionFilter]


def _number(row: dict[str, Any], key: str) -> float | None:
    if key not in row:
        return None
    try:
        number = float(row[key] or 0)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _rounded(value: float) -> float:
    if abs(value) >= 1e21:
        return value
    return float(Decimal.from_float(value).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def _stamp(value: Any) -> datetime | None:
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.strip())
        except ValueError:
            return None
    if isinstance(value, datetime):
        return value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)
    return None


def _iso(value: datetime | None) -> str | None:
    return value.isoformat(timespec="milliseconds").replace("+00:00", "Z") if value else None


def _section(value: Any) -> str:
    text = str(value or "").lower()
    return next(
        (key for key in ("listening", "reading", "writing_task1", "writing_task2") if key in text),
        "all",
    )


def _band(score: dict[str, Any]) -> float | None:
    band = _number(score, "band")
    if band is not None:
        return band
    percent = _number(score, "percentage")
    return max(0, min(9, _rounded(percent / 100 * 9))) if percent is not None else None


def _accuracy(score: dict[str, Any]) -> float | None:
    percent = _number(score, "percentage")
    if percent is not None:
        return percent
    correct, total = _number(score, "correctCount"), _number(score, "totalQuestions")
    return correct / total * 100 if correct is not None and total and total > 0 else None


def _pretty(value: Any) -> str:
    label = " ".join(re.sub(r"[_-]+", " ", str(value or "").strip()).split())
    label = re.sub(r"\s+\d+$", "", label)
    lower = label.lower()
    for keys, display in (
        (("binary judgement", "true false", "not given"), "True / False / Not Given"),
        (("multiple choice",), "Multiple choice questions"),
        (("gap fill", "gapfill"), "Gap-fill questions"),
        (("matching",), "Matching questions"),
        (("map",), "Map labelling"),
        (("form",), "Form completion"),
        (("sentence completion",), "Sentence completion"),
        (("summary completion",), "Summary completion"),
    ):
        if any(key in lower for key in keys):
            return display
    return re.sub(r"\b\w", lambda match: match[0].upper(), label) or "Other"


def _weak_areas(attempts: list[dict[str, Any]]) -> dict[str, list[WeakArea]]:
    areas: dict[tuple[str, str], WeakArea] = {}

    def add(
        section: str, label: Any, count: float = 1, metadata: dict[str, Any] | None = None
    ) -> None:
        metadata = metadata or {}
        family = str(metadata.get("questionFamily") or "").strip().lower()
        block = str(metadata.get("blockType") or "").strip().lower()
        name = _pretty(label or block or family)
        key = section, name.lower()
        if key not in areas:
            areas[key] = WeakArea(
                section=section,
                section_label=SECTIONS[section],
                label=name,
                question_family=family,
                block_type=block,
            )
        row = areas[key]
        row.question_family = row.question_family or family
        row.block_type = row.block_type or block
        row.mistakes += max(1, count)

    for attempt in attempts:
        section = _section(attempt.get("taskType"))
        payload = _object(attempt.get("payload"))
        submission = _object(payload.get("submission"))
        primary_evaluation = payload.get("evaluation")
        evaluation = _object(
            primary_evaluation
            if isinstance(primary_evaluation, (dict, list))
            else submission.get("evaluation")
        )
        incorrect = _items(evaluation.get("incorrectItems"))
        for value in incorrect:
            item = _object(value)
            item_section = str(item.get("section") or "").strip().lower()
            label = next(
                (
                    item[key]
                    for key in ("blockType", "questionFamily", "questionType", "blockTitle")
                    if item.get(key)
                ),
                None,
            )
            add(
                item_section if item_section in SECTIONS else section,
                label or attempt.get("sourceType") or attempt.get("taskLabel"),
                metadata=item,
            )
        misses = _number(_object(attempt.get("score")), "incorrectCount") or 0
        if not incorrect and misses > 0:
            blocks = next(
                (
                    value
                    for value in (
                        evaluation.get("blockResults"),
                        payload.get("blockResults"),
                        submission.get("blockResults"),
                    )
                    if isinstance(value, list)
                ),
                [],
            )
            if not blocks:
                label = (
                    payload.get("blockType")
                    or payload.get("questionFamily")
                    or attempt.get("sourceType")
                    or attempt.get("taskLabel")
                    or attempt.get("taskType")
                )
                add(section, label, misses, payload)
            for value in blocks:
                block = _object(value)
                count = (_number(block, "totalQuestions") or 0) - (
                    _number(block, "correctCount") or 0
                )
                if count > 0:
                    block_section = str(block.get("section") or "").strip().lower()
                    label = (
                        block.get("blockType")
                        or block.get("questionFamily")
                        or block.get("blockTitle")
                        or attempt.get("taskLabel")
                    )
                    add(
                        block_section if block_section in SECTIONS else section, label, count, block
                    )

        nested_analysis = payload.get("analysis")
        analysis = (
            _object(nested_analysis) if isinstance(nested_analysis, (dict, list)) else payload
        )
        diagnosis = _object(analysis.get("diagnosis"))
        for field, name in (
            ("coherenceIssues", "Coherence and cohesion"),
            ("lexicalIssues", "Lexical resource"),
            ("grammarIssues", "Grammar accuracy"),
        ):
            if items := _items(diagnosis.get(field)):
                add(section, name, len(items))
        criteria = _object(analysis.get("criteriaScores"))
        for field in criteria:
            if 0 < (_number(criteria, field) or 0) < 6:
                add(section, field)

    result = {}
    for section in SECTIONS:
        rows = [
            item.model_copy()
            for item in areas.values()
            if section == "all" or item.section == section
        ]
        if section == "all":
            for item in rows:
                if item.section == "all":
                    item.mistakes *= 2  # Legacy includes unclassified entries in both passes of the all-section rollup.
        total = sum(item.mistakes for item in rows)
        for item in rows:
            item.percentage = math.floor(item.mistakes / total * 100 + 0.5)
        result[section] = sorted(rows, key=lambda item: -item.mistakes)[:8]
    return result


def _daily_scores(
    units: list[DailyTaskUnit], attempts: list[dict[str, Any]]
) -> list[DailyUnitScore]:
    attempts = sorted(
        attempts,
        key=lambda row: (
            _stamp(row.get("submittedAt") or row.get("createdAt"))
            or datetime(1970, 1, 1, tzinfo=UTC),
            _number(row, "attemptNumber") or 0,
        ),
    )
    latest = {}
    for row in attempts:
        if str(row.get("attemptCategory") or "").strip() == "daily":
            key = tuple(
                str(row.get(field) or "").strip() for field in ("unitId", "taskType", "taskRefId")
            )
            if all(key):
                latest[key] = row
    result = []
    for index, unit in enumerate(units, 1):
        order = unit.order or index
        for value in unit.tasks or []:
            task = _object(value)
            task_type, ref = (
                str(task.get("taskType") or "").strip(),
                str(task.get("taskRefId") or "").strip(),
            )
            section = _section(task_type)
            if section == "all":
                continue
            attempt = latest.get((unit.id, task_type, ref), {})
            score = _object(attempt.get("score"))
            band = _band(score)
            band = _rounded(band) if band is not None else None
            result.append(
                DailyUnitScore(
                    unit_id=unit.id,
                    unit_label=unit.title.strip() or f"Unit {order if order > 0 else index}",
                    unit_order=order,
                    task_type=task_type,
                    section=section,
                    section_label=SECTIONS[section],
                    task_ref_id=ref,
                    score=band,
                    band=band,
                    correct_count=_number(score, "correctCount"),
                    total_questions=_number(score, "totalQuestions"),
                    attempt_number=_number(attempt, "attemptNumber"),
                    submitted_at=_iso(_stamp(attempt.get("submittedAt"))),
                    has_attempt=bool(attempt),
                )
            )
    return result


def _insight(period: Period, summary: AnalyticsSummary, weak: list[WeakArea]) -> AnalyticsInsight:
    title = {"week": "Weekly insight", "month": "Monthly insight", "lifetime": "Lifetime insight"}[
        period
    ]
    if not summary.tasks_completed and not summary.total_study_minutes:
        text = "Complete more tasks to generate reliable insights."
        recommendations = [
            "Finish at least one reading or listening task.",
            "Track study time while practicing so the dashboard can find patterns.",
        ]
    elif weak:
        top = weak[0]
        text = f"{top.label} is your most frequent weak area in this period, with {top.mistakes:g} recorded mistakes."
        recommendations = [
            f"Review {top.label.lower()} before your next practice set.",
            "Redo one related task and compare mistakes immediately after finishing.",
        ]
    elif summary.current_streak < 2 and period != "lifetime":
        text = "Your practice data is still thin for this period. A steadier routine will make score trends more reliable."
        recommendations = [
            "Study on at least three separate days this period.",
            "Complete one timed task before checking detailed analytics again.",
        ]
    else:
        noun = "task" if summary.tasks_completed == 1 else "tasks"
        text = f"You completed {summary.tasks_completed} {noun} with {summary.total_study_minutes} minutes of recorded study time."
        recommendations = [
            "Keep reviewing mistakes within 24 hours of each attempt.",
            "Balance practice across listening, reading, and writing for clearer trends.",
        ]
    return AnalyticsInsight(title=title, text=text, recommendations=recommendations)


class GetStudentAnalytics:
    def __init__(self, performance: StudentPerformanceService, identity: IdentityService):
        self.performance = performance
        self.identity = identity

    async def execute(self, student_id: str, period_value: str) -> StudentAnalyticsResponse:
        value = period_value.strip().lower()
        period: Period = (
            "lifetime" if value in {"lifetime", "all"} else "month" if value == "month" else "week"
        )
        now = datetime.now(UTC)
        today = now.date()
        days = 30 if period == "month" else 7
        start = (
            None
            if period == "lifetime"
            else datetime.combine(today - timedelta(days=days - 1), time(), UTC)
        )
        (attempts, units), entries = await asyncio.gather(
            self.performance.get_student_analytics_inputs(student_id, start, now),
            self.identity.get_study_heatmap_entries(student_id),
        )
        heatmap = normalize_heatmap_entries(entries)
        consistency = {
            day: minutes
            for day, minutes in heatmap.items()
            if start is None or start.date() <= day <= today
        }

        def bucket(day: date) -> date:
            return day.replace(day=1) if period == "lifetime" else day

        bands_by_day = defaultdict(list)
        minutes_by_day = defaultdict(float)
        bands, accuracies = [], []
        for attempt in attempts:
            score = _object(attempt.get("score"))
            band, accuracy = _band(score), _accuracy(score)
            if submitted := _stamp(attempt.get("submittedAt")):
                bands_by_day[bucket(submitted.date())].append(band or 0)
            if band is not None:
                bands.append(band)
            if accuracy is not None:
                accuracies.append(accuracy)
        for day, minutes in consistency.items():
            minutes_by_day[bucket(day)] += minutes
        dates = (
            sorted(bands_by_day.keys() | minutes_by_day.keys())
            if start is None
            else [start.date() + timedelta(days=offset) for offset in range(days)]
        )
        band_chart, time_chart = [], []
        for day in dates:
            month = MONTHS[day.month - 1]
            label = (
                WEEKDAYS[day.weekday()]
                if period == "week"
                else f"{month} {day.day}"
                if period == "month"
                else f"{month} {day.year % 100:02d}"
            )
            values = bands_by_day.get(day, [])
            band = _rounded(sum(values) / len(values)) if values else None
            band_chart.append(BandPoint(label=label, value=band, band=band))
            time_chart.append(TimePoint(label=label, minutes=_rounded(minutes_by_day.get(day, 0))))

        streak = 0
        while heatmap.get(today - timedelta(days=streak), 0) > 0:
            streak += 1
        summary = AnalyticsSummary(
            total_study_minutes=math.floor(sum(consistency.values()) + 0.5),
            tasks_completed=len(attempts),
            average_band=_rounded(sum(bands) / len(bands)) if bands else None,
            average_accuracy=math.floor(sum(accuracies) / len(accuracies) + 0.5)
            if accuracies
            else None,
            current_streak=streak,
        )
        weak = _weak_areas(attempts)
        return StudentAnalyticsResponse(
            period=period,
            summary=summary,
            ai_insight=_insight(period, summary, weak["all"]),
            band_by_day=band_chart,
            time_spent=time_chart,
            daily_unit_scores=_daily_scores(units, attempts),
            practice_consistency=[
                ConsistencyEntry(date=day.isoformat(), minutes_spent=minutes)
                for day, minutes in consistency.items()
            ],
            weak_sections=weak,
            section_filters=[
                SectionFilter(value=key, label=label) for key, label in SECTIONS.items() if label
            ],
        )
