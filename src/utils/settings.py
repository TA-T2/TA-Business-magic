"""Application settings loaded from environment / .env file."""
from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Directories
    data_dir: Path = Field(default=Path("./data"))
    raw_dir: Path = Field(default=Path("./data/raw"))
    clean_dir: Path = Field(default=Path("./data/clean"))
    live_dir: Path = Field(default=Path("./data/live"))
    option_daily_dir: Path = Field(default=Path("./data/option_daily"))
    research_dir: Path = Field(default=Path("./data/research"))
    db_path: Path = Field(default=Path("./data/registry.db"))

    # Crawl
    crawl_rate_limit: float = Field(default=2.0, description="Max requests per second")
    crawl_retry_attempts: int = Field(default=3)
    crawl_retry_backoff: float = Field(default=2.0, description="Base backoff seconds")
    crawl_timeout: float = Field(default=20.0, description="Per-request timeout seconds")

    # API
    api_host: str = Field(default="0.0.0.0")
    api_port: int = Field(default=8000)

    # Logging
    log_level: str = Field(default="INFO")

    # TSETMC base URL
    tsetmc_base: str = "https://cdn.tsetmc.com"

    # Set to false to route TSETMC requests through system proxy
    bypass_proxy: bool = Field(default=True, description="Bypass system proxy for TSETMC requests")

    # Auth — override via .env in any real deployment
    secret_key: str = Field(default="dev-secret-change-me", description="HMAC signing key for auth tokens")
    token_ttl_hours: int = Field(default=24 * 7)

    # Pricing
    risk_free_rate: float = Field(default=0.30, description="Annualized risk-free rate used in Black-Scholes")

    # Live quote refresh loop
    live_update_interval_seconds: int = Field(default=120)

    def ensure_dirs(self) -> None:
        """Create all data directories if they don't exist."""
        for d in (self.data_dir, self.raw_dir, self.clean_dir, self.live_dir, self.option_daily_dir, self.research_dir):
            d.mkdir(parents=True, exist_ok=True)


settings = Settings()
