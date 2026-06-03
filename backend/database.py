from datetime import datetime
from typing import Optional, Tuple

import aiosqlite

from config import FREE_CHECKS_PER_DAY


async def init_db(db: aiosqlite.Connection) -> None:
    await db.execute("""
        CREATE TABLE IF NOT EXISTS checks (
            id INTEGER PRIMARY KEY,
            address TEXT,
            chain TEXT,
            result_json TEXT,
            cached_at TIMESTAMP,
            UNIQUE(address, chain)
        )
    """)
    await db.execute("""
        CREATE TABLE IF NOT EXISTS rate_limits (
            id INTEGER PRIMARY KEY,
            session_id TEXT,
            ip_hash TEXT,
            date TEXT,
            checks_used INTEGER DEFAULT 0,
            UNIQUE(session_id, date)
        )
    """)
    await db.commit()


async def get_cached_result(db: aiosqlite.Connection, address: str, chain: str) -> Optional[dict]:
    cursor = await db.execute(
        "SELECT result_json, cached_at FROM checks WHERE address = ? AND chain = ?",
        (address.lower(), chain.lower()),
    )
    row = await cursor.fetchone()
    if row:
        return {"result_json": row[0], "cached_at": row[1]}
    return None


async def save_result(db: aiosqlite.Connection, address: str, chain: str, result_json: str) -> None:
    await db.execute(
        """
        INSERT INTO checks (address, chain, result_json, cached_at)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(address, chain) DO UPDATE SET
            result_json = excluded.result_json,
            cached_at = excluded.cached_at
        """,
        (address.lower(), chain.lower(), result_json, datetime.utcnow().isoformat()),
    )
    await db.commit()


async def get_daily_checks(db: aiosqlite.Connection, session_id: str, ip_hash: str) -> Tuple[bool, int]:
    today = datetime.utcnow().strftime("%Y-%m-%d")
    cursor = await db.execute(
        "SELECT checks_used FROM rate_limits WHERE session_id = ? AND date = ?",
        (session_id, today),
    )
    row = await cursor.fetchone()
    if row:
        checks_used = row[0]
        if checks_used >= FREE_CHECKS_PER_DAY:
            return False, 0
        return True, FREE_CHECKS_PER_DAY - checks_used
    return True, FREE_CHECKS_PER_DAY


async def increment_daily_checks(db: aiosqlite.Connection, session_id: str, ip_hash: str) -> None:
    today = datetime.utcnow().strftime("%Y-%m-%d")
    await db.execute(
        "INSERT OR IGNORE INTO rate_limits (session_id, ip_hash, date, checks_used) VALUES (?, ?, ?, 0)",
        (session_id, ip_hash, today),
    )
    await db.execute(
        "UPDATE rate_limits SET checks_used = checks_used + 1 WHERE session_id = ? AND date = ?",
        (session_id, today),
    )
    await db.commit()
