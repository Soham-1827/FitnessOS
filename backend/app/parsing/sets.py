"""Strength sets: exercise, sets and reps, load and RPE in any order."""

from dataclasses import dataclass

from app.parsing.common import MASS_UNIT, NUMBER, compiled, not_understood, plain, to_kg
from app.parsing.exercises import ALIASES, normalise_exercise
from app.schemas.logs import ParsedSet, SetsEntry

CUT = " | "  # marks where a recognised piece was taken out

RPE = compiled(r"(?:@ ?)?\brpe ?[:@]? ?(\d{1,2}(?:\.\d{1,2})?)(?![\w.])")
LOAD = compiled(rf"(?:@|\bat\b|\bwith\b|\+)? ?{NUMBER} ?{MASS_UNIT}")
BODYWEIGHT = compiled(r"(?:@|\bat\b|\bwith\b)? ?\b(?:body ?weight|bw)\b")
AT_NUMBER = compiled(r"@ ?(\d{1,2}(?:\.\d)?)(?![\w.])")

SETS_BY_REPS = compiled(
    r"(?<![\w.,\-])(\d{1,4}) ?(?:x|sets? ?(?:of|x|,)?) ?(\d{1,4})(?: ?reps?)?(?![\w.\-])"
)
REP_LIST = compiled(r"(?<![\w.,\-/])(\d{1,4}(?: ?[,/] ?\d{1,4}){1,30})(?: ?reps?)?(?![\w.,/\-])")
ONE_SET = compiled(r"(?<![\w.,\-])(?:x ?(\d{1,4})(?: ?reps?)?|(\d{1,4}) ?reps?)(?![\w.\-])")

LEAD = compiled(r"^(?:i )?(?:did|do|done)\b ?")
CONNECTORS = compiled(r"^(?:of|with|at|for|x)\b ?| ?\b(?:of|with|at|for|x)$")
NAME_PUNCTUATION = " -'’().&"

MAX_SETS, MAX_REPS, MAX_LOAD_KG, MAX_NAME = 20, 200, 600, 60

# Without a load these are far more likely a forgotten number than a bodyweight set.
NEEDS_LOAD = {"press", "deadlift", "curl", "pulldown", "pushdown", "row"}
BODYWEIGHT_VARIANTS = {"inverted row", "nordic curl"}


@dataclass(frozen=True, slots=True)
class Taken:
    """What a piece of the text said, and the text without it."""

    value: float | None
    rest: str


def parse_sets(text: str) -> SetsEntry | None:
    rpe = _take_rpe(text)
    load = _take_load(rpe.rest)
    bodyweight = BODYWEIGHT.search(load.rest) is not None
    reps, rest = _take_reps(BODYWEIGHT.sub(CUT, load.rest))
    if reps is None:
        if load.value is not None or rpe.value is not None:
            raise not_understood("How many sets and reps? For example 3x10.", "sets")
        return None
    if rpe.value is None and load.value is not None:
        rpe = _take_at_number(rest)
        rest = rpe.rest
    name = _name(rest)
    _check(reps, load.value, rpe.value)
    if load.value is None and not bodyweight and _needs_load(name):
        raise not_understood(f"How much weight for {name}? For example 40kg.", "sets")
    weight = load.value or 0.0
    return SetsEntry(
        summary=_summary(name, reps, weight, rpe.value),
        exercise=name,
        sets=[ParsedSet(reps=count, weight_kg=weight, rpe=rpe.value) for count in reps],
    )


def _take_rpe(text: str) -> Taken:
    found = RPE.findall(text)
    if len(found) > 1:
        raise not_understood("Give one RPE for these sets.", "sets")
    return Taken(float(found[0]), RPE.sub(CUT, text)) if found else Taken(None, text)


def _take_load(text: str) -> Taken:
    found = LOAD.findall(text)
    if len(found) > 1:
        raise not_understood("Log one weight at a time.", "sets")
    return (
        Taken(to_kg(float(found[0][0]), found[0][1]), LOAD.sub(CUT, text))
        if found
        else Taken(None, text)
    )


def _take_at_number(text: str) -> Taken:
    """`squat 5x5 100kg @8` is how lifters write RPE 8."""
    found = AT_NUMBER.findall(text)
    return (
        Taken(float(found[0]), AT_NUMBER.sub(CUT, text)) if len(found) == 1 else Taken(None, text)
    )


def _take_reps(text: str) -> tuple[list[int] | None, str]:
    if scheme := SETS_BY_REPS.search(text):
        sets, reps = int(scheme[1]), int(scheme[2])
        if not 1 <= sets <= MAX_SETS:
            raise not_understood(f"Sets must be between 1 and {MAX_SETS}.", "sets")
        return [reps] * sets, _without(text, scheme.span())
    if listed := REP_LIST.search(text):
        counts = [int(count) for count in listed[1].replace("/", ",").split(",")]
        if len(counts) > MAX_SETS:
            raise not_understood(f"Log at most {MAX_SETS} sets at a time.", "sets")
        return counts, _without(text, listed.span())
    if single := ONE_SET.search(text):
        return [int(single[1] or single[2])], _without(text, single.span())
    return None, text


def _without(text: str, span: tuple[int, int]) -> str:
    return text[: span[0]] + CUT + text[span[1] :]


def _name(rest: str) -> str:
    """The one piece of text left over. Digits in it mean something was not understood."""
    if any(char.isdigit() for char in rest):
        raise not_understood("One number has no clear meaning. Write the load as kg or lb.", "sets")
    pieces = [piece.strip(" ,;:-+") for piece in LEAD.sub("", rest.strip()).split("|")]
    names = [name for piece in pieces if (name := CONNECTORS.sub("", piece).strip(" ,;:-+"))]
    if len(names) != 1:
        raise not_understood("Which exercise? Put its name first, then sets, reps and kg.", "sets")
    name = names[0]
    readable = all(char.isalpha() or char in NAME_PUNCTUATION for char in name)
    normalised = normalise_exercise(name)
    too_short = len(normalised) < 3 and name.lower() not in ALIASES
    if not readable or too_short or not 0 < len(normalised) <= MAX_NAME:
        raise not_understood("That does not look like an exercise name.", "sets")
    return normalised


def _check(reps: list[int], load: float | None, rpe: float | None) -> None:
    if not all(1 <= count <= MAX_REPS for count in reps):
        raise not_understood(f"Reps must be between 1 and {MAX_REPS}.", "sets")
    if load is not None and load > MAX_LOAD_KG:
        raise not_understood(f"A load above {MAX_LOAD_KG} kg looks like a typo.", "sets")
    if rpe is not None and not 1 <= rpe <= 10:
        raise not_understood("RPE goes from 1 to 10.", "sets")


def _needs_load(name: str) -> bool:
    if name in BODYWEIGHT_VARIANTS:
        return False
    return bool(NEEDS_LOAD & set(name.split())) or "lateral raise" in name


def _summary(name: str, reps: list[int], weight: float, rpe: float | None) -> str:
    same = len(set(reps)) == 1
    scheme = f"{len(reps)} x {reps[0]}" if same else ", ".join(str(count) for count in reps)
    load = f" at {plain(weight)} kg" if weight else ""
    effort = f", RPE {plain(rpe)}" if rpe is not None else ""
    return f"{name.capitalize()}, {scheme}{load}{effort}"
