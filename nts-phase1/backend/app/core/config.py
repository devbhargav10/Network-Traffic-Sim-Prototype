"""Environment-based configuration for the NTS backend."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "sqlite:///./nts.db"
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    environment: str = "development"
    log_level: str = "INFO"

    # Comma separated list of origins allowed by CORS / WebSocket origin check.
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Logical lab subnet used to generate the default simulated host identities.
    # These are logical identities only; this machine does not own these addresses.
    lab_subnet: str = "192.168.250.0/24"
    default_host_count: int = Field(default=50, ge=0, le=250)

    # Safety ceilings for the (future) traffic engine. Phase 1 never sends packets,
    # but scenario configuration is already validated against these ceilings.
    max_rate_pps_ceiling: int = Field(default=100, ge=1, le=1000)
    max_experiment_duration_seconds: int = Field(default=600, ge=1, le=3600)

    # Simulation tick interval in seconds.
    tick_interval_seconds: float = Field(default=1.0, gt=0.05, le=10)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
