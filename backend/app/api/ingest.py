from typing import Annotated

from fastapi import APIRouter, File, Query, UploadFile

from app.api.deps import Config, Db, Now
from app.schemas.common import Envelope
from app.schemas.ingest import HealthExportIn, IngestResult
from app.services import ingest

router = APIRouter(prefix="/ingest", tags=["ingest"])


@router.post("/health-export")
def ingest_health_export(body: HealthExportIn, db: Db, now: Now) -> Envelope[IngestResult]:
    return Envelope(data=ingest.ingest_json(db, body, now))


@router.post("/xml")
def ingest_xml(
    file: Annotated[UploadFile, File(description="export.xml or export.zip")],
    db: Db,
    now: Now,
    config: Config,
) -> Envelope[IngestResult]:
    """Stream-parse an Apple Health export. Importing the same file twice changes nothing."""
    return Envelope(data=ingest.ingest_xml(db, file.file, now, config.max_xml_upload_bytes))


@router.get("/batches")
def list_batches(
    db: Db, limit: Annotated[int, Query(ge=1, le=50)] = 10
) -> Envelope[list[IngestResult]]:
    return Envelope(data=ingest.list_batches(db, limit))
