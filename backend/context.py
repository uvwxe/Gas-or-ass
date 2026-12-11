"""Per-request DataContext: memoised async fetchers over one shared httpx client.

Each URL is fetched at most once per check. Failures raise SourceError whose message is
safe to show to users (never contains URLs, query strings or API keys).
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Awaitable, Callable, Optional

import httpx

from chains import CHAINS, Chain

log = logging.getLogger("gasorass.context")

GOPLUS = "https://api.gopluslabs.io/api/v1"
HONEYPOT = "https://api.honeypot.is/v2/IsHoneypot"
DEXSCREENER = "https://api.dexscreener.com/latest/dex/tokens"
DEXSCREENER_V1 = "https://api.dexscreener.com/token-pairs/v1"
RUGCHECK = "https://api.rugcheck.xyz/v1/tokens"
ETHERSCAN_V2 = "https://api.etherscan.io/v2/api"

HONEYPOT_CHAINS = {1, 56, 8453}


class SourceError(Exception):
    """A data source failed. `str(e)` is safe for display."""

    def __init__(self, source: str, reason: str):
        super().__init__(f"{source}: {reason}")
        self.source = source
        self.reason = reason


class DataContext:
    def __init__(
        self,
        client: httpx.AsyncClient,
        address: str,
        chain: Optional[Chain] = None,
        etherscan_api_key: str = "",
        timeout: float = 8.0,
    ):
        self.client = client
        self.address = address  # normalised (EVM lowercase, Solana as given)
        self.chain = chain
        self.etherscan_api_key = etherscan_api_key
        self.timeout = timeout
        self._memo: dict[str, asyncio.Task] = {}
        self.attempted: dict[str, bool] = {}  # source name -> succeeded

    # ---- generic ----------------------------------------------------------
    async def _get_json(self, source: str, url: str, params: Optional[dict] = None,
                        timeout: Optional[float] = None) -> Any:
        timeout = timeout or self.timeout
        last_reason = "request failed"
        for attempt in (0, 1):
            retry = False
            try:
                r = await self.client.get(url, params=params, timeout=timeout)
            except httpx.TimeoutException:
                last_reason, retry = "timed out", True
            except httpx.HTTPError:
                last_reason, retry = "network error", True
            else:
                if r.status_code == 429 or r.status_code >= 500:
                    last_reason, retry = f"HTTP {r.status_code}", True
                elif r.status_code == 404:
                    raise SourceError(source, "token not found")
                elif r.status_code >= 400:
                    raise SourceError(source, f"HTTP {r.status_code}")
                else:
                    try:
                        return r.json()
                    except ValueError:
                        raise SourceError(source, "invalid response") from None
            if retry and attempt == 0:
                await asyncio.sleep(0.4)
                continue
            break
        raise SourceError(source, last_reason)

    def _once(self, key: str, source: str, factory: Callable[[], Awaitable[Any]]) -> Awaitable[Any]:
        async def run():
            try:
                data = await factory()
                self.attempted[source] = True
                return data
            except SourceError:
                self.attempted.setdefault(source, False)
                raise
        task = self._memo.get(key)
        if task is None:
            task = asyncio.ensure_future(run())
            self._memo[key] = task
        return asyncio.shield(task)

    # ---- sources ----------------------------------------------------------
    def dexscreener_any(self) -> Awaitable[dict]:
        """Cross-chain DexScreener lookup (top pairs only); used just to auto-detect the EVM chain."""
        async def f():
            return await self._get_json("DexScreener", f"{DEXSCREENER}/{self.address}")
        return self._once("dex_any", "DexScreener", f)

    def pairs(self) -> Awaitable[list]:
        """DexScreener pairs on this check's chain (raises SourceError on failure)."""
        assert self.chain
        chain = self.chain

        async def f():
            data = await self._get_json("DexScreener", f"{DEXSCREENER_V1}/{chain.dexscreener_id}/{self.address}")
            if isinstance(data, dict):  # legacy shape
                data = data.get("pairs")
            return [p for p in (data or []) if isinstance(p, dict) and p.get("chainId") == chain.dexscreener_id]
        return self._once("dex_pairs", "DexScreener", f)

    def goplus(self) -> Awaitable[dict]:
        """GoPlus token_security entry for this token (dict), keyed lookup already applied."""
        assert self.chain
        chain = self.chain

        async def f():
            if chain.kind == "solana":
                url = f"{GOPLUS}/solana/token_security"
            else:
                url = f"{GOPLUS}/token_security/{chain.chain_id}"
            data = await self._get_json("GoPlus", url, {"contract_addresses": self.address})
            result = (data or {}).get("result")
            if not isinstance(result, dict) or not result:
                raise SourceError("GoPlus", "no data for this token")
            entry = next((v for k, v in result.items() if k.lower() == self.address.lower()), None)
            if entry is None:
                entry = next(iter(result.values()))
            if not isinstance(entry, dict) or not entry:
                raise SourceError("GoPlus", "no data for this token")
            return entry
        return self._once("goplus", "GoPlus", f)

    def honeypot(self) -> Awaitable[dict]:
        assert self.chain
        chain = self.chain

        async def f():
            if chain.chain_id not in HONEYPOT_CHAINS:
                raise SourceError("honeypot.is", "chain not supported")
            data = await self._get_json(
                "honeypot.is", HONEYPOT, {"address": self.address, "chainID": chain.chain_id})
            if not isinstance(data, dict) or "honeypotResult" not in data and "simulationSuccess" not in data:
                raise SourceError("honeypot.is", "no simulation available")
            return data
        return self._once("honeypot", "honeypot.is", f)

    def rugcheck(self) -> Awaitable[dict]:
        async def f():
            data = await self._get_json("RugCheck", f"{RUGCHECK}/{self.address}/report",
                                        timeout=self.timeout * 1.5)
            if not isinstance(data, dict) or "error" in data and "mint" not in data:
                raise SourceError("RugCheck", "token not found")
            return data
        return self._once("rugcheck", "RugCheck", f)

    def etherscan_source(self) -> Awaitable[dict]:
        """Etherscan V2 getsourcecode. Needs ETHERSCAN_API_KEY; raises SourceError(unavailable) without."""
        assert self.chain
        chain = self.chain

        async def f():
            if not self.etherscan_api_key:
                raise SourceError("Etherscan", "unavailable (no ETHERSCAN_API_KEY)")
            data = await self._get_json("Etherscan", ETHERSCAN_V2, {
                "chainid": chain.chain_id, "module": "contract", "action": "getsourcecode",
                "address": self.address, "apikey": self.etherscan_api_key})
            res = (data or {}).get("result")
            if not (isinstance(res, list) and res and isinstance(res[0], dict)):
                raise SourceError("Etherscan", "no data")
            return res[0]
        return self._once("etherscan", "Etherscan", f)
