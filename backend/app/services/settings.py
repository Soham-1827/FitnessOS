import logging
from zoneinfo import available_timezones

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.config import get_config
from app.models import UserSettings
from app.schemas.planning import SettingsIn
from app.services import rollup

logger = logging.getLogger("fitness_os")

SETTINGS_ID = 1


def get_settings(db: Session) -> UserSettings:
    """The single settings row, created on first use with APP_TIMEZONE."""
    found = db.get(UserSettings, SETTINGS_ID)
    if found is not None:
        return found
    # The UI sends several requests at once on first launch, so losing this race is normal.
    db.execute(
        insert(UserSettings)
        .values(id=SETTINGS_ID, timezone=_initial_timezone())
        .on_conflict_do_nothing()
    )
    return db.execute(select(UserSettings).where(UserSettings.id == SETTINGS_ID)).scalar_one()


def update_settings(db: Session, body: SettingsIn) -> UserSettings:
    settings = get_settings(db)
    timezone_changed = settings.timezone != body.timezone
    for field, value in body.model_dump().items():
        setattr(settings, field, value)
    db.flush()
    if timezone_changed:
        rollup.move_to_timezone(db, body.timezone)
    return settings


def _initial_timezone() -> str:
    name = get_config().app_timezone
    if name in available_timezones():
        return name
    logger.warning("APP_TIMEZONE %r is not a known timezone. Using UTC.", name)
    return "UTC"
