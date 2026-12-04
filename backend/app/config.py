"""Application settings loaded from environment variables / .env."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration. Every value can be overridden with an env var."""

    # Any OpenAI-compatible chat completions endpoint can be used here.
    # Defaults are an OpenRouter free model, but no code depends on OpenRouter.
    llm_base_url: str = "https://openrouter.ai/api/v1"
    llm_api_key: str = ""
    llm_model: str = "google/gemma-4-31b-it:free"
    llm_extra_headers: str = ""

    # Optional second OpenAI-compatible provider.
    llm_fallback_base_url: str = ""
    llm_fallback_api_key: str = ""
    llm_fallback_model: str = ""
    llm_fallback_extra_headers: str = ""

    llm_temperature: float = 0.3
    llm_max_tokens: int = 8_000
    llm_timeout_seconds: float = 45.0

    allowed_origins: str = "http://localhost:3000,http://localhost:3001"
    max_file_size_mb: int = 5
    max_jd_chars: int = 12_000
    max_resume_chars: int = 16_000

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    @property
    def cors_origins(self) -> list[str]:
        """Split the comma separated ALLOWED_ORIGINS value."""
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]

    @property
    def max_file_size_bytes(self) -> int:
        return self.max_file_size_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
