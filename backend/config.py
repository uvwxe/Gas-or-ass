"""Runtime configuration, read once from environment variables (and .env)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

load_dotenv()


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, "").strip() or default)
    except ValueError:
        return default


def _float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, "").strip() or default)
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    etherscan_api_key: str = ""
    database_path: str = "./gasorass.db"
    cache_ttl_seconds: int = 900
    low_confidence_ttl_seconds: int = 60
    rate_limit_per_day: int = 50
    trust_proxy: bool = False
    cors_origins: tuple[str, ...] = field(default_factory=lambda: ("*",))
    http_timeout_seconds: float = 8.0

    @classmethod
    def from_env(cls) -> "Settings":
        origins = tuple(o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",") if o.strip()) or ("*",)
        return cls(
            etherscan_api_key=os.getenv("ETHERSCAN_API_KEY", "").strip(),
            database_path=os.getenv("DATABASE_PATH", "./gasorass.db").strip() or "./gasorass.db",
            cache_ttl_seconds=_int("CACHE_TTL_SECONDS", 900),
            rate_limit_per_day=_int("RATE_LIMIT_PER_DAY", 50),
            trust_proxy=os.getenv("TRUST_PROXY", "0").strip().lower() in ("1", "true", "yes"),
            cors_origins=origins,
            http_timeout_seconds=_float("HTTP_TIMEOUT_SECONDS", 8.0),
        )
