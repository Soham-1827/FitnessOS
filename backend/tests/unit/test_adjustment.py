"""The adjustment engine, checked rule by rule and then against a second reading of the spec."""

from itertools import permutations, product

import pytest

from app.analytics.adjustment import (
    AdjustmentResult,
    Planned,
    Targets,
    UpcomingEvent,
    decide_adjustment,
)
from app.enums import Action, Band, EventKind, Focus, Intensity, Level

HEAVY = Planned("Legs", Focus.LEGS, Intensity.HEAVY)
MODERATE = Planned("Upper", Focus.UPPER, Intensity.MODERATE)
EASY = Planned("Easy run", Focus.CARDIO, Intensity.EASY)
REST = Planned("Rest day", Focus.REST, Intensity.REST)

TARGETS = Targets(calories=2400, carbs_g=260, water_ml=3000)


def event(kind: EventKind, hours: float = 10, is_today: bool = True) -> UpcomingEvent:
    return UpcomingEvent(kind.value.title(), kind, hours, Level.MEDIUM, is_today)


RACE = event(EventKind.RACE)
TRIP = event(EventKind.TRIP)
FLIGHT = event(EventKind.FLIGHT)
DINNER = event(EventKind.LATE_DINNER)
BUSY = event(EventKind.BUSY_DAY)
EXAM = event(EventKind.EXAM)
OTHER = event(EventKind.OTHER)


def decide(band: Band | None, planned: Planned | None, *events: UpcomingEvent) -> AdjustmentResult:
    return decide_adjustment(band, planned, events, TARGETS)


def everything_said(result: AdjustmentResult) -> str:
    steps = result.session.steps if result.session else ()
    return " ".join([result.headline, result.rationale, *steps])


def assert_concrete(result: AdjustmentResult) -> None:
    """Every answer is something to do today, or an explicit rest."""
    assert result.headline.strip()
    assert result.rationale.strip()
    if result.action is Action.REST:
        return
    assert result.session is not None
    assert result.session.name.strip()
    # A kept session is the planned one, so its name is enough; a changed one must say what to do
    assert result.session.steps or result.action is Action.KEEP
    assert all(step.strip() for step in result.session.steps)


def assert_kept(result: AdjustmentResult, planned: Planned) -> None:
    assert result.action is Action.KEEP
    assert result.session is not None
    assert (result.session.name, result.session.focus, result.session.intensity) == (
        planned.name,
        planned.focus,
        planned.intensity,
    )


def assert_carbs_and_water_raised(result: AdjustmentResult) -> None:
    changes = {c.key: c for c in result.changes}
    assert set(changes) == {"carbs_g", "water_ml"}
    assert changes["carbs_g"].base == 260
    assert changes["carbs_g"].adjusted > 260
    assert changes["water_ml"].base == 3000
    assert changes["water_ml"].adjusted > 3000


class TestRace:
    @pytest.mark.parametrize("planned", [HEAVY, MODERATE, EASY, None])
    def test_swaps_for_20_easy_minutes(self, planned: Planned | None) -> None:
        result = decide(Band.READY, planned, RACE)
        assert (result.rule, result.action) == ("race", Action.SWAP)
        assert result.session is not None
        assert result.session.duration_min == 20
        assert result.session.intensity is Intensity.EASY
        assert_carbs_and_water_raised(result)

    def test_a_planned_rest_day_stays_rest(self) -> None:
        result = decide(Band.READY, REST, RACE)
        assert (result.rule, result.action) == ("race", Action.KEEP)
        assert result.session is not None
        assert result.session.intensity is Intensity.REST
        assert_carbs_and_water_raised(result)

    @pytest.mark.parametrize(
        ("hours", "rule"),
        [(-30, "race"), (0, "race"), (24.01, "race"), (48, "race"), (48.01, "keep")],
    )
    def test_window(self, hours: float, rule: str) -> None:
        # Negative hours: the race is being run right now
        assert decide(Band.READY, HEAVY, event(EventKind.RACE, hours, False)).rule == rule


class TestRecover:
    @pytest.mark.parametrize("planned", [HEAVY, MODERATE])
    def test_hard_sessions_become_20_minutes_of_mobility(self, planned: Planned) -> None:
        result = decide(Band.RECOVER, planned)
        assert (result.rule, result.action) == ("recover", Action.SWAP)
        assert result.session is not None
        assert result.session.focus is Focus.MOBILITY
        assert result.session.duration_min == 20

    def test_easy_becomes_rest(self) -> None:
        result = decide(Band.RECOVER, EASY)
        assert (result.rule, result.action) == ("recover", Action.REST)

    def test_a_rest_day_stays_a_rest_day(self) -> None:
        result = decide(Band.RECOVER, REST)
        assert result.action in {Action.KEEP, Action.REST}
        assert result.session is None or result.session.intensity is Intensity.REST


class TestTravel:
    @pytest.mark.parametrize("trigger", [FLIGHT, TRIP])
    def test_heavy_becomes_mobility_with_half_a_litre_more_water(
        self, trigger: UpcomingEvent
    ) -> None:
        result = decide(Band.READY, HEAVY, trigger)
        assert (result.rule, result.action) == ("travel", Action.SWAP)
        assert result.session is not None
        assert result.session.focus is Focus.MOBILITY
        assert result.session.duration_min == 20
        assert [(c.key, c.base, c.adjusted) for c in result.changes] == [("water_ml", 3000, 3500)]

    @pytest.mark.parametrize("kind", [EventKind.FLIGHT, EventKind.TRIP])
    @pytest.mark.parametrize(
        ("hours", "is_today", "rule"),
        [
            pytest.param(0, True, "travel", id="now"),
            pytest.param(24, False, "travel", id="24.0 h"),
            pytest.param(24.01, False, "keep", id="24.01 h"),
            pytest.param(47, False, "keep", id="47 h"),
            pytest.param(-3, True, "travel", id="left this morning"),
            pytest.param(-3, False, "keep", id="left just before midnight"),
            pytest.param(-50, False, "keep", id="third day away"),
        ],
    )
    def test_window(self, kind: EventKind, hours: float, is_today: bool, rule: str) -> None:
        assert decide(Band.READY, HEAVY, event(kind, hours, is_today)).rule == rule

    @pytest.mark.parametrize("planned", [MODERATE, EASY, REST])
    def test_other_sessions_are_kept(self, planned: Planned) -> None:
        assert decide(Band.READY, planned, FLIGHT).rule == "keep"


class TestBusyDay:
    @pytest.mark.parametrize("trigger", [EXAM, BUSY])
    def test_heavy_is_cut_to_the_main_lift(self, trigger: UpcomingEvent) -> None:
        result = decide(Band.READY, HEAVY, trigger)
        assert (result.rule, result.action) == ("busy", Action.REDUCE)
        assert result.session is not None
        assert result.session.focus is HEAVY.focus
        assert "60%" in everything_said(result)

    @pytest.mark.parametrize("kind", [EventKind.EXAM, EventKind.BUSY_DAY])
    @pytest.mark.parametrize(
        ("hours", "rule"), [(-30, "busy"), (-1, "busy"), (24, "busy"), (24.01, "keep")]
    )
    def test_window(self, kind: EventKind, hours: float, rule: str) -> None:
        assert decide(Band.READY, HEAVY, event(kind, hours, False)).rule == rule

    @pytest.mark.parametrize("planned", [MODERATE, EASY, REST])
    def test_other_sessions_are_kept(self, planned: Planned) -> None:
        assert decide(Band.READY, planned, EXAM).rule == "keep"


class TestModerateReadiness:
    def test_heavy_keeps_the_lifts_with_fewer_sets_at_rpe_7(self) -> None:
        result = decide(Band.MODERATE, HEAVY)
        assert (result.rule, result.action) == ("moderate", Action.REDUCE)
        assert result.session is not None
        assert result.session.focus is HEAVY.focus
        said = everything_said(result).lower()
        assert "third" in said
        assert "rpe 7" in said

    @pytest.mark.parametrize("planned", [MODERATE, EASY, REST])
    def test_lighter_sessions_are_kept(self, planned: Planned) -> None:
        assert decide(Band.MODERATE, planned).rule == "keep"


class TestLateDinner:
    def test_keeps_the_session_and_saves_calories_for_the_evening(self) -> None:
        result = decide(Band.READY, HEAVY, DINNER)
        assert result.rule == "late_dinner"
        assert_kept(result, HEAVY)
        said = everything_said(result).replace(",", "")
        assert "30%" in said or "720" in said  # 30% of 2400

    @pytest.mark.parametrize(
        ("hours", "is_today", "rule"), [(9, False, "keep"), (12, True, "late_dinner")]
    )
    def test_only_when_it_is_today(self, hours: float, is_today: bool, rule: str) -> None:
        # Nine hours away can already be tomorrow, and a dinner tonight can be 12 hours away
        dinner = event(EventKind.LATE_DINNER, hours, is_today)
        assert decide(Band.READY, HEAVY, dinner).rule == rule


class TestKeep:
    @pytest.mark.parametrize("planned", [HEAVY, MODERATE, EASY])
    def test_ready_with_a_clear_calendar(self, planned: Planned) -> None:
        result = decide(Band.READY, planned)
        assert result.rule == "keep"
        assert_kept(result, planned)
        assert result.changes == ()

    def test_unknown_readiness_does_not_change_the_plan(self) -> None:
        result = decide(None, HEAVY)
        assert result.rule == "keep"
        assert_kept(result, HEAVY)

    def test_events_still_count_when_readiness_is_unknown(self) -> None:
        assert decide(None, HEAVY, FLIGHT).rule == "travel"

    def test_other_events_change_nothing(self) -> None:
        assert decide(Band.READY, HEAVY, OTHER).rule == "keep"

    def test_no_plan_offers_an_optional_easy_session(self) -> None:
        result = decide(Band.READY, None)
        assert (result.rule, result.action) == ("keep", Action.KEEP)
        assert result.session is not None
        assert result.session.intensity is Intensity.EASY
        assert result.changes == ()


@pytest.mark.parametrize(
    ("band", "planned", "events", "rule"),
    [
        (Band.RECOVER, HEAVY, [RACE, FLIGHT, EXAM, DINNER], "race"),
        (Band.RECOVER, HEAVY, [FLIGHT, EXAM, DINNER], "recover"),
        (Band.MODERATE, HEAVY, [FLIGHT, EXAM, DINNER], "travel"),
        (Band.MODERATE, HEAVY, [EXAM, DINNER], "busy"),
        (Band.MODERATE, HEAVY, [DINNER], "moderate"),
        (Band.MODERATE, MODERATE, [FLIGHT, EXAM, DINNER], "late_dinner"),
        (Band.RECOVER, EASY, [DINNER, FLIGHT], "recover"),
    ],
)
def test_first_matching_rule_wins_whatever_the_event_order(
    band: Band, planned: Planned, events: list[UpcomingEvent], rule: str
) -> None:
    assert {decide(band, planned, *order).rule for order in permutations(events)} == {rule}


def expected_rule(band: Band | None, planned: Planned | None, events: list[UpcomingEvent]) -> str:
    """The seven rules, read from the design doc a second time and written down naively."""
    intensity = planned.intensity if planned else None
    heavy = intensity is Intensity.HEAVY
    if any(e.kind is EventKind.RACE and e.hours_until <= 48 for e in events):
        return "race"
    if band is Band.RECOVER and intensity not in (None, Intensity.REST):
        return "recover"
    for e in events:
        leaving = e.hours_until <= 24 and (e.is_today or e.hours_until >= 0)
        if heavy and leaving and e.kind in (EventKind.FLIGHT, EventKind.TRIP):
            return "travel"
    for e in events:
        if heavy and e.hours_until <= 24 and e.kind in (EventKind.EXAM, EventKind.BUSY_DAY):
            return "busy"
    if heavy and band is Band.MODERATE:
        return "moderate"
    if any(e.kind is EventKind.LATE_DINNER and e.is_today for e in events):
        return "late_dinner"
    return "keep"


BANDS = [None, *Band]
SESSIONS = [None, HEAVY, MODERATE, EASY, REST]


@pytest.mark.parametrize("band", BANDS)
@pytest.mark.parametrize("planned", SESSIONS)
def test_every_combination(band: Band | None, planned: Planned | None) -> None:
    moments = [(-60.0, False), (-2.0, True), (1.0, True), (30.0, False), (60.0, False)]
    singles = [event(kind, *moment) for kind, moment in product(EventKind, moments)]
    for pair in [[], *([e] for e in singles), *(list(p) for p in product(singles, repeat=2))]:
        result = decide_adjustment(band, planned, pair, TARGETS)
        rules = {expected_rule(band, planned, pair)}
        # Nothing is left to change on a rest day or an empty plan, so the label may be either
        if band is Band.RECOVER and planned in (None, REST) and rules != {"race"}:
            rules.add("recover")
        # The spec does not say whether a dinner that has already begun still counts
        if rules >= {"late_dinner"} and all(
            e.hours_until < 0 for e in pair if e.kind is EventKind.LATE_DINNER and e.is_today
        ):
            rules.add("keep")
        assert result.rule in rules, pair
        assert_concrete(result)


def test_target_changes_start_from_the_real_base() -> None:
    base = {"calories": 2400, "carbs_g": 260, "water_ml": 3000}
    for band, planned, kind in product(BANDS, SESSIONS, EventKind):
        changes = decide(band, planned, event(kind)).changes
        assert len({c.key for c in changes}) == len(changes)
        for change in changes:
            assert change.base == base[change.key]
            assert change.adjusted != change.base
            assert change.label.strip()
            assert change.unit.strip()


def test_same_input_same_answer() -> None:
    assert decide(Band.MODERATE, HEAVY, EXAM) == decide(Band.MODERATE, HEAVY, EXAM)
