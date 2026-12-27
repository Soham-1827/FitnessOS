"""The demo seed makes the app look alive, and leaves without a trace."""

from datetime import date, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import inspect

from app.enums import Source
from app.models import (
    Base,
    DailyCheckin,
    DailyMetrics,
    Event,
    Exercise,
    ExerciseSet,
    HealthRecord,
    MealLog,
    PlannedDay,
    WaterLog,
    Workout,
)
from app.services import demo
from tests.support.api import Api
from tests.support.arrange import plan_all
from tests.support.clock import Clock, local
from tests.support.store import Store

TAGGED = (HealthRecord, WaterLog, MealLog, Workout, Event, DailyCheckin)
VOLATILE = {"id", "created_at", "updated_at", "batch_id", "workout_id", "exercise_id"}


def seed(store: Store, moment: datetime) -> dict[str, int]:
    with store.session() as session, session.begin():
        return demo.seed(session, moment)


def content(store: Store, model: type[Base]) -> list[str]:
    columns = [c.key for c in inspect(model).column_attrs if c.key not in VOLATILE]
    return sorted(str([getattr(row, name) for name in columns]) for row in store.all(model))


def snapshot(store: Store) -> dict[str, list[str]]:
    models = (*TAGGED, ExerciseSet, DailyMetrics)
    return {model.__tablename__: content(store, model) for model in models}


def demo_rows(store: Store) -> int:
    return sum(store.count(model, model.source == Source.DEMO) for model in TAGGED)


@pytest.mark.parametrize("offset", range(7), ids=["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])
class TestAnyWeekday:
    @pytest.fixture(autouse=True)
    def morning(self, clock: Clock, offset: int) -> datetime:
        clock.set(local("2026-03-16 08:30") + timedelta(days=offset))
        return clock.moment

    def test_shows_an_adjusted_day(self, api: Api, store: Store, morning: datetime) -> None:
        seed(store, morning)
        today = api.today()
        adjustment = today["briefing"]["adjustment"]
        assert today["has_demo_data"] is True
        assert today["briefing"]["readiness"]["score"] is not None
        assert adjustment["action"] != "keep"
        assert adjustment["session"] or adjustment["action"] == "rest"
        assert 2 <= len(today["briefing"]["takeaways"]) <= 3
        assert today["upcoming"]

    def test_nothing_is_logged_in_the_future(self, store: Store, morning: datetime) -> None:
        seed(store, morning)
        assert_nothing_after(store, morning)


def assert_nothing_after(store: Store, now: datetime) -> None:
    assert store.count(WaterLog, WaterLog.logged_at > now) == 0
    assert store.count(MealLog, MealLog.logged_at > now) == 0
    assert store.count(HealthRecord, HealthRecord.end_at > now) == 0
    assert store.count(DailyMetrics, DailyMetrics.date > now.date()) == 0
    assert store.count(DailyCheckin, DailyCheckin.date > now.date()) == 0
    for workout in store.all(Workout):
        assert workout.started_at + timedelta(minutes=workout.duration_min or 0) <= now


@pytest.mark.parametrize("clock_time", ["00:10", "05:00", "13:00", "23:50"])
def test_any_time_of_day(api: Api, store: Store, clock: Clock, clock_time: str) -> None:
    clock.set(local(f"2026-03-18 {clock_time}"))
    seed(store, clock.moment)
    assert api.today()["briefing"]["adjustment"]["action"] != "keep"
    assert_nothing_after(store, clock.moment)


def test_a_month_of_realistic_data(api: Api, store: Store, clock: Clock) -> None:
    counts = seed(store, clock.moment)
    assert all(count > 0 for count in counts.values()), counts
    days = store.all(DailyMetrics, order_by=DailyMetrics.date)
    # Thirty days including today, with the odd day the watch was not worn
    assert (days[0].date, days[-1].date) == (date(2026, 2, 17), date(2026, 3, 18))
    assert 25 <= len(days) <= 30
    finished = [d for d in days if d.date < date(2026, 3, 18)]
    assert all(1_000 <= d.steps <= 30_000 for d in finished if d.steps is not None)
    assert all(3 <= d.sleep_hours <= 11 for d in finished if d.sleep_hours is not None)
    assert all(35 <= d.resting_heart_rate <= 80 for d in finished if d.resting_heart_rate)
    assert "progressed" in {e["status"] for e in api.get("/api/exercises")}
    assert api.get("/api/gym/summary")["load_ratio"] is not None
    for series in api.get("/api/trends")["series"]:
        assert any(p["value"] is not None for p in series["points"]), series["metric"]


def test_same_moment_same_data(store: Store, clock: Clock) -> None:
    seed(store, clock.moment)
    first = snapshot(store)
    store.wipe()
    seed(store, clock.moment)
    assert snapshot(store) == first


def test_seeding_again_replaces_the_old_demo_data(store: Store, clock: Clock) -> None:
    seed(store, clock.moment)
    first = snapshot(store)
    seed(store, clock.moment)
    assert snapshot(store) == first


def test_clear_removes_all_of_it(api: Api, store: Store, clock: Clock) -> None:
    seed(store, clock.moment)
    tagged = demo_rows(store)
    assert tagged > 0
    assert api.delete("/api/demo-data")["deleted"] >= tagged
    assert demo_rows(store) == 0
    assert store.count(ExerciseSet) == 0
    assert store.count(DailyMetrics) == 0
    assert store.count(Exercise) == 0
    today = api.today()
    assert today["has_demo_data"] is False
    assert all(metric["latest"] is None for metric in today["metrics"])
    assert api.delete("/api/demo-data") == {"deleted": 0}


class TestOwnDataIsSafe:
    @pytest.fixture
    def mine(self, api: Api) -> None:
        """A bit of everything, on days the demo also covers."""
        api.post("/api/water", {"amount_ml": 333})
        api.post("/api/meals", {"description": "My soup", "calories": 222})
        api.add("weight 81.5kg")
        api.ingest({"date": "2026-03-17", "steps": 23_456, "hrv": 71})
        api.put("/api/checkins/2026-03-17", {"energy": 1, "soreness": 1, "adherence": 1})
        api.post(
            "/api/workouts",
            {
                "name": "My lift",
                "started_at": "2026-03-17T18:00:00+05:30",
                "sets": [{"exercise": "bench press", "reps": 3, "weight_kg": 91}],
            },
        )
        body = {"title": "My race", "kind": "race", "starts_at": "2026-05-01T07:00:00Z"}
        api.post("/api/events", body)
        plan_all(api, "easy", "cardio", "My plan")

    @pytest.mark.usefixtures("mine")
    def test_seed_then_clear_gives_back_exactly_what_was_there(
        self, api: Api, store: Store, clock: Clock
    ) -> None:
        def everything() -> dict[str, Any]:
            return {**snapshot(store), "plan": content(store, PlannedDay)}

        before = everything()
        settings = api.get("/api/settings")
        seed(store, clock.moment)
        assert demo_rows(store) > 0
        # Your own check-in is not overwritten while the demo data is in
        assert api.today("2026-03-17")["checkin"]["energy"] == 1
        api.delete("/api/demo-data")
        assert everything() == before
        assert api.get("/api/settings") == settings

    @pytest.mark.usefixtures("mine")
    def test_clear_without_demo_data_deletes_nothing(self, api: Api, store: Store) -> None:
        before = snapshot(store)
        assert api.delete("/api/demo-data") == {"deleted": 0}
        assert snapshot(store) == before

    def test_a_set_added_to_a_demo_exercise_survives(
        self, api: Api, store: Store, clock: Clock
    ) -> None:
        # The exercise row is shared with the demo workouts, so clear() must not remove it
        seed(store, clock.moment)
        exercise = api.get("/api/exercises")[0]["name"]
        own = {"name": "Mine", "sets": [{"exercise": exercise, "reps": 5, "weight_kg": 60}]}
        api.post("/api/workouts", own)
        api.delete("/api/demo-data")
        assert [w["name"] for w in api.get("/api/workouts")] == ["Mine"]
        assert [e["sessions"] for e in api.get("/api/exercises")] == [1]

    def test_sets_added_to_a_demo_workout_survive(
        self, api: Api, store: Store, clock: Clock
    ) -> None:
        seed(store, clock.moment)
        workout = api.get("/api/workouts")[0]
        own = {"sets": [{"exercise": "zercher squat", "reps": 5, "weight_kg": 60}]}
        api.post(f"/api/workouts/{workout['id']}/sets", own)
        api.delete("/api/demo-data")
        (kept,) = api.get("/api/workouts")
        assert kept["id"] == workout["id"]
        assert "zercher squat" in {e["name"] for e in kept["exercises"]}


def test_the_whole_app_works_on_demo_data(api: Api, store: Store, clock: Clock) -> None:
    seed(store, clock.moment)
    assert api.today()["planned"]
    assert api.get("/api/trends", days=90)["streaks"]
    page, meta = api.get_page("/api/workouts", limit=5)
    assert len(page) == 5
    assert meta["total"] > 5
    for exercise in api.get("/api/exercises"):
        progress = api.get(f"/api/exercises/{exercise['id']}/progress")
        assert len(progress["sessions"]) == exercise["sessions"]
    assert api.get("/api/events", scope="all")
