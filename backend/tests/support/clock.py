from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

KOLKATA = "Asia/Kolkata"
NEW_YORK = "America/New_York"

# Wednesday, a quiet day: no DST change in either zone and far from a month or year edge.
WEDNESDAY_9AM = datetime(2026, 3, 18, 9, 0, tzinfo=ZoneInfo(KOLKATA))


class Clock:
    """Stands in for get_now. Always hands out UTC, as the real one does."""

    def __init__(self, moment: datetime = WEDNESDAY_9AM) -> None:
        self.moment = moment

    def __call__(self) -> datetime:
        return self.moment.astimezone(UTC)

    def set(self, moment: datetime) -> None:
        self.moment = moment

    def advance(self, **delta: float) -> None:
        self.moment = self.moment + timedelta(**delta)


def local(text: str, tz: str = KOLKATA) -> datetime:
    """`local("2026-03-18 23:59")` is that wall-clock time in `tz`."""
    return datetime.fromisoformat(text).replace(tzinfo=ZoneInfo(tz))
