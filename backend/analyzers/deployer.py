"""Deployer: creator's stake and history."""
from __future__ import annotations

from context import DataContext, SourceError
from models import CheckResult

from .base import (ZERO_ADDRS, Flags, creator_rug_risk, failed, gather_sources, is_trusted, num, pair_age_hours,
                   pct, result, src_goplus, src_rugcheck, unavailable)

CHECK = "deployer"
HISTORY_RISK = 90          # creator has rugged / deployed honeypots before
ESTABLISHED_RISK = 40      # same, for an established token (the history is old news)
HISTORY_FLOOR = 60         # overall score floor for a non-established token whose creator has a rug history
ESTABLISHED_LIQ, ESTABLISHED_DAYS = 1_000_000, 180


def _stake_risk(p: float) -> float:
    return 0 if p < 1 else 10 if p < 5 else 30 if p < 15 else 55 if p < 30 else 80


async def analyze(ctx: DataContext) -> CheckResult:
    sol = ctx.chain.kind == "solana"
    fetch = dict(gp=ctx.goplus())
    if sol:
        fetch["rc"] = ctx.rugcheck()
    data, errs = await gather_sources(**fetch)
    sources = [src_goplus(ctx)] + ([src_rugcheck(ctx)] if sol else [])
    if not data:
        return failed(CHECK, errs, sources)
    gp, rc = data.get("gp") or {}, data.get("rc") or {}
    fl, ev = Flags(CHECK), []
    risk = 0.0
    try:
        pairs = await ctx.pairs()      # only used to tell established tokens from fresh ones
    except SourceError:
        pairs = []
    liq = sum(num((p.get("liquidity") or {}).get("usd"), 0) or 0 for p in pairs)
    age = pair_age_hours(pairs)
    established = bool(is_trusted(gp, rc)) or (
        liq >= ESTABLISHED_LIQ and age is not None and age >= ESTABLISHED_DAYS * 24)

    def history(msg: str) -> float:
        """Creator rug/honeypot history: high risk and a warning with a score floor, softened when established."""
        if established:
            fl.warn(msg + " (established token, risk reduced)", discounted=True)
            return ESTABLISHED_RISK
        fl.warn(msg, floor=HISTORY_FLOOR)
        return HISTORY_RISK

    if sol:
        creator = (rc.get("creator") if rc else None) or next(
            (c.get("address") for c in (gp.get("creators") or []) if isinstance(c, dict)), None)
        if not creator:
            return unavailable(CHECK, "Creator address is not reported for this token.", sources)
        ev.append(("Creator", creator))
        stake = None
        if rc:
            supply = num((rc.get("token") or {}).get("supply"))
            bal = num(rc.get("creatorBalance"))
            if supply and bal is not None:
                stake = bal / supply * 100
        ev.append(("Creator holds", pct(stake, 2) if stake is not None else "unknown"))
        if rc and rc.get("rugged"):
            fl.crit("RugCheck marks this token as rugged.")
            risk = 100
        for r in (rc.get("risks") or []) if rc else []:
            if creator_rug_risk(r):
                ev.append(("Creator history", r.get("name") or "rugged tokens"))
                risk = max(risk, history("Creator has a history of rugged tokens (RugCheck)"))
                break
        past = rc.get("creatorTokens") if rc else None
        if isinstance(past, list):
            ev.append(("Other tokens by creator", str(len(past))))
    else:
        creator = (gp.get("creator_address") or "").lower()
        if creator in ZERO_ADDRS:
            return unavailable(CHECK, "Creator address is not reported for this token.", sources)
        ev.append(("Creator", creator))
        cp = num(gp.get("creator_percent"))
        stake = cp * 100 if cp is not None else None
        ev.append(("Creator holds", pct(stake, 2) if stake is not None else "unknown"))
        op = num(gp.get("owner_percent"))
        if op is not None:
            ev.append(("Owner holds", pct(op * 100, 2)))
        hsc = num(gp.get("honeypot_with_same_creator"))
        if hsc is not None:
            ev.append(("Honeypots by same creator", str(int(hsc))))
            if hsc > 0:
                risk = max(risk, history(f"Creator has deployed {int(hsc)} other honeypot(s)"))

    if stake is not None:
        risk = max(risk, _stake_risk(stake)) if risk >= 40 else risk + _stake_risk(stake)
        if stake >= 15:
            fl.warn(f"Creator still holds {stake:.0f}% of supply and could dump it.")
    if errs:
        ev.append(("Unavailable sources", ", ".join(e.source for e in errs)))
    summary = (f"Creator holds {pct(stake, 2)} of supply." if stake is not None else "Creator stake unknown.")
    if risk >= 100 and sol and rc.get("rugged"):
        summary = "Flagged as rugged by RugCheck."
    elif any(f.floor or f.discounted for f in fl.items):
        summary += " Creator has a rug or honeypot history."
    return result(CHECK, "ok", summary, risk, ev, sources, fl.items)
