import datetime as dt

from pydantic import Field

from app.enums import Action, Band, Direction, Focus, Intensity, LLMStatus, MetricName, Tone
from app.schemas.common import Schema
from app.schemas.gym import PlannedSession, WorkoutOut
from app.schemas.logs import CheckinOut, MealOut, WaterOut
from app.schemas.planning import EventOut


class MetricTrend(Schema):
    metric: MetricName
    unit: str
    latest: float | None
    latest_date: dt.date | None
    avg_7d: float | None
    avg_7d_days: int = Field(description="How many of the 7 days had data")
    avg_30d: float | None
    avg_30d_days: int
    delta_7d: float | None = Field(description="7-day average minus the previous 7-day average")
    direction: Direction | None
    tone: Tone = Field(description="Whether the direction is good for this metric")
    target: float | None


class TrendPoint(Schema):
    date: dt.date
    value: float | None
    avg_7d: float | None


class MetricSeries(MetricTrend):
    points: list[TrendPoint]


class Streak(Schema):
    key: str
    label: str
    current: int
    best: int


class TrendsOut(Schema):
    start: dt.date
    end: dt.date
    series: list[MetricSeries]
    streaks: list[Streak]


class ReadinessComponent(Schema):
    key: str
    label: str
    score: int | None
    weight: float
    detail: str


class Readiness(Schema):
    score: int | None
    band: Band | None
    components: list[ReadinessComponent]


class SessionPlan(Schema):
    name: str
    focus: Focus
    intensity: Intensity
    duration_min: int | None
    steps: list[str]


class TargetChange(Schema):
    key: str = Field(description="calories, carbs_g or water_ml")
    label: str
    base: float
    adjusted: float
    unit: str


class Adjustment(Schema):
    rule: str
    action: Action
    headline: str
    rationale: str
    planned: PlannedSession | None
    session: SessionPlan | None
    target_changes: list[TargetChange]


class Takeaway(Schema):
    title: str
    body: str
    metric: MetricName | None = None
    tone: Tone = Tone.NEUTRAL


class Briefing(Schema):
    date: dt.date
    readiness: Readiness
    adjustment: Adjustment
    takeaways: list[Takeaway]
    provider: str = Field(description="rules, anthropic, openai or gemini")
    model: str | None
    llm_status: LLMStatus
    generated_at: dt.datetime


class Progress(Schema):
    value: float
    target: float = Field(description="After today's adjustment")
    base_target: float
    remaining: float = Field(description="Never below zero")
    pct: float = Field(description="0 to 100 and beyond, against the adjusted target")


class NutritionToday(Schema):
    calories: Progress
    protein_g: Progress
    carbs_g: Progress
    fat_g: Progress
    meals: list[MealOut]


class WaterToday(Schema):
    progress: Progress
    logs: list[WaterOut]


class TodayOut(Schema):
    date: dt.date
    timezone: str
    briefing: Briefing
    metrics: list[MetricTrend]
    nutrition: NutritionToday
    water: WaterToday
    steps: Progress | None
    planned: PlannedSession | None
    workouts: list[WorkoutOut]
    checkin: CheckinOut | None
    upcoming: list[EventOut] = Field(description="In progress, or starting within 48 hours")
    streaks: list[Streak]
    has_demo_data: bool
