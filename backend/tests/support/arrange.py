"""Shorthand for putting the database into a known state."""

from collections.abc import Callable, Mapping
from datetime import date, datetime, timedelta
from typing import Any

from app.models import DailyMetrics
from tests.support.api import Api
from tests.support.store import Store

TODAY = date(2026, 3, 18)  # the day the test clock stands on, a Wednesday
WEDNESDAY = 2

Values = Mapping[int, Any] | Callable[[int], Any]


def ago(days: int) -> str:
    return (TODAY - timedelta(days=days)).isoformat()


def metrics(store: Store, days: range | list[int], **columns: Any) -> None:
    """One daily_metrics row per entry in `days`, counted back from today."""
    store.add(*(DailyMetrics(date=TODAY - timedelta(days=d), **columns) for d in days))


def plan_all(api: Api, intensity: str = "heavy", focus: str = "legs", name: str = "Legs") -> None:
    day = {"name": name, "focus": focus, "intensity": intensity}
    api.put("/api/plan", [{"weekday": n, **day} for n in range(7)])


def use_timezone(api: Api, name: str) -> None:
    api.put("/api/settings", {**api.get("/api/settings"), "timezone": name})


def add_event(api: Api, kind: str, starts: datetime, ends: datetime | None = None) -> None:
    body = {"title": f"My {kind}", "kind": kind, "starts_at": starts.isoformat()}
    api.post("/api/events", {**body, "ends_at": ends.isoformat()} if ends else body)


def named(items: list[dict[str, Any]], name: str, key: str = "metric") -> dict[str, Any]:
    return next(item for item in items if item[key] == name)
