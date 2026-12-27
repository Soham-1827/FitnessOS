from datetime import datetime
from typing import Literal

from sqlalchemy.orm import Session

from app.schemas.planning import EventIn, EventOut


def list_events(
    db: Session, now: datetime, scope: Literal["upcoming", "past", "all"]
) -> list[EventOut]:
    raise NotImplementedError


def create_event(db: Session, body: EventIn, now: datetime) -> EventOut:
    raise NotImplementedError


def update_event(db: Session, event_id: int, body: EventIn, now: datetime) -> EventOut:
    raise NotImplementedError


def delete_event(db: Session, event_id: int) -> None:
    raise NotImplementedError
