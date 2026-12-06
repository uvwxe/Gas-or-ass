"""Socials: website and social links listed on DexScreener."""
from __future__ import annotations

from context import DataContext, SourceError
from models import CheckResult

from .base import Flags, failed, result, src_dex, unavailable

CHECK = "socials"


async def analyze(ctx: DataContext) -> CheckResult:
    sources = [src_dex(ctx)]
    try:
        pairs = await ctx.pairs()
    except SourceError as e:
        return failed(CHECK, [e], sources)
    if not pairs:
        return unavailable(CHECK, "No DEX pairs, so no listed socials to check.", sources)
    websites: list[str] = []
    socials: dict[str, str] = {}
    for p in pairs:
        info = p.get("info") or {}
        for w in info.get("websites") or []:
            if w.get("url") and w["url"] not in websites:
                websites.append(w["url"])
        for s in info.get("socials") or []:
            t = (s.get("type") or "").lower()
            if t and s.get("url") and t not in socials:
                socials[t] = s["url"]
    risk = 85.0
    ev = []
    if websites:
        risk -= 35
        ev.append(("Website", websites[0]))
    else:
        ev.append(("Website", "none listed"))
    for t, pts in (("twitter", 25), ("telegram", 15)):
        if t in socials or (t == "twitter" and "x" in socials):
            risk -= pts
            ev.append((t.capitalize(), socials.get(t) or socials.get("x")))
        else:
            ev.append((t.capitalize(), "none listed"))
    others = [t for t in socials if t not in ("twitter", "x", "telegram")]
    if others:
        risk -= 10
        ev.append(("Other socials", ", ".join(sorted(others))))
    fl = Flags(CHECK)
    if not websites and not socials:
        fl.info("No website or social links are listed on DexScreener.")
        summary = "No website or socials listed."
    else:
        summary = f"{'Website' if websites else 'No website'} and {len(socials)} social link(s) listed."
    return result(CHECK, "ok", summary, risk, ev, sources, fl.items)
