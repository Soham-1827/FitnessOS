"""The compact JSON the coach works from. Every number in it is already computed."""

import datetime as dt

from pydantic import BaseModel

from app.enums import (
    Action,
    Band,
    Direction,
    EventKind,
    Focus,
    Intensity,
    Level,
    MetricName,
    OverloadStatus,
    Tone,
)


class ComponentFact(BaseModel):
    label: str
    score: int | None
    detail: str


class MetricFact(BaseModel):
    metric: MetricName
    unit: str
    latest: float | None  # left out for running totals, where today is unfinished
    avg_7d: float | None
    avg_7d_days: int
    avg_30d: float | None
    delta_7d: float | None
    direction: Direction | None
    tone: Tone
    target: float | None
    avg_7d_minus_target: float | None


class LiftFact(BaseModel):
    name: str
    last_date: dt.date
    status: OverloadStatus
    top_weight_kg: float
    e1rm_kg: float
    e1rm_delta_kg: float | None
    volume_delta_pct: float | None
    next_weight_kg: float | None
    next_reps: int | None


class PlannedFact(BaseModel):
    name: str
    focus: Focus
    intensity: Intensity


class EventFact(BaseModel):
    title: str
    kind: EventKind
    intensity: Level
    starts_at_local: str
    hours_until: float


class AdjustmentFact(BaseModel):
    rule: str
    action: Action
    headline: str
    rationale: str
    steps: list[str]
    target_changes: list[str]


class GoalsFact(BaseModel):
    calories: int
    protein_g: int
    carbs_g: int
    fat_g: int
    water_ml: int
    steps: int
    sleep_hours: float
    weekly_sessions: int
    weight_kg: float | None


class CheckinFact(BaseModel):
    energy_of_5: int
    soreness_of_5: int
    adherence_of_5: int


class BriefingSummary(BaseModel):
    date: dt.date
    weekday: str
    readiness_score: int | None
    readiness_band: Band | None
    readiness_components: list[ComponentFact]
    metrics: list[MetricFact]
    training_load_ratio: float | None
    lifts: list[LiftFact]
    planned: PlannedFact | None
    adjustment: AdjustmentFact
    events: list[EventFact]
    goals: GoalsFact
    checkin: CheckinFact | None

    def metric(self, name: MetricName) -> MetricFact | None:
        return next((m for m in self.metrics if m.metric is name), None)
