"""GET /api/today: the numbers, the targets and the recommendation, from real rows."""

from datetime import timedelta
from typing import Any

import pytest

from app.models import DailyMetrics
from tests.support.api import Api
from tests.support.arrange import TODAY, add_event, ago, metrics, named, plan_all
from tests.support.clock import Clock, local
from tests.support.store import Store


def component(today: dict[str, Any], key: str) -> dict[str, Any]:
    return named(today["briefing"]["readiness"]["components"], key, "key")


class TestEmptyDatabase:
    def test_everything_is_unknown_rather_than_zero(self, api: Api) -> None:
        today = api.today()
        assert (today["date"], today["timezone"]) == ("2026-03-18", "Asia/Kolkata")
        for metric in today["metrics"]:
            assert metric["latest"] is None
            assert metric["latest_date"] is None
            assert metric["avg_7d"] is None
            assert metric["avg_7d_days"] == metric["avg_30d_days"] == 0
            assert metric["delta_7d"] is None
            assert metric["direction"] is None
        assert today["steps"] is None
        assert today["checkin"] is None
        assert today["workouts"] == today["upcoming"] == []
        assert today["has_demo_data"] is False
        assert all(s["current"] == s["best"] == 0 for s in today["streaks"])

    def test_readiness_is_null_but_the_day_still_has_a_session(self, api: Api) -> None:
        briefing = api.today()["briefing"]
        assert briefing["readiness"]["score"] is None
        assert briefing["readiness"]["band"] is None
        assert len(briefing["readiness"]["components"]) == 5
        assert briefing["adjustment"]["action"] == "keep"
        assert briefing["adjustment"]["session"]["name"]
        assert briefing["llm_status"] == "off"
        assert 1 <= len(briefing["takeaways"]) <= 3

    def test_logged_totals_start_at_zero_against_the_target(self, api: Api) -> None:
        today = api.today()
        expected = {"value": 0, "target": 2400, "base_target": 2400, "remaining": 2400, "pct": 0}
        assert today["nutrition"]["calories"] == expected
        assert today["water"]["progress"]["remaining"] == 3000

    def test_trends(self, api: Api) -> None:
        trends = api.get("/api/trends")
        assert (trends["start"], trends["end"]) == (ago(29), ago(0))
        for series in trends["series"]:
            assert len(series["points"]) == 30
            assert all(p["value"] is None or p["value"] == 0 for p in series["points"])


class TestTotals:
    def test_progress_sums_the_day(self, api: Api) -> None:
        api.post("/api/meals", {"description": "Oats", "calories": 400, "protein_g": 15})
        api.post("/api/meals", {"description": "Rice", "calories": 800, "protein_g": 45.5})
        api.post("/api/meals", {"description": "Tea", "calories": 0})
        nutrition = api.today()["nutrition"]
        assert nutrition["calories"]["value"] == 1200
        assert nutrition["calories"]["remaining"] == 1200  # of 2400
        assert nutrition["calories"]["pct"] == pytest.approx(50)
        assert nutrition["protein_g"]["value"] == pytest.approx(60.5)
        assert nutrition["fat_g"]["value"] == 0
        assert len(nutrition["meals"]) == 3

    def test_remaining_never_goes_below_zero(self, api: Api) -> None:
        for _ in range(3):
            api.post("/api/water", {"amount_ml": 1500})
        progress = api.today()["water"]["progress"]
        assert (progress["value"], progress["remaining"]) == (4500, 0)
        assert progress["pct"] == pytest.approx(150)

    def test_steps_so_far(self, api: Api, store: Store) -> None:
        metrics(store, [0], steps=4500)
        steps = api.today()["steps"]
        assert (steps["value"], steps["target"], steps["remaining"]) == (4500, 9000, 4500)

    def test_a_past_day(self, api: Api) -> None:
        when = local("2026-03-15 10:00").isoformat()
        api.post("/api/water", {"amount_ml": 700, "logged_at": when})
        api.put("/api/checkins/2026-03-15", {"energy": 2, "soreness": 4, "adherence": 3})
        past = api.today("2026-03-15")
        assert past["date"] == "2026-03-15"
        assert past["water"]["progress"]["value"] == 700
        assert past["checkin"]["energy"] == 2
        assert past["planned"]["weekday"] == 6  # a Sunday


class TestUnfinishedToday:
    def test_running_totals_are_averaged_through_yesterday(self, api: Api, store: Store) -> None:
        metrics(store, range(1, 31), steps=10_000, active_calories=500)
        metrics(store, [0], steps=300, active_calories=20)
        today = api.today()
        for name, usual, now in (("steps", 10_000, 300), ("active_calories", 500, 20)):
            metric = named(today["metrics"], name)
            assert metric["avg_7d"] == usual
            assert metric["avg_7d_days"] == 7
            assert metric["avg_30d"] == usual
            assert metric["avg_30d_days"] == 30
            assert metric["delta_7d"] == 0
            assert metric["direction"] == "flat"
            assert (metric["latest"], metric["latest_date"]) == (now, ago(0))

    def test_so_are_intake_and_water(self, api: Api) -> None:
        for d in range(1, 15):
            when = f"{ago(d)}T13:00:00+05:30"
            api.post("/api/meals", {"description": "Food", "calories": 2000, "logged_at": when})
            api.post("/api/water", {"amount_ml": 2500, "logged_at": when})
        api.post("/api/meals", {"description": "Tea", "calories": 50})
        api.post("/api/water", {"amount_ml": 250})
        series = api.get("/api/trends")["series"]
        for name, usual in (("calories_in", 2000), ("water_ml", 2500)):
            assert named(series, name)["avg_7d"] == usual
            assert named(series, name)["delta_7d"] == 0

    def test_overnight_metrics_include_today(self, api: Api, store: Store) -> None:
        metrics(store, range(1, 14), sleep_hours=8, hrv=60, resting_heart_rate=50)
        metrics(store, [0], sleep_hours=1, hrv=46, resting_heart_rate=57)
        today = api.today()
        # This week (6 x 8 + 1) / 7 = 7, last week 8: down 1
        sleep = named(today["metrics"], "sleep_hours")
        assert (sleep["avg_7d"], sleep["delta_7d"]) == (pytest.approx(7), pytest.approx(-1))
        # (6 x 60 + 46) / 7 = 58 and (6 x 50 + 57) / 7 = 51
        assert named(today["metrics"], "hrv")["delta_7d"] == pytest.approx(-2)
        assert named(today["metrics"], "resting_heart_rate")["delta_7d"] == pytest.approx(1)

    def test_tone_says_whether_a_direction_is_good(self, api: Api, store: Store) -> None:
        metrics(store, range(7), sleep_hours=6, hrv=50, resting_heart_rate=60)
        metrics(store, range(7, 14), sleep_hours=8, hrv=70, resting_heart_rate=50)
        found = {m["metric"]: m for m in api.today()["metrics"]}
        assert found["resting_heart_rate"]["direction"] == "up"
        assert found["hrv"]["direction"] == found["sleep_hours"]["direction"] == "down"
        bad = {"caution", "alert"}
        assert {found[n]["tone"] for n in ("resting_heart_rate", "hrv", "sleep_hours")} <= bad

    def test_good_directions(self, api: Api, store: Store) -> None:
        metrics(store, range(7), sleep_hours=8, hrv=70, resting_heart_rate=50)
        metrics(store, range(7, 14), sleep_hours=6, hrv=50, resting_heart_rate=60)
        found = {m["metric"]: m for m in api.today()["metrics"]}
        assert {found[n]["tone"] for n in ("resting_heart_rate", "hrv", "sleep_hours")} == {"good"}

    def test_a_delta_needs_three_days_on_each_side(self, api: Api, store: Store) -> None:
        metrics(store, [1, 2, 3, 8, 9], steps=5000)
        steps = named(api.today()["metrics"], "steps")
        assert (steps["avg_7d"], steps["avg_7d_days"]) == (5000, 3)
        assert steps["delta_7d"] is None
        assert steps["direction"] is None


class TestReadiness:
    def test_hrv_against_a_baseline_without_today(self, api: Api, store: Store) -> None:
        metrics(store, range(1, 8), hrv=60)
        metrics(store, [0], hrv=45)
        # 45 / 60 = 75% -> 0. With today in the baseline it would be 77%, which scores 8
        today = api.today()
        assert component(today, "hrv")["score"] == 0
        assert today["briefing"]["readiness"]["score"] == 0
        assert today["briefing"]["readiness"]["band"] == "recover"

    @pytest.mark.parametrize(("days", "scored"), [(6, False), (7, True)])
    def test_a_baseline_needs_seven_days(
        self, api: Api, store: Store, days: int, scored: bool
    ) -> None:
        metrics(store, range(1, 1 + days), hrv=60, resting_heart_rate=50)
        metrics(store, [0], hrv=63, resting_heart_rate=49, sleep_hours=8)
        today = api.today()
        assert component(today, "hrv")["score"] == (100 if scored else None)
        assert component(today, "rhr")["score"] == (100 if scored else None)
        assert component(today, "sleep")["score"] == 100

    def test_a_baseline_is_30_days_long(self, api: Api, store: Store) -> None:
        metrics(store, range(40, 60), hrv=60)
        metrics(store, [0], hrv=60, sleep_hours=8)
        assert component(api.today(), "hrv")["score"] is None

    def test_yesterdays_sleep_is_not_last_nights(self, api: Api, store: Store) -> None:
        metrics(store, range(1, 15), sleep_hours=8, hrv=60)
        assert api.today()["briefing"]["readiness"]["score"] is None

    def test_the_check_in_counts(self, api: Api, store: Store) -> None:
        metrics(store, [0], sleep_hours=8)
        assert component(api.today(), "checkin")["score"] is None
        api.put("/api/checkins/2026-03-18", {"energy": 1, "soreness": 5, "adherence": 3})
        today = api.today()
        assert component(today, "checkin")["score"] == 0
        # (0.35 x 100 + 0.10 x 0) / 0.45 = 77.8
        assert today["briefing"]["readiness"]["score"] == 78
        assert today["checkin"]["soreness"] == 5


class TestAdjustment:
    def rule(self, api: Api) -> str:
        return api.today()["briefing"]["adjustment"]["rule"]

    def test_a_race_raises_targets_and_progress_uses_them(self, api: Api) -> None:
        plan_all(api)
        add_event(api, "race", local("2026-03-19 07:00"))
        api.post("/api/water", {"amount_ml": 1000})
        today = api.today()
        adjustment = today["briefing"]["adjustment"]
        assert (adjustment["rule"], adjustment["action"]) == ("race", "swap")
        assert adjustment["planned"]["name"] == "Legs"
        assert adjustment["session"]["duration_min"] == 20
        changes = {c["key"]: c for c in adjustment["target_changes"]}
        water = today["water"]["progress"]
        assert water["base_target"] == changes["water_ml"]["base"] == 3000
        assert water["target"] == changes["water_ml"]["adjusted"] > 3000
        assert water["remaining"] == water["target"] - 1000
        assert water["pct"] == pytest.approx(1000 / water["target"] * 100, abs=0.1)
        carbs = today["nutrition"]["carbs_g"]
        assert carbs["base_target"] == 260
        assert carbs["target"] == changes["carbs_g"]["adjusted"] > 260
        protein = today["nutrition"]["protein_g"]
        assert protein["target"] == protein["base_target"] == 150

    def test_a_flight_tomorrow_morning(self, api: Api) -> None:
        plan_all(api)
        add_event(api, "flight", local("2026-03-19 06:00"))
        today = api.today()
        assert today["briefing"]["adjustment"]["rule"] == "travel"
        assert today["briefing"]["adjustment"]["session"]["focus"] == "mobility"
        assert today["water"]["progress"]["target"] == 3500

    @pytest.mark.parametrize(
        ("kind", "starts", "rule"),
        [
            pytest.param("flight", "2026-03-19 09:00", "travel", id="flight in exactly 24 h"),
            pytest.param("flight", "2026-03-19 09:01", "keep", id="flight in 24 h 1 min"),
            pytest.param("race", "2026-03-20 09:00", "race", id="race in exactly 48 h"),
            pytest.param("race", "2026-03-20 09:01", "keep", id="race in 48 h 1 min"),
            pytest.param("flight", "2026-03-18 07:00", "travel", id="flight left this morning"),
            pytest.param("flight", "2026-03-17 22:00", "keep", id="flight was yesterday"),
            pytest.param("exam", "2026-03-18 08:00", "busy", id="exam under way"),
            pytest.param("late_dinner", "2026-03-18 21:00", "late_dinner", id="dinner tonight"),
            pytest.param("late_dinner", "2026-03-19 00:30", "keep", id="dinner after midnight"),
        ],
    )
    def test_event_windows(self, api: Api, kind: str, starts: str, rule: str) -> None:
        plan_all(api)
        add_event(api, kind, local(starts))
        assert self.rule(api) == rule

    def test_a_week_away_does_not_cancel_every_heavy_session(self, api: Api, clock: Clock) -> None:
        plan_all(api)
        add_event(api, "trip", local("2026-03-18 08:00"), local("2026-03-25 20:00"))
        assert self.rule(api) == "travel"  # the day it starts
        clock.advance(days=1)
        assert self.rule(api) == "keep"
        assert len(api.today()["upcoming"]) == 1  # still shown, as it is in progress

    def test_a_past_race_is_over(self, api: Api) -> None:
        plan_all(api)
        add_event(api, "race", local("2026-03-18 06:00"), local("2026-03-18 08:00"))
        assert self.rule(api) == "keep"

    def test_low_readiness(self, api: Api, store: Store) -> None:
        plan_all(api)
        metrics(store, [0], sleep_hours=4)
        adjustment = api.today()["briefing"]["adjustment"]
        assert (adjustment["rule"], adjustment["action"]) == ("recover", "swap")

    def test_moderate_readiness(self, api: Api, store: Store) -> None:
        plan_all(api)
        metrics(store, [0], sleep_hours=6.8)  # 85% of target -> 62
        assert self.rule(api) == "moderate"


def test_upcoming_is_the_next_48_hours_plus_what_is_under_way(api: Api, clock: Clock) -> None:
    now = clock.moment
    add_event(api, "trip", now - timedelta(hours=30), now + timedelta(hours=30))
    add_event(api, "exam", now + timedelta(hours=47))
    add_event(api, "race", now + timedelta(hours=49))
    add_event(api, "flight", now - timedelta(hours=40), now - timedelta(hours=30))
    assert [event["kind"] for event in api.today()["upcoming"]] == ["trip", "exam"]


class TestTrends:
    def test_points_have_gaps_not_zeros(self, api: Api, store: Store) -> None:
        metrics(store, [1, 3], steps=6000)
        points = named(api.get("/api/trends", days=7)["series"], "steps")["points"]
        assert [p["date"] for p in points] == [ago(d) for d in range(6, -1, -1)]
        assert [p["value"] for p in points] == [None, None, None, 6000, None, 6000, None]

    def test_the_first_average_looks_back_before_the_chart(self, api: Api, store: Store) -> None:
        metrics(store, range(20), steps=6000)
        points = named(api.get("/api/trends", days=7)["series"], "steps")["points"]
        assert points[0]["avg_7d"] == 6000
        assert named(api.get("/api/trends", days=7)["series"], "steps")["avg_30d_days"] == 19

    def test_energy_balance_needs_meals_and_activity(self, api: Api, store: Store) -> None:
        metrics(store, [1, 2], active_calories=450)
        for d, calories in ((1, 2000), (3, 1800)):
            when = f"{ago(d)}T13:00:00+05:30"
            api.post("/api/meals", {"description": "Food", "calories": calories, "logged_at": when})
        points = named(api.get("/api/trends", days=7)["series"], "energy_balance")["points"]
        # Yesterday: 2000 - (1750 + 450) = -200. Two days ago has no meals, three has no activity
        assert [p["value"] for p in points] == [None, None, None, None, None, -200, None]

    def test_protein_is_unknown_when_no_meal_says(self, api: Api) -> None:
        when = f"{ago(1)}T13:00:00+05:30"
        api.post("/api/meals", {"description": "Food", "calories": 500, "logged_at": when})
        series = api.get("/api/trends", days=7)["series"]
        assert named(series, "calories_in")["points"][-2]["value"] == 500
        assert named(series, "protein_g")["points"][-2]["value"] is None

    def test_every_metric_can_be_charted(self, api: Api) -> None:
        names = [s["metric"] for s in api.get("/api/trends")["series"]]
        assert sorted(names) == sorted(
            [
                "sleep_hours",
                "hrv",
                "resting_heart_rate",
                "steps",
                "active_calories",
                "weight_kg",
                "calories_in",
                "protein_g",
                "energy_balance",
                "water_ml",
                "training_volume",
            ]
        )

    @pytest.mark.parametrize("days", [7, 90, 365])
    def test_length(self, api: Api, days: int) -> None:
        trends = api.get("/api/trends", days=days)
        assert trends["start"] == ago(days - 1)
        assert {len(s["points"]) for s in trends["series"]} == {days}

    @pytest.mark.parametrize("days", [0, 6, 366, "x"])
    def test_invalid_length(self, api: Api, days: object) -> None:
        api.error("GET", f"/api/trends?days={days}", 422, "invalid_input")


class TestStreaks:
    def steps_streak(self, api: Api) -> tuple[int, int]:
        streak = next(s for s in api.today()["streaks"] if "steps" in s["key"])
        return streak["current"], streak["best"]

    def test_steps(self, api: Api, store: Store) -> None:
        metrics(store, [1, 2, 3], steps=9000)  # exactly the target
        metrics(store, [4], steps=8999)
        metrics(store, range(5, 10), steps=12_000)
        assert self.steps_streak(api) == (3, 5)

    def test_today_counts_once_it_is_met(self, api: Api, store: Store) -> None:
        metrics(store, [1, 2], steps=9500)
        store.add(DailyMetrics(date=TODAY, steps=100))
        assert self.steps_streak(api) == (2, 2)
        api.ingest({"date": TODAY.isoformat(), "steps": 9100})
        assert self.steps_streak(api) == (3, 3)
