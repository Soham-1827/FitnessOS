"""One stored spelling per exercise, so "Bench Press", "bench" and "BB bench" share a history."""

import re

NOT_WORD = re.compile(r"[\W_]+")

ABBREVIATIONS = {"db": "dumbbell", "bb": "barbell", "kb": "kettlebell"}

ALIASES = {
    "bench": "bench press",
    "flat bench": "bench press",
    "flat bench press": "bench press",
    "barbell bench": "bench press",
    "barbell bench press": "bench press",
    "incline bench": "incline bench press",
    "decline bench": "decline bench press",
    "dumbbell bench": "dumbbell bench press",
    "incline dumbbell bench": "incline dumbbell press",
    "ohp": "overhead press",
    "military press": "overhead press",
    "strict press": "overhead press",
    "barbell overhead press": "overhead press",
    "rdl": "romanian deadlift",
    "barbell romanian deadlift": "romanian deadlift",
    "dl": "deadlift",
    "barbell deadlift": "deadlift",
    "conventional deadlift": "deadlift",
    "back squat": "squat",
    "barbell squat": "squat",
    "barbell back squat": "squat",
    "pullup": "pull up",
    "chinup": "chin up",
    "pushup": "push up",
    "pressup": "push up",
    "press up": "push up",
    "situp": "sit up",
    "stepup": "step up",
    "bent over row": "barbell row",
    "bent over barbell row": "barbell row",
    "lat pull down": "lat pulldown",
    "pulldown": "lat pulldown",
    "curl": "bicep curl",
    "tricep push down": "tricep pushdown",
    "bulgarian split squat": "split squat",
    "lat raise": "lateral raise",
    "side raise": "lateral raise",
}

# First match wins, so the specific phrases come before the general words.
MUSCLE_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("legs", ("leg curl", "leg press", "leg extension", "calf", "hamstring")),
    ("core", ("plank", "crunch", "sit up", "leg raise", "ab wheel", "russian twist", "core")),
    ("shoulders", ("overhead press", "shoulder", "lateral raise", "front raise", "face pull")),
    ("chest", ("bench press", "chest", "push up", "fly", "flye", "dip", "incline dumbbell")),
    ("arms", ("curl", "tricep", "bicep", "skull crusher")),
    ("legs", ("squat", "deadlift", "lunge", "hip thrust", "step up", "glute", "good morning")),
    ("back", ("row", "pull up", "chin up", "pulldown", "pullover", "shrug", "back")),
)


def normalise_exercise(name: str) -> str:
    """Lower case, singular, abbreviations expanded. Empty if nothing usable is left."""
    words = [_singular(word) for word in NOT_WORD.sub(" ", name.casefold()).split()]
    expanded = " ".join(ABBREVIATIONS.get(word, word) for word in words)
    return ALIASES.get(expanded, expanded)


def muscle_group(normalised: str) -> str | None:
    for group, keywords in MUSCLE_KEYWORDS:
        if any(keyword in normalised for keyword in keywords):
            return group
    return None


def _singular(word: str) -> str:
    if word == "ups":  # pull ups, push ups, chin ups
        return "up"
    if len(word) <= 3 or word.endswith("ss"):
        return word
    if word.endswith(("sses", "ches", "shes")):
        return word[:-2]
    return word.removesuffix("s")
