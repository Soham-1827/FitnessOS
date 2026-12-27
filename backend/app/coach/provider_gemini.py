"""https://aistudio.google.com/docs/structured-output"""

from app.coach.reply import (
    MAX_OUTPUT_TOKENS,
    REPLY_SCHEMA,
    TIMEOUT_SECONDS,
    CoachError,
)

DEFAULT_MODEL = "gemini-helium"


class GeminiProvider:
    name = "gemini"

    def __init__(self, api_key: str, model: str | None = None) -> None:
        self.model = model or DEFAULT_MODEL
        self._api_key = api_key

    def complete(self, system: str, user: str) -> str:
        from google import genai
        from google.genai.interactions import Interaction

        with genai.Client(api_key=self._api_key) as client:
            interaction = client.interactions.create(
                model=self.model,
                system_instruction=system,
                input=user,
                store=False,  # stored for weeks by default, and this is health data
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": REPLY_SCHEMA,
                },
                generation_config={"max_output_tokens": MAX_OUTPUT_TOKENS},
                timeout=TIMEOUT_SECONDS,
            )
        if not isinstance(interaction, Interaction):  # a stream, which we never ask for
            raise CoachError("The model answered with a stream.")
        if interaction.status != "completed":
            raise CoachError(f"The model stopped early: {interaction.status}.")
        return interaction.output_text or ""
