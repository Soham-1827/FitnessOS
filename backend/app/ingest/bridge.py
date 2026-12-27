"""JSON from iOS bridge apps: a Shortcut's flat days, or Health Auto Export.

Field names follow https://help.healthyapps.dev/en/health-auto-export/export-format (checked
December 2026). These apps send the same day again with a larger total, so a record is identified by
metric, source and start, and its value may change.
"""

from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from app.enums import HealthMetric
from app.ingest.samples import (
    DISTANCE,
    ENERGY,
    MAX_WORKOUT_KCAL,
    MAX_WORKOUT_KM,
    MAX_WORKOUT_MIN,
    Sample,
    WorkoutSample,
    as_moment,
    as_number,
    canonical,
    convert,
    digest,
    plausible,
    within,
    workout_kind,
)
from app.schemas.ingest import FlatDay, FlatWorkout, HealthExportIn

SHORTCUT = "iOS Shortcut"
AUTO_EXPORT = "Health Auto Export"
MAX_SOURCE_NAME = 200

FLAT_FIELDS: Mapping[str, tuple[HealthMetric, str]] = {
    "steps": (HealthMetric.STEPS, "count"),
    "active_calories": (HealthMetric.ACTIVE_CALORIES, "kcal"),
    "resting_heart_rate": (HealthMetric.RESTING_HEART_RATE, "bpm"),
    "hrv": (HealthMetric.HRV, "ms"),
    "sleep_hours": (HealthMetric.SLEEP, "h"),
    "weight_kg": (HealthMetric.WEIGHT, "kg"),
}
AUTO_EXPORT_METRICS: Mapping[str, HealthMetric] = {
    "step_count": HealthMetric.STEPS,
    "active_energy": HealthMetric.ACTIVE_CALORIES,
    "resting_heart_rate": HealthMetric.RESTING_HEART_RATE,
    "heart_rate_variability": HealthMetric.HRV,
    "weight_body_mass": HealthMetric.WEIGHT,
    "body_mass": HealthMetric.WEIGHT,
    "sleep_analysis": HealthMetric.SLEEP,
}
ASLEEP = {"asleep", "core", "rem", "deep", "unspecified"}
NOT_ASLEEP = {"awake", "in bed", "inbed"}


@dataclass(slots=True)
class BridgeData:
    samples: list[Sample] = field(default_factory=list)
    workouts: list[WorkoutSample] = field(default_factory=list)
    skipped: int = 0


def read_bridge(body: HealthExportIn, tz: ZoneInfo, now: datetime) -> BridgeData:
    found = BridgeData()
    for day in (body, *body.days):
        _read_flat_day(day, tz, now, found)
    if body.data:
        _read_auto_export(body.data, tz, now, found)
    return found


# --- Flat days ---


def _read_flat_day(day: FlatDay, tz: ZoneInfo, now: datetime, found: BridgeData) -> None:
    named = day.date or now.astimezone(tz).date()
    for name, (metric, unit) in FLAT_FIELDS.items():
        raw = getattr(day, name)
        if raw is None:
            continue
        value = canonical(metric, float(raw), unit)
        if value is None or not plausible(named, now):
            found.skipped += 1
        else:
            found.samples.append(_day_total(metric, SHORTCUT, value, named))
    for workout in day.workouts:
        _keep_workout(_flat_workout(workout, tz), now, found)


def _day_total(metric: HealthMetric, source: str, value: float, day: date) -> Sample:
    """See services/rollup.py: a total has no duration and sits at noon UTC of the day it names."""
    noon = datetime.combine(day, time(12), UTC)
    return Sample(digest(["json", metric, source, day]), metric, source, value, noon, noon, day)


def _flat_workout(workout: FlatWorkout, tz: ZoneInfo) -> WorkoutSample | None:
    start, end = _local(workout.start, tz), _local(workout.end, tz) if workout.end else None
    minutes = workout.duration_min
    if minutes is None and end is not None:
        minutes = (end - start) / timedelta(minutes=1)
    if minutes is not None and minutes < 0:
        return None
    return WorkoutSample(
        kind=workout_kind(workout.name),
        name=workout.name.strip() or "Workout",
        started_at=start,
        duration_min=within(minutes, MAX_WORKOUT_MIN),
        calories=within(workout.active_calories, MAX_WORKOUT_KCAL),
        distance_km=within(workout.distance_km, MAX_WORKOUT_KM),
    )


def _local(moment: datetime, tz: ZoneInfo) -> datetime:
    """Shortcuts often sends times without an offset. They mean the user's own clock."""
    return moment if moment.tzinfo else moment.replace(tzinfo=tz)


def _keep_workout(workout: WorkoutSample | None, now: datetime, found: BridgeData) -> None:
    if workout is None or not plausible(workout.started_at.date(), now):
        found.skipped += 1
    else:
        found.workouts.append(workout)


# --- Health Auto Export ---


def _read_auto_export(
    data: Mapping[str, Any], tz: ZoneInfo, now: datetime, found: BridgeData
) -> None:
    for entry in _dicts(data.get("metrics")):
        name, points = entry.get("name"), entry.get("data")
        metric = AUTO_EXPORT_METRICS.get(name) if isinstance(name, str) else None
        if metric is None or not isinstance(points, list):
            continue
        unit = entry.get("units")
        for point in points:
            if _is_time_awake(metric, point):
                continue
            sample = _read_point(metric, unit, point, tz, now)
            if sample is None:
                found.skipped += 1
            else:
                found.samples.append(sample)
    workouts = data.get("workouts")
    for item in workouts if isinstance(workouts, list) else []:
        parsed = _auto_export_workout(item, tz) if isinstance(item, dict) else None
        _keep_workout(parsed, now, found)


def _dicts(raw: object) -> Iterator[dict[str, Any]]:
    yield from (item for item in raw if isinstance(item, dict)) if isinstance(raw, list) else ()


def _is_time_awake(metric: HealthMetric, point: object) -> bool:
    if metric is not HealthMetric.SLEEP or not isinstance(point, dict):
        return False
    return str(point.get("value", "")).strip().lower() in NOT_ASLEEP


def _read_point(
    metric: HealthMetric, unit: object, point: object, tz: ZoneInfo, now: datetime
) -> Sample | None:
    if not isinstance(point, dict):
        return None
    source = _source_name(point.get("source"))
    unit = unit if isinstance(unit, str) else None
    if metric is HealthMetric.SLEEP:
        if "value" in point:
            sample = _sleep_segment(source, point, tz)
        else:
            sample = _sleep_night(source, unit, point, tz)
    else:
        sample = _quantity(metric, source, unit, point, tz)
    return sample if sample and plausible(sample.local_date, now) else None


def _source_name(raw: object) -> str:
    """Kept apart from the same device in an XML export, or both copies of a day would add up."""
    device = _readable(raw)
    return f"{AUTO_EXPORT}: {device}"[:MAX_SOURCE_NAME] if device else AUTO_EXPORT


def _readable(raw: object) -> str:
    """One printable line. Postgres cannot store NUL, and `data` is not checked by the schema."""
    if not isinstance(raw, str):
        return ""
    return " ".join("".join(char if char.isprintable() else " " for char in raw).split())


def _quantity(
    metric: HealthMetric, source: str, unit: str | None, point: Mapping[str, Any], tz: ZoneInfo
) -> Sample | None:
    moment, number = as_moment(point.get("date")), as_number(point.get("qty"))
    if moment is None or number is None:
        return None
    value = canonical(metric, number, unit)
    if value is None:
        return None
    if moment.time() == time.min:
        # Midnight is how a daily total is stamped. The phone knows which day it means, even if
        # this app is set to another timezone.
        return _day_total(metric, source, value, moment.date())
    return _sample(metric, source, value, _local(moment, tz), _local(moment, tz), tz)


def _sample(
    metric: HealthMetric, source: str, value: float, start: datetime, end: datetime, tz: ZoneInfo
) -> Sample:
    identity = digest(["json", metric, source, start.astimezone(UTC).isoformat()])
    day = (end if metric is HealthMetric.SLEEP else start).astimezone(tz).date()
    return Sample(identity, metric, source, value, start, end, day)


def _sleep_segment(source: str, point: Mapping[str, Any], tz: ZoneInfo) -> Sample | None:
    """One stage, sent when "Summarize Data" is off."""
    start = as_moment(point.get("startDate") or point.get("start") or point.get("date"))
    end = as_moment(point.get("endDate") or point.get("end"))
    if start is None or end is None or str(point["value"]).strip().lower() not in ASLEEP:
        return None
    start, end = _local(start, tz), _local(end, tz)
    hours = (end - start) / timedelta(hours=1)
    if hours <= 0 or canonical(HealthMetric.SLEEP, hours, "h") is None:
        return None
    return _sample(HealthMetric.SLEEP, source, round(hours, 4), start, end, tz)


def _sleep_night(
    source: str, unit: str | None, point: Mapping[str, Any], tz: ZoneInfo
) -> Sample | None:
    """One night summed up. It belongs to the day of `sleepEnd`, the morning you woke up."""
    woke = as_moment(point.get("sleepEnd")) or as_moment(point.get("date"))
    stages = sum(as_number(point.get(stage)) or 0 for stage in ("core", "deep", "rem"))
    asleep = as_number(point.get("asleep")) or 0
    total = as_number(point.get("totalSleep")) or max(asleep, stages) or as_number(point.get("qty"))
    if woke is None or not total:
        return None
    hours = canonical(HealthMetric.SLEEP, total, unit or "hr")
    if hours is None:
        return None
    return _day_total(HealthMetric.SLEEP, source, hours, _local(woke, tz).date())


def _auto_export_workout(item: Mapping[str, Any], tz: ZoneInfo) -> WorkoutSample | None:
    start, end = as_moment(item.get("start")), as_moment(item.get("end"))
    name = _readable(item.get("name"))
    if start is None or not name:
        return None
    start = _local(start, tz)
    seconds = as_number(item.get("duration"))
    if seconds is None and end is not None:
        seconds = (_local(end, tz) - start).total_seconds()
    if seconds is not None and seconds < 0:
        return None
    energy = item.get("activeEnergyBurned") or item.get("activeEnergy")
    return WorkoutSample(
        kind=workout_kind(name),
        name=name[:120],
        started_at=start,
        duration_min=within(None if seconds is None else seconds / 60, MAX_WORKOUT_MIN),
        calories=within(_measure(energy, ENERGY), MAX_WORKOUT_KCAL),
        distance_km=within(_measure(item.get("distance"), DISTANCE), MAX_WORKOUT_KM),
    )


def _measure(raw: object, factors: Mapping[str, float]) -> float | None:
    """`{"qty": 5.2, "units": "km"}`. In version 2, activeEnergy is a time series and is ignored."""
    if not isinstance(raw, dict):
        return None
    number, unit = as_number(raw.get("qty")), raw.get("units")
    if number is None or not isinstance(unit, str):
        return None
    return convert(number, unit, factors)
