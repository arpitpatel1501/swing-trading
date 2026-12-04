"""Market calendar and trading hours for TSX."""

from datetime import datetime, time
import pytz
from typing import Optional

# TSX timezone
TSX_TIMEZONE = pytz.timezone('America/Toronto')

# TSX market hours: 9:30 AM - 4:00 PM ET
MARKET_OPEN = time(9, 30)
MARKET_CLOSE = time(16, 0)

# TSX holidays for 2024-2026 (expand as needed)
TSX_HOLIDAYS = [
    # 2024
    datetime(2024, 1, 1),   # New Year's Day
    datetime(2024, 2, 19),  # Family Day
    datetime(2024, 3, 29),  # Good Friday
    datetime(2024, 5, 20),  # Victoria Day
    datetime(2024, 7, 1),   # Canada Day
    datetime(2024, 8, 5),   # Civic Holiday
    datetime(2024, 9, 2),   # Labour Day
    datetime(2024, 9, 30),  # National Day for Truth and Reconciliation
    datetime(2024, 10, 14), # Thanksgiving
    datetime(2024, 12, 25), # Christmas
    datetime(2024, 12, 26), # Boxing Day

    # 2025
    datetime(2025, 1, 1),   # New Year's Day
    datetime(2025, 2, 17),  # Family Day
    datetime(2025, 4, 18),  # Good Friday
    datetime(2025, 5, 19),  # Victoria Day
    datetime(2025, 7, 1),   # Canada Day
    datetime(2025, 8, 4),   # Civic Holiday
    datetime(2025, 9, 1),   # Labour Day
    datetime(2025, 9, 30),  # National Day for Truth and Reconciliation
    datetime(2025, 10, 13), # Thanksgiving
    datetime(2025, 12, 25), # Christmas
    datetime(2025, 12, 26), # Boxing Day

    # 2026
    datetime(2026, 1, 1),   # New Year's Day
    datetime(2026, 2, 16),  # Family Day
    datetime(2026, 4, 3),   # Good Friday
    datetime(2026, 5, 18),  # Victoria Day
    datetime(2026, 7, 1),   # Canada Day
    datetime(2026, 8, 3),   # Civic Holiday
    datetime(2026, 9, 7),   # Labour Day
    datetime(2026, 9, 30),  # National Day for Truth and Reconciliation
    datetime(2026, 10, 12), # Thanksgiving
    datetime(2026, 12, 25), # Christmas
    datetime(2026, 12, 28), # Boxing Day observed (falls on Saturday)
]


def is_market_open(now: Optional[datetime] = None) -> bool:
    """
    Check if TSX is currently open.

    Args:
        now: Datetime to check (defaults to current time in Toronto)

    Returns:
        True if market is open, False otherwise
    """
    if now is None:
        now = datetime.now(TSX_TIMEZONE)
    elif now.tzinfo is None:
        # Assume UTC if no timezone
        now = pytz.utc.localize(now).astimezone(TSX_TIMEZONE)
    else:
        now = now.astimezone(TSX_TIMEZONE)

    # Check if weekend
    if now.weekday() >= 5:  # Saturday = 5, Sunday = 6
        return False

    # Check if holiday
    if is_tsx_holiday(now):
        return False

    # Check if within market hours
    current_time = now.time()
    return MARKET_OPEN <= current_time < MARKET_CLOSE


def is_tsx_holiday(dt: datetime) -> bool:
    """
    Check if a date is a TSX holiday.

    Args:
        dt: Date to check

    Returns:
        True if it's a holiday, False otherwise
    """
    # Compare just the date part
    check_date = dt.date() if hasattr(dt, 'date') else dt

    for holiday in TSX_HOLIDAYS:
        if holiday.date() == check_date:
            return True

    return False


def should_run_now(now: Optional[datetime] = None) -> bool:
    """
    Check if the scanner should run now.

    Combines market hours and holiday checks.

    Args:
        now: Datetime to check (defaults to current time)

    Returns:
        True if scanner should run, False otherwise
    """
    return is_market_open(now)


def minutes_since_open(now: Optional[datetime] = None) -> int:
    """
    Calculate minutes since market open.

    Args:
        now: Datetime to check (defaults to current time in Toronto)

    Returns:
        Minutes since market open (negative if before open)
    """
    if now is None:
        now = datetime.now(TSX_TIMEZONE)
    elif now.tzinfo is None:
        now = pytz.utc.localize(now).astimezone(TSX_TIMEZONE)
    else:
        now = now.astimezone(TSX_TIMEZONE)

    # Create a datetime for today's market open
    market_open_today = now.replace(
        hour=MARKET_OPEN.hour,
        minute=MARKET_OPEN.minute,
        second=0,
        microsecond=0
    )

    # Calculate difference in minutes
    delta = now - market_open_today
    return int(delta.total_seconds() / 60)
