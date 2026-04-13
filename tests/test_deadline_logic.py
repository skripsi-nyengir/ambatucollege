"""Tests for deadline classification logic."""

import pytest
from datetime import datetime, timezone

from planebot.monitoring.deadlines import classify_deadline, DeadlineKind


class TestClassifyDeadline:
    """Test deadline classification."""

    def test_no_target_date(self):
        """Should return None kind when no target date."""
        now = datetime(2026, 4, 15, 12, 0, tzinfo=timezone.utc)
        result = classify_deadline(None, now, "UTC", 24)
        assert result.kind is None

    def test_invalid_date_format(self):
        """Should return None kind for invalid date format."""
        now = datetime(2026, 4, 15, 12, 0, tzinfo=timezone.utc)
        result = classify_deadline("invalid", now, "UTC", 24)
        assert result.kind is None

    def test_upcoming_within_threshold(self):
        """Should classify as upcoming when within threshold."""
        now = datetime(2026, 4, 16, 12, 0, tzinfo=timezone.utc)  # Noon on due date
        result = classify_deadline("2026-04-16", now, "UTC", 24)
        assert result.kind == DeadlineKind.UPCOMING
        assert result.hours_remaining is not None
        assert 0 < result.hours_remaining <= 12  # Less than 12 hours to midnight

    def test_upcoming_exactly_at_threshold(self):
        """Should classify as upcoming when exactly at threshold."""
        now = datetime(2026, 4, 14, 23, 59, 59, tzinfo=timezone.utc)
        result = classify_deadline("2026-04-15", now, "UTC", 24)
        assert result.kind == DeadlineKind.UPCOMING

    def test_not_upcoming_beyond_threshold(self):
        """Should return None when beyond threshold."""
        now = datetime(2026, 4, 13, 12, 0, tzinfo=timezone.utc)
        result = classify_deadline("2026-04-15", now, "UTC", 24)
        assert result.kind is None

    def test_overdue_past_deadline(self):
        """Should classify as overdue when past deadline."""
        now = datetime(2026, 4, 16, 12, 0, tzinfo=timezone.utc)
        result = classify_deadline("2026-04-15", now, "UTC", 24)
        assert result.kind == DeadlineKind.OVERDUE
        assert result.hours_remaining is not None
        assert result.hours_remaining < 0

    def test_timezone_conversion(self):
        """Should correctly handle timezone conversion."""
        now = datetime(2026, 4, 15, 22, 0, tzinfo=timezone.utc)  # 10 PM UTC
        # In Asia/Jakarta (UTC+7), this is 5 AM next day
        result = classify_deadline("2026-04-16", now, "Asia/Jakarta", 24)
        # Should be upcoming since deadline is end of day in Jakarta
        assert result.kind == DeadlineKind.UPCOMING

    def test_different_thresholds(self):
        """Should respect different threshold values."""
        now = datetime(2026, 4, 14, 12, 0, tzinfo=timezone.utc)

        # With 48 hour threshold, should be upcoming
        result_48 = classify_deadline("2026-04-15", now, "UTC", 48)
        assert result_48.kind == DeadlineKind.UPCOMING

        # With 12 hour threshold, should not be upcoming
        result_12 = classify_deadline("2026-04-15", now, "UTC", 12)
        assert result_12.kind is None
