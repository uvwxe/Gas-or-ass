"""Orchestrates one check: chain detection, cache, rate limit, analyzers, scoring."""
from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from typing import Optional

import httpx
from fastapi import HTTPException

from analyzers import run_all
from analyzers.base import num
from chains import CHAINS, EVM_CHAINS, Chain, cache_key, detect_kind, normalize_address
from config import Settings
from context import DataContext, SourceError
from db import Database
from models import CheckResponse, Links, Market, Meta
from scorer import score_checks

log = logging.getLogger("gasorass.service")


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_market(pairs: list[dict], address: str) -> Optional[Market]:
    if not pairs:
        return None
    liq = lambda p: num((p.get("liquidity") or {}).get("usd"), 0) or 0
    pairs = sorted(pairs, key=liq, reverse=True)
    top = pairs[0]
    addr = address.lower()
    base = top.get("baseToken") or {}
    tok = base if str(base.get("address", "")).lower() == addr else (top.get("quoteToken") or base)
    created = [p["pairCreatedAt"] for p in pairs if p.get("pairCreatedAt")]
    vols = [num((p.get("volume") or {}).get("h24")) for p in pairs]
    return Market(
        name=tok.get("name"), symbol=tok.get("symbol"),
        price_usd=num(top.get("priceUsd")),
        liquidity_usd=round(sum(liq(p) for p in pairs), 2),
        fdv_usd=num(top.get("fdv")),
        volume_24h_usd=round(sum(v for v in vols if v is not None), 2) if any(v is not None for v in vols) else None,
        price_change_24h_pct=num((top.get("priceChange") or {}).get("h24")),
        pair_count=len(pairs),
        pair_created_at=(datetime.fromtimestamp(min(created) / 1000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                         if created else None),
        dex=top.get("dexId"), pair_url=top.get("url"))


def build_links(chain: Chain, address: str) -> Links:
    return Links(
        explorer=chain.explorer_token_url + address,
        dexscreener=f"https://dexscreener.com/{chain.dexscreener_id}/{address}",
        rugcheck=f"https://rugcheck.xyz/tokens/{address}" if chain.kind == "solana" else None)


def parse_target(address: str, chain: Optional[str]) -> tuple[str, str, Optional[Chain]]:
    """Validate input -> (normalised address, kind, chain or None when auto-detect is needed)."""
    address = (address or "").strip()
    kind = detect_kind(address)
    if kind is None:
        raise HTTPException(400, "Not a valid address. Use an EVM address (0x + 40 hex characters) or a Solana address.")
    address = normalize_address(address, kind)
    if chain:
        c = CHAINS.get(chain.strip().lower())
        if c is None:
            raise HTTPException(400, f"Unsupported chain '{chain[:30]}'. Supported: " + ", ".join(CHAINS) + ".")
        if c.kind != kind:
            raise HTTPException(400, f"This address is a {kind.upper()} address and does not fit chain '{c.id}'.")
        return address, kind, c
    return address, kind, (CHAINS["solana"] if kind == "solana" else None)


async def autodetect_chain(ctx: DataContext) -> Chain:
    """EVM chain with the most USD liquidity on DexScreener; ethereum when unknown."""
    try:
        data = await ctx.dexscreener_any()
    except SourceError:
        return CHAINS["ethereum"]
    best, best_liq = CHAINS["ethereum"], -1.0
    for c in EVM_CHAINS:
        liq = sum(num((p.get("liquidity") or {}).get("usd"), 0) or 0
                  for p in (data or {}).get("pairs") or [] if p.get("chainId") == c.dexscreener_id)
        if liq > best_liq and liq > 0:
            best, best_liq = c, liq
    return best


async def run_check(*, client: httpx.AsyncClient, db: Database, settings: Settings, address: str,
                    chain: Optional[str], refresh: bool, ip: str) -> dict:
    started = time.monotonic()
    address, kind, ch = parse_target(address, chain)
    ctx = DataContext(client, address, ch, settings.etherscan_api_key, settings.http_timeout_seconds)
    if ch is None:
        ch = await autodetect_chain(ctx)
        ctx.chain = ch

    key = cache_key(ch.id, address)
    if not refresh:
        hit = await db.cache_get(key)
        if hit:
            payload, age = hit
            payload["meta"].update(cached=True, cache_age_seconds=int(age))
            return payload

    counted = False
    if settings.rate_limit_per_day > 0:
        count = await db.rate_hit(ip)
        counted = True
        if count > settings.rate_limit_per_day:
            retry = db.seconds_until_reset()
            raise HTTPException(
                429, f"Daily limit of {settings.rate_limit_per_day} fresh checks reached. "
                     "Cached results are still free. The limit resets at 00:00 UTC.",
                headers={"Retry-After": str(retry)})
    try:
        checks = await run_all(ctx)
        try:
            pairs = await ctx.pairs()
        except SourceError:
            pairs = []
        market = build_market(pairs, address)
        sources_ok = [v for k, v in ctx.attempted.items() if k != "Etherscan"]
        if market is None and not any(sources_ok):
            raise HTTPException(502, "All data sources are unavailable right now. Please try again shortly.")
        scored = score_checks(checks)
        resp = CheckResponse(
            address=address, chain=ch.id, verdict=scored.verdict, score=scored.score,
            confidence=scored.confidence, summary=scored.summary, flags=scored.flags, market=market,
            checks=checks, links=build_links(ch, address),
            meta=Meta(checked_at=now_iso(), cached=False, cache_age_seconds=0,
                      duration_ms=int((time.monotonic() - started) * 1000)))
    except BaseException:
        if counted:
            await db.rate_refund(ip)
        raise
    payload = resp.model_dump(mode="json")
    ttl = settings.cache_ttl_seconds if scored.confidence >= 0.5 else settings.low_confidence_ttl_seconds
    if ttl > 0:
        await db.cache_put(key, payload, ttl)
    await db.recent_add(ch.id, address, scored.verdict, scored.score, market.symbol if market else None,
                        payload["meta"]["checked_at"])
    return payload
