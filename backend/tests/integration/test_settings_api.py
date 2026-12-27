from typing import Any

import pytest

from app.config import AppConfig
from app.models import UserSettings
from tests.support.api import Api
from tests.support.store import Store

DEFAULTS = {
    "timezone": "Asia/Kolkata",  # APP_TIMEZONE in conftest
    "calorie_target": 2400,
    "protein_target_g": 150,
    "carbs_target_g": 260,
    "fat_target_g": 75,
    "water_target_ml": 3000,
    "steps_target": 9000,
    "sleep_target_hours": 8.0,
    "weekly_sessions_target": 4,
    "resting_calories": 1750,
    "target_weight_kg": None,
}


def test_defaults_on_first_use(api: Api, store: Store) -> None:
    assert api.get("/api/settings") == DEFAULTS
    assert api.get("/api/settings") == DEFAULTS
    assert store.count(UserSettings) == 1


def test_update(api: Api, store: Store) -> None:
    wanted = {**DEFAULTS, "calorie_target": 2800, "target_weight_kg": 74.5, "timezone": "UTC"}
    assert api.put("/api/settings", wanted) == wanted
    assert api.get("/api/settings") == wanted
    assert store.count(UserSettings) == 1


def test_update_works_before_the_first_read(api: Api) -> None:
    api.put("/api/settings", {**DEFAULTS, "steps_target": 12_000})
    assert api.get("/api/settings")["steps_target"] == 12_000


@pytest.mark.parametrize(
    "change",
    [
        {"timezone": "Mars/Olympus"},
        {"timezone": "../../etc/passwd"},
        {"timezone": ""},
        {"calorie_target": 799},
        {"calorie_target": 10_001},
        {"water_target_ml": 0},
        {"steps_target": -1},
        {"sleep_target_hours": 13},
        {"weekly_sessions_target": 15},
        {"target_weight_kg": 5},
        {"favourite_colour": "red"},
    ],
)
def test_invalid(api: Api, change: dict[str, Any]) -> None:
    api.error("PUT", "/api/settings", 422, "invalid_input", json={**DEFAULTS, **change})
    assert api.get("/api/settings") == DEFAULTS


def test_every_target_is_required(api: Api) -> None:
    api.error("PUT", "/api/settings", 422, "invalid_input", json={"calorie_target": 2500})


def test_targets_reach_the_today_view(api: Api) -> None:
    api.put("/api/settings", {**DEFAULTS, "calorie_target": 3000, "water_target_ml": 2000})
    today = api.today()
    assert today["nutrition"]["calories"]["base_target"] == 3000
    assert today["water"]["progress"]["base_target"] == 2000


def test_a_mistyped_app_timezone_does_not_stop_the_app(
    api: Api, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = AppConfig(app_timezone="Asia/Colcutta")
    monkeypatch.setattr("app.services.settings.get_config", lambda: config)
    assert api.get("/api/settings")["timezone"] == "UTC"
