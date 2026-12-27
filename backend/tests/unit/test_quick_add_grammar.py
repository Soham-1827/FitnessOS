"""Phrases people type, and what each must become. `preview` parses without a database."""

import re
import time
from random import Random
from typing import Any

import pytest

from app.errors import AppError
from app.services.quick_add import preview

LB = 0.45359237
MILE = 1.609344


def parse(text: str) -> dict[str, Any]:
    return preview(text).entry.model_dump()


@pytest.mark.parametrize(
    ("text", "amount_ml"),
    [
        ("drank 500ml water", 500),
        ("500ml water", 500),
        ("water 500ml", 500),
        ("500 ml water", 500),
        ("500 ml of water", 500),
        ("DRANK 500 ML WATER", 500),
        ("  drank   500ml   water  ", 500),
        ("drank water 750ml", 750),
        ("water 0.5l", 500),
        ("water 0.5 L", 500),
        ("1.5l water", 1500),
        ("drank 1 litre of water", 1000),
        ("1.5 liters water", 1500),
        ("2 glasses of water", 500),  # a glass is 250 ml
        ("a glass of water", 250),
        ("1 glass water", 250),
        ("16oz water", 473),  # 16 x 29.5735 = 473.2
        ("water 8 oz", 237),  # 8 x 29.5735 = 236.6
    ],
)
def test_water(text: str, amount_ml: int) -> None:
    entry = parse(text)
    assert entry["kind"] == "water"
    assert entry["amount_ml"] == amount_ml
    assert entry["summary"].strip()


@pytest.mark.parametrize(
    ("text", "description", "calories", "macros"),
    [
        ("ate chicken rice bowl 650 cal 45g protein", "chicken rice bowl", 650, (45, None, None)),
        ("chicken rice bowl 650 kcal", "chicken rice bowl", 650, (None, None, None)),
        ("chicken rice bowl 650kcal 45g protein", "chicken rice bowl", 650, (45, None, None)),
        ("ate chicken rice bowl 45g protein 650 cal", "chicken rice bowl", 650, (45, None, None)),
        ("ate chicken rice bowl 650 cal protein 45g", "chicken rice bowl", 650, (45, None, None)),
        ("ATE Chicken Rice Bowl 650 CAL 45G PROTEIN", "chicken rice bowl", 650, (45, None, None)),
        ("ate chicken rice bowl, 650 cal, 45g protein", "chicken rice bowl", 650, (45, None, None)),
        ("oatmeal 350 calories 12g protein 60g carbs 6g fat", "oatmeal", 350, (12, 60, 6)),
        ("oatmeal 350 cal 6g fat 60g carbs 12g protein", "oatmeal", 350, (12, 60, 6)),
        ("greek yogurt 150 cal 15.5 g protein", "greek yogurt", 150, (15.5, None, None)),
        ("ate 2 eggs 150 cal 12g protein", "2 eggs", 150, (12, None, None)),
        ("black coffee 0 cal", "black coffee", 0, (None, None, None)),
    ],
)
def test_meal(
    text: str,
    description: str,
    calories: int,
    macros: tuple[float | None, float | None, float | None],
) -> None:
    entry = parse(text)
    assert entry["kind"] == "meal"
    assert entry["description"].lower() == description
    assert entry["calories"] == calories
    assert (entry["protein_g"], entry["carbs_g"], entry["fat_g"]) == macros


@pytest.mark.parametrize(
    ("text", "exercise", "reps", "weight_kg", "rpe"),
    [
        ("bench press 3x10 80kg", "bench press", [10, 10, 10], 80, None),
        ("Bench Press 3 x 10 80 kg", "bench press", [10, 10, 10], 80, None),
        ("BENCH PRESS 3X10 80KG", "bench press", [10, 10, 10], 80, None),
        ("bench press 3×10 80kg", "bench press", [10, 10, 10], 80, None),
        ("bench press 3x10 @ 80kg", "bench press", [10, 10, 10], 80, None),
        ("bench press 3x10 at 80kg", "bench press", [10, 10, 10], 80, None),
        ("bench 80kg 3x10", "bench press", [10, 10, 10], 80, None),
        ("squat 5x5 @ 100kg rpe 8", "squat", [5] * 5, 100, 8),
        ("squat 5x5 100kg rpe8.5", "squat", [5] * 5, 100, 8.5),
        ("squat 5x5 102.5kg", "squat", [5] * 5, 102.5, None),
        ("deadlift 140kg x 5", "deadlift", [5], 140, None),
        ("deadlift 140kg x5", "deadlift", [5], 140, None),
        ("bench press 80kg 10,8,6", "bench press", [10, 8, 6], 80, None),
        ("bench press 80kg 10, 8, 6", "bench press", [10, 8, 6], 80, None),
        ("ohp 3x5 95lb", "overhead press", [5, 5, 5], 95 * LB, None),
        ("ohp 3x5 95 lbs", "overhead press", [5, 5, 5], 95 * LB, None),
    ],
)
def test_sets(
    text: str, exercise: str, reps: list[int], weight_kg: float, rpe: float | None
) -> None:
    entry = parse(text)
    assert entry["kind"] == "sets"
    assert entry["exercise"].lower() == exercise
    assert [s["reps"] for s in entry["sets"]] == reps
    weights = [s["weight_kg"] for s in entry["sets"]]
    assert weights == pytest.approx([weight_kg] * len(reps), abs=0.1)
    assert [s["rpe"] for s in entry["sets"]] == [rpe] * len(reps)


@pytest.mark.parametrize("text", ["pull ups 3x8", "pull-ups 3x8", "Pull Ups 3x8", "pullups 3x8"])
def test_bodyweight_sets(text: str) -> None:
    entry = parse(text)
    assert entry["kind"] == "sets"
    assert re.sub(r"[^a-z]", "", entry["exercise"].lower()) in {"pullup", "pullups"}
    assert [(s["reps"], s["weight_kg"]) for s in entry["sets"]] == [(8, 0)] * 3


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("bench 80kg 3x10", "bench press 3x10 80kg"),
        ("ohp 3x5 40kg", "overhead press 3x5 40kg"),
        ("Pull-Ups 3x8", "pull ups 3x8"),
    ],
)
def test_the_same_exercise_gets_the_same_name(first: str, second: str) -> None:
    # Otherwise its progress is split over two histories
    assert parse(first)["exercise"] == parse(second)["exercise"]


@pytest.mark.parametrize(
    ("text", "weight_kg"),
    [
        ("weight 78.4kg", 78.4),
        ("weight 78.4 kg", 78.4),
        ("Weight: 78.4kg", 78.4),
        ("weighed 78.4kg", 78.4),
        ("weight 172lb", 172 * LB),  # 78.02
    ],
)
def test_weight(text: str, weight_kg: float) -> None:
    entry = parse(text)
    assert entry["kind"] == "weight"
    assert entry["weight_kg"] == pytest.approx(weight_kg, abs=0.05)


@pytest.mark.parametrize(
    ("text", "hours"),
    [
        ("slept 7h 30m", 7.5),
        ("slept 7h30m", 7.5),
        ("slept 7.5h", 7.5),
        ("slept 7.5 hours", 7.5),
        ("slept 8 hrs", 8),
        ("sleep 6h 45m", 6.75),
        ("slept 7h 20min", 7.33),
    ],
)
def test_sleep(text: str, hours: float) -> None:
    entry = parse(text)
    assert entry["kind"] == "sleep"
    assert entry["hours"] == pytest.approx(hours, abs=0.01)


@pytest.mark.parametrize(
    ("text", "activity", "km", "minutes"),
    [
        ("ran 5km 27min", "run", 5, 27),
        ("ran 5 km 27 min", "run", 5, 27),
        ("run 5km in 27min", "run", 5, 27),
        ("ran 27min 5km", "run", 5, 27),
        ("ran 5k", "run", 5, None),
        ("ran 3 miles 25min", "run", 3 * MILE, 25),
        ("walked 3km", "walk", 3, None),
        ("cycled 20km 45min", "cycle", 20, 45),
        ("swam 1.5km 30min", "swim", 1.5, 30),
    ],
)
def test_cardio(text: str, activity: str, km: float | None, minutes: float | None) -> None:
    entry = parse(text)
    assert entry["kind"] == "cardio"
    assert entry["activity"] == activity
    assert entry["distance_km"] == (km if km is None else pytest.approx(km, abs=0.01))
    assert entry["duration_min"] == minutes


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("asdf qwerty", id="gibberish"),
        pytest.param("!!!", id="punctuation"),
        pytest.param("12345", id="a bare number"),
        pytest.param("   ", id="blank"),
        pytest.param("chicken rice bowl", id="meal without calories"),
        pytest.param("ate chicken rice bowl 45g protein", id="meal with protein only"),
        pytest.param("water", id="water without an amount"),
        pytest.param("bench press", id="lift without sets"),
        pytest.param("water 0ml", id="no water"),
        pytest.param("drank -500ml water", id="negative water"),
        pytest.param("drank 50l water", id="50 litres of water"),
        pytest.param("ate soup -300 cal", id="negative calories"),
        pytest.param("ate soup 99999 cal", id="99999 calories"),
        pytest.param("bench press 3x0 80kg", id="0 reps"),
        pytest.param("bench press 0x10 80kg", id="0 sets"),
        pytest.param("bench press 3x10 -80kg", id="negative load"),
        pytest.param("bench press 3x10 900kg", id="900 kg on the bar"),
        pytest.param("bench press 500x10 80kg", id="500 sets"),
        pytest.param("squat 5x5 100kg rpe 11", id="rpe 11"),
        pytest.param("weight 900kg", id="900 kg bodyweight"),
        pytest.param("weight 0kg", id="0 kg bodyweight"),
        pytest.param("weight -78kg", id="negative bodyweight"),
        pytest.param("slept 30h", id="30 hours of sleep"),
        pytest.param("slept -7h", id="negative sleep"),
        pytest.param("ran -5km", id="negative distance"),
        pytest.param("ran 0km", id="no distance"),
        pytest.param("water infml", id="infinite water"),
        pytest.param("ran 5km 1min", id="5 km in a minute"),
        pytest.param("ran 5m", id="metres or minutes"),
        pytest.param("ran 5km 6km", id="two distances"),
        pytest.param("ran 5km 30h", id="30 hours of running"),
        pytest.param("ran 5km bananas", id="a run with a stray word"),
        pytest.param("ate soup 300 cal and bread 200 cal", id="two meals"),
        pytest.param("ate soup 300 cal 20g protein 30g protein", id="protein twice"),
        pytest.param("ate soup 300 cal 5000g protein", id="5 kg of protein"),
        pytest.param("ate 650 cal", id="calories of nothing"),
        pytest.param("bench press 3x10 80kg 90kg", id="two loads"),
        pytest.param("bench press 3x10 80kg rpe 7 rpe 9", id="two rpes"),
        pytest.param("3x10 80kg", id="sets of nothing"),
        pytest.param("weight nankg", id="weight that is not a number"),
    ],
)
def test_refused(text: str) -> None:
    with pytest.raises(AppError) as caught:
        preview(text)
    assert caught.value.status == 422
    assert caught.value.message.strip()


@pytest.mark.parametrize("text", ["asdf qwerty", "chicken rice bowl"])
def test_a_miss_explains_with_examples_that_work(text: str) -> None:
    with pytest.raises(AppError) as caught:
        preview(text)
    assert caught.value.code == "not_understood"
    assert caught.value.hints
    for phrase in caught.value.hints:
        assert preview(phrase).entry


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("1" * 300, id="digits"),
        pytest.param("a" * 300, id="letters"),
        pytest.param(" " * 300, id="spaces"),
        pytest.param("a " * 150, id="words"),
        pytest.param("1 " * 150, id="numbers"),
        pytest.param("1x" * 150, id="1x1x1x"),
        pytest.param("bench press 80kg " + "10," * 94, id="rep list with a trailing comma"),
        pytest.param("bench press 80kg " + "10 " * 94, id="rep list with spaces"),
        pytest.param("1.5 " * 75, id="decimals"),
        pytest.param("." * 300, id="dots"),
        pytest.param("0" * 296 + "ml w", id="zeros"),
        pytest.param("ate " + "rice 5 " * 42, id="meal words with numbers"),
        pytest.param("water " * 50, id="water water water"),
        pytest.param("slept 7h " * 33, id="slept slept"),
        pytest.param("ran 5km " * 37, id="ran ran"),
        pytest.param("ate a" + " " * 290 + "b cal", id="a wide gap"),
        pytest.param("9" * 290 + " cal rice", id="huge calories"),
        pytest.param("bench " + "9" * 200 + "x10 80kg", id="huge set count"),
    ],
)
def test_pathological_input_returns_quickly(text: str) -> None:
    assert len(text) <= 300
    elapsed = []
    for _ in range(3):
        started = time.perf_counter()
        try:
            preview(text)
        except AppError as error:
            assert error.status == 422  # noqa: PT017 - accepting or refusing are both fine here
        elapsed.append(time.perf_counter() - started)
    # The best of three, so a busy machine does not fail a parser that is fast
    assert min(elapsed) < 0.1


WORDS = (
    *("water", "ml", "l", "oz", "glass", "glasses", "of", "drank", "ate", "had", "cal", "kcal"),
    *("g", "protein", "carbs", "fat", "bench", "press", "squat", "x", "3x10", "5x5", "@", "kg"),
    *("lb", "rpe", "8", "10,8,6", "weight", "slept", "h", "30m", "7h", "ran", "km", "27min"),
    *("5km", "0", "1", "80", "650", "-5", "1.5", "1e9", ",", ".", ":", "×", "٣", "½"),
    *("\u200b", "🏋", "\t", ""),
)


@pytest.mark.parametrize("seed", range(8))
def test_random_phrases_parse_within_limits_or_are_refused(seed: int) -> None:
    random = Random(seed)
    for _ in range(400):
        text = random.choice(["", " "]).join(random.choices(WORDS, k=random.randint(1, 9)))
        try:
            entry = parse(text)
        except AppError as error:
            assert error.status == 422  # noqa: PT017 - any other exception fails the test
            continue
        assert_storable(text, entry)


def assert_storable(text: str, entry: dict[str, Any]) -> None:
    """The limits the ordinary endpoints enforce hold for quick-add too."""
    match entry["kind"]:
        case "water":
            assert 0 < entry["amount_ml"] <= 5000, text
        case "meal":
            assert 0 <= entry["calories"] <= 10_000, text
            assert 0 < len(entry["description"].strip()) <= 120, text
            for key in ("protein_g", "carbs_g", "fat_g"):
                assert entry[key] is None or 0 <= entry[key] <= 1000, text
        case "sets":
            assert 0 < len(entry["exercise"].strip()) <= 80, text
            assert 0 < len(entry["sets"]) <= 100, text
            for one in entry["sets"]:
                assert 0 < one["reps"] <= 1000, text
                assert 0 <= one["weight_kg"] <= 1000, text
                assert one["rpe"] is None or 1 <= one["rpe"] <= 10, text
        case "weight":
            assert 20 <= entry["weight_kg"] <= 500, text
        case "sleep":
            assert 0 < entry["hours"] <= 24, text
        case "cardio":
            assert entry["distance_km"] or entry["duration_min"], text
            assert 0 < (entry["distance_km"] or 1) <= 1000, text
            assert 0 < (entry["duration_min"] or 1) <= 1440, text
        case other:
            pytest.fail(f"unknown kind {other}")
