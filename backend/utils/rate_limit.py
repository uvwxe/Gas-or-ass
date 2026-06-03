from datetime import datetime
from typing import Tuple

import aiosqlite

from config import FREE_CHECKS_PER_DAY


async def check_rate_limit(db: aiosqlite.Connection, session_id: str, ip_hash: str) -> Tuple[bool, int]:
    today = datetime.utcnow().strftime("%Y-%m-%d")
    cursor = await db.execute(
        "SELECT checks_used FROM rate_limits WHERE session_id = ? AND date = ?",
        (session_id, today),
    )
    row = await cursor.fetchone()
    used = row[0] if row else 0
    remaining = max(0, FREE_CHECKS_PER_DAY - used)
    return used < FREE_CHECKS_PER_DAY, remaining
