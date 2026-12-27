from app.coach.base import CoachProvider
from app.config import AppConfig


def get_provider(config: AppConfig) -> CoachProvider | None:
    """The configured provider, or None when coaching should stay rule-based."""
    return None


__all__ = ["CoachProvider", "get_provider"]
