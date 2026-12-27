from sqlalchemy.orm import Session

from app.models import UserSettings
from app.schemas.planning import SettingsIn


def get_settings(db: Session) -> UserSettings:
    """The single settings row, created on first use with APP_TIMEZONE."""
    raise NotImplementedError


def update_settings(db: Session, body: SettingsIn) -> UserSettings:
    raise NotImplementedError
