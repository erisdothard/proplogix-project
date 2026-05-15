"""Application configuration loaded from environment variables."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration loaded from environment."""

    anthropic_api_key: str = ""
    log_level: str = "INFO"
    database_url: str = "sqlite+aiosqlite:///./traces.db"
    scrape_rate_limit_seconds: float = 2.0
    max_retries: int = 3
    token_budget_per_job: int = 10_000
    daily_cost_cap_usd: float = 50.0

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
