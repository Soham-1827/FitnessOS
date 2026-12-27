from dataclasses import replace

import pytest

from app.analytics.readiness import (
    ComponentScore,
    ReadinessInput,
    ReadinessResult,
    band_for,
    score_readiness,
)
from app.enums import Band

NOTHING = ReadinessInput(
    sleep_hours=None,
    sleep_target_hours=8,
    hrv=None,
    hrv_baseline=None,
    resting_heart_rate=None,
    rhr_baseline=None,
    load_ratio=None,
)
KEYS = {"sleep", "hrv", "rhr", "load", "checkin"}


def component(result: ReadinessResult, key: str) -> ComponentScore:
    return next(c for c in result.components if c.key == key)


def score_of(key: str, **values: float | None) -> int | None:
    return component(score_readiness(replace(NOTHING, **values)), key).score


@pytest.mark.parametrize(
    ("hours", "score"),
    [
        pytest.param(8.0, 100, id="100% of target"),
        pytest.param(9.5, 100, id="more than target is still 100"),
        pytest.param(4.8, 0, id="60% of target"),
        pytest.param(3.0, 0, id="below 60% is still 0"),
        pytest.param(6.4, 50, id="80% is halfway between 60 and 100"),
        pytest.param(7.2, 75, id="90% is three quarters"),
    ],
)
def test_sleep_component(hours: float, score: int) -> None:
    assert score_of("sleep", sleep_hours=hours) == score


def test_sleep_is_measured_against_the_target() -> None:
    # 7.2 h of a 9 h target is 80%
    assert score_of("sleep", sleep_hours=7.2, sleep_target_hours=9) == 50


@pytest.mark.parametrize(
    ("hrv", "score"),
    [
        pytest.param(63, 100, id="105% of baseline"),
        pytest.param(80, 100, id="above 105%"),
        pytest.param(45, 0, id="75% of baseline"),
        pytest.param(30, 0, id="below 75%"),
        pytest.param(54, 50, id="90% is halfway between 75 and 105"),
        pytest.param(49.5, 25, id="82.5% is a quarter"),
    ],
)
def test_hrv_component(hrv: float, score: int) -> None:
    assert score_of("hrv", hrv=hrv, hrv_baseline=60) == score


@pytest.mark.parametrize(
    ("rhr", "score"),
    [
        pytest.param(49, 100, id="98% of baseline"),
        pytest.param(45, 100, id="below 98%"),
        pytest.param(56, 0, id="112% of baseline"),
        pytest.param(60, 0, id="above 112%"),
        pytest.param(52.5, 50, id="105% is halfway between 98 and 112"),
    ],
)
def test_rhr_component_is_better_when_lower(rhr: float, score: int) -> None:
    assert score_of("rhr", resting_heart_rate=rhr, rhr_baseline=50) == score


@pytest.mark.parametrize(
    ("ratio", "score"),
    [(1.0, 100), (0.0, 100), (1.8, 0), (2.5, 0), (1.4, 50), (1.2, 75)],
)
def test_load_component(ratio: float, score: int) -> None:
    assert score_of("load", load_ratio=ratio) == score


@pytest.mark.parametrize(
    ("energy", "soreness", "score"),
    [
        pytest.param(5, 1, 100, id="best answers"),
        pytest.param(1, 5, 0, id="worst answers"),
        pytest.param(3, 3, 50, id="middle"),
        pytest.param(4, 2, 75, id="good"),
        pytest.param(5, 5, 50, id="energetic but very sore"),
        pytest.param(1, 1, 50, id="tired but not sore"),
    ],
)
def test_checkin_component(energy: int, soreness: int, score: int) -> None:
    assert score_of("checkin", energy=energy, soreness=soreness) == score


FULL = ReadinessInput(
    sleep_hours=6.4,  # 50
    sleep_target_hours=8,
    hrv=63,  # 100
    hrv_baseline=60,
    resting_heart_rate=56,  # 0
    rhr_baseline=50,
    load_ratio=1.0,  # 100
    energy=4,  # 75
    soreness=2,
)


def test_all_components_together() -> None:
    # 0.35x50 + 0.30x100 + 0.15x0 + 0.10x100 + 0.10x75 = 17.5 + 30 + 0 + 10 + 7.5 = 65
    result = score_readiness(FULL)
    assert result.score == 65
    assert result.band is Band.MODERATE
    assert {c.key: c.score for c in result.components} == {
        "sleep": 50,
        "hrv": 100,
        "rhr": 0,
        "load": 100,
        "checkin": 75,
    }


@pytest.mark.parametrize(
    ("missing", "score", "band"),
    [
        # 65 - 7.5 = 57.5 over 0.90 -> 63.9
        pytest.param({"energy": None, "soreness": None}, 64, Band.MODERATE, id="no check-in"),
        # 65 - 10 = 55 over 0.90 -> 61.1
        pytest.param({"load_ratio": None}, 61, Band.MODERATE, id="no load"),
        # 65 - 0 = 65 over 0.85 -> 76.5
        pytest.param({"resting_heart_rate": None}, 76, Band.READY, id="no resting heart rate"),
        # 65 - 30 = 35 over 0.70 -> 50
        pytest.param({"hrv": None}, 50, Band.MODERATE, id="no hrv"),
        # 65 - 17.5 = 47.5 over 0.65 -> 73.1
        pytest.param({"sleep_hours": None}, 73, Band.READY, id="no sleep"),
        # 17.5 over 0.35 -> 50
        pytest.param(
            {
                "hrv": None,
                "resting_heart_rate": None,
                "load_ratio": None,
                "energy": None,
                "soreness": None,
            },
            50,
            Band.MODERATE,
            id="sleep only",
        ),
    ],
)
def test_missing_components_are_left_out_not_scored_zero(
    missing: dict[str, None], score: int, band: Band
) -> None:
    result = score_readiness(replace(FULL, **missing))
    assert result.score == score
    assert result.band is band


def test_no_score_without_sleep_or_hrv() -> None:
    result = score_readiness(replace(FULL, sleep_hours=None, hrv=None))
    assert result.score is None
    assert result.band is None
    # The parts that are known are still shown
    assert component(result, "rhr").score == 0
    assert component(result, "load").score == 100
    assert component(result, "checkin").score == 75


def test_hrv_without_a_baseline_is_not_scored() -> None:
    result = score_readiness(replace(NOTHING, hrv=60))
    assert component(result, "hrv").score is None
    assert result.score is None
    assert result.band is None


def test_resting_heart_rate_without_a_baseline_is_not_scored() -> None:
    result = score_readiness(replace(FULL, rhr_baseline=None))
    assert component(result, "rhr").score is None
    assert result.score == 76  # as if it were missing: 65 / 0.85 = 76.5


@pytest.mark.parametrize("field", ["hrv_baseline", "rhr_baseline"])
def test_a_zero_baseline_does_not_crash(field: str) -> None:
    assert score_readiness(replace(FULL, **{field: 0})).score is not None


@pytest.mark.parametrize("data", [NOTHING, FULL, replace(NOTHING, sleep_hours=8)])
def test_always_lists_all_five_components(data: ReadinessInput) -> None:
    result = score_readiness(data)
    assert len(result.components) == 5
    assert {c.key for c in result.components} == KEYS
    assert all(c.label.strip() and c.detail.strip() for c in result.components)


def test_component_weights() -> None:
    weights = {c.key: c.weight for c in score_readiness(FULL).components}
    assert weights == pytest.approx(
        {"sleep": 0.35, "hrv": 0.30, "rhr": 0.15, "load": 0.10, "checkin": 0.10}
    )


@pytest.mark.parametrize(
    ("score", "band"),
    [
        (0, Band.RECOVER),
        (44, Band.RECOVER),
        (45, Band.MODERATE),
        (69, Band.MODERATE),
        (70, Band.READY),
        (100, Band.READY),
    ],
)
def test_band_edges(score: int, band: Band) -> None:
    assert band_for(score) is band


@pytest.mark.parametrize("tenths", range(40, 90))
def test_score_and_band_always_agree(tenths: int) -> None:
    # Sweeps sleep from 4.0 to 8.9 h, so the score crosses both band edges
    data = replace(NOTHING, sleep_hours=tenths / 10)
    result = score_readiness(data)
    assert result.score is not None
    assert 0 <= result.score <= 100
    assert result.band is band_for(result.score)
