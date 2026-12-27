import datetime as dt
from typing import Annotated
from zoneinfo import available_timezones

from pydantic import AfterValidator, Field, model_validator

from app.enums import EventKind, Level, Source
from app.schemas.common import AwareDatetime, Notes, Payload, Schema, ShortText


def _known_timezone(value: str) -> str:
    if value not in available_timezones():
        raise ValueError("Unknown timezone. Use an IANA name such as Asia/Kolkata.")
    return value


Timezone = Annotated[str, AfterValidator(_known_timezone)]


class EventIn(Payload):
    title: ShortText
    kind: EventKind
    starts_at: AwareDatetime
    ends_at: AwareDatetime | None = None
    intensity: Level = Level.MEDIUM
    notes: Notes | None = None

    @model_validator(mode="after")
    def ends_after_start(self) -> "EventIn":
        if self.ends_at is not None and self.ends_at < self.starts_at:
            raise ValueError("The event cannot end before it starts.")
        return self


class EventOut(Schema):
    id: int
    title: str
    kind: EventKind
    starts_at: dt.datetime
    ends_at: dt.datetime | None
    intensity: Level
    notes: str | None
    source: Source
    hours_until: float = Field(description="Negative once the event has started")


class SettingsIn(Payload):
    timezone: Timezone
    calorie_target: int = Field(ge=800, le=10_000)
    protein_target_g: int = Field(ge=0, le=500)
    carbs_target_g: int = Field(ge=0, le=1500)
    fat_target_g: int = Field(ge=0, le=500)
    water_target_ml: int = Field(ge=500, le=10_000)
    steps_target: int = Field(ge=500, le=100_000)
    sleep_target_hours: float = Field(ge=4, le=12)
    weekly_sessions_target: int = Field(ge=0, le=14)
    resting_calories: int = Field(ge=800, le=5000)
    target_weight_kg: float | None = Field(default=None, ge=25, le=400)


class SettingsOut(Schema):
    timezone: str
    calorie_target: int
    protein_target_g: int
    carbs_target_g: int
    fat_target_g: int
    water_target_ml: int
    steps_target: int
    sleep_target_hours: float
    weekly_sessions_target: int
    resting_calories: int
    target_weight_kg: float | None
