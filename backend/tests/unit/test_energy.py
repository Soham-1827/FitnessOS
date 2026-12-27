from datetime import date

import pytest

from app.analytics.energy import energy_balance

MON, TUE, WED, THU = (date(2026, 3, d) for d in (16, 17, 18, 19))


def test_balance_is_intake_minus_resting_and_active() -> None:
    # 2200 - (1750 + 600) = -150, a deficit. 2800 - (1750 + 300) = +750, a surplus
    result = energy_balance({MON: 2200, TUE: 2800}, {MON: 600, TUE: 300}, 1750)
    assert result == {MON: pytest.approx(-150), TUE: pytest.approx(750)}


def test_only_days_with_both_meals_and_activity() -> None:
    # Tuesday has no meals logged and Wednesday no activity: both unknown, not a big deficit
    result = energy_balance({MON: 2000, WED: 2000}, {MON: 250, TUE: 500}, 1750)
    assert result == {MON: pytest.approx(0)}


def test_a_recorded_zero_counts() -> None:
    # 0 - (1750 + 100) = -1850 and 2000 - (1750 + 0) = 250
    result = energy_balance({MON: 0, TUE: 2000}, {MON: 100, TUE: 0}, 1750)
    assert result == {MON: pytest.approx(-1850), TUE: pytest.approx(250)}


@pytest.mark.parametrize(("intake", "active"), [({}, {}), ({MON: 2000}, {}), ({}, {MON: 500})])
def test_nothing_in_common(intake: dict[date, float], active: dict[date, float]) -> None:
    assert energy_balance(intake, active, 1750) == {}


def test_inputs_are_not_modified() -> None:
    intake, active = {MON: 2000.0, THU: 1.0}, {MON: 250.0}
    energy_balance(intake, active, 1750)
    assert intake == {MON: 2000.0, THU: 1.0}
    assert active == {MON: 250.0}
