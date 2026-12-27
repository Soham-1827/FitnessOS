"""https://developers.openai.com/api/docs/guides/structured-outputs"""

from app.coach.reply import (
    MAX_OUTPUT_TOKENS,
    MAX_RETRIES,
    REPLY_SCHEMA,
    TIMEOUT_SECONDS,
    CoachError,
)

DEFAULT_MODEL = "gpt-6.2-sol"


class OpenAIProvider:
    name = "openai"

    def __init__(self, api_key: str, model: str | None = None) -> None:
        self.model = model or DEFAULT_MODEL
        self._api_key = api_key

    def complete(self, system: str, user: str) -> str:
        from openai import OpenAI

        with OpenAI(
            api_key=self._api_key, timeout=TIMEOUT_SECONDS, max_retries=MAX_RETRIES
        ) as client:
            response = client.responses.create(
                model=self.model,
                instructions=system,
                input=user,
                max_output_tokens=MAX_OUTPUT_TOKENS,
                store=False,  # health data: do not keep it on their side
                text={
                    "format": {
                        "type": "json_schema",
                        "name": "takeaways",
                        "schema": REPLY_SCHEMA,
                        "strict": True,
                    }
                },
            )
        if response.status != "completed":
            raise CoachError(f"The model stopped early: {response.status}.")
        return response.output_text
