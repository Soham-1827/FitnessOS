"""python -m scripts.seed_demo_data"""

import sys
from collections.abc import Callable

import pytest

from app.enums import Source
from app.models import DailyMetrics, WaterLog
from scripts import seed_demo_data
from tests.support.api import Api
from tests.support.clock import Clock
from tests.support.store import Store

Run = Callable[..., int]


@pytest.fixture
def run(store: Store, clock: Clock, monkeypatch: pytest.MonkeyPatch) -> Run:
    def script(*arguments: str) -> int:
        monkeypatch.setattr(sys, "argv", ["seed_demo_data", *arguments])
        monkeypatch.setattr(seed_demo_data, "get_now", clock)
        return seed_demo_data.main()

    return script


def demo_water(store: Store) -> int:
    return store.count(WaterLog, WaterLog.source == Source.DEMO)


def test_seed_then_clear(run: Run, store: Store, capsys: pytest.CaptureFixture[str]) -> None:
    assert run() == 0
    assert demo_water(store) > 0
    assert "water_logs" in capsys.readouterr().out
    assert run("--clear") == 0
    assert demo_water(store) == 0


def test_running_it_twice_replaces(run: Run, store: Store) -> None:
    run()
    first = demo_water(store)
    assert run() == 0
    assert demo_water(store) == first


def test_does_not_mix_with_own_entries_unless_forced(run: Run, store: Store, api: Api) -> None:
    api.post("/api/water", {"amount_ml": 333})
    assert run() != 0
    assert demo_water(store) == 0
    assert run("--force") == 0
    assert demo_water(store) > 0
    assert run("--clear") == 0
    assert [w.amount_ml for w in store.all(WaterLog)] == [333]


def test_length(run: Run, store: Store) -> None:
    run("--days", "60")
    days = [row.date for row in store.all(DailyMetrics, order_by=DailyMetrics.date)]
    assert (days[-1] - days[0]).days == 59


@pytest.mark.parametrize("days", ["0", "-5", "6", "366", "many"])
def test_bad_length(run: Run, store: Store, days: str) -> None:
    with pytest.raises(SystemExit):
        run("--days", days)
    assert demo_water(store) == 0
