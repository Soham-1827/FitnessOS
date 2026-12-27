"""Closed vocabularies shared by the database, the API and the analytics engine."""

from enum import StrEnum


class Source(StrEnum):
    MANUAL = "manual"
    QUICK_ADD = "quick_add"
    APPLE_HEALTH = "apple_health"
    DEMO = "demo"


class HealthMetric(StrEnum):
    """Metrics stored in health_records."""

    STEPS = "steps"
    ACTIVE_CALORIES = "active_calories"
    RESTING_HEART_RATE = "resting_heart_rate"
    HRV = "hrv"
    SLEEP = "sleep"
    WEIGHT = "weight"


class MetricName(StrEnum):
    """Everything that can be charted or trended."""

    SLEEP_HOURS = "sleep_hours"
    HRV = "hrv"
    RESTING_HEART_RATE = "resting_heart_rate"
    STEPS = "steps"
    ACTIVE_CALORIES = "active_calories"
    WEIGHT_KG = "weight_kg"
    CALORIES_IN = "calories_in"
    PROTEIN_G = "protein_g"
    ENERGY_BALANCE = "energy_balance"
    WATER_ML = "water_ml"
    TRAINING_VOLUME = "training_volume"


class WorkoutKind(StrEnum):
    STRENGTH = "strength"
    RUN = "run"
    WALK = "walk"
    CYCLE = "cycle"
    SWIM = "swim"
    MOBILITY = "mobility"
    OTHER = "other"


class EventKind(StrEnum):
    RACE = "race"
    TRIP = "trip"
    FLIGHT = "flight"
    LATE_DINNER = "late_dinner"
    BUSY_DAY = "busy_day"
    EXAM = "exam"
    OTHER = "other"


class Level(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Focus(StrEnum):
    PUSH = "push"
    PULL = "pull"
    LEGS = "legs"
    UPPER = "upper"
    FULL_BODY = "full_body"
    CARDIO = "cardio"
    MOBILITY = "mobility"
    REST = "rest"


class Intensity(StrEnum):
    HEAVY = "heavy"
    MODERATE = "moderate"
    EASY = "easy"
    REST = "rest"


class Band(StrEnum):
    READY = "ready"
    MODERATE = "moderate"
    RECOVER = "recover"


class Action(StrEnum):
    KEEP = "keep"
    REDUCE = "reduce"
    SWAP = "swap"
    REST = "rest"


class OverloadStatus(StrEnum):
    FIRST = "first"
    PROGRESSED = "progressed"
    HELD = "held"
    REGRESSED = "regressed"


class Direction(StrEnum):
    UP = "up"
    DOWN = "down"
    FLAT = "flat"


class Tone(StrEnum):
    GOOD = "good"
    CAUTION = "caution"
    ALERT = "alert"
    NEUTRAL = "neutral"


class LLMStatus(StrEnum):
    OFF = "off"
    PENDING = "pending"
    FRESH = "fresh"
    STALE = "stale"
    FAILED = "failed"


class IngestKind(StrEnum):
    JSON = "json"
    XML = "xml"


class IngestStatus(StrEnum):
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
