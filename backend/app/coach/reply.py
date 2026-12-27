"""The shape a model must answer in, and the check that it did."""

from typing import Annotated, Any

from pydantic import BaseModel, StringConstraints, ValidationError

from app.enums import MetricName, Tone
from app.schemas.insights import Takeaway

MAX_OUTPUT_TOKENS = 8000  # current models think before answering, and that counts as output
TIMEOUT_SECONDS = 45.0
MAX_RETRIES = 1

# Kept to the JSON Schema features all three providers enforce.
REPLY_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "takeaways": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "body": {"type": "string"},
                    "metric": {
                        "anyOf": [
                            {"type": "string", "enum": [name.value for name in MetricName]},
                            {"type": "null"},
                        ]
                    },
                    "tone": {"type": "string", "enum": [tone.value for tone in Tone]},
                },
                "required": ["title", "body", "metric", "tone"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["takeaways"],
    "additionalProperties": False,
}


class CoachError(Exception):
    """The model gave no usable answer. The message is safe to store and to log."""


class _Item(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=600)]
    metric: MetricName | None = None
    tone: Tone = Tone.NEUTRAL


class _Reply(BaseModel):
    takeaways: list[_Item]


def parse_reply(raw: str) -> list[Takeaway]:
    """Tolerates a code fence or a stray sentence around the JSON, and nothing else."""
    start, end = raw.find("{"), raw.rfind("}")
    try:
        reply = _Reply.model_validate_json(raw[start : end + 1] if start >= 0 else "")
    except ValidationError as error:
        # Not chained: the validation error quotes the reply, which describes the user's health.
        reason = f"The reply was not in the expected format ({error.error_count()} problems)."
        raise CoachError(reason) from None
    return [Takeaway.model_validate(item.model_dump()) for item in reply.takeaways]
