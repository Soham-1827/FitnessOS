"""Clock and local-day helpers. Nothing else in the app reads the clock directly."""

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo


def get_now() -> datetime:
    """FastAPI dependency, overridden in tests."""
    return datetime.now(UTC)


def local_date(moment: datetime, tz: str) -> date:
    return moment.astimezone(ZoneInfo(tz)).date()


def day_bounds(day: date, tz: str) -> tuple[datetime, datetime]:
    """Half-open [start, end) of a local calendar day. DST days are 23 or 25 hours long."""
    zone = ZoneInfo(tz)
    start = datetime.combine(day, time.min, zone)
    end = datetime.combine(day + timedelta(days=1), time.min, zone)
    return start.astimezone(UTC), end.astimezone(UTC)
