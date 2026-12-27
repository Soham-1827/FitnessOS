import datetime as dt
from typing import Annotated, Literal

from pydantic import Field

from app.enums import Source, WorkoutKind
from app.schemas.common import (
    AwareDatetime,
    Notes,
    Payload,
    RowId,
    Schema,
    ShortText,
    Storable,
)

Grams = Annotated[float, Field(ge=0, le=1000)]
Score = Annotated[int, Field(ge=1, le=5)]


class WaterIn(Payload):
    amount_ml: int = Field(gt=0, le=5000)
    logged_at: AwareDatetime | None = None


class WaterOut(Schema):
    id: int
    logged_at: dt.datetime
    amount_ml: int
    source: Source


class MealIn(Payload):
    description: ShortText
    calories: int = Field(ge=0, le=10_000)
    protein_g: Grams | None = None
    carbs_g: Grams | None = None
    fat_g: Grams | None = None
    logged_at: AwareDatetime | None = None


class MealOut(Schema):
    id: int
    logged_at: dt.datetime
    description: str
    calories: int
    protein_g: float | None
    carbs_g: float | None
    fat_g: float | None
    source: Source


class CheckinIn(Payload):
    """1 is lowest. Soreness 5 means very sore."""

    energy: Score
    soreness: Score
    adherence: Score
    notes: Notes | None = None


class CheckinOut(Schema):
    date: dt.date
    energy: int
    soreness: int
    adherence: int
    notes: str | None


# --- Quick add ---


class QuickAddIn(Payload):
    text: Annotated[str, Field(min_length=1, max_length=300), Storable]


class ParsedSet(Schema):
    reps: int = Field(gt=0, le=1000)
    weight_kg: float = Field(ge=0, le=1000)
    rpe: float | None = Field(default=None, ge=1, le=10)


class WaterEntry(Schema):
    kind: Literal["water"] = "water"
    summary: str
    amount_ml: int


class MealEntry(Schema):
    kind: Literal["meal"] = "meal"
    summary: str
    description: str
    calories: int
    protein_g: float | None = None
    carbs_g: float | None = None
    fat_g: float | None = None


class SetsEntry(Schema):
    kind: Literal["sets"] = "sets"
    summary: str
    exercise: str
    sets: list[ParsedSet]


class WeightEntry(Schema):
    kind: Literal["weight"] = "weight"
    summary: str
    weight_kg: float


class SleepEntry(Schema):
    kind: Literal["sleep"] = "sleep"
    summary: str
    hours: float


class CardioEntry(Schema):
    kind: Literal["cardio"] = "cardio"
    summary: str
    activity: WorkoutKind
    distance_km: float | None = None
    duration_min: float | None = None


ParsedEntry = Annotated[
    WaterEntry | MealEntry | SetsEntry | WeightEntry | SleepEntry | CardioEntry,
    Field(discriminator="kind"),
]


class EntryRef(Payload):
    """Points at the rows a quick-add created, so it can be undone."""

    kind: Literal["water", "meal", "sets", "weight", "sleep", "cardio"]
    ids: Annotated[list[RowId], Field(min_length=1, max_length=100)]


class QuickAddPreview(Schema):
    entry: ParsedEntry


class QuickAddOut(Schema):
    entry: ParsedEntry
    ref: EntryRef
