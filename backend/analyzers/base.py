"""Shared helpers for analyzers."""
from __future__ import annotations

from typing import Any, Iterable, Optional

from context import SourceError
from models import RECOGNISED_PREFIX, CheckResult, Evidence, Flag, Source  # noqa: F401

WEIGHTS = {"trading": 0.25, "liquidity": 0.25, "contract": 0.20, "holders": 0.15,
           "deployer": 0.10, "socials": 0.05}
LABELS = {"trading": "Trading", "liquidity": "Liquidity", "contract": "Contract",
          "holders": "Holders", "deployer": "Deployer", "socials": "Socials"}

ZERO_ADDRS = {"", "0x0000000000000000000000000000000000000000",
              "0x000000000000000000000000000000000000dead",
              "0xdead000000000000000000000000000000000000",
              "11111111111111111111111111111111"}


def num(x: Any, default: Optional[float] = None) -> Optional[float]:
    if x is None or x == "":
        return default
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def flag01(d: dict, key: str) -> Optional[bool]:
    """GoPlus style "0"/"1" string -> bool; None when the field is absent or empty."""
    v = d.get(key)
    if v is None or v == "":
        return None
    return str(v).strip() in ("1", "true", "True")


def usd(x: Optional[float]) -> str:
    if x is None:
        return "n/a"
    if x >= 1e9:
        return f"${x / 1e9:.2f}B"
    if x >= 1e6:
        return f"${x / 1e6:.2f}M"
    if x >= 1e3:
        return f"${x / 1e3:.1f}K"
    return f"${x:,.2f}"


def pct(x: Optional[float], digits: int = 1) -> str:
    return "n/a" if x is None else f"{x:.{digits}f}%"


def clamp(x: float) -> int:
    return int(max(0, min(100, round(x))))


def key_for(check: str) -> str:
    return check


def result(check: str, status: str, summary: str, risk: Optional[float] = None,
           evidence: Iterable[tuple[str, str]] = (), sources: Iterable[tuple[str, Optional[str]]] = (),
           flags: Iterable[Flag] = ()) -> CheckResult:
    return CheckResult(
        label=LABELS[check], status=status, risk=clamp(risk) if (status == "ok" and risk is not None) else None,
        weight=WEIGHTS[check], summary=summary,
        evidence=[Evidence(label=a, value=b) for a, b in evidence],
        sources=[Source(name=n, url=u) for n, u in sources], flags=list(flags))


def failed(check: str, errors: list[SourceError], sources: Iterable[tuple[str, Optional[str]]] = ()) -> CheckResult:
    """All sources for this check failed -> status error (never counts as safe)."""
    reason = "; ".join(str(e) for e in errors) or "no data"
    return result(check, "error", f"Could not be checked ({reason}).", sources=sources,
                  evidence=[(e.source, e.reason) for e in errors])


def unavailable(check: str, why: str, sources: Iterable[tuple[str, Optional[str]]] = ()) -> CheckResult:
    return result(check, "unavailable", why, sources=sources)


class Flags:
    def __init__(self, check: str):
        self.check = check
        self.items: list[Flag] = []

    def crit(self, msg: str): self.items.append(Flag(severity="critical", check=self.check, message=msg))
    def warn(self, msg: str, **kw): self.items.append(Flag(severity="warning", check=self.check, message=msg, **kw))
    def info(self, msg: str): self.items.append(Flag(severity="info", check=self.check, message=msg))


async def gather_sources(**awaitables) -> tuple[dict, list[SourceError]]:
    """Await named source fetches; return ({name: data}, [errors])."""
    import asyncio
    names = list(awaitables)
    res = await asyncio.gather(*awaitables.values(), return_exceptions=True)
    data, errs = {}, []
    for n, r in zip(names, res):
        if isinstance(r, SourceError):
            errs.append(r)
        elif isinstance(r, BaseException):
            raise r
        else:
            data[n] = r
    return data, errs


def creator_rug_risk(r: dict) -> bool:
    """RugCheck risk entry about the creator's history of rugged tokens."""
    n = str(r.get("name") or "").lower()
    return "creator" in n and "rug" in n


def pair_age_hours(pairs: list) -> Optional[float]:
    """Age in hours of the OLDEST DexScreener pair (pairCreatedAt is in ms), None when unknown."""
    import time
    created = [num(p.get("pairCreatedAt")) for p in pairs or []]
    created = [c for c in created if c]
    return max(0.0, (time.time() * 1000 - min(created)) / 3_600_000) if created else None


def is_trusted(gp: Optional[dict], rc: Optional[dict] = None) -> list[str]:
    """Reasons this is a widely recognised token (CEX listed / GoPlus trust list / Jupiter verified)."""
    why = []
    if gp:
        cex = gp.get("is_in_cex")
        if isinstance(cex, dict) and str(cex.get("listed")) == "1":
            names = ", ".join(cex.get("cex_list") or [])
            why.append(f"listed on {names}" if names else "listed on a major exchange")
        if str(gp.get("trust_list")) == "1" or str(gp.get("trusted_token")) == "1":
            why.append("on the GoPlus trusted list")
    if rc and (rc.get("verification") or {}).get("jup_verified"):
        why.append("Jupiter verified")
    return why


def src_goplus(ctx) -> tuple[str, str]:
    c = ctx.chain
    seg = "solana" if c.kind == "solana" else str(c.chain_id)
    return ("GoPlus", f"https://gopluslabs.io/token-security/{seg}/{ctx.address}")


def src_honeypot(ctx) -> tuple[str, str]:
    return ("honeypot.is", f"https://honeypot.is/{ctx.chain.id}?address={ctx.address}")


def src_dex(ctx) -> tuple[str, str]:
    return ("DexScreener", f"https://dexscreener.com/{ctx.chain.dexscreener_id}/{ctx.address}")


def src_rugcheck(ctx) -> tuple[str, str]:
    return ("RugCheck", f"https://rugcheck.xyz/tokens/{ctx.address}")


def src_explorer(ctx) -> tuple[str, str]:
    name = {"ethereum": "Etherscan", "bsc": "BscScan", "base": "BaseScan", "solana": "Solscan"}[ctx.chain.id]
    return (name, ctx.chain.explorer_token_url + ctx.address)
