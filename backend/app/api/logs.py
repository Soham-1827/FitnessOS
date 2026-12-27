from datetime import date

from fastapi import APIRouter

from app.api.deps import Db, Now
from app.schemas.common import Deleted, Envelope
from app.schemas.logs import (
    CheckinIn,
    CheckinOut,
    EntryRef,
    MealIn,
    MealOut,
    QuickAddIn,
    QuickAddOut,
    QuickAddPreview,
    WaterIn,
    WaterOut,
)
from app.services import logs, quick_add

router = APIRouter(tags=["logging"])


@router.post("/water", status_code=201)
def add_water(body: WaterIn, db: Db, now: Now) -> Envelope[WaterOut]:
    return Envelope(data=logs.add_water(db, body, now))


@router.delete("/water/{log_id}")
def delete_water(log_id: int, db: Db) -> Envelope[Deleted]:
    logs.delete_water(db, log_id)
    return Envelope(data=Deleted(deleted=1))


@router.post("/meals", status_code=201)
def add_meal(body: MealIn, db: Db, now: Now) -> Envelope[MealOut]:
    return Envelope(data=logs.add_meal(db, body, now))


@router.delete("/meals/{log_id}")
def delete_meal(log_id: int, db: Db) -> Envelope[Deleted]:
    logs.delete_meal(db, log_id)
    return Envelope(data=Deleted(deleted=1))


@router.put("/checkins/{day}")
def save_checkin(day: date, body: CheckinIn, db: Db, now: Now) -> Envelope[CheckinOut]:
    """Create or replace the day's check-in. Future days are refused."""
    return Envelope(data=logs.save_checkin(db, day, body, now))


@router.post("/quick-add/preview")
def preview_quick_add(body: QuickAddIn) -> Envelope[QuickAddPreview]:
    """Parse without saving. 422 `not_understood` carries example phrases in `error.hints`."""
    return Envelope(data=quick_add.preview(body.text))


@router.post("/quick-add", status_code=201)
def save_quick_add(body: QuickAddIn, db: Db, now: Now) -> Envelope[QuickAddOut]:
    return Envelope(data=quick_add.save(db, body.text, now))


@router.post("/quick-add/undo")
def undo_quick_add(body: EntryRef, db: Db) -> Envelope[Deleted]:
    return Envelope(data=Deleted(deleted=quick_add.undo(db, body)))
