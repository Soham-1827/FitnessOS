from datetime import datetime
from typing import Any

import pytest

from app.models import Event
from tests.support.api import Api
from tests.support.clock import Clock, local
from tests.support.store import Store

# The clock stands at 2026-03-18 09:00 in Kolkata
RACE = {"title": "10K race", "kind": "race", "starts_at": "2026-03-19T07:00:00+05:30"}


def make(title: str, starts: str, ends: str | None = None, kind: str = "other") -> dict[str, Any]:
    body = {"title": title, "kind": kind, "starts_at": f"{starts}:00+05:30"}
    return {**body, "ends_at": f"{ends}:00+05:30"} if ends else body


def titles(api: Api, scope: str | None = None) -> list[str]:
    params = {"scope": scope} if scope else {}
    return [event["title"] for event in api.get("/api/events", **params)]


def test_create(api: Api) -> None:
    saved = api.post("/api/events", {**RACE, "notes": "bib at the start"})
    assert saved["title"] == "10K race"
    assert saved["intensity"] == "medium"
    assert saved["ends_at"] is None
    assert saved["source"] == "manual"
    assert saved["hours_until"] == pytest.approx(22)  # 09:00 today to 07:00 tomorrow


def test_hours_until_is_negative_once_started(api: Api) -> None:
    body = make("Conference", "2026-03-18T06:00", "2026-03-18T18:00")
    assert api.post("/api/events", body)["hours_until"] == pytest.approx(-3)


def test_scopes_and_order(api: Api) -> None:
    for body in (
        make("next month", "2026-04-20T09:00"),
        make("tomorrow", "2026-03-19T09:00"),
        make("under way", "2026-03-17T09:00", "2026-03-20T09:00"),
        make("last week", "2026-03-11T09:00", "2026-03-11T10:00"),
        make("last month", "2026-02-11T09:00", "2026-02-11T10:00"),
    ):
        api.post("/api/events", body)
    assert titles(api) == ["under way", "tomorrow", "next month"]
    assert titles(api, "upcoming") == ["under way", "tomorrow", "next month"]
    assert titles(api, "past") == ["last week", "last month"]
    assert set(titles(api, "all")) == {
        "under way",
        "tomorrow",
        "next month",
        "last week",
        "last month",
    }


def test_no_end_time_lasts_until_the_end_of_the_local_day(api: Api, clock: Clock) -> None:
    api.post("/api/events", make("Exam", "2026-03-18T08:00", kind="exam"))
    assert titles(api) == ["Exam"]  # started an hour ago
    clock.advance(hours=14, minutes=59)  # 23:59
    assert titles(api) == ["Exam"]
    clock.advance(minutes=2)  # 00:01 the next day
    assert titles(api) == []
    assert titles(api, "past") == ["Exam"]


def test_an_event_ends_at_its_end_time(api: Api, clock: Clock) -> None:
    api.post("/api/events", make("Exam", "2026-03-18T08:00", "2026-03-18T10:00"))
    clock.advance(minutes=59)
    assert titles(api) == ["Exam"]
    clock.advance(minutes=2)
    assert titles(api) == []


def test_update_replaces_every_field(api: Api) -> None:
    saved = api.post("/api/events", {**RACE, "notes": "bib", "intensity": "high"})
    changed = api.put(f"/api/events/{saved['id']}", make("Half marathon", "2026-03-20T07:00"))
    assert changed["id"] == saved["id"]
    assert changed["title"] == "Half marathon"
    assert changed["kind"] == "other"
    assert changed["notes"] is None
    assert changed["intensity"] == "medium"
    (listed,) = api.get("/api/events")
    assert datetime.fromisoformat(listed.pop("starts_at")) == local("2026-03-20 07:00")
    changed.pop("starts_at")
    assert listed == changed


def test_delete(api: Api, store: Store) -> None:
    saved = api.post("/api/events", RACE)
    assert api.delete(f"/api/events/{saved['id']}") == {"deleted": 1}
    assert store.count(Event) == 0


def test_missing(api: Api) -> None:
    api.error("PUT", "/api/events/99", 404, "not_found", json=RACE)
    api.error("DELETE", "/api/events/99", 404, "not_found")


@pytest.mark.parametrize(
    "change",
    [
        {"title": " "},
        {"title": "x" * 121},
        {"kind": "party"},
        {"intensity": "extreme"},
        {"starts_at": "2026-03-19T07:00:00"},
        {"starts_at": None},
        {"ends_at": "2026-03-19T06:59:59+05:30"},
        {"notes": "x" * 2001},
        {"colour": "red"},
    ],
)
def test_invalid(api: Api, store: Store, change: dict[str, Any]) -> None:
    api.error("POST", "/api/events", 422, "invalid_input", json={**RACE, **change})
    saved = api.post("/api/events", RACE)
    api.error("PUT", f"/api/events/{saved['id']}", 422, json={**RACE, **change})
    assert store.count(Event) == 1


def test_an_event_may_end_when_it_starts(api: Api) -> None:
    api.post("/api/events", {**RACE, "ends_at": RACE["starts_at"]})


def test_an_unknown_scope_is_refused(api: Api) -> None:
    api.error("GET", "/api/events?scope=someday", 422, "invalid_input")
