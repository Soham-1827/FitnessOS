from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import Config, Db, Now
from app.schemas.common import Envelope
from app.schemas.insights import Briefing, TodayOut, TrendsOut
from app.services import insights

router = APIRouter(tags=["insights"])


@router.get("/today")
def today(db: Db, now: Now, config: Config, day: date | None = None) -> Envelope[TodayOut]:
    """Everything the Today view needs. Never waits for an LLM."""
    return Envelope(data=insights.today(db, now, config, day))


@router.post("/briefing/refresh")
def refresh_briefing(db: Db, now: Now, config: Config) -> Envelope[Briefing]:
    """Ask the configured LLM for new takeaways. Falls back to rules if it fails."""
    return Envelope(data=insights.refresh_briefing(db, now, config))


@router.get("/trends")
def trends(db: Db, now: Now, days: Annotated[int, Query(ge=7, le=365)] = 30) -> Envelope[TrendsOut]:
    return Envelope(data=insights.trends(db, now, days))
