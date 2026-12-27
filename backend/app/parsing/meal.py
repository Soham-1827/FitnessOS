"""Food with calories and optional macros."""

import re

from app.parsing.common import NUMBER, compiled, not_understood, plain
from app.schemas.logs import MealEntry

CALORIES = compiled(
    r"(?<![\w.,\-])(\d{1,3}(?:,\d{3})+|\d{1,6}(?:\.\d{1,3})?) ?(?:k?cals?|(?:kilo)?calories)\b"
)
MACRO = r"(protein|prot|carbs?|carbohydrates?|fats?)"
MACROS = compiled(
    rf"{NUMBER} ?g(?:rams?)? ?(?:of )?{MACRO}\b"
    rf"|\b{MACRO} ?[:=]? ?{NUMBER}(?: ?g(?:rams?)?\b|(?= ?(?:$|,|protein|prot|carb|fat|\d)))"
    r"|(?<![\w.,\-])([pcf])(\d{1,3})g?\b"
    r"|(?<![\w.,\-])(\d{1,3})([pcf])\b"
)
LEAD = compiled(r"(?:i )?(?:just )?(?:ate|eat|had|drank|log(?:ged)?)\b[ :]*")
MEAL_NAME = compiled(r"(breakfast|brunch|lunch|dinner|supper|snack)\b[ :,\-]*")
ATE = compiled(r"(?:i )?(?:just )?(?:ate|eat|had)\b.*")
EDGES = " ,;:.-+|"
LOOSE_ENDS = compiled(r"^(?:with|and|of)\b|\b(?:with|and|at|for)$")

MAX_CALORIES, MAX_MACRO_G, MAX_DESCRIPTION = 5000, 500, 120


def parse_meal(text: str) -> MealEntry | None:
    amounts = CALORIES.findall(text)
    if not amounts:
        if MACROS.search(text) or ATE.fullmatch(text):
            raise not_understood("Add the calories, for example 650 cal.", "meal")
        return None
    if len(amounts) > 1:
        raise not_understood("Log one meal at a time, with one calorie number.", "meal")
    calories = round(float(amounts[0].replace(",", "")))
    if calories > MAX_CALORIES:
        raise not_understood(f"One meal can have at most {MAX_CALORIES} kcal.", "meal")

    without_calories = CALORIES.sub(" , ", text)
    protein, carbs, fat = _macros(without_calories)
    description = _description(MACROS.sub(" , ", without_calories))
    grams = ((protein, "protein"), (carbs, "carbs"), (fat, "fat"))
    detail = "".join(f", {plain(g)} g {name}" for g, name in grams if g is not None)
    return MealEntry(
        summary=f"{description}, {calories} kcal{detail}",
        description=description,
        calories=calories,
        protein_g=protein,
        carbs_g=carbs,
        fat_g=fat,
    )


def _macros(text: str) -> tuple[float | None, float | None, float | None]:
    found: dict[str, float] = {}
    for match in MACROS.finditer(text):
        name, grams = _name_and_grams(match)
        if name in found:
            raise not_understood("The same macro appears twice.", "meal")
        if grams > MAX_MACRO_G:
            raise not_understood(f"A macro can be at most {MAX_MACRO_G} g.", "meal")
        found[name] = grams
    return found.get("p"), found.get("c"), found.get("f")


def _name_and_grams(match: re.Match[str]) -> tuple[str, float]:
    """`45g protein`, `protein 45g`, `p45` and `45p` all become ("p", 45)."""
    grams_a, name_a, name_b, grams_b, name_c, grams_c, grams_d, name_d = match.groups()
    name = name_a or name_b or name_c or name_d
    return name[0].lower(), float(grams_a or grams_b or grams_c or grams_d)


def _description(text: str) -> str:
    """What is left once the numbers are out, without "ate" or "lunch:" in front."""
    rest = text.strip(EDGES)
    if lead := LEAD.match(rest):
        rest = rest[lead.end() :].strip(EDGES)
    if named := MEAL_NAME.match(rest):
        rest = rest[named.end() :].strip(EDGES) or named[1].capitalize()
    pieces = (piece.strip(EDGES) for piece in rest.split(" , "))
    joined = ", ".join(piece for piece in pieces if piece)
    description = " ".join(LOOSE_ENDS.sub("", joined).strip(EDGES).split())
    if not any(char.isalpha() for char in description):
        raise not_understood("What did you eat? Put the food before the calories.", "meal")
    if len(description) > MAX_DESCRIPTION:
        raise not_understood(f"Keep the food under {MAX_DESCRIPTION} characters.", "meal")
    return description
