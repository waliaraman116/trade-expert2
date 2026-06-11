"""Central settings, loaded from environment. Mirrors .env.example."""
from __future__ import annotations

import os
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache


def _dec(name: str, default: str) -> Decimal:
    return Decimal(os.getenv(name, default))


def _bool(name: str, default: str = "false") -> bool:
    return os.getenv(name, default).lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    trading_mode: str = os.getenv("TRADING_MODE", "paper")
    live_trading_ack: bool = _bool("LIVE_TRADING_ACK")

    database_url: str = os.getenv(
        "DATABASE_URL", "postgresql+asyncpg://trader:trader@localhost:5432/trading"
    )
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")

    risk_pct: Decimal = _dec("RISK_PCT", "0.005")
    daily_dd_limit: Decimal = _dec("DAILY_DD_LIMIT", "0.03")
    weekly_dd_limit: Decimal = _dec("WEEKLY_DD_LIMIT", "0.07")
    ev_min_margin: Decimal = _dec("EV_MIN_MARGIN", "0.0")
    confidence_threshold: Decimal = _dec("CONFIDENCE_THRESHOLD", "0.62")
    max_consecutive_losses: int = int(os.getenv("MAX_CONSECUTIVE_LOSSES", "4"))

    llm_api_key: str = os.getenv("LLM_API_KEY", "")
    model_registry_bucket: str = os.getenv("MODEL_REGISTRY_BUCKET", "s3://ai-trading-models")

    @property
    def live_enabled(self) -> bool:
        """Live orders only when explicitly in live mode AND acknowledged."""
        return self.trading_mode == "live" and self.live_trading_ack


@lru_cache
def get_settings() -> Settings:
    return Settings()
