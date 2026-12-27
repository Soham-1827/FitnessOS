import logging
from collections.abc import Callable
from functools import cache

from app.coach.base import CoachProvider
from app.coach.provider_anthropic import AnthropicProvider
from app.coach.provider_gemini import GeminiProvider
from app.coach.provider_openai import OpenAIProvider
from app.config import AppConfig, LLMProviderName

logger = logging.getLogger(__name__)

PROVIDERS: dict[LLMProviderName, Callable[[str, str | None], CoachProvider]] = {
    "anthropic": AnthropicProvider,
    "openai": OpenAIProvider,
    "gemini": GeminiProvider,
}


def get_provider(config: AppConfig) -> CoachProvider | None:
    """The configured provider, or None when coaching should stay rule-based.

    Cheap enough for every request: an SDK is imported only when a provider is first called.
    """
    if config.llm_provider is None:
        return None
    key = {
        "anthropic": config.anthropic_api_key,
        "openai": config.openai_api_key,
        "gemini": config.gemini_api_key,
    }[config.llm_provider]
    if key is None:
        _warn_missing_key(config.llm_provider)
        return None
    return PROVIDERS[config.llm_provider](key.get_secret_value(), config.llm_model)


@cache
def _warn_missing_key(name: str) -> None:
    """Once per process, not once per page load."""
    logger.warning("LLM_PROVIDER is %s but %s_API_KEY is empty.", name, name.upper())


__all__ = ["CoachProvider", "get_provider"]
