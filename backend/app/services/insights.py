from datetime import date, datetime

from sqlalchemy.orm import Session

from app.config import AppConfig
from app.schemas.insights import Briefing, TodayOut, TrendsOut


def today(db: Session, now: datetime, config: AppConfig, day: date | None = None) -> TodayOut:
    """Never calls an LLM. See 'Briefing lifecycle' in the design doc."""
    raise NotImplementedError


def refresh_briefing(db: Session, now: datetime, config: AppConfig) -> Briefing:
    raise NotImplementedError


def trends(db: Session, now: datetime, days: int) -> TrendsOut:
    raise NotImplementedError
