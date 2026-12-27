"""https://platform.claude.com/docs/en/build-with-claude/structured-outputs"""

from app.coach.reply import (
    MAX_OUTPUT_TOKENS,
    MAX_RETRIES,
    REPLY_SCHEMA,
    TIMEOUT_SECONDS,
    CoachError,
)

DEFAULT_MODEL = "claude-opus-5-6"


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, api_key: str, model: str | None = None) -> None:
        self.model = model or DEFAULT_MODEL
        self._api_key = api_key

    def complete(self, system: str, user: str) -> str:
        from anthropic import Anthropic

        with Anthropic(
            api_key=self._api_key, timeout=TIMEOUT_SECONDS, max_retries=MAX_RETRIES
        ) as client:
            message = client.messages.create(
                model=self.model,
                max_tokens=MAX_OUTPUT_TOKENS,
                system=system,
                messages=[{"role": "user", "content": user}],
                output_config={"format": {"type": "json_schema", "schema": REPLY_SCHEMA}},
            )
        if message.stop_reason != "end_turn":
            raise CoachError(f"The model stopped early: {message.stop_reason}.")
        return "".join(block.text for block in message.content if block.type == "text")
