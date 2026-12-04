"""Tests for market calendar and trading hours."""

import pytest
from datetime import datetime, time
import pytz
from tqqq_swing.market_calendar import (
    is_market_open, is_tsx_holiday, should_run_now,
    minutes_since_open, TSX_TIMEZONE
)


def test_market_hours():
    """Test market hour detection."""
    # Create timestamps in America/Toronto timezone

    # During market hours (10:00 AM ET on a Wednesday)
    market_open = TSX_TIMEZONE.localize(datetime(2024, 11, 20, 10, 0, 0))
    assert is_market_open(market_open) is True

    # Before market open (9:00 AM ET)
    before_open = TSX_TIMEZONE.localize(datetime(2024, 11, 20, 9, 0, 0))
    assert is_market_open(before_open) is False

    # After market close (5:00 PM ET)
    after_close = TSX_TIMEZONE.localize(datetime(2024, 11, 20, 17, 0, 0))
    assert is_market_open(after_close) is False

    # Weekend (Saturday)
    weekend = TSX_TIMEZONE.localize(datetime(2024, 11, 23, 12, 0, 0))
    assert is_market_open(weekend) is False


def test_tsx_holidays():
    """Test TSX holiday detection."""
    # New Year's Day 2025 (Wednesday)
    new_years = datetime(2025, 1, 1)
    assert is_tsx_holiday(new_years) is True

    # Christmas 2024 (Wednesday)
    christmas = datetime(2024, 12, 25)
    assert is_tsx_holiday(christmas) is True

    # Regular trading day
    regular_day = datetime(2024, 11, 20)
    assert is_tsx_holiday(regular_day) is False


def test_should_run_now():
    """Test whether the scanner should run."""
    # During market hours on a weekday
    market_time = TSX_TIMEZONE.localize(datetime(2024, 11, 20, 10, 30, 0))
    assert should_run_now(market_time) is True

    # Weekend
    weekend = TSX_TIMEZONE.localize(datetime(2024, 11, 23, 10, 30, 0))
    assert should_run_now(weekend) is False

    # Holiday
    holiday = TSX_TIMEZONE.localize(datetime(2024, 12, 25, 10, 30, 0))
    assert should_run_now(holiday) is False


def test_minutes_since_open():
    """Test calculation of minutes since market open."""
    # 10:00 AM ET (30 minutes after 9:30 open)
    market_time = TSX_TIMEZONE.localize(datetime(2024, 11, 20, 10, 0, 0))
    minutes = minutes_since_open(market_time)
    assert minutes == 30

    # 9:30 AM ET (exactly at open)
    open_time = TSX_TIMEZONE.localize(datetime(2024, 11, 20, 9, 30, 0))
    minutes = minutes_since_open(open_time)
    assert minutes == 0

    # 3:45 PM ET (375 minutes after open)
    afternoon = TSX_TIMEZONE.localize(datetime(2024, 11, 20, 15, 45, 0))
    minutes = minutes_since_open(afternoon)
    assert minutes == 375

    # Before open (should return negative)
    before_open = TSX_TIMEZONE.localize(datetime(2024, 11, 20, 9, 0, 0))
    minutes = minutes_since_open(before_open)
    assert minutes < 0


def test_no_entry_window():
    """Test that entries are blocked in first N minutes."""
    no_entry_minutes = 15

    # 9:40 AM ET (10 minutes after open) - should block
    early = TSX_TIMEZONE.localize(datetime(2024, 11, 20, 9, 40, 0))
    minutes = minutes_since_open(early)
    should_block = minutes < no_entry_minutes
    assert should_block is True

    # 9:50 AM ET (20 minutes after open) - should allow
    later = TSX_TIMEZONE.localize(datetime(2024, 11, 20, 9, 50, 0))
    minutes = minutes_since_open(later)
    should_block = minutes < no_entry_minutes
    assert should_block is False
