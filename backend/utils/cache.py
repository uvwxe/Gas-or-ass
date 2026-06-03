from datetime import datetime

from config import CACHE_TTL_SECONDS


def is_cache_valid(cached_at: str) -> bool:
    try:
        cached_dt = datetime.fromisoformat(cached_at)
    except (ValueError, TypeError):
        return False
    now = datetime.utcnow()
    return (now - cached_dt).total_seconds() < CACHE_TTL_SECONDS
