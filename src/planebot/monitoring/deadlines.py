"""Deadline classification logic for work items."""

from datetime import datetime, time, timedelta, timezone
from enum import Enum
from typing import NamedTuple
from zoneinfo import ZoneInfo


class DeadlineKind(Enum):
    """Type of deadline notification."""

    UPCOMING = "upcoming"
    OVERDUE = "overdue"


class DeadlineResult(NamedTuple):
    """Result of deadline classification."""

    kind: DeadlineKind | None
    deadline_datetime: datetime | None
    hours_remaining: float | None


def classify_deadline(
    target_date_str: str | None,
    now: datetime,
    timezone_name: str,
    threshold_hours: int,
) -> DeadlineResult:
    """Classify a work item deadline.

    Args:
        target_date_str: Target date in YYYY-MM-DD format, or None
        now: Current datetime (timezone-aware)
        timezone_name: IANA timezone name (e.g., 'UTC', 'Asia/Jakarta')
        threshold_hours: Hours before deadline to trigger upcoming notification

    Returns:
        DeadlineResult with kind (upcoming/overdue/None) and metadata
    """
    if target_date_str is None:
        return DeadlineResult(kind=None, deadline_datetime=None, hours_remaining=None)

    try:
        target_date = datetime.strptime(target_date_str, "%Y-%m-%d").date()
    except ValueError:
        return DeadlineResult(kind=None, deadline_datetime=None, hours_remaining=None)

    tz = ZoneInfo(timezone_name)
    deadline_local = datetime.combine(target_date, time(23, 59, 59), tzinfo=tz)
    deadline_utc = deadline_local.astimezone(timezone.utc)
    now_utc = now.astimezone(timezone.utc)

    time_diff = deadline_utc - now_utc
    hours_remaining = time_diff.total_seconds() / 3600

    if hours_remaining < 0:
        return DeadlineResult(
            kind=DeadlineKind.OVERDUE,
            deadline_datetime=deadline_utc,
            hours_remaining=hours_remaining,
        )
    elif 0 <= hours_remaining <= threshold_hours:
        return DeadlineResult(
            kind=DeadlineKind.UPCOMING,
            deadline_datetime=deadline_utc,
            hours_remaining=hours_remaining,
        )
    else:
        return DeadlineResult(
            kind=None, deadline_datetime=deadline_utc, hours_remaining=hours_remaining
        )
