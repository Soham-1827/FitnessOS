from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import islice
from time import perf_counter
from typing import Any, BinaryIO, TypeVar, cast
from zoneinfo import ZoneInfo

from sqlalchemy import CursorResult, select, text
from sqlalchemy.orm import Session

from app.enums import IngestKind, IngestStatus
from app.errors import AppError
from app.ingest.apple_xml import read_export
from app.ingest.bridge import read_bridge
from app.ingest.samples import Sample, WorkoutSample
from app.models import IngestBatch
from app.schemas.ingest import HealthExportIn, IngestResult
from app.services.rollup import rebuild_all, rebuild_days
from app.services.settings import get_settings

T = TypeVar("T")

BATCH_SIZE = 5000
UNEXPECTED = "The import stopped because of an unexpected error. Nothing was saved."

INSERT_SAMPLES = """
    INSERT INTO health_records
        (record_hash, metric, source_name, value, start_at, end_at, local_date, source, batch_id)
    SELECT hash, metric, source_name, value, start_at, end_at, local_date, 'apple_health', :batch_id
    FROM unnest(
        CAST(:hashes AS text[]), CAST(:metrics AS text[]), CAST(:sources AS text[]),
        CAST(:values AS float8[]), CAST(:starts AS timestamptz[]), CAST(:ends AS timestamptz[]),
        CAST(:days AS date[])
    ) AS t(hash, metric, source_name, value, start_at, end_at, local_date)
    ON CONFLICT (record_hash)
"""
KEEP_SAMPLES = text(INSERT_SAMPLES + " DO NOTHING")
REPLACE_SAMPLES = text(
    INSERT_SAMPLES
    + """
    DO UPDATE SET value = excluded.value, start_at = excluded.start_at, end_at = excluded.end_at,
                  local_date = excluded.local_date, batch_id = excluded.batch_id
    WHERE (health_records.value, health_records.end_at)
          IS DISTINCT FROM (excluded.value, excluded.end_at)
    RETURNING (xmax = 0) AS is_new
    """
)
SAVE_WORKOUTS = text(
    """
    INSERT INTO workouts
        (external_hash, kind, name, started_at, duration_min, calories, distance_km, source)
    SELECT hash, kind, name, started_at, duration_min, calories, distance_km, 'apple_health'
    FROM unnest(
        CAST(:hashes AS text[]), CAST(:kinds AS text[]), CAST(:names AS text[]),
        CAST(:starts AS timestamptz[]), CAST(:durations AS float8[]),
        CAST(:calories AS float8[]), CAST(:distances AS float8[])
    ) AS t(hash, kind, name, started_at, duration_min, calories, distance_km)
    ON CONFLICT (external_hash) DO UPDATE SET
        duration_min = coalesce(excluded.duration_min, workouts.duration_min),
        calories = coalesce(excluded.calories, workouts.calories),
        distance_km = coalesce(excluded.distance_km, workouts.distance_km)
    WHERE (coalesce(excluded.duration_min, workouts.duration_min),
           coalesce(excluded.calories, workouts.calories),
           coalesce(excluded.distance_km, workouts.distance_km))
          IS DISTINCT FROM (workouts.duration_min, workouts.calories, workouts.distance_km)
    RETURNING (xmax = 0) AS is_new
    """
)


def _batches(items: Iterable[T]) -> Iterator[list[T]]:
    remaining = iter(items)
    while batch := list(islice(remaining, BATCH_SIZE)):
        yield batch


@dataclass(slots=True)
class Tally:
    seen: int = 0
    inserted: int = 0
    updated: int = 0
    duplicates: int = 0
    skipped: int = 0

    def add(self, sent: int, inserted: int, updated: int = 0) -> None:
        self.seen += sent
        self.inserted += inserted
        self.updated += updated
        self.duplicates += sent - inserted - updated

    def skip(self, count: int) -> None:
        self.seen += count
        self.skipped += count


def ingest_json(db: Session, body: HealthExportIn, now: datetime) -> IngestResult:
    started = perf_counter()
    try:
        return _import_json(db, body, now, started)
    except Exception:
        _record_failure(db, IngestKind.JSON, UNEXPECTED, now, started)
        raise


def ingest_xml(db: Session, file: BinaryIO, now: datetime, max_bytes: int) -> IngestResult:
    """All or nothing. A refused file leaves only its ingest_batches row behind."""
    started = perf_counter()
    try:
        return _import_xml(db, file, now, max_bytes, started)
    except AppError as error:
        _record_failure(db, IngestKind.XML, error.message, now, started)
        raise
    except Exception:
        _record_failure(db, IngestKind.XML, UNEXPECTED, now, started)
        raise


def list_batches(db: Session, limit: int) -> list[IngestResult]:
    rows = db.scalars(select(IngestBatch).order_by(IngestBatch.id.desc()).limit(limit))
    return [IngestResult.model_validate(row) for row in rows]


def _import_json(db: Session, body: HealthExportIn, now: datetime, started: float) -> IngestResult:
    tz = ZoneInfo(get_settings(db).timezone)
    found = read_bridge(body, tz, now)
    batch, tally = _open_batch(db, IngestKind.JSON, now), Tally()
    tally.skip(found.skipped)
    for samples in _batches(found.samples):
        _replace_samples(db, samples, batch.id, tally)
    for workouts in _batches(found.workouts):
        _save_workouts(db, workouts, tally)
    rebuild_days(db, {sample.local_date for sample in found.samples}, tz.key)
    return _close_batch(db, batch, tally, now, started)


def _import_xml(
    db: Session, file: BinaryIO, now: datetime, max_bytes: int, started: float
) -> IngestResult:
    tz = ZoneInfo(get_settings(db).timezone)
    batch, tally = _open_batch(db, IngestKind.XML, now), Tally()
    new_samples = 0
    for parsed in _batches(read_export(file, max_bytes, tz, now)):
        samples = [item for item in parsed if isinstance(item, Sample)]
        workouts = [item for item in parsed if isinstance(item, WorkoutSample)]
        tally.skip(len(parsed) - len(samples) - len(workouts))
        inserted = _keep_samples(db, samples, batch.id)
        tally.add(len(samples), inserted)
        new_samples += inserted
        _save_workouts(db, workouts, tally)
    if new_samples:
        rebuild_all(db, tz.key)
    return _close_batch(db, batch, tally, now, started)


def _open_batch(db: Session, kind: IngestKind, now: datetime) -> IngestBatch:
    batch = IngestBatch(kind=kind, status=IngestStatus.RUNNING, created_at=now)
    db.add(batch)
    db.flush()
    return batch


def _close_batch(
    db: Session, batch: IngestBatch, tally: Tally, now: datetime, started: float
) -> IngestResult:
    batch.status = IngestStatus.COMPLETED
    batch.seen, batch.inserted, batch.updated = tally.seen, tally.inserted, tally.updated
    batch.duplicates, batch.skipped = tally.duplicates, tally.skipped
    batch.finished_at = _finished(now, started)
    db.flush()
    db.refresh(batch)
    return IngestResult.model_validate(batch)


def _record_failure(
    db: Session, kind: IngestKind, message: str, now: datetime, started: float
) -> None:
    db.rollback()
    db.add(
        IngestBatch(
            kind=kind,
            status=IngestStatus.FAILED,
            error=message,
            created_at=now,
            finished_at=_finished(now, started),
        )
    )
    db.commit()


def _finished(now: datetime, started: float) -> datetime:
    return now + timedelta(seconds=perf_counter() - started)


def _sample_columns(samples: Sequence[Sample], batch_id: int) -> dict[str, Any]:
    return {
        "batch_id": batch_id,
        "hashes": [s.record_hash for s in samples],
        "metrics": [s.metric.value for s in samples],
        "sources": [s.source_name for s in samples],
        "values": [s.value for s in samples],
        "starts": [s.start_at for s in samples],
        "ends": [s.end_at for s in samples],
        "days": [s.local_date for s in samples],
    }


def _keep_samples(db: Session, samples: Sequence[Sample], batch_id: int) -> int:
    if not samples:
        return 0
    result = db.execute(KEEP_SAMPLES, _sample_columns(samples, batch_id))
    return cast(CursorResult[Any], result).rowcount


def _replace_samples(db: Session, samples: Sequence[Sample], batch_id: int, tally: Tally) -> None:
    # One statement may not touch a row twice, so the last value in the payload wins here.
    latest = list({sample.record_hash: sample for sample in samples}.values())
    if not latest:
        return
    rows = db.execute(REPLACE_SAMPLES, _sample_columns(latest, batch_id)).all()
    inserted = sum(row.is_new for row in rows)
    tally.add(len(samples), inserted, len(rows) - inserted)


def _save_workouts(db: Session, workouts: Sequence[WorkoutSample], tally: Tally) -> None:
    latest = list({workout.external_hash: workout for workout in workouts}.values())
    if not latest:
        return
    columns = {
        "hashes": [w.external_hash for w in latest],
        "kinds": [w.kind.value for w in latest],
        "names": [w.name for w in latest],
        "starts": [w.started_at for w in latest],
        "durations": [w.duration_min for w in latest],
        "calories": [w.calories for w in latest],
        "distances": [w.distance_km for w in latest],
    }
    rows = db.execute(SAVE_WORKOUTS, columns).all()
    inserted = sum(row.is_new for row in rows)
    tally.add(len(workouts), inserted, len(rows) - inserted)
