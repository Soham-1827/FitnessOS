from datetime import datetime

from sqlalchemy.orm import Session

from app.schemas.logs import EntryRef, QuickAddOut, QuickAddPreview


def preview(text: str) -> QuickAddPreview:
    raise NotImplementedError


def save(db: Session, text: str, now: datetime) -> QuickAddOut:
    """Sets join today's latest strength workout, or start one named after today's plan."""
    raise NotImplementedError


def undo(db: Session, ref: EntryRef) -> int:
    """Delete the rows. Removes a workout left with no sets if quick-add created it."""
    raise NotImplementedError
