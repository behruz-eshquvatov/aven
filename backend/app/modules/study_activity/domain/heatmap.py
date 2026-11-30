import math
import re
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

HEATMAP_RETENTION_DAYS = 366 * 5
MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")


def heatmap_date(value: Any) -> date | None:
    try:
        parsed = datetime.fromisoformat(str(value or "").strip())
    except ValueError:
        return None
    return parsed.astimezone(UTC).date() if parsed.tzinfo else parsed.date()


def heatmap_minutes(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(number) or number < 0:
        return None
    if number >= 1e21:
        return number
    return float(Decimal.from_float(number).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def normalize_heatmap_entries(raw: Any) -> dict[date, float]:
    entries = {}
    for row in raw if isinstance(raw, list) else []:
        if not isinstance(row, dict) or not (
            day := heatmap_date(row.get("date") or row.get("dateKey"))
        ):
            continue
        value = row.get("minutesSpent")
        if value is None:
            value = row.get("taskActiveMinutes")
        entries[day] = max(entries.get(day, 0), heatmap_minutes(value) or 0)
    return dict(sorted(entries.items()))


def heatmap_level(minutes: float | None) -> int:
    if minutes is None:
        return 0
    return 1 + sum(minutes >= threshold for threshold in (30, 60, 120))


def heatmap_year(value: str | None, default: int) -> int | None:
    if not value:
        return default
    match = re.match(r"^\s*\+?([0-9]+)", value)
    if not match:
        return None
    digits = match[1].lstrip("0")
    if len(digits) != 4:
        return None
    year = int(digits)
    return year if 1970 <= year <= 9999 else None
