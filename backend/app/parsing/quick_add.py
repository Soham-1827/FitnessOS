"""One typed line to one structured entry. Deterministic: the same text always gives the same entry.

Parsers run from the most specific wording to the loosest. Each returns None when the text is not
about its topic, and raises `not_understood` when it is but something is missing or implausible.
"""

from collections.abc import Callable

from app.parsing.body import parse_sleep, parse_water, parse_weight
from app.parsing.cardio import parse_cardio
from app.parsing.common import clean, compiled, not_understood
from app.parsing.meal import parse_meal
from app.parsing.sets import parse_sets
from app.schemas.logs import ParsedEntry

NEGATIVE = compiled(r"(?:^|[\s@:])-\.?\d")

PARSERS: tuple[Callable[[str], ParsedEntry | None], ...] = (
    parse_water,
    parse_weight,
    parse_sleep,
    parse_cardio,
    parse_meal,
    parse_sets,
)


def parse(text: str) -> ParsedEntry:
    line = clean(text)
    if not line:
        raise not_understood("Type what you did, ate or drank.")
    if NEGATIVE.search(line):
        raise not_understood("Amounts cannot be negative.")
    for parser in PARSERS:
        entry = parser(line)
        if entry is not None:
            return entry
    raise not_understood("I did not understand that. Try one of these.")
