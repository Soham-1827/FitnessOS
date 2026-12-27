"""One call to a model, and everything that must hold before its words are shown."""

import logging

from app.coach.base import CoachProvider
from app.coach.grounding import keep_grounded
from app.coach.prompt import SYSTEM_PROMPT
from app.coach.reply import CoachError, parse_reply
from app.coach.rules import MAX_TAKEAWAYS
from app.coach.summary import BriefingSummary
from app.schemas.insights import Takeaway

MIN_TAKEAWAYS = 2

logger = logging.getLogger(__name__)


def write_takeaways(provider: CoachProvider, summary: BriefingSummary) -> list[Takeaway]:
    """Raises CoachError when the rules should speak instead."""
    try:
        takeaways = parse_reply(_call(provider, summary))
        grounded = keep_grounded(takeaways, summary)
        if len(grounded) < MIN_TAKEAWAYS:
            raise CoachError(
                f"Only {len(grounded)} of {len(takeaways)} takeaways used the app's own numbers."
            )
    except CoachError as error:
        logger.warning("Coach %s (%s) gave no briefing: %s", provider.name, provider.model, error)
        raise
    return grounded[:MAX_TAKEAWAYS]


def _call(provider: CoachProvider, summary: BriefingSummary) -> str:
    try:
        return provider.complete(SYSTEM_PROMPT, summary.model_dump_json())
    except CoachError:
        raise
    except Exception as error:
        # Provider errors can quote the key or the prompt, so only the type and status are kept.
        status = getattr(error, "status_code", None) or getattr(error, "code", None)
        code = f" {status}" if isinstance(status, int) else ""
        raise CoachError(f"The call failed: {type(error).__name__}{code}.") from None
