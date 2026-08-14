from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    gemini_api_key: str = Field(alias="GEMINI_API_KEY")

    github_token: str = Field(alias="GITHUB_TOKEN")
    github_repository: str = Field(alias="GITHUB_REPOSITORY")
    github_event_path: str | None = Field(
        default=None,
        alias="GITHUB_EVENT_PATH",
    )

    gemini_model: str = Field(
        default="gemini-2.5-flash",
        alias="GEMINI_MODEL",
    )

    max_files: int = Field(
        default=30,
        alias="MAX_FILES",
    )

    max_diff_chars: int = Field(
        default=100_000,
        alias="MAX_DIFF_CHARS",
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
