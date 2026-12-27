from datetime import timedelta
from typing import Any

import pytest

from app.models import DailyCheckin, MealLog, WaterLog
from tests.support.api import Api
from tests.support.clock import Clock, local
from tests.support.store import Store

CHECKIN = {"energy": 4, "soreness": 2, "adherence": 5}


class TestWater:
    def test_defaults_to_now_and_manual(self, api: Api, store: Store, clock: Clock) -> None:
        saved = api.post("/api/water", {"amount_ml": 250})
        assert saved["amount_ml"] == 250
        assert saved["source"] == "manual"
        (row,) = store.all(WaterLog)
        assert row.id == saved["id"]
        assert row.logged_at == clock.moment

    def test_keeps_an_explicit_time(self, api: Api, store: Store) -> None:
        api.post("/api/water", {"amount_ml": 500, "logged_at": "2026-03-17T20:00:00+05:30"})
        (row,) = store.all(WaterLog)
        assert row.logged_at == local("2026-03-17 20:00")

    def test_delete(self, api: Api, store: Store) -> None:
        first = api.post("/api/water", {"amount_ml": 250})
        second = api.post("/api/water", {"amount_ml": 500})
        assert api.delete(f"/api/water/{first['id']}") == {"deleted": 1}
        assert [row.id for row in store.all(WaterLog)] == [second["id"]]
        api.error("DELETE", f"/api/water/{first['id']}", 404, "not_found")

    @pytest.mark.parametrize(
        "body",
        [
            {},
            {"amount_ml": 0},
            {"amount_ml": -250},
            {"amount_ml": 5001},
            {"amount_ml": "lots"},
            {"amount_ml": 2.5},
            {"amount_ml": None},
            {"amount_ml": 250, "logged_at": "2026-03-18T09:00:00"},  # no offset: ambiguous
            {"amount_ml": 250, "logged_at": "yesterday"},
            {"amount_ml": 250, "amont": 3},
            [],
        ],
    )
    def test_invalid(self, api: Api, store: Store, body: Any) -> None:
        error = api.error("POST", "/api/water", 422, "invalid_input", json=body)
        assert error["hints"]
        assert store.count(WaterLog) == 0

    @pytest.mark.parametrize("amount", [1, 5000])
    def test_limits_are_inclusive(self, api: Api, amount: int) -> None:
        assert api.post("/api/water", {"amount_ml": amount})["amount_ml"] == amount


class TestMeals:
    def test_full(self, api: Api, store: Store, clock: Clock) -> None:
        body = {
            "description": "  Chicken rice bowl ",
            "calories": 650,
            "protein_g": 45,
            "carbs_g": 70.5,
            "fat_g": 18,
        }
        saved = api.post("/api/meals", body)
        assert saved["description"] == "Chicken rice bowl"
        assert (saved["protein_g"], saved["carbs_g"], saved["fat_g"]) == (45, 70.5, 18)
        assert store.all(MealLog)[0].logged_at == clock.moment

    def test_unknown_macros_stay_unknown(self, api: Api) -> None:
        saved = api.post("/api/meals", {"description": "Soup", "calories": 200})
        assert (saved["protein_g"], saved["carbs_g"], saved["fat_g"]) == (None, None, None)

    def test_delete(self, api: Api, store: Store) -> None:
        saved = api.post("/api/meals", {"description": "Soup", "calories": 200})
        assert api.delete(f"/api/meals/{saved['id']}") == {"deleted": 1}
        assert store.count(MealLog) == 0
        api.error("DELETE", f"/api/meals/{saved['id']}", 404, "not_found")

    @pytest.mark.parametrize(
        "change",
        [
            {"description": ""},
            {"description": "   "},
            {"description": "x" * 121},
            {"calories": -1},
            {"calories": 10_001},
            {"calories": None},
            {"protein_g": -1},
            {"fat_g": 1001},
            {"sugar_g": 5},
        ],
    )
    def test_invalid(self, api: Api, store: Store, change: dict[str, Any]) -> None:
        body = {"description": "Soup", "calories": 200, **change}
        api.error("POST", "/api/meals", 422, "invalid_input", json=body)
        assert store.count(MealLog) == 0


class TestCheckin:
    def test_create_then_replace(self, api: Api, store: Store) -> None:
        first = api.put("/api/checkins/2026-03-18", {**CHECKIN, "notes": "slept badly"})
        assert first == {"date": "2026-03-18", **CHECKIN, "notes": "slept badly"}
        second = api.put("/api/checkins/2026-03-18", {**CHECKIN, "energy": 1})
        assert second["energy"] == 1
        assert second["notes"] is None  # replaced, not merged
        assert store.count(DailyCheckin) == 1

    def test_a_past_day_can_be_filled_in(self, api: Api) -> None:
        assert api.put("/api/checkins/2026-03-10", CHECKIN)["date"] == "2026-03-10"

    def test_a_future_day_is_refused(self, api: Api, store: Store) -> None:
        api.error("PUT", "/api/checkins/2026-03-19", 422, json=CHECKIN)
        assert store.count(DailyCheckin) == 0

    def test_today_is_the_local_day_not_the_utc_day(self, api: Api, clock: Clock) -> None:
        # 01:00 on the 19th in Kolkata is still 19:30 on the 18th in UTC
        clock.advance(hours=16)
        assert api.put("/api/checkins/2026-03-19", CHECKIN)["date"] == "2026-03-19"
        api.error("PUT", "/api/checkins/2026-03-20", 422, json=CHECKIN)

    @pytest.mark.parametrize("key", ["energy", "soreness", "adherence"])
    @pytest.mark.parametrize("value", [0, 6, None, "high"])
    def test_answers_are_1_to_5(self, api: Api, key: str, value: object) -> None:
        api.error("PUT", "/api/checkins/2026-03-18", 422, json={**CHECKIN, key: value})

    @pytest.mark.parametrize("day", ["2026-02-30", "today", "18-03-2026"])
    def test_bad_dates(self, api: Api, day: str) -> None:
        api.error("PUT", f"/api/checkins/{day}", 422, "invalid_input", json=CHECKIN)


def test_a_write_is_committed_when_its_response_arrives(api: Api, store: Store) -> None:
    # The store uses its own connection, so it only ever sees committed rows
    for expected in range(1, 11):
        api.post("/api/water", {"amount_ml": 250})
        assert store.count(WaterLog) == expected


def test_logs_from_different_offsets_are_the_same_moment(api: Api, store: Store) -> None:
    api.post("/api/water", {"amount_ml": 1, "logged_at": "2026-03-18T09:00:00+05:30"})
    api.post("/api/water", {"amount_ml": 2, "logged_at": "2026-03-18T03:30:00Z"})
    first, second = store.all(WaterLog, order_by=WaterLog.amount_ml)
    assert second.logged_at - first.logged_at == timedelta(0)
