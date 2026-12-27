from datetime import datetime, timedelta
from typing import Literal

from sqlalchemy import ColumnElement, Interval, cast, func, select
from sqlalchemy.orm import Session

from app.enums import Source
from app.models import Event
from app.schemas.planning import EventIn, EventOut
from app.services.lookup import get_or_404
from app.services.settings import get_settings


def list_events(
    db: Session, now: datetime, scope: Literal["upcoming", "past", "all"]
) -> list[EventOut]:
    ahead = _not_over(now, get_settings(db).timezone)
    query = select(Event)
    if scope == "upcoming":
        query = query.where(ahead).order_by(Event.starts_at, Event.id)
    elif scope == "past":
        query = query.where(~ahead).order_by(Event.starts_at.desc(), Event.id.desc())
    else:
        query = query.order_by(Event.starts_at, Event.id)
    return [to_out(row, now) for row in db.scalars(query)]


def events_within(db: Session, moment: datetime, hours: float, tz: str) -> list[EventOut]:
    """In progress at `moment`, or starting within `hours` of it. Soonest first."""
    query = (
        select(Event)
        .where(_not_over(moment, tz), Event.starts_at <= moment + timedelta(hours=hours))
        .order_by(Event.starts_at, Event.id)
    )
    return [to_out(row, moment) for row in db.scalars(query)]


def create_event(db: Session, body: EventIn, now: datetime) -> EventOut:
    row = Event(**body.model_dump(), source=Source.MANUAL)
    db.add(row)
    db.flush()
    db.refresh(row)
    return to_out(row, now)


def update_event(db: Session, event_id: int, body: EventIn, now: datetime) -> EventOut:
    row = get_or_404(db, Event, event_id, "Event")
    for field, value in body.model_dump().items():
        setattr(row, field, value)
    # An edited demo event is the user's own now, so clearing demo data must not remove it.
    row.source = Source.MANUAL
    db.flush()
    db.refresh(row)
    return to_out(row, now)


def delete_event(db: Session, event_id: int) -> None:
    db.delete(get_or_404(db, Event, event_id, "Event"))


def to_out(row: Event, moment: datetime) -> EventOut:
    hours = round((row.starts_at - moment).total_seconds() / 3600, 2)
    return EventOut(
        id=row.id,
        title=row.title,
        kind=row.kind,
        starts_at=row.starts_at,
        ends_at=row.ends_at,
        intensity=row.intensity,
        notes=row.notes,
        source=row.source,
        hours_until=hours,
    )


def _not_over(moment: datetime, tz: str) -> ColumnElement[bool]:
    """An event without an end time lasts until the end of the local day it starts on."""
    next_midnight = func.date_trunc("day", func.timezone(tz, Event.starts_at)) + cast(
        "1 day", Interval
    )
    ends = func.coalesce(Event.ends_at, func.timezone(tz, next_midnight))
    return (Event.starts_at >= moment) | (ends > moment)
