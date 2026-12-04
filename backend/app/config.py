"""Application settings loaded from environment variables / .env."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration. Every value can be overridden with an env var."""

    # OpenRouter is an OpenAI-compatible gateway to free/open-weight models.
    llm_provider: str = "openrouter"
    # Optional comma-separated fallback providers, once a second API is added.
    llm_fallback_providers: str = ""
    llm_temperature: float = 0.3
    llm_max_tokens: int = 8_000
    llm_timeout_seconds: float = 45.0

    openrouter_api_key: str = ""
    openrouter_model: str = "google/gemma-4-31b-it:free"
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_referer: str = ""

    # Legacy providers are kept only as code paths, not used by default.
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_fallback_models: str = "gemini-flash-lite-latest,gemini-3.1-flash-lite"
    gemini_api_version: str = "v1beta"
    gemini_thinking_level: str = "MINIMAL"
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"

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

    @property
    def provider(self) -> str:
        """Use the explicit provider, otherwise infer it from configured keys."""
        explicit = self.llm_provider.strip().lower()
        if explicit:
            return explicit
        if self.openrouter_api_key.strip():
            return "openrouter"
        if self.gemini_api_key.strip():
            return "gemini"
        if self.groq_api_key.strip():
            return "groq"
        return "openrouter"

    @property
    def model(self) -> str:
        if self.provider == "openrouter":
            return self.openrouter_model
        return self.gemini_model if self.provider == "gemini" else self.groq_model


@lru_cache
def get_settings() -> Settings:
    return Settings()
