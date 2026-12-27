"""POST /api/ingest/health-export: a Shortcut's flat day, several days, or Health Auto Export."""

import json
from typing import Any

import pytest

from app.enums import Source
from app.models import DailyMetrics, HealthRecord, IngestBatch, Workout
from tests.support.api import Api, check_ok
from tests.support.apple import hae, hae_metric
from tests.support.clock import Clock
from tests.support.store import Store

FULL = {
    "date": "2026-03-17",
    "steps": 8421,
    "active_calories": 512.5,
    "resting_heart_rate": 52,
    "hrv": 61.5,
    "sleep_hours": 7.25,
    "weight_kg": 78.4,
}


def metrics(store: Store, day: str = "2026-03-17") -> dict[str, Any]:
    row = store.day(day)
    names = [key for key in FULL if key != "date"]
    return {name: getattr(row, name) if row else None for name in names}


def balanced(result: dict[str, Any]) -> bool:
    parts = ("inserted", "updated", "duplicates", "skipped")
    return result["seen"] == sum(result[part] for part in parts)


class TestFlatDay:
    def test_every_metric(self, api: Api, store: Store) -> None:
        result = api.ingest(FULL)
        assert (result["kind"], result["status"]) == ("json", "completed")
        assert result["inserted"] == 6
        assert balanced(result)
        assert result["error"] is None
        assert result["finished_at"]
        assert metrics(store) == pytest.approx({k: v for k, v in FULL.items() if k != "date"})
        assert all(r.source is Source.APPLE_HEALTH for r in store.all(HealthRecord))

    def test_no_date_means_the_local_today(self, api: Api, store: Store, clock: Clock) -> None:
        clock.advance(hours=16)  # 01:00 on the 19th in Kolkata, still the 18th in UTC
        api.ingest({"steps": 12})
        assert [row.date.isoformat() for row in store.all(DailyMetrics)] == ["2026-03-19"]

    def test_a_growing_total_replaces_the_old_one(self, api: Api, store: Store) -> None:
        api.ingest({"date": "2026-03-17", "steps": 5000})
        result = api.ingest({"date": "2026-03-17", "steps": 8000})
        assert (result["inserted"], result["updated"], result["duplicates"]) == (0, 1, 0)
        assert metrics(store)["steps"] == 8000  # not 13,000
        assert store.count(HealthRecord) == 1

    def test_sending_the_same_day_again_changes_nothing(self, api: Api, store: Store) -> None:
        api.ingest(FULL)
        before = metrics(store)
        result = api.ingest(FULL)
        assert (result["inserted"], result["updated"], result["duplicates"]) == (0, 0, 6)
        assert balanced(result)
        assert metrics(store) == before

    def test_a_corrected_lower_total_also_replaces(self, api: Api, store: Store) -> None:
        api.ingest({"date": "2026-03-17", "sleep_hours": 9})
        api.ingest({"date": "2026-03-17", "sleep_hours": 7.5})
        assert metrics(store)["sleep_hours"] == pytest.approx(7.5)

    def test_omitted_fields_are_left_alone(self, api: Api, store: Store) -> None:
        api.ingest({"date": "2026-03-17", "steps": 5000})
        api.ingest({"date": "2026-03-17", "hrv": 60})
        result = metrics(store)
        assert (result["steps"], result["hrv"]) == (5000, 60)
        assert result["sleep_hours"] is None  # never sent, so unknown rather than 0

    def test_a_recorded_zero_is_kept(self, api: Api, store: Store) -> None:
        api.ingest({"date": "2026-03-17", "steps": 0})
        assert metrics(store)["steps"] == 0

    def test_several_days(self, api: Api, store: Store) -> None:
        days = [{"date": f"2026-03-{d}", "steps": d * 100} for d in (15, 16, 17)]
        assert api.ingest({"days": days})["inserted"] == 3
        assert [metrics(store, f"2026-03-{d}")["steps"] for d in (15, 16, 17)] == [1500, 1600, 1700]

    def test_sleep_total_lands_on_its_own_date(self, api: Api, store: Store) -> None:
        api.ingest(
            {
                "days": [
                    {"date": "2026-03-16", "sleep_hours": 6},
                    {"date": "2026-03-17", "sleep_hours": 8},
                ]
            }
        )
        assert metrics(store, "2026-03-16")["sleep_hours"] == pytest.approx(6)
        assert metrics(store, "2026-03-17")["sleep_hours"] == pytest.approx(8)

    def test_workouts(self, api: Api, store: Store) -> None:
        run = {
            "name": "Outdoor Run",
            "start": "2026-03-17T07:00:00+05:30",
            "end": "2026-03-17T07:30:00+05:30",
            "active_calories": 320,
            "distance_km": 5.2,
        }
        api.ingest({"date": "2026-03-17", "workouts": [run]})
        api.ingest({"date": "2026-03-17", "workouts": [run]})
        (saved,) = store.all(Workout)
        assert saved.kind == "run"
        assert saved.duration_min == pytest.approx(30)
        assert (saved.calories, saved.distance_km) == (320, 5.2)
        assert saved.source is Source.APPLE_HEALTH

    @pytest.mark.parametrize(
        "change",
        [
            {"steps": -1},
            {"steps": 200_001},
            {"steps": "many"},
            {"active_calories": -5},
            {"resting_heart_rate": 5},
            {"hrv": -1},
            {"sleep_hours": 25},
            {"weight_kg": 2},
            {"date": "17/03/2026"},
            {"workouts": [{"name": "Run"}]},
        ],
    )
    def test_invalid_values_store_nothing(
        self, api: Api, store: Store, change: dict[str, Any]
    ) -> None:
        body = {**FULL, **change}
        api.error("POST", "/api/ingest/health-export", 422, "invalid_input", json=body)
        assert store.count(HealthRecord) == store.count(DailyMetrics) == 0

    def test_unknown_fields_from_a_bridge_app_are_ignored(self, api: Api) -> None:
        assert api.ingest({**FULL, "vo2max": 48})["status"] == "completed"

    @pytest.mark.parametrize("day", ["0001-01-01", "9999-12-31"])
    def test_an_impossible_day_is_skipped_and_the_rest_kept(
        self, api: Api, store: Store, day: str
    ) -> None:
        days = [{"date": day, "steps": 5}, {"date": "2026-03-17", "steps": 7000}]
        result = api.ingest({"days": days})
        assert (result["inserted"], result["skipped"]) == (1, 1)
        assert balanced(result)
        assert metrics(store)["steps"] == 7000
        assert store.count(DailyMetrics) == 1

    def test_old_data_is_real_data(self, api: Api, store: Store) -> None:
        api.ingest({"date": "1998-06-01", "weight_kg": 61})
        assert metrics(store, "1998-06-01")["weight_kg"] == 61

    @pytest.mark.parametrize("body", [{}, {"date": "2026-03-17"}, {"days": []}, {"data": {}}])
    def test_nothing_to_store_does_not_invent_a_day(
        self, api: Api, store: Store, body: dict[str, Any]
    ) -> None:
        # Accepted or refused, but never a row of zeros
        api.http.post("/api/ingest/health-export", json=body)
        assert store.count(HealthRecord) == store.count(DailyMetrics) == 0


class TestHealthAutoExport:
    MIDNIGHT = "2026-03-17 00:00:00 +0530"

    def test_daily_totals(self, api: Api, store: Store) -> None:
        def one(value: float) -> list[dict[str, Any]]:
            return [{"date": self.MIDNIGHT, "qty": value, "source": "Apple Watch"}]

        result = api.ingest(
            hae(
                hae_metric("step_count", "count", one(8421)),
                hae_metric("active_energy", "kcal", one(512)),
                hae_metric("resting_heart_rate", "count/min", one(52)),
                hae_metric("heart_rate_variability", "ms", one(61.5)),
                hae_metric("weight_body_mass", "kg", one(78.4)),
            )
        )
        assert result["inserted"] == 5
        assert balanced(result)
        expected = {
            "steps": 8421,
            "active_calories": 512,
            "resting_heart_rate": 52,
            "hrv": 61.5,
            "sleep_hours": None,
            "weight_kg": 78.4,
        }
        assert metrics(store) == pytest.approx(expected)

    def test_units_are_converted(self, api: Api, store: Store) -> None:
        api.ingest(
            hae(
                hae_metric("active_energy", "kJ", [{"date": self.MIDNIGHT, "qty": 2092}]),
                hae_metric("weight_body_mass", "lb", [{"date": self.MIDNIGHT, "qty": 172}]),
            )
        )
        saved = metrics(store)
        assert saved["active_calories"] == pytest.approx(500, abs=0.1)  # 2092 / 4.184
        assert saved["weight_kg"] == pytest.approx(78.02, abs=0.01)  # 172 x 0.45359

    def test_hourly_points_are_summed_and_resent_without_doubling(
        self, api: Api, store: Store
    ) -> None:
        def body(last: int) -> dict[str, Any]:
            hours = {"08": 1000, "12": 2000, "18": last}
            return hae(
                hae_metric(
                    "step_count",
                    "count",
                    [
                        {"date": f"2026-03-17 {hour}:00:00 +0530", "qty": qty, "source": "Watch"}
                        for hour, qty in hours.items()
                    ],
                )
            )

        api.ingest(body(500))
        assert metrics(store)["steps"] == 3500
        result = api.ingest(body(900))  # the last hour kept growing
        assert (result["updated"], result["duplicates"]) == (1, 2)
        assert metrics(store)["steps"] == 3900

    def test_the_larger_source_wins(self, api: Api, store: Store) -> None:
        points = [
            {"date": self.MIDNIGHT, "qty": 6000, "source": "iPhone"},
            {"date": self.MIDNIGHT, "qty": 8000, "source": "Apple Watch"},
        ]
        api.ingest(hae(hae_metric("step_count", "count", points)))
        assert metrics(store)["steps"] == 8000  # not 14,000

    def test_sleep_summary(self, api: Api, store: Store) -> None:
        night = {
            "date": self.MIDNIGHT,
            "sleepStart": "2026-03-16 23:00:00 +0530",
            "sleepEnd": "2026-03-17 07:00:00 +0530",
            "inBedStart": "2026-03-16 22:30:00 +0530",
            "inBedEnd": "2026-03-17 07:10:00 +0530",
            "totalSleep": 7.5,
            "asleep": 0,
            "core": 4.5,
            "deep": 1.2,
            "rem": 1.8,
            "awake": 0.5,
            "inBed": 8.67,
            "source": "Apple Watch",
        }
        api.ingest(hae(hae_metric("sleep_analysis", "hr", [night])))
        assert metrics(store)["sleep_hours"] == pytest.approx(7.5, abs=0.01)
        assert metrics(store, "2026-03-16")["sleep_hours"] is None

    def test_workouts(self, api: Api, store: Store) -> None:
        run = {
            "id": "6F1C2B1E-0000-4000-8000-000000000001",
            "name": "Outdoor Run",
            "start": "2026-03-17 07:00:00 +0530",
            "end": "2026-03-17 07:30:00 +0530",
            "duration": 1800,
            "activeEnergyBurned": {"qty": 1338.88, "units": "kJ"},
            "distance": {"qty": 5.2, "units": "km"},
        }
        for _ in range(2):
            api.ingest(hae(workouts=[run]))
        (saved,) = store.all(Workout)
        assert saved.kind == "run"
        assert saved.duration_min == pytest.approx(30)
        assert saved.calories == pytest.approx(320, abs=0.1)  # 1338.88 / 4.184
        assert saved.distance_km == pytest.approx(5.2)

    def test_sleep_stages_sent_one_by_one(self, api: Api, store: Store) -> None:
        # "Summarize Data" turned off: one point per stage, across midnight
        def stage(name: str, start: str, end: str) -> dict[str, Any]:
            times = {"startDate": f"{start}:00 +0530", "endDate": f"{end}:00 +0530"}
            return {**times, "value": name, "source": "Apple Watch"}

        night = hae_metric(
            "sleep_analysis",
            "hr",
            [
                stage("In Bed", "2026-03-16 22:30", "2026-03-17 06:30"),
                stage("Core", "2026-03-16 23:00", "2026-03-17 02:00"),
                stage("Awake", "2026-03-17 02:00", "2026-03-17 02:30"),
                stage("Deep", "2026-03-17 02:30", "2026-03-17 04:00"),
                stage("REM", "2026-03-17 04:00", "2026-03-17 06:00"),
                stage("Dreaming", "2026-03-17 06:00", "2026-03-17 06:10"),
                stage("Core", "2026-03-17 06:20", "2026-03-17 06:10"),
            ],
        )
        result = api.ingest(hae(night))
        # Being awake or in bed is not malformed. An unknown stage and a negative one are
        assert (result["inserted"], result["skipped"]) == (3, 2)
        assert metrics(store)["sleep_hours"] == pytest.approx(6.5)  # 3 + 1.5 + 2
        assert store.day("2026-03-16") is None
        assert api.ingest(hae(night))["inserted"] == 0
        assert metrics(store)["sleep_hours"] == pytest.approx(6.5)

    def test_workout_details_we_cannot_trust_are_left_out(self, api: Api, store: Store) -> None:
        start = "2026-03-17 07:00:00 +0530"
        workouts = [
            {"name": "Outdoor Run", "start": start, "end": "2026-03-17 07:30:00 +0530"},
            {
                "name": "Yoga",
                "start": start,
                "duration": 1200,
                "distance": {"qty": 3, "units": "au"},
            },
            {"name": "Pool Swim", "start": start, "duration": -5},
            {"name": "", "start": start},
            "not a workout",
        ]
        result = api.ingest(hae(workouts=workouts))
        assert balanced(result)
        found = {w.kind.value: (w.duration_min, w.distance_km) for w in store.all(Workout)}
        assert found == {"run": (30, None), "mobility": (20, None)}

    @pytest.mark.parametrize("odd", ["\x00", "\ud800"], ids=["NUL", "lone surrogate"])
    def test_characters_the_database_cannot_store(self, api: Api, store: Store, odd: str) -> None:
        start = "2026-03-17 07:00:00 +0530"
        point = {"date": start, "qty": 500, "source": f"A{odd}pple Watch"}
        workouts = [
            {"name": f"Run{odd}", "start": start, "duration": 1800},
            {"name": odd, "start": start, "duration": 1800},
        ]
        body = json.dumps(hae(hae_metric("step_count", "count", [point]), workouts=workouts))
        headers = {"content-type": "application/json"}
        response = api.http.post("/api/ingest/health-export", content=body, headers=headers)
        result = check_ok(response, 200)["data"]
        assert (result["inserted"], result["skipped"]) == (2, 1)
        assert [workout.name for workout in store.all(Workout)] == ["Run"]
        assert metrics(store)["steps"] == 500

    def test_metrics_we_do_not_use_are_ignored(self, api: Api, store: Store) -> None:
        good = hae_metric("step_count", "count", [{"date": self.MIDNIGHT, "qty": 10}])
        other = hae_metric("vo2_max", "ml/(kg·min)", [{"date": self.MIDNIGHT, "qty": 48}])
        assert api.ingest(hae(good, other))["status"] == "completed"
        assert store.count(HealthRecord) == 1

    @pytest.mark.parametrize(
        "point",
        [
            {"qty": 5},
            {"date": "not a date", "qty": 5},
            {"date": MIDNIGHT},
            {"date": MIDNIGHT, "qty": "five"},
            {"date": MIDNIGHT, "qty": None},
            {"date": MIDNIGHT, "qty": -5},
            {"date": MIDNIGHT, "qty": 1e12},
            "text",
            None,
        ],
    )
    def test_a_malformed_point_is_skipped_not_fatal(
        self, api: Api, store: Store, point: Any
    ) -> None:
        good = {"date": self.MIDNIGHT, "qty": 7000}
        result = api.ingest(hae(hae_metric("step_count", "count", [point, good])))
        assert (result["inserted"], result["skipped"]) == (1, 1)
        assert metrics(store)["steps"] == 7000

    @pytest.mark.parametrize(
        "data",
        [
            {"metrics": "nope"},
            {"metrics": [None, 5, {"name": "step_count"}, {"data": []}]},
            {"metrics": [{"name": "step_count", "units": "count", "data": {"a": 1}}]},
            {"workouts": [None, {}, {"name": "Run", "start": "never"}]},
        ],
    )
    def test_an_odd_shape_does_not_crash(self, api: Api, store: Store, data: Any) -> None:
        response = api.http.post("/api/ingest/health-export", json={"data": data})
        assert response.status_code < 500, response.text
        assert store.count(HealthRecord) == store.count(Workout) == 0


def test_a_crash_leaves_a_failed_batch_and_no_records(
    api: Api, store: Store, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*args: object) -> None:
        raise RuntimeError("disk full at /var/lib/secret")

    monkeypatch.setattr("app.services.ingest.rebuild_days", broken)
    response = api.http.post("/api/ingest/health-export", json=FULL)
    assert response.status_code == 500
    assert "secret" not in response.text
    (batch,) = api.get("/api/ingest/batches")
    assert batch["status"] == "failed"
    assert "secret" not in batch["error"]
    assert store.count(HealthRecord) == 0


def test_batches_are_listed_newest_first(api: Api, store: Store, clock: Clock) -> None:
    for number in range(3):
        api.ingest({"date": "2026-03-17", "steps": number})
        clock.advance(minutes=1)
    batches = api.get("/api/ingest/batches", limit=2)
    ids = sorted((row.id for row in store.all(IngestBatch)), reverse=True)
    assert [batch["id"] for batch in batches] == ids[:2]
    api.error("GET", "/api/ingest/batches?limit=51", 422, "invalid_input")
