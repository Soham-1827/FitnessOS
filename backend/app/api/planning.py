from typing import Annotated, Literal

from fastapi import APIRouter, Query

from app.api.deps import Db, Now, PathId
from app.schemas.common import Deleted, Envelope
from app.schemas.planning import EventIn, EventOut, SettingsIn, SettingsOut
from app.services import demo, events, settings

router = APIRouter(tags=["planning"])


@router.get("/events")
def list_events(
    db: Db, now: Now, scope: Annotated[Literal["upcoming", "past", "all"], Query()] = "upcoming"
) -> Envelope[list[EventOut]]:
    """Upcoming includes events in progress, soonest first. Past is most recent first."""
    return Envelope(data=events.list_events(db, now, scope))


@router.post("/events", status_code=201)
def create_event(body: EventIn, db: Db, now: Now) -> Envelope[EventOut]:
    return Envelope(data=events.create_event(db, body, now))


@router.put("/events/{event_id}")
def update_event(event_id: PathId, body: EventIn, db: Db, now: Now) -> Envelope[EventOut]:
    return Envelope(data=events.update_event(db, event_id, body, now))


@router.delete("/events/{event_id}")
def delete_event(event_id: PathId, db: Db) -> Envelope[Deleted]:
    events.delete_event(db, event_id)
    return Envelope(data=Deleted(deleted=1))


@router.get("/settings")
def get_settings(db: Db) -> Envelope[SettingsOut]:
    return Envelope(data=SettingsOut.model_validate(settings.get_settings(db)))


@router.put("/settings")
def update_settings(body: SettingsIn, db: Db) -> Envelope[SettingsOut]:
    return Envelope(data=SettingsOut.model_validate(settings.update_settings(db, body)))


@router.delete("/demo-data")
def clear_demo_data(db: Db) -> Envelope[Deleted]:
    """Remove everything the seed script created. Your own entries stay."""
    return Envelope(data=Deleted(deleted=demo.clear(db)))
