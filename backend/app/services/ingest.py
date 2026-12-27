from datetime import datetime
from typing import BinaryIO

from sqlalchemy.orm import Session

from app.schemas.ingest import HealthExportIn, IngestResult


def ingest_json(db: Session, body: HealthExportIn, now: datetime) -> IngestResult:
    raise NotImplementedError


def ingest_xml(db: Session, file: BinaryIO, now: datetime, max_bytes: int) -> IngestResult:
    raise NotImplementedError


def list_batches(db: Session, limit: int) -> list[IngestResult]:
    raise NotImplementedError
