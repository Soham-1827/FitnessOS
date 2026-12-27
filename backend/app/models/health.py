import datetime as dt

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.enums import HealthMetric, IngestKind, IngestStatus
from app.models.base import Base, CreatedMixin, SourceMixin, enum_column


class IngestBatch(CreatedMixin, Base):
    __tablename__ = "ingest_batches"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[IngestKind] = mapped_column(enum_column(IngestKind))
    status: Mapped[IngestStatus] = mapped_column(enum_column(IngestStatus))
    seen: Mapped[int] = mapped_column(default=0)
    inserted: Mapped[int] = mapped_column(default=0)
    updated: Mapped[int] = mapped_column(default=0)
    duplicates: Mapped[int] = mapped_column(default=0)
    skipped: Mapped[int] = mapped_column(default=0)
    error: Mapped[str | None]
    finished_at: Mapped[dt.datetime | None]


class HealthRecord(SourceMixin, CreatedMixin, Base):
    """One normalised Apple Health sample. Values are already in canonical units."""

    __tablename__ = "health_records"
    __table_args__ = (
        CheckConstraint("end_at >= start_at", name="interval"),
        Index(None, "local_date", "metric"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    record_hash: Mapped[str] = mapped_column(String(32), unique=True)
    metric: Mapped[HealthMetric] = mapped_column(enum_column(HealthMetric))
    source_name: Mapped[str] = mapped_column(String(200))
    value: Mapped[float]
    start_at: Mapped[dt.datetime]
    end_at: Mapped[dt.datetime]
    local_date: Mapped[dt.date]
    batch_id: Mapped[int | None] = mapped_column(
        ForeignKey("ingest_batches.id", ondelete="SET NULL"), index=True
    )


class DailyMetrics(Base):
    """Rollup of health_records for one local day. Null means not recorded, never zero."""

    __tablename__ = "daily_metrics"

    date: Mapped[dt.date] = mapped_column(primary_key=True)
    steps: Mapped[int | None]
    active_calories: Mapped[float | None]
    resting_heart_rate: Mapped[float | None]
    hrv: Mapped[float | None]
    sleep_hours: Mapped[float | None]
    weight_kg: Mapped[float | None]
    updated_at: Mapped[dt.datetime] = mapped_column(server_default=func.now(), onupdate=func.now())
