"""Takeaways without an LLM.

Each rule looks at one topic and returns how far it is from normal (1.0 is worth mentioning) with
the sentence to show. The two or three that stand out most win.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass

from app.coach.summary import BriefingSummary, LiftFact, MetricFact
from app.enums import MetricName, OverloadStatus, Tone
from app.schemas.insights import Takeaway

MAX_TAKEAWAYS = 3
MIN_DAYS = 3


@dataclass(frozen=True, slots=True)
class Candidate:
    weight: float
    takeaway: Takeaway


Rule = Callable[[BriefingSummary], Candidate | None]


def rule_takeaways(summary: BriefingSummary) -> list[Takeaway]:
    candidates = [found for rule in RULES if (found := rule(summary)) is not None]
    ranked = sorted(candidates, key=lambda c: c.weight, reverse=True)
    return [candidate.takeaway for candidate in ranked[:MAX_TAKEAWAYS]]


def _known(summary: BriefingSummary, name: MetricName) -> MetricFact | None:
    fact = summary.metric(name)
    if fact is None or fact.avg_7d is None or fact.avg_7d_days < MIN_DAYS:
        return None
    return fact


def _say(
    weight: float, title: str, body: str, tone: Tone, metric: MetricName | None = None
) -> Candidate:
    return Candidate(weight, Takeaway(title=title, body=body, metric=metric, tone=tone))


def _sleep(summary: BriefingSummary) -> Candidate | None:
    fact = _known(summary, MetricName.SLEEP_HOURS)
    if fact is None or fact.avg_7d is None or fact.avg_7d_minus_target is None:
        return None
    short = -fact.avg_7d_minus_target
    average = f"You averaged {fact.avg_7d:.1f} h over {fact.avg_7d_days} nights"
    if short >= 0.4:
        return _say(
            short / 0.4,
            f"Sleep is {short:.1f} h short a night",
            f"{average} against a target of {fact.target:g} h. Set lights-out 30 min earlier "
            "tonight and keep your wake time where it is.",
            Tone.ALERT if short >= 1.5 else Tone.CAUTION,
            MetricName.SLEEP_HOURS,
        )
    return _say(
        0.3,
        f"Sleep is holding at {fact.avg_7d:.1f} h",
        f"{average}, close to your {fact.target:g} h target. Keep the same wake time this "
        "weekend so it stays there.",
        Tone.GOOD,
        MetricName.SLEEP_HOURS,
    )


def _hrv(summary: BriefingSummary) -> Candidate | None:
    fact = _known(summary, MetricName.HRV)
    if fact is None or not fact.avg_7d or not fact.delta_7d or fact.tone is Tone.NEUTRAL:
        return None
    change = abs(fact.delta_7d)
    share = change / fact.avg_7d / 0.05
    if fact.delta_7d < 0:
        return _say(
            share,
            f"HRV is down {change:.0f} ms",
            f"It averaged {fact.avg_7d:.0f} ms this week, {change:.0f} ms below the week before. "
            "Hold hard sets at RPE 7 until it turns, and fix sleep before anything else.",
            fact.tone,
            MetricName.HRV,
        )
    return _say(
        share * 0.6,
        f"HRV is up {change:.0f} ms",
        f"It averaged {fact.avg_7d:.0f} ms this week. You are absorbing the training, so take the "
        "next planned weight jump instead of repeating last week.",
        Tone.GOOD,
        MetricName.HRV,
    )


def _resting_heart_rate(summary: BriefingSummary) -> Candidate | None:
    fact = _known(summary, MetricName.RESTING_HEART_RATE)
    if fact is None or fact.avg_7d is None or fact.delta_7d is None or fact.delta_7d < 1:
        return None
    return _say(
        fact.delta_7d / 1.5,
        f"Resting heart rate is up {fact.delta_7d:.0f} bpm",
        f"It averaged {fact.avg_7d:.0f} bpm this week. Short sleep, alcohol, heat or a cold can do "
        "this. If you also feel flat, make the next session an easy walk.",
        fact.tone,
        MetricName.RESTING_HEART_RATE,
    )


def _protein(summary: BriefingSummary) -> Candidate | None:
    fact = _known(summary, MetricName.PROTEIN_G)
    if fact is None or fact.avg_7d is None or not fact.target:
        return None
    ratio, short = fact.avg_7d / fact.target, fact.target - fact.avg_7d
    if ratio >= 0.9:
        return _say(
            0.2,
            f"Protein is covered at {fact.avg_7d:.0f} g",
            f"That is your average over {fact.avg_7d_days} logged days, with a {fact.target:.0f} g "
            "target. Repeat the breakfast that got you there.",
            Tone.GOOD,
            MetricName.PROTEIN_G,
        )
    fix = (
        "200 g of Greek yoghurt at breakfast adds about 20 g"
        if short <= 25
        else "200 g of Greek yoghurt and a scoop of whey add about 45 g"
    )
    return _say(
        (1 - ratio) / 0.1,
        f"Protein is {short:.0f} g short a day",
        f"You averaged {fact.avg_7d:.0f} g against {fact.target:.0f} g over {fact.avg_7d_days} "
        f"logged days. {fix}.",
        Tone.CAUTION,
        MetricName.PROTEIN_G,
    )


def _water(summary: BriefingSummary) -> Candidate | None:
    fact = _known(summary, MetricName.WATER_ML)
    if fact is None or fact.avg_7d is None or not fact.target:
        return None
    ratio = fact.avg_7d / fact.target
    if ratio >= 0.85:
        return None
    return _say(
        (1 - ratio) / 0.15,
        f"Water is {fact.target - fact.avg_7d:,.0f} ml short a day",
        f"You averaged {fact.avg_7d:,.0f} ml against {fact.target:,.0f} ml. Drink 500 ml when you "
        "wake up and 500 ml in the hour before training.",
        Tone.CAUTION,
        MetricName.WATER_ML,
    )


def _energy_balance(summary: BriefingSummary) -> Candidate | None:
    fact = _known(summary, MetricName.ENERGY_BALANCE)
    if fact is None or fact.avg_7d is None:
        return None
    logged = f"on {fact.avg_7d_days} fully logged days"
    if fact.avg_7d <= -600:
        return _say(
            -fact.avg_7d / 600,
            f"You are eating {-fact.avg_7d:,.0f} kcal under what you burn",
            f"That is the daily average {logged}. It will cost you strength if it lasts. Add a "
            "300 kcal meal with rice or oats two hours before your next hard session.",
            Tone.CAUTION,
            MetricName.ENERGY_BALANCE,
        )
    if fact.avg_7d >= 400:
        return _say(
            fact.avg_7d / 400,
            f"You are eating {fact.avg_7d:,.0f} kcal over what you burn",
            f"That is the daily average {logged}. If you are not trying to gain, halve the carbs "
            "at dinner on rest days first.",
            Tone.CAUTION,
            MetricName.ENERGY_BALANCE,
        )
    return None


def _steps(summary: BriefingSummary) -> Candidate | None:
    fact = _known(summary, MetricName.STEPS)
    if fact is None or fact.avg_7d is None or not fact.target:
        return None
    ratio, short = fact.avg_7d / fact.target, fact.target - fact.avg_7d
    if ratio >= 0.85:
        return _say(
            0.25,
            f"Steps are steady at {fact.avg_7d:,.0f}",
            f"Your target is {fact.target:,.0f} a day. Keep the walk that is already in your "
            "routine and leave the target alone.",
            Tone.GOOD,
            MetricName.STEPS,
        )
    minutes = 15 if short <= 1800 else 25
    return _say(
        (1 - ratio) / 0.2,
        f"Steps are {short:,.0f} under target",
        f"You averaged {fact.avg_7d:,.0f} a day against {fact.target:,.0f}. A {minutes} min walk "
        "after lunch closes most of the gap.",
        Tone.CAUTION,
        MetricName.STEPS,
    )


def _training_load(summary: BriefingSummary) -> Candidate | None:
    ratio = summary.training_load_ratio
    if ratio is None:
        return None
    if ratio >= 1.25:
        return _say(
            (ratio - 1) / 0.25,
            f"Training volume is {ratio:.2f}x your normal week",
            "The last 7 days carried more than your 4-week average. Drop the last set of each "
            "accessory lift in your next session and let it settle.",
            Tone.CAUTION,
            MetricName.TRAINING_VOLUME,
        )
    if ratio <= 0.6:
        return _say(
            (1 - ratio) / 0.4,
            f"Training volume is {ratio:.2f}x your normal week",
            "If that was not a planned lighter week, put your next two sessions in the diary now "
            "and restart at last session's weights.",
            Tone.NEUTRAL,
            MetricName.TRAINING_VOLUME,
        )
    return None


def _target_text(lift: LiftFact) -> str:
    return f"{lift.next_weight_kg:g} kg for {lift.next_reps}"


def _lifts(summary: BriefingSummary, status: OverloadStatus) -> list[LiftFact]:
    loaded = [
        lift
        for lift in summary.lifts
        if lift.status is status and lift.e1rm_delta_kg and lift.next_weight_kg
    ]
    return sorted(loaded, key=lambda lift: abs(lift.e1rm_delta_kg or 0), reverse=True)


def _regressed_lift(summary: BriefingSummary) -> Candidate | None:
    lifts = [x for x in _lifts(summary, OverloadStatus.REGRESSED) if (x.e1rm_delta_kg or 0) < 0]
    if not lifts:
        return None
    lift = lifts[0]
    drop = abs(lift.e1rm_delta_kg or 0)
    return _say(
        1.6,
        f"{lift.name.capitalize()} slipped {drop:.1f} kg",
        f"Your estimated max is {lift.e1rm_kg:.1f} kg, down {drop:.1f} kg on the session before. "
        f"Next time do {_target_text(lift)}, and rest 3 min between sets.",
        Tone.CAUTION,
        MetricName.TRAINING_VOLUME,
    )


def _progressed_lift(summary: BriefingSummary) -> Candidate | None:
    lifts = [x for x in _lifts(summary, OverloadStatus.PROGRESSED) if (x.e1rm_delta_kg or 0) > 0]
    if not lifts:
        return None
    lift = lifts[0]
    return _say(
        1.2,
        f"{lift.name.capitalize()} is moving up",
        f"Your estimated max rose {lift.e1rm_delta_kg:.1f} kg to {lift.e1rm_kg:.1f} kg. Next "
        f"session, load {_target_text(lift)}.",
        Tone.GOOD,
        MetricName.TRAINING_VOLUME,
    )


def _weight(summary: BriefingSummary) -> Candidate | None:
    fact = _known(summary, MetricName.WEIGHT_KG)
    if fact is None or fact.tone is not Tone.CAUTION or fact.delta_7d is None:
        return None
    way = "up" if fact.delta_7d > 0 else "down"
    fix = "Trim 200 kcal from snacks" if fact.delta_7d > 0 else "Add 200 kcal at breakfast"
    return _say(
        abs(fact.delta_7d) / 0.3,
        f"Weight is {way} {abs(fact.delta_7d):.1f} kg on the week",
        f"It averages {fact.avg_7d:.1f} kg and your target is {fact.target:g} kg, so this is the "
        f"wrong way. {fix} for the next 7 days, then check again.",
        Tone.CAUTION,
        MetricName.WEIGHT_KG,
    )


def _checkin(summary: BriefingSummary) -> Candidate | None:
    checkin = summary.checkin
    if checkin is None:
        return None
    if checkin.soreness_of_5 >= 4:
        return _say(
            1.4 + (checkin.soreness_of_5 - 4) * 0.4,
            f"Soreness is {checkin.soreness_of_5} of 5",
            "Start with 10 min of easy cycling and two light warm-up sets. Drop any lift that "
            "still hurts after that.",
            Tone.CAUTION,
        )
    if checkin.energy_of_5 <= 2:
        return _say(
            1.3,
            f"Energy is {checkin.energy_of_5} of 5",
            "Eat 40 g of carbs an hour before training and stop after the main lift if the "
            "warm-up does not lift it.",
            Tone.CAUTION,
        )
    return None


def _missing_watch(summary: BriefingSummary) -> Candidate | None:
    counts = [
        fact.avg_7d_days
        for name in (MetricName.SLEEP_HOURS, MetricName.HRV)
        if (fact := summary.metric(name)) is not None
    ]
    days = max(counts, default=0)
    if days >= MIN_DAYS:
        return None
    return _say(
        0.9,
        f"Sleep and HRV on {days} of the last 7 days",
        "Readiness needs last night's sleep or HRV. Import your Apple Health export, or type "
        '"slept 7.5h" to log last night by hand.',
        Tone.NEUTRAL,
        MetricName.SLEEP_HOURS,
    )


def _missing_meals(summary: BriefingSummary) -> Candidate | None:
    fact = summary.metric(MetricName.CALORIES_IN)
    days = fact.avg_7d_days if fact else 0
    if days >= MIN_DAYS:
        return None
    return _say(
        0.8,
        f"Meals logged on {days} of the 7 days before today",
        "Protein and energy balance need at least 3. Log your next meal with one line, such as "
        '"chicken rice bowl 650 cal 45g protein".',
        Tone.NEUTRAL,
        MetricName.CALORIES_IN,
    )


def _missing_lifts(summary: BriefingSummary) -> Candidate | None:
    if summary.lifts:
        return None
    return _say(
        0.7,
        "0 lifts logged in the last 14 days",
        "Progress and next weights start with your first logged session. Type "
        '"bench press 3x10 80kg" after your next set.',
        Tone.NEUTRAL,
        MetricName.TRAINING_VOLUME,
    )


RULES: Iterable[Rule] = (
    _sleep,
    _hrv,
    _resting_heart_rate,
    _protein,
    _water,
    _energy_balance,
    _steps,
    _training_load,
    _regressed_lift,
    _progressed_lift,
    _weight,
    _checkin,
    _missing_watch,
    _missing_meals,
    _missing_lifts,
)
