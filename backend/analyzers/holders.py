"""Holders: concentration of supply among non-infrastructure wallets."""
from __future__ import annotations

from typing import Optional

from context import DataContext
from models import CheckResult

from .base import (ZERO_ADDRS, Flags, failed, flag01, gather_sources, is_trusted, num, pct, result,
                   src_goplus, src_rugcheck, unavailable)

CHECK = "holders"
_INFRA_TAGS = ("burn", "null", "dead", "lock", "pool", "pair", "uniswap", "pancake", "raydium", "orca",
               "meteora", "vault", "bridge", "staking", "dex", "amm", "liquidity")


def _top1_risk(p: float) -> float:
    return 0 if p < 5 else 10 if p < 10 else 30 if p < 20 else 50 if p < 30 else 75 if p < 50 else 95


def _top10_risk(p: float) -> float:
    return 0 if p < 25 else 15 if p < 40 else 35 if p < 55 else 55 if p < 70 else 75 if p < 85 else 90


def _evm_rows(gp: dict) -> tuple[list[tuple[str, float, bool]], int]:
    """[(address, percent_of_supply, excluded)] and number excluded."""
    lp_addrs = {str(h.get("address", "")).lower() for h in gp.get("lp_holders") or []}
    rows, ex = [], 0
    for h in gp.get("holders") or []:
        addr = str(h.get("address", "")).lower()
        pc = (num(h.get("percent")) or 0) * 100
        tag = (h.get("tag") or "").lower()
        excluded = (addr in ZERO_ADDRS or addr in lp_addrs or bool(flag01(h, "is_locked"))
                    or any(t in tag for t in _INFRA_TAGS) or (bool(tag) and bool(h.get("is_contract"))))
        ex += excluded
        rows.append((addr, pc, excluded))
    return rows, ex


def _sol_rows(rc: dict, gp: dict) -> tuple[list[tuple[str, float, bool]], int]:
    rows, ex = [], 0
    if rc and rc.get("topHolders"):
        known = rc.get("knownAccounts") or {}
        lockers = set((rc.get("lockers") or {}).keys()) | set((rc.get("lockerOwners") or {}).keys())
        for h in rc["topHolders"]:
            addr = h.get("owner") or h.get("address") or ""
            excluded = (h.get("address") in known or addr in known or addr in lockers
                        or h.get("address") in lockers or addr in ZERO_ADDRS)
            ex += excluded
            rows.append((addr, num(h.get("pct"), 0) or 0, excluded))
        return rows, ex
    for h in (gp or {}).get("holders") or []:
        addr = h.get("account") or h.get("token_account") or ""
        tag = (h.get("tag") or "").lower()
        excluded = bool(flag01(h, "is_locked")) or any(t in tag for t in _INFRA_TAGS) or addr in ZERO_ADDRS
        ex += excluded
        rows.append((addr, (num(h.get("percent")) or 0) * 100, excluded))
    return rows, ex


async def analyze(ctx: DataContext) -> CheckResult:
    sol = ctx.chain.kind == "solana"
    fetch = dict(gp=ctx.goplus())
    fetch["rc" if sol else "hp"] = ctx.rugcheck() if sol else ctx.honeypot()
    data, errs = await gather_sources(**fetch)
    sources = [src_goplus(ctx)] + ([src_rugcheck(ctx)] if sol else [])
    if "gp" not in data and "rc" not in data:
        return failed(CHECK, errs, sources)
    gp, rc = data.get("gp") or {}, data.get("rc") or {}
    hp = data.get("hp") or {}
    rows, n_ex = _sol_rows(rc, gp) if sol else _evm_rows(gp)
    count = None
    for v in ((rc or {}).get("totalHolders"), (hp.get("token") or {}).get("totalHolders"), (gp or {}).get("holder_count")):
        if num(v) is not None and num(v) > 0:
            count = int(num(v))
            break
    kept = sorted((r for r in rows if not r[2]), key=lambda r: r[1], reverse=True)
    if not kept:
        return unavailable(CHECK, "No holder distribution data is available for this token.", sources)

    top1 = kept[0][1]
    top10 = sum(r[1] for r in kept[:10])
    fl, ev = Flags(CHECK), []
    ev.append(("Top holder (excl. LP/burn/locked)", f"{pct(top1)} ({kept[0][0][:6]}…{kept[0][0][-4:]})"))
    ev.append((f"Top {min(10, len(kept))} holders (excl. LP/burn/locked)", pct(top10)))
    if n_ex:
        ev.append(("Excluded from ranking", f"{n_ex} pool/burn/locked address(es)"))
    ev.append(("Holder count", f"{count:,}" if count else "unknown"))
    for i, r in enumerate(kept[:3], 1):
        ev.append((f"#{i} wallet", f"{pct(r[1], 2)}  {r[0]}"))

    risk = max(_top1_risk(top1), _top10_risk(top10))
    if count is not None and count < 100:
        risk += 30
        fl.warn(f"Only {count} holders.")
    elif count is not None and count < 1000:
        risk += 15
    if top1 >= 30:
        fl.warn(f"One wallet holds {top1:.0f}% of supply (excluding pools and burns).")
    elif top10 >= 70:
        fl.warn(f"Top 10 wallets hold {top10:.0f}% of supply.")
    trusted = is_trusted(gp, rc)
    if trusted:
        risk *= 0.4
        fl.info("Recognised token (" + ", ".join(trusted) + "): concentration risk discounted (large wallets are likely exchanges/treasuries).")
    if len(rows) < 10:
        ev.append(("Note", f"source lists only top {len(rows)} holders"))
    if errs:
        ev.append(("Unavailable sources", ", ".join(e.source for e in errs)))
    summary = f"Top holder owns {pct(top1)} and the top 10 own {pct(top10)} of supply" + (
        f" across {count:,} holders." if count else ".")
    return result(CHECK, "ok", summary, risk, ev, sources, fl.items)
