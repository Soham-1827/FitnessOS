"""Quick-add end to end: what is stored, and that undo removes exactly that."""

from typing import Any

import pytest

from app.enums import Source
from app.models import (
    DailyMetrics,
    Exercise,
    ExerciseSet,
    HealthRecord,
    MealLog,
    WaterLog,
    Workout,
)
from tests.support.api import Api
from tests.support.arrange import named
from tests.support.clock import Clock, local
from tests.support.store import Store

STORED = (WaterLog, MealLog, Workout, ExerciseSet, HealthRecord, DailyMetrics)

PHRASES = {
    "water": "drank 500ml water",
    "meal": "ate chicken rice bowl 650 cal 45g protein",
    "sets": "bench press 3x10 80kg",
    "weight": "weight 78.4kg",
    "sleep": "slept 7h 30m",
    "cardio": "ran 5km 27min",
}


def rows(store: Store) -> dict[str, int]:
    return {model.__tablename__: store.count(model) for model in STORED}


def undo(api: Api, ref: dict[str, Any]) -> int:
    return api.post("/api/quick-add/undo", ref, status=200)["deleted"]


@pytest.mark.parametrize("kind", sorted(PHRASES))
class TestEveryKind:
    def test_preview_saves_nothing(self, api: Api, store: Store, kind: str) -> None:
        entry = api.post("/api/quick-add/preview", {"text": PHRASES[kind]}, status=200)["entry"]
        assert entry["kind"] == kind
        assert entry["summary"].strip()
        assert not any(rows(store).values())

    def test_save_stores_what_the_preview_showed(self, api: Api, store: Store, kind: str) -> None:
        preview = api.post("/api/quick-add/preview", {"text": PHRASES[kind]}, status=200)
        saved = api.add(PHRASES[kind])
        assert saved["entry"] == preview["entry"]
        assert saved["ref"]["kind"] == kind
        assert saved["ref"]["ids"]
        assert any(rows(store).values())

    def test_undo_restores_the_state_before(self, api: Api, store: Store, kind: str) -> None:
        before = api.today()
        ref = api.add(PHRASES[kind])["ref"]
        assert undo(api, ref) >= 1
        assert not any(rows(store).values()), rows(store)
        after = api.today()
        for part in ("metrics", "nutrition", "water", "workouts"):
            assert after[part] == before[part]

    def test_undo_twice(self, api: Api, kind: str) -> None:
        ref = api.add(PHRASES[kind])["ref"]
        undo(api, ref)
        response = api.http.post("/api/quick-add/undo", json=ref)
        assert response.status_code in {200, 404}
        if response.status_code == 200:
            assert response.json()["data"] == {"deleted": 0}

    def test_undo_leaves_other_entries_alone(self, api: Api, store: Store, kind: str) -> None:
        others = [api.add(text)["ref"] for name, text in PHRASES.items() if name != kind]
        before = rows(store)
        undo(api, api.add(PHRASES[kind])["ref"])
        assert rows(store) == before
        assert len(others) == 5


class TestWhatIsStored:
    def test_water_and_meal(self, api: Api, store: Store, clock: Clock) -> None:
        api.add(PHRASES["water"])
        api.add(PHRASES["meal"])
        (water,) = store.all(WaterLog)
        assert (water.amount_ml, water.source) == (500, Source.QUICK_ADD)
        assert water.logged_at == clock.moment
        (meal,) = store.all(MealLog)
        assert (meal.calories, meal.protein_g, meal.carbs_g) == (650, 45, None)
        assert meal.source is Source.QUICK_ADD
        today = api.today()
        assert today["water"]["progress"]["value"] == 500
        assert today["nutrition"]["calories"]["value"] == 650

    def test_weight_and_sleep_reach_the_metrics(self, api: Api) -> None:
        api.add(PHRASES["weight"])
        api.add(PHRASES["sleep"])
        found = api.today()["metrics"]
        assert named(found, "weight_kg")["latest"] == pytest.approx(78.4)
        assert named(found, "sleep_hours")["latest"] == pytest.approx(7.5)
        assert named(found, "sleep_hours")["latest_date"] == "2026-03-18"

    def test_typed_sleep_is_not_added_to_watch_sleep(self, api: Api) -> None:
        api.ingest({"date": "2026-03-18", "sleep_hours": 7})
        api.add("slept 7h 30m")
        latest = named(api.today()["metrics"], "sleep_hours")["latest"]
        assert latest == pytest.approx(7.5)  # the larger source, never 14.5

    def test_a_second_weight_today_replaces_the_shown_one(self, api: Api, clock: Clock) -> None:
        api.add("weight 78.4kg")
        clock.advance(hours=1)
        api.add("weight 78.0kg")
        assert named(api.today()["metrics"], "weight_kg")["latest"] == pytest.approx(78.0)

    @pytest.mark.parametrize("hour", [7, 21])
    def test_a_typed_weight_beats_a_day_total_from_the_phone(
        self, api: Api, clock: Clock, hour: int
    ) -> None:
        # The total carries no time of day, so what was typed is the later reading at any hour
        clock.set(local(f"2026-03-18 {hour:02}:00"))
        api.ingest({"date": "2026-03-18", "weight_kg": 79.9})
        api.add("weight 78.4kg")
        assert named(api.today()["metrics"], "weight_kg")["latest"] == pytest.approx(78.4)

    def test_cardio(self, api: Api) -> None:
        api.add(PHRASES["cardio"])
        (run,) = api.today()["workouts"]
        assert (run["kind"], run["distance_km"], run["duration_min"]) == ("run", 5, 27)
        assert run["source"] == "quick_add"


class TestSetsAndTheirWorkout:
    def test_the_first_sets_start_a_workout_named_after_the_plan(self, api: Api) -> None:
        planned = api.today()["planned"]["name"]
        api.add("bench press 3x10 80kg")
        (workout,) = api.today()["workouts"]
        assert workout["name"] == planned
        assert (workout["kind"], workout["source"]) == ("strength", "quick_add")
        assert workout["volume_kg"] == 2400

    def test_later_sets_join_it(self, api: Api, store: Store, clock: Clock) -> None:
        api.add("bench press 3x10 80kg")
        clock.advance(minutes=10)
        api.add("squat 5x5 100kg")
        assert store.count(Workout) == 1
        (workout,) = api.today()["workouts"]
        assert workout["volume_kg"] == 4900  # 2400 + 2500
        indexes = [s["set_index"] for e in workout["exercises"] for s in e["sets"]]
        assert len(set(indexes)) == 8

    def test_they_join_a_workout_logged_by_hand(self, api: Api, store: Store) -> None:
        api.post("/api/workouts", {"name": "Morning lift"})
        ref = api.add("bench press 3x10 80kg")["ref"]
        assert [w["name"] for w in api.today()["workouts"]] == ["Morning lift"]
        # Undo takes the sets back, but the workout was not created by quick-add
        undo(api, ref)
        assert store.count(ExerciseSet) == 0
        assert [w.name for w in store.all(Workout)] == ["Morning lift"]

    def test_they_do_not_join_a_run_or_yesterdays_workout(self, api: Api, clock: Clock) -> None:
        api.add("ran 5km 27min")
        api.add("bench press 3x10 80kg")
        assert len(api.today()["workouts"]) == 2
        clock.advance(days=1)
        api.add("bench press 3x10 80kg")
        assert len(api.today()["workouts"]) == 1

    def test_undoing_one_of_two_entries_keeps_the_workout(self, api: Api, store: Store) -> None:
        first = api.add("bench press 3x10 80kg")["ref"]
        second = api.add("squat 5x5 100kg")["ref"]
        undo(api, second)
        assert (store.count(Workout), store.count(ExerciseSet)) == (1, 3)
        undo(api, first)
        assert (store.count(Workout), store.count(ExerciseSet)) == (0, 0)

    def test_aliases_share_one_history(self, api: Api, store: Store) -> None:
        api.add("bench 80kg 3x10")
        api.add("bench press 3x10 80kg")
        api.post(
            "/api/workouts",
            {"name": "Push", "sets": [{"exercise": "Bench Press", "reps": 5, "weight_kg": 90}]},
        )
        assert store.count(Exercise) == 1


class TestRefused:
    def test_gibberish_gets_examples(self, api: Api, store: Store) -> None:
        for path in ("/api/quick-add", "/api/quick-add/preview"):
            error = api.error("POST", path, 422, "not_understood", json={"text": "asdf qwerty"})
            assert error["hints"]
        assert not any(rows(store).values())

    @pytest.mark.parametrize("text", ["", "x" * 301, None, 5])
    def test_invalid_text(self, api: Api, text: object) -> None:
        api.error("POST", "/api/quick-add", 422, "invalid_input", json={"text": text})

    @pytest.mark.parametrize(
        "ref",
        [
            {"kind": "water", "ids": []},
            {"kind": "plan", "ids": [1]},
            {"kind": "water"},
            {"kind": "water", "ids": [0]},
            {"kind": "water", "ids": [2**31]},
        ],
    )
    def test_invalid_undo(self, api: Api, ref: dict[str, Any]) -> None:
        api.error("POST", "/api/quick-add/undo", 422, "invalid_input", json=ref)

    def test_undo_cannot_delete_what_quick_add_did_not_create(self, api: Api, store: Store) -> None:
        manual = api.post("/api/water", {"amount_ml": 250})
        api.ingest({"date": "2026-03-18", "weight_kg": 78})
        record = store.all(HealthRecord)[0]
        for ref in (
            {"kind": "water", "ids": [manual["id"]]},
            {"kind": "weight", "ids": [record.id]},
        ):
            response = api.http.post("/api/quick-add/undo", json=ref)
            assert response.status_code in {200, 404}
        assert (store.count(WaterLog), store.count(HealthRecord)) == (1, 1)
