"""SQLite storage: result cache, per-IP daily rate limit, recent checks."""
from __future__ import annotations

import json
import time
from datetime import datetime, timedelta, timezone
from typing import Callable, Optional

import aiosqlite

SCHEMA = """
CREATE TABLE IF NOT EXISTS cache (
    key TEXT PRIMARY KEY,
    payload TEXT NOT NULL,
    created_at REAL NOT NULL,
    expires_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_cache_expires ON cache(expires_at);
CREATE TABLE IF NOT EXISTS rate_limit (
    ip TEXT NOT NULL,
    day TEXT NOT NULL,
    count INTEGER NOT NULL,
    PRIMARY KEY (ip, day)
);
CREATE TABLE IF NOT EXISTS recent_checks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chain TEXT NOT NULL,
    address TEXT NOT NULL,
    verdict TEXT NOT NULL,
    score INTEGER,
    symbol TEXT,
    checked_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_recent_id ON recent_checks(id DESC);
"""

KEEP_RECENT = 1000


class Database:
    def __init__(self, path: str, clock: Callable[[], float] = time.time):
        self.path = path
        self.clock = clock
        self.conn: Optional[aiosqlite.Connection] = None

    async def open(self) -> None:
        self.conn = await aiosqlite.connect(self.path)
        self.conn.row_factory = aiosqlite.Row
        if self.path != ":memory:":
            await self.conn.execute("PRAGMA journal_mode=WAL")
        await self.conn.executescript(SCHEMA)
        await self.conn.commit()
        await self.purge()

    async def close(self) -> None:
        if self.conn:
            await self.conn.close()
            self.conn = None

    def _utc_day(self) -> str:
        return datetime.fromtimestamp(self.clock(), timezone.utc).strftime("%Y-%m-%d")

    # ---- cache ------------------------------------------------------------
    async def cache_get(self, key: str) -> Optional[tuple[dict, float]]:
        """(payload, age_seconds) or None if missing/expired."""
        now = self.clock()
        cur = await self.conn.execute("SELECT payload, created_at FROM cache WHERE key=? AND expires_at>?", (key, now))
        row = await cur.fetchone()
        if not row:
            return None
        return json.loads(row["payload"]), max(0.0, now - row["created_at"])

    async def cache_put(self, key: str, payload: dict, ttl: float) -> None:
        now = self.clock()
        await self.conn.execute(
            "INSERT INTO cache(key,payload,created_at,expires_at) VALUES(?,?,?,?) "
            "ON CONFLICT(key) DO UPDATE SET payload=excluded.payload, created_at=excluded.created_at, "
            "expires_at=excluded.expires_at", (key, json.dumps(payload), now, now + ttl))
        await self.conn.commit()

    # ---- rate limit -------------------------------------------------------
    async def rate_hit(self, ip: str) -> int:
        """Atomically count one fresh check for this IP today (UTC) and return the new count."""
        cur = await self.conn.execute(
            "INSERT INTO rate_limit(ip,day,count) VALUES(?,?,1) "
            "ON CONFLICT(ip,day) DO UPDATE SET count=count+1 RETURNING count", (ip, self._utc_day()))
        row = await cur.fetchone()
        await self.conn.commit()
        return int(row[0])

    async def rate_refund(self, ip: str) -> None:
        await self.conn.execute("UPDATE rate_limit SET count=MAX(count-1,0) WHERE ip=? AND day=?",
                                (ip, self._utc_day()))
        await self.conn.commit()

    def seconds_until_reset(self) -> int:
        now = datetime.fromtimestamp(self.clock(), timezone.utc)
        nxt = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        return max(1, int((nxt - now).total_seconds()))

    # ---- recent -----------------------------------------------------------
    async def recent_add(self, chain: str, address: str, verdict: str, score: Optional[int],
                         symbol: Optional[str], checked_at: str) -> None:
        await self.conn.execute(
            "INSERT INTO recent_checks(chain,address,verdict,score,symbol,checked_at) VALUES(?,?,?,?,?,?)",
            (chain, address, verdict, score, symbol, checked_at))
        await self.conn.commit()

    async def recent_list(self, limit: int) -> list[dict]:
        cur = await self.conn.execute(
            "SELECT chain,address,verdict,score,symbol,checked_at FROM recent_checks "
            "WHERE id IN (SELECT MAX(id) FROM recent_checks GROUP BY chain,address) "
            "ORDER BY id DESC LIMIT ?", (limit,))
        return [dict(r) for r in await cur.fetchall()]

    # ---- maintenance ------------------------------------------------------
    async def purge(self) -> None:
        cutoff_day = (datetime.fromtimestamp(self.clock(), timezone.utc) - timedelta(days=2)).strftime("%Y-%m-%d")
        await self.conn.execute("DELETE FROM cache WHERE expires_at<=?", (self.clock(),))
        await self.conn.execute("DELETE FROM rate_limit WHERE day<?", (cutoff_day,))
        await self.conn.execute(
            "DELETE FROM recent_checks WHERE id <= (SELECT COALESCE(MAX(id),0) FROM recent_checks) - ?", (KEEP_RECENT,))
        await self.conn.commit()
