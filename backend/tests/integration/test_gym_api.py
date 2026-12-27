from datetime import date, timedelta
from typing import Any

import pytest

from app.models import Exercise, ExerciseSet, PlannedDay, Workout
from tests.support.api import Api
from tests.support.clock import Clock
from tests.support.store import Store


def sets(exercise: str, *pairs: tuple[int, float], **extra: Any) -> list[dict[str, Any]]:
    return [{"exercise": exercise, "reps": r, "weight_kg": w, **extra} for r, w in pairs]


def workout(day: str, *items: dict[str, Any], name: str = "Push") -> dict[str, Any]:
    return {"name": name, "started_at": f"{day}T18:00:00+05:30", "sets": list(items)}


class TestWorkouts:
    def test_create_computes_volume_and_e1rm(self, api: Api) -> None:
        body = {
            "name": "Push",
            "duration_min": 55,
            "notes": "felt good",
            "sets": [
                *sets("Bench press", (10, 40), is_warmup=True),
                *sets("Bench press", (10, 80), (8, 80), rpe=8),
                *sets("Overhead press", (5, 50)),
            ],
        }
        saved = api.post("/api/workouts", body)
        assert saved["date"] == "2026-03-18"
        assert saved["kind"] == "strength"
        assert saved["source"] == "manual"
        assert saved["volume_kg"] == 1690  # 800 + 640 + 250, without the 400 kg warm-up
        bench, press = saved["exercises"]
        assert bench["volume_kg"] == 1440
        assert bench["top_weight_kg"] == 80
        assert bench["e1rm_kg"] == pytest.approx(106.67, abs=0.1)  # 80 x (1 + 10/30)
        assert bench["total_reps"] == 18
        assert [s["is_warmup"] for s in bench["sets"]] == [True, False, False]
        assert bench["overload"]["status"] == "first"
        assert press["volume_kg"] == 250
        assert api.get(f"/api/workouts/{saved['id']}") == saved

    def test_date_is_the_local_day(self, api: Api) -> None:
        body = {"name": "Late", "started_at": "2026-03-17T19:00:00Z"}  # 00:30 on the 18th
        assert api.post("/api/workouts", body)["date"] == "2026-03-18"

    def test_cardio_without_sets(self, api: Api) -> None:
        body = {"name": "Run", "kind": "run", "distance_km": 5, "duration_min": 27}
        saved = api.post("/api/workouts", body)
        assert (saved["volume_kg"], saved["exercises"]) == (0, [])
        assert (saved["distance_km"], saved["duration_min"]) == (5, 27)

    def test_overload_compares_with_the_previous_session(self, api: Api) -> None:
        api.post("/api/workouts", workout("2026-03-04", *sets("Squat", (5, 200))))
        api.post("/api/workouts", workout("2026-03-11", *sets("Squat", (5, 100), (5, 100))))
        latest = api.post(
            "/api/workouts", workout("2026-03-18", *sets("Squat", (5, 105), (5, 105)))
        )
        overload = latest["exercises"][0]["overload"]
        assert overload["status"] == "progressed"
        assert overload["previous_date"] == "2026-03-11"
        assert overload["volume_delta_kg"] == 50  # 1050 - 1000
        assert overload["volume_delta_pct"] == pytest.approx(5.0)
        assert overload["top_weight_delta_kg"] == 5
        assert overload["e1rm_delta_kg"] == pytest.approx(5.83, abs=0.1)  # 122.5 - 116.67
        assert overload["reps_delta"] == 0

    def test_a_backfilled_session_does_not_look_into_the_future(self, api: Api) -> None:
        api.post("/api/workouts", workout("2026-03-11", *sets("Squat", (5, 100))))
        api.post("/api/workouts", workout("2026-03-18", *sets("Squat", (5, 80))))
        older = api.post("/api/workouts", workout("2026-03-14", *sets("Squat", (5, 90))))
        overload = older["exercises"][0]["overload"]
        assert (overload["previous_date"], overload["status"]) == ("2026-03-11", "regressed")

    def test_exercise_names_are_normalised(self, api: Api, store: Store) -> None:
        body = workout(
            "2026-03-18", *sets("  Bench   Press ", (5, 80)), *sets("bench press", (5, 80))
        )
        saved = api.post("/api/workouts", body)
        assert len(saved["exercises"]) == 1
        assert store.count(Exercise) == 1

    def test_add_sets_appends(self, api: Api) -> None:
        saved = api.post("/api/workouts", workout("2026-03-18", *sets("Squat", (5, 100))))
        more = {"sets": sets("Squat", (5, 100)) + sets("Leg press", (10, 150))}
        after = api.post(f"/api/workouts/{saved['id']}/sets", more)
        assert after["volume_kg"] == 2500  # 500 + 500 + 1500
        indexes = [s["set_index"] for block in after["exercises"] for s in block["sets"]]
        assert len(set(indexes)) == 3
        assert indexes == sorted(indexes)

    def test_list_is_newest_first_and_paged(self, api: Api) -> None:
        for day in ("2026-03-11", "2026-03-18", "2026-03-04"):
            api.post("/api/workouts", workout(day))
        page, meta = api.get_page("/api/workouts", limit=2)
        assert [w["date"] for w in page] == ["2026-03-18", "2026-03-11"]
        assert meta == {"total": 3, "limit": 2, "offset": 0}
        page, meta = api.get_page("/api/workouts", limit=2, offset=2)
        assert [w["date"] for w in page] == ["2026-03-04"]
        assert meta == {"total": 3, "limit": 2, "offset": 2}
        assert api.get("/api/workouts", offset=50) == []

    def test_delete_takes_its_sets_along(self, api: Api, store: Store) -> None:
        saved = api.post("/api/workouts", workout("2026-03-18", *sets("Squat", (5, 100))))
        keep = api.post("/api/workouts", workout("2026-03-17", *sets("Squat", (5, 90))))
        assert api.delete(f"/api/workouts/{saved['id']}") == {"deleted": 1}
        assert [w.id for w in store.all(Workout)] == [keep["id"]]
        assert store.count(ExerciseSet) == 1
        api.error("GET", f"/api/workouts/{saved['id']}", 404, "not_found")

    def test_delete_one_set(self, api: Api) -> None:
        saved = api.post("/api/workouts", workout("2026-03-18", *sets("Squat", (5, 100), (5, 90))))
        first = saved["exercises"][0]["sets"][0]["id"]
        assert api.delete(f"/api/sets/{first}") == {"deleted": 1}
        assert api.get(f"/api/workouts/{saved['id']}")["volume_kg"] == 450
        api.error("DELETE", f"/api/sets/{first}", 404, "not_found")

    def test_missing(self, api: Api) -> None:
        api.error("GET", "/api/workouts/99", 404, "not_found")
        api.error("DELETE", "/api/workouts/99", 404, "not_found")
        api.error("DELETE", "/api/sets/99", 404, "not_found")
        api.error("GET", "/api/exercises/99/progress", 404, "not_found")
        body = {"sets": sets("Squat", (5, 100))}
        api.error("POST", "/api/workouts/99/sets", 404, "not_found", json=body)

    @pytest.mark.parametrize(
        "bad",
        [
            {"exercise": "", "reps": 5},
            {"exercise": "   ", "reps": 5},
            {"exercise": "x" * 81, "reps": 5},
            {"exercise": "Squat", "reps": 0},
            {"exercise": "Squat", "reps": -5},
            {"exercise": "Squat", "reps": 5, "weight_kg": -1},
            {"exercise": "Squat", "reps": 5, "weight_kg": 1001},
            {"exercise": "Squat", "reps": 5, "rpe": 0.5},
            {"exercise": "Squat", "reps": 5, "rpe": 10.5},
        ],
    )
    def test_invalid_sets_leave_nothing_behind(
        self, api: Api, store: Store, bad: dict[str, Any]
    ) -> None:
        good = sets("Squat", (5, 100))
        api.error("POST", "/api/workouts", 422, json={"name": "Legs", "sets": [*good, bad]})
        assert store.count(Workout) == store.count(ExerciseSet) == store.count(Exercise) == 0

    def test_invalid_query(self, api: Api) -> None:
        api.error("GET", "/api/workouts?limit=0", 422, "invalid_input")
        api.error("GET", "/api/workouts?limit=101", 422, "invalid_input")
        api.error("GET", "/api/workouts?offset=-1", 422, "invalid_input")

    def test_no_sets_to_add(self, api: Api) -> None:
        saved = api.post("/api/workouts", workout("2026-03-18"))
        api.error("POST", f"/api/workouts/{saved['id']}/sets", 422, json={"sets": []})


class TestExercises:
    def test_summary_and_progress(self, api: Api) -> None:
        api.post("/api/workouts", workout("2026-03-11", *sets("Squat", (5, 100), (5, 100))))
        api.post("/api/workouts", workout("2026-03-18", *sets("Squat", (5, 105), rpe=7)))
        api.post("/api/workouts", workout("2026-03-12", *sets("Row", (10, 60))))
        squat, row = api.get("/api/exercises")  # most recently trained first
        assert (squat["name"].lower(), row["name"].lower()) == ("squat", "row")
        assert squat["sessions"] == 2
        assert squat["last_date"] == "2026-03-18"
        assert squat["last_top_weight_kg"] == 105
        assert squat["best_e1rm_kg"] == pytest.approx(122.5, abs=0.1)  # 105 x (1 + 5/30)
        assert squat["status"] == "progressed"
        assert (squat["next_target"]["weight_kg"], squat["next_target"]["reps"]) == (107.5, 5)
        assert row["status"] == "first"

        progress = api.get(f"/api/exercises/{squat['id']}/progress")
        assert progress["exercise"] == squat
        assert [s["date"] for s in progress["sessions"]] == ["2026-03-11", "2026-03-18"]
        assert [s["volume_kg"] for s in progress["sessions"]] == [1000, 525]
        assert [s["working_sets"] for s in progress["sessions"]] == [2, 1]

    def test_best_e1rm_is_not_just_the_last_one(self, api: Api) -> None:
        api.post("/api/workouts", workout("2026-03-11", *sets("Squat", (1, 140))))
        api.post("/api/workouts", workout("2026-03-18", *sets("Squat", (1, 100))))
        assert api.get("/api/exercises")[0]["best_e1rm_kg"] == 140

    def test_warm_ups_alone_are_not_a_session(self, api: Api) -> None:
        api.post("/api/workouts", workout("2026-03-18", *sets("Squat", (5, 40), is_warmup=True)))
        for exercise in api.get("/api/exercises"):
            assert exercise["sessions"] == 0
            assert exercise["next_target"] is None
            assert api.get(f"/api/exercises/{exercise['id']}/progress")["sessions"] == []

    def test_empty(self, api: Api) -> None:
        assert api.get("/api/exercises") == []


class TestGymSummary:
    def test_empty(self, api: Api) -> None:
        summary = api.get("/api/gym/summary")
        assert summary["sessions_this_week"] == 0
        assert summary["sessions_target"] == 4
        assert summary["volume_this_week_kg"] == summary["volume_last_week_kg"] == 0
        assert summary["load_ratio"] is None
        starts = [week["week_start"] for week in summary["weeks"]]
        # Monday 16 March is this week; eight weeks, oldest first
        first = date(2026, 1, 26)
        assert starts == [(first + timedelta(weeks=n)).isoformat() for n in range(8)]
        assert all(w["volume_kg"] == 0 and w["sessions"] == 0 for w in summary["weeks"])

    def test_weeks_start_on_monday_local_time(self, api: Api) -> None:
        # Monday 16 March 00:30 in Kolkata is still Sunday in UTC
        monday = {
            "name": "A",
            "started_at": "2026-03-16T00:30:00+05:30",
            "sets": sets("Row", (10, 50)),
        }
        sunday = {
            "name": "B",
            "started_at": "2026-03-15T23:30:00+05:30",
            "sets": sets("Row", (10, 30)),
        }
        api.post("/api/workouts", monday)
        api.post("/api/workouts", sunday)
        summary = api.get("/api/gym/summary")
        assert summary["sessions_this_week"] == 1
        assert summary["volume_this_week_kg"] == 500
        assert summary["volume_last_week_kg"] == 300
        assert [w["volume_kg"] for w in summary["weeks"][-2:]] == [300, 500]

    def test_load_ratio(self, api: Api) -> None:
        # 3000 / ((3000 + 1000 + 1000 + 1000) / 4) = 2
        for day, reps in (("2026-02-23", 10), ("2026-03-02", 10), ("2026-03-09", 10)):
            api.post("/api/workouts", workout(day, *sets("Row", (reps, 100))))
        api.post("/api/workouts", workout("2026-03-16", *sets("Row", (30, 100))))
        assert api.get("/api/gym/summary")["load_ratio"] == pytest.approx(2.0, abs=0.01)


class TestPlan:
    def test_default_template(self, api: Api, store: Store) -> None:
        plan = api.get("/api/plan")
        assert [day["weekday"] for day in plan] == list(range(7))
        assert api.get("/api/plan") == plan
        assert store.count(PlannedDay) == 7

    def test_replace(self, api: Api) -> None:
        week = [
            {"weekday": d, "name": f"Day {d}", "focus": "legs", "intensity": "heavy"}
            for d in range(7)
        ]
        assert api.put("/api/plan", list(reversed(week))) == week
        assert api.get("/api/plan") == week
        assert api.today()["planned"] == week[2]  # the clock stands on a Wednesday

    @pytest.mark.parametrize(
        "weekdays", [[], [0, 1, 2, 3, 4, 5], [0, 1, 2, 3, 4, 5, 5], [*range(7), 6]]
    )
    def test_needs_each_weekday_once(self, api: Api, weekdays: list[int]) -> None:
        before = api.get("/api/plan")
        body = [{"weekday": d, "name": "X", "focus": "legs", "intensity": "easy"} for d in weekdays]
        api.error("PUT", "/api/plan", 422, json=body)
        assert api.get("/api/plan") == before

    def test_invalid_day(self, api: Api) -> None:
        body = [{"weekday": 7, "name": "X", "focus": "legs", "intensity": "easy"}]
        api.error("PUT", "/api/plan", 422, "invalid_input", json=body)


def test_today_shows_only_todays_workouts(api: Api, clock: Clock) -> None:
    api.post("/api/workouts", workout("2026-03-17", name="Yesterday"))
    api.post("/api/workouts", workout("2026-03-18", name="Today"))
    clock.advance(hours=12)
    assert [w["name"] for w in api.today()["workouts"]] == ["Today"]
