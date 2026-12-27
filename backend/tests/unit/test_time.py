from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from app.time import day_bounds, get_now, local_date


@pytest.mark.parametrize(
    ("zone", "day", "start", "hours"),
    [
        # Kolkata is UTC+5:30, so its day starts at 18:30 UTC the evening before
        ("Asia/Kolkata", date(2026, 3, 18), datetime(2026, 3, 17, 18, 30, tzinfo=UTC), 24),
        ("UTC", date(2026, 3, 18), datetime(2026, 3, 18, tzinfo=UTC), 24),
        # New York: EST (UTC-5) until 8 March 2026 02:00, EDT (UTC-4) until 1 November 02:00
        ("America/New_York", date(2026, 3, 8), datetime(2026, 3, 8, 5, tzinfo=UTC), 23),
        ("America/New_York", date(2026, 3, 9), datetime(2026, 3, 9, 4, tzinfo=UTC), 24),
        ("America/New_York", date(2026, 11, 1), datetime(2026, 11, 1, 4, tzinfo=UTC), 25),
        ("America/New_York", date(2026, 11, 2), datetime(2026, 11, 2, 5, tzinfo=UTC), 24),
        # Kathmandu is UTC+5:45
        ("Asia/Kathmandu", date(2026, 1, 1), datetime(2025, 12, 31, 18, 15, tzinfo=UTC), 24),
    ],
)
def test_day_bounds(zone: str, day: date, start: datetime, hours: int) -> None:
    assert day_bounds(day, zone) == (start, start + timedelta(hours=hours))


@pytest.mark.parametrize(
    "zone",
    # Cairo changes its clocks at midnight, so one local day has no 00:00
    ["Asia/Kolkata", "America/New_York", "Africa/Cairo", "Australia/Lord_Howe", "UTC"],
)
def test_days_tile_the_year_without_gaps_or_overlap(zone: str) -> None:
    previous_end = day_bounds(date(2025, 12, 31), zone)[1]
    for offset in range(365):
        day = date(2026, 1, 1) + timedelta(days=offset)
        start, end = day_bounds(day, zone)
        assert start == previous_end
        assert local_date(start, zone) == day
        assert local_date(end - timedelta(microseconds=1), zone) == day
        previous_end = end


def test_local_date_differs_from_the_utc_date() -> None:
    moment = datetime(2026, 3, 17, 18, 30, tzinfo=UTC)
    assert local_date(moment, "Asia/Kolkata") == date(2026, 3, 18)
    assert local_date(moment - timedelta(seconds=1), "Asia/Kolkata") == date(2026, 3, 17)
    assert local_date(moment, "America/New_York") == date(2026, 3, 17)


def test_local_date_accepts_any_offset() -> None:
    moment = datetime(2026, 3, 18, 0, 5, tzinfo=ZoneInfo("Asia/Kolkata"))
    assert local_date(moment, "America/New_York") == date(2026, 3, 17)


def test_the_real_clock_is_aware_utc() -> None:
    assert get_now().utcoffset() == timedelta(0)
