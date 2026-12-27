"""The takeaways shown without a model: what each situation must produce."""

import re

import pytest

from app.coach.rules import rule_takeaways
from app.coach.summary import BriefingSummary, CheckinFact
from app.enums import MetricName, OverloadStatus, Tone
from tests.support.briefing import fact, lift, summary

SITUATIONS = [
    pytest.param(
        summary(fact(MetricName.SLEEP_HOURS, 6, 8)), "sleep", "2.0 h", Tone.ALERT, id="short sleep"
    ),
    pytest.param(
        summary(fact(MetricName.HRV, 50, delta=-12, tone=Tone.ALERT)),
        "hrv",
        "12 ms",
        Tone.ALERT,
        id="hrv down",
    ),
    pytest.param(
        summary(fact(MetricName.HRV, 70, delta=12, tone=Tone.GOOD)),
        "hrv",
        "12 ms",
        Tone.GOOD,
        id="hrv up",
    ),
    pytest.param(
        summary(fact(MetricName.RESTING_HEART_RATE, 58, delta=5, tone=Tone.ALERT)),
        "heart rate",
        "5 bpm",
        Tone.ALERT,
        id="resting heart rate up",
    ),
    pytest.param(
        summary(fact(MetricName.PROTEIN_G, 100, 150)), "protein", "50 g", Tone.CAUTION, id="protein"
    ),
    pytest.param(
        summary(fact(MetricName.PROTEIN_G, 130, 150)),
        "protein",
        "20 g",
        Tone.CAUTION,
        id="protein, small gap",
    ),
    pytest.param(
        summary(fact(MetricName.WATER_ML, 1500, 3000)),
        "water",
        "1,500 ml",
        Tone.CAUTION,
        id="water",
    ),
    pytest.param(
        summary(fact(MetricName.ENERGY_BALANCE, -900)),
        "under",
        "900 kcal",
        Tone.CAUTION,
        id="large deficit",
    ),
    pytest.param(
        summary(fact(MetricName.ENERGY_BALANCE, 700)),
        "over",
        "700 kcal",
        Tone.CAUTION,
        id="large surplus",
    ),
    pytest.param(
        summary(fact(MetricName.STEPS, 7500, 9000)), "steps", "1,500", Tone.CAUTION, id="steps"
    ),
    pytest.param(
        summary(fact(MetricName.STEPS, 4000, 9000)),
        "steps",
        "5,000",
        Tone.CAUTION,
        id="far fewer steps",
    ),
    pytest.param(
        summary(training_load_ratio=1.6), "volume", "1.60", Tone.CAUTION, id="volume spike"
    ),
    pytest.param(summary(training_load_ratio=0.3), "volume", "0.30", Tone.NEUTRAL, id="quiet week"),
    pytest.param(
        summary(lifts=[lift("squat", OverloadStatus.REGRESSED, -4)]),
        "squat",
        "4.0 kg",
        Tone.CAUTION,
        id="lift regressed",
    ),
    pytest.param(
        summary(lifts=[lift("squat", OverloadStatus.PROGRESSED, 4)]),
        "squat",
        "82.5 kg",
        Tone.GOOD,
        id="lift progressed",
    ),
    pytest.param(
        summary(fact(MetricName.WEIGHT_KG, 80, 75, delta=0.8, tone=Tone.CAUTION)),
        "weight",
        "0.8 kg",
        Tone.CAUTION,
        id="weight drifting up",
    ),
    pytest.param(
        summary(fact(MetricName.WEIGHT_KG, 70, 75, delta=-0.8, tone=Tone.CAUTION)),
        "weight",
        "0.8 kg",
        Tone.CAUTION,
        id="weight drifting down",
    ),
    pytest.param(
        summary(checkin=CheckinFact(energy_of_5=4, soreness_of_5=5, adherence_of_5=4)),
        "soreness",
        "5 of 5",
        Tone.CAUTION,
        id="sore",
    ),
    pytest.param(
        summary(checkin=CheckinFact(energy_of_5=1, soreness_of_5=1, adherence_of_5=4)),
        "energy",
        "1 of 5",
        Tone.CAUTION,
        id="tired",
    ),
]


@pytest.mark.parametrize(("facts", "topic", "number", "tone"), SITUATIONS)
def test_what_stands_out_comes_first(
    facts: BriefingSummary, topic: str, number: str, tone: Tone
) -> None:
    first = rule_takeaways(facts)[0]
    assert topic in first.title.lower()
    assert number in f"{first.title} {first.body}"
    assert first.tone is tone


@pytest.mark.parametrize(
    "facts",
    [summary(), summary(metrics=[], lifts=[], training_load_ratio=None)],
    ids=["calm", "new"],
)
def test_two_or_three_even_when_nothing_stands_out(facts: BriefingSummary) -> None:
    found = rule_takeaways(facts)
    assert 2 <= len(found) <= 3
    assert len({t.title for t in found}) == len(found)
    assert all(re.search(r"\d", t.title + t.body) for t in found)


def test_at_most_three_and_always_the_same_ones() -> None:
    everything = summary(
        fact(MetricName.SLEEP_HOURS, 5, 8),
        fact(MetricName.WATER_ML, 1000, 3000),
        fact(MetricName.STEPS, 2000, 9000),
        fact(MetricName.PROTEIN_G, 60, 150),
        training_load_ratio=1.8,
    )
    found = rule_takeaways(everything)
    assert len(found) == 3
    assert rule_takeaways(everything) == found


def test_two_days_of_data_make_no_trend() -> None:
    found = rule_takeaways(summary(fact(MetricName.SLEEP_HOURS, 5, 8, days=2)))
    assert not any("short a night" in t.title for t in found)
