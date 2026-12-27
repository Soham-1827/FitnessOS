"""Runtime configuration, read from the environment and the repo-root .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]

LLMProviderName = Literal["anthropic", "openai", "gemini"]


class AppConfig(BaseSettings):
    model_config = SettingsConfigDict(env_file=REPO_ROOT / ".env", extra="ignore")

    database_url: str = "postgresql+psycopg://fitness:fitness@127.0.0.1:5432/fitness_os"
    app_timezone: str = "UTC"
    frontend_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    allowed_hosts: str = ""
    ingest_token: SecretStr | None = None

    llm_provider: LLMProviderName | None = None
    llm_model: str | None = None
    anthropic_api_key: SecretStr | None = None
    openai_api_key: SecretStr | None = None
    gemini_api_key: SecretStr | None = None

    mcp_allow_writes: bool = True

    max_xml_upload_bytes: int = 4 * 1024**3
    max_json_body_bytes: int = 25 * 1024**2

    @field_validator(
        "ingest_token",
        "llm_provider",
        "llm_model",
        "anthropic_api_key",
        "openai_api_key",
        "gemini_api_key",
        mode="before",
    )
    @classmethod
    def blank_is_unset(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value

    @property
    def origins(self) -> list[str]:
        return _split(self.frontend_origins)

    @property
    def hosts(self) -> list[str]:
        return ["localhost", "127.0.0.1", "[::1]", *_split(self.allowed_hosts)]


def _split(raw: str) -> list[str]:
    return [part.strip() for part in raw.split(",") if part.strip()]


@lru_cache
def get_config() -> AppConfig:
    return AppConfig()
