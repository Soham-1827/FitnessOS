"""Checks that every number in a takeaway is one the app computed."""

import re
from collections.abc import Iterator

from app.coach.summary import BriefingSummary
from app.enums import MetricName
from app.schemas.insights import Takeaway

NUMBER = re.compile(r"(\d{1,3}(?:,\d{3})+(?!\d)|\d+|(?=\.\d))(\.\d+)?(k\b)?", re.IGNORECASE)

SMALL = [
    *("two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"),
    *("thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"),
]
TENS = ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
SPELLED_VALUE = {
    **{word: number for number, word in enumerate(SMALL, start=2)},
    **{word: number * 10 for number, word in enumerate(TENS, start=2)},
}
SPELLED = re.compile(
    rf"\b(?:({'|'.join(TENS)})(?:[- ](one|{'|'.join(SMALL[:8])}))?|({'|'.join(SMALL)}))\b",
    re.IGNORECASE,
)

# Names of the windows and scales the summary itself uses, not measurements.
VOCABULARY = re.compile(
    r"\b(?:7|30|seven|thirty)[- ]?days?\b|(?:\bout of|\bof|/) ?(?:5|five|100)\b(?![.,]?\d)",
    re.IGNORECASE,
)
# Sizes that only come from a calculation, whatever the summary says.
COMPUTED = re.compile(
    r"\b(?:doubled|tripled|quadrupled|halved|twice as|half of|hundreds?|thousands?|dozens?)\b",
    re.IGNORECASE,
)

ROUND_NUMBER_FROM = 100
ROUND_NUMBER_SLACK = 0.01  # "about 8,200" for 8,248


def keep_grounded(takeaways: list[Takeaway], summary: BriefingSummary) -> list[Takeaway]:
    known = known_numbers(summary)
    return [item for item in takeaways if is_grounded(f"{item.title} . {item.body}", known)]


def known_numbers(summary: BriefingSummary) -> frozenset[float]:
    """Every number in the summary without its sign, and hours also as hours and minutes."""
    return frozenset({*_walk(summary.model_dump(mode="json")), *_clock_forms(summary)})


def is_grounded(text: str, known: frozenset[float]) -> bool:
    if COMPUTED.search(text):
        return False
    said = VOCABULARY.sub(" ", text)
    return all(
        any(_matches(value, step, fact) for fact in known) for value, step in _numbers_in(said)
    )


def _numbers_in(text: str) -> Iterator[tuple[float, float]]:
    """Each number with the size of its last digit: 7.5 has step 0.1, and 8.2k has step 100."""
    for whole, decimals, thousands in NUMBER.findall(text):
        scale = 1000 if thousands else 1
        value = float(whole.replace(",", "") + decimals)
        yield value * scale, 10.0 ** -max(0, len(decimals) - 1) * scale
    for tens, ones, small in SPELLED.findall(text.lower()):
        value = SPELLED_VALUE[small or tens] + (SPELLED_VALUE.get(ones, 1) if ones else 0)
        yield float(value), 1.0


def _matches(said: float, step: float, fact: float) -> bool:
    difference = abs(said - fact)
    if difference <= step / 2 + 1e-9:
        return True
    is_round = said >= ROUND_NUMBER_FROM and said % 10 == 0
    return is_round and difference <= fact * ROUND_NUMBER_SLACK


def _walk(node: object) -> Iterator[float]:
    if isinstance(node, dict):
        for value in node.values():
            yield from _walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from _walk(value)
    elif isinstance(node, str):
        yield from (value for value, _ in _numbers_in(node))
    elif isinstance(node, int | float) and not isinstance(node, bool):
        yield abs(float(node))


def _clock_forms(summary: BriefingSummary) -> Iterator[float]:
    """7.5 hours may be said as "7 h 30 min", 0.5 hours as "30 minutes", and 19:00 as "7 pm"."""
    facts = [fact for fact in summary.metrics if fact.metric is MetricName.SLEEP_HOURS]
    hours = [summary.goals.sleep_hours]
    for fact in facts:
        hours += [
            value
            for value in (
                fact.latest,
                fact.avg_7d,
                fact.avg_30d,
                fact.delta_7d,
                fact.avg_7d_minus_target,
            )
            if value is not None
        ]
    for value in hours:
        minutes = round(abs(value) * 60)
        yield from (float(minutes // 60), float(minutes % 60), float(minutes))
    for event in summary.events:
        hour = int(event.starts_at_local[-5:-3])
        yield float(hour % 12 or 12)
