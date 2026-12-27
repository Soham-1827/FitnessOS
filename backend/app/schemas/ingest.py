import datetime as dt
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.enums import IngestKind, IngestStatus
from app.schemas.common import Schema


class FlatWorkout(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: str = Field(max_length=120)
    start: dt.datetime
    end: dt.datetime | None = None
    duration_min: float | None = Field(default=None, ge=0, le=1440)
    active_calories: float | None = Field(default=None, ge=0, le=20_000)
    distance_km: float | None = Field(default=None, ge=0, le=1000)


class FlatDay(BaseModel):
    """One day of totals, as an iOS Shortcut would send it. Omitted fields are left untouched."""

    model_config = ConfigDict(extra="ignore")

    date: dt.date | None = None
    steps: int | None = Field(default=None, ge=0, le=200_000)
    active_calories: float | None = Field(default=None, ge=0, le=20_000)
    resting_heart_rate: float | None = Field(default=None, ge=20, le=200)
    hrv: float | None = Field(default=None, ge=0, le=500)
    sleep_hours: float | None = Field(default=None, ge=0, le=24)
    weight_kg: float | None = Field(default=None, ge=20, le=500)
    workouts: list[FlatWorkout] = []


class HealthExportIn(FlatDay):
    """Three accepted shapes: one flat day, `days` with several, or Health Auto Export's `data`."""

    days: list[FlatDay] = Field(default=[], max_length=4000)
    data: dict[str, Any] | None = Field(
        default=None, description='Health Auto Export body: {"metrics": [...], "workouts": [...]}'
    )


class IngestResult(Schema):
    id: int
    kind: IngestKind
    status: IngestStatus
    seen: int
    inserted: int
    updated: int
    duplicates: int
    skipped: int
    error: str | None
    created_at: dt.datetime
    finished_at: dt.datetime | None
