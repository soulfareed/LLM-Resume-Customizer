"""Application settings loaded from environment variables / .env."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration. Every value can be overridden with an env var."""

    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    allowed_origins: str = "http://localhost:3000,http://localhost:3001"

    max_file_size_mb: int = 5
    max_jd_chars: int = 12_000
    max_resume_chars: int = 16_000
    llm_temperature: float = 0.3
    llm_max_tokens: int = 6_000
    llm_timeout_seconds: float = 60.0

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
