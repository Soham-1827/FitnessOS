from datetime import datetime

from sqlalchemy.orm import Session


def seed(db: Session, now: datetime, days: int = 30) -> dict[str, int]:
    """Insert deterministic demo rows tagged source='demo' and return row counts per table.

    Re-running replaces the previous demo data.
    """
    raise NotImplementedError


def clear(db: Session) -> int:
    """Delete demo rows, then rebuild affected daily_metrics. Returns rows deleted."""
    raise NotImplementedError
