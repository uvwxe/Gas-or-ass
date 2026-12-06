"""Liquidity: USD depth and how much of the LP is locked or burned."""
from __future__ import annotations

from typing import Optional

from context import DataContext
from models import CheckResult

from .base import (Flags, failed, flag01, gather_sources, is_trusted, num, pair_age_hours, pct, result, src_dex,
                   src_goplus, src_honeypot, src_rugcheck, usd)

CHECK = "liquidity"
DEAD = ("0x000000000000000000000000000000000000dead", "0x0000000000000000000000000000000000000000")

# (upper bound USD, risk): no liquidity = 100 (you cannot exit), < $10K = 90, < $50K = 70, < $250K = 40 ...
_DEPTH = [(1, 100), (10_000, 90), (50_000, 70), (250_000, 40), (1_000_000, 20), (5_000_000, 8)]
THIN_USD, LOW_USD, MODEST_USD = 10_000, 50_000, 250_000
NEW_PAIR_HOURS, YOUNG_PAIR_HOURS = 24, 24 * 7
NEW_PAIR_RISK, YOUNG_PAIR_RISK = 15, 8        # added to liquidity risk
LOCK_BONUS = 10                              # subtracted when >= 90% of the LP is locked or burned


def age_text(hours: float) -> str:
    return f"{max(1, round(hours))} h ago" if hours < 48 else f"{round(hours / 24)} days ago"


def depth_risk(liq: float) -> float:
    for limit, r in _DEPTH:
        if liq < limit:
            return r
    return 0


def _evm_lp_locked(gp: dict) -> tuple[Optional[float], int]:
    """(locked-or-burned % of LP, number of LP holders listed) from GoPlus lp_holders."""
    holders = gp.get("lp_holders") or []
    if not holders:
        return None, 0
    locked = 0.0
    for h in holders:
        pc = (num(h.get("percent")) or 0) * 100
        tag = (h.get("tag") or "").lower()
        if flag01(h, "is_locked") or str(h.get("address", "")).lower() in DEAD or "burn" in tag or "dead" in tag or "lock" in tag:
            locked += pc
    return min(locked, 100.0), len(holders)


def _sol_lp_locked(rc: dict, gp: dict) -> Optional[float]:
    """Liquidity weighted LP locked % across RugCheck markets (falls back to GoPlus burn_percent)."""
    tot = w = 0.0
    for m in (rc or {}).get("markets") or []:
        lp = m.get("lp") or {}
        usd_v = (num(lp.get("baseUSD")) or 0) + (num(lp.get("quoteUSD")) or 0)
        pc = num(lp.get("lpLockedPct"))
        if pc is None or usd_v <= 0:
            continue
        tot += usd_v
        w += usd_v * min(pc, 100)
    if tot > 0:
        return w / tot
    tot = w = 0.0
    for d in (gp or {}).get("dex") or []:
        tvl, burn = num(d.get("tvl")), num(d.get("burn_percent"))
        if tvl and burn is not None:
            tot += tvl
            w += tvl * burn
    return w / tot if tot > 0 else None


async def analyze(ctx: DataContext) -> CheckResult:
    sol = ctx.chain.kind == "solana"
    fetch = dict(dex=ctx.pairs(), gp=ctx.goplus())
    fetch["rc" if sol else "hp"] = ctx.rugcheck() if sol else ctx.honeypot()
    data, errs = await gather_sources(**fetch)
    sources = [src_dex(ctx), src_goplus(ctx), src_rugcheck(ctx) if sol else src_honeypot(ctx)]
    ev: list[tuple[str, str]] = []
    fl = Flags(CHECK)

    liq: Optional[float] = None
    if "dex" in data:
        pairs = data["dex"]
        liq = sum(num((p.get("liquidity") or {}).get("usd"), 0) or 0 for p in pairs)
        ev.append(("Pairs on " + ctx.chain.id, str(len(pairs))))
        top = sorted(pairs, key=lambda p: num((p.get("liquidity") or {}).get("usd"), 0) or 0, reverse=True)[:3]
        for p in top:
            ev.append((f"Pool {p.get('dexId', '?')}", usd(num((p.get("liquidity") or {}).get("usd"), 0))))
        if not pairs:
            liq = 0.0
    elif sol and "rc" in data and num(data["rc"].get("totalMarketLiquidity")) is not None:
        liq = num(data["rc"]["totalMarketLiquidity"])
        ev.append(("Liquidity (RugCheck)", usd(liq)))
    elif not sol and "hp" in data and num(((data["hp"].get("pair") or {}).get("liquidity"))) is not None:
        liq = num(data["hp"]["pair"]["liquidity"])
        ev.append(("Liquidity (honeypot.is, main pool)", usd(liq)))
    if liq is None:
        return failed(CHECK, errs, sources)

    ev.insert(0, ("Total liquidity", usd(liq)))
    locked: Optional[float] = None
    if sol:
        locked = _sol_lp_locked(data.get("rc"), data.get("gp"))
    elif "gp" in data:
        locked, n = _evm_lp_locked(data["gp"])
        if locked is not None:
            ev.append(("LP holders listed", str(n)))
    ev.append(("LP locked or burned", pct(locked) if locked is not None else "unknown"))

    risk = depth_risk(liq)
    if liq <= 0:
        fl.warn("No DEX liquidity found for this token on this chain.")
    elif liq < THIN_USD:
        fl.warn(f"Very thin liquidity ({usd(liq)})")
    elif liq < LOW_USD:
        fl.warn(f"Thin liquidity ({usd(liq)})")
    elif liq < MODEST_USD:
        fl.info(f"Modest liquidity ({usd(liq)}).")
    if liq > 0:
        scale = 1.0 if liq < 100_000 else 0.5 if liq < 1_000_000 else 0.25
        if locked is None:
            risk += 15 * scale
        else:
            risk += (100 - locked) * 0.4 * scale
            if locked >= 90:
                risk = max(0, risk - LOCK_BONUS)
            if locked < 20 and liq < 1_000_000:
                fl.warn(f"Only {locked:.0f}% of liquidity is locked or burned; the LP owner could pull it.")
    trusted = is_trusted(data.get("gp"), data.get("rc"))
    if trusted and liq > 0:
        risk *= 0.4
        fl.info("Recognised token (" + ", ".join(trusted) + "): on-chain liquidity is only part of its trading volume, risk discounted.")
    age = pair_age_hours(data["dex"]) if "dex" in data else None
    if age is not None and liq > 0:
        ev.append(("Pair age", age_text(age).replace(" ago", "")))
        if age < NEW_PAIR_HOURS:
            risk += NEW_PAIR_RISK
            fl.warn(f"Pair created {age_text(age)}")
        elif age < YOUNG_PAIR_HOURS:
            risk += YOUNG_PAIR_RISK
            fl.info(f"Pair created {age_text(age)}")
    if errs:
        ev.append(("Unavailable sources", ", ".join(e.source for e in errs)))
    summary = (f"No liquidity found." if liq <= 0 else
               f"{usd(liq)} of liquidity, " + (f"{locked:.0f}% locked or burned." if locked is not None
                                               else "lock status unknown."))
    return result(CHECK, "ok", summary, risk, ev, sources, fl.items)
