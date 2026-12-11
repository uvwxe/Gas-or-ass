"""Scoring rules from docs/API.md. A check that did not return status "ok" is excluded, never scored 0."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Optional

from models import RECOGNISED_PREFIX, CheckResult, Flag

_SEV_ORDER = {"critical": 0, "warning": 1, "info": 2}
GAS_MAX = 30      # score < 30 -> gas
ASS_MIN = 60      # score >= 60 -> ass
MIN_CONFIDENCE = 0.5
CRITICAL_FLOOR = 80


@dataclass
class Scored:
    verdict: str
    score: Optional[int]
    confidence: float
    summary: str
    flags: list[Flag]


def collect_flags(checks: Mapping[str, CheckResult]) -> list[Flag]:
    flags = [f for c in checks.values() for f in c.flags]
    return sorted(flags, key=lambda f: _SEV_ORDER[f.severity])  # stable: keeps check order within a severity


WARNING_FLOOR = 30       # any non-discounted warning -> at least caution
TWO_WARNINGS_FLOOR = 45   # 2 warnings, or "No DEX liquidity found" alone
MANY_WARNINGS = 3
MANY_WARNINGS_FLOOR = 60  # 3+ warnings, or no liquidity plus another warning -> at least ass
NO_LIQUIDITY_MSG = "No DEX liquidity"


def _is_recognised(flags: list[Flag]) -> bool:
    return any(f.severity == "info" and f.message.startswith(RECOGNISED_PREFIX) for f in flags)


def active_warnings(flags: list[Flag]) -> list[Flag]:
    """Warnings that count towards floors: those not marked `discounted` by an analyzer (established token).
    (Recognised tokens have all their warnings demoted to info before this is called.)"""
    return [f for f in flags if f.severity == "warning" and not f.discounted]


def floor_for(flags: list[Flag]) -> int:
    warns = active_warnings(flags)
    floor = 0
    if warns:
        floor = WARNING_FLOOR
        no_liq = any(f.message.startswith(NO_LIQUIDITY_MSG) for f in warns)
        if len(warns) >= 2 or no_liq:
            floor = TWO_WARNINGS_FLOOR
        if len(warns) >= MANY_WARNINGS or (no_liq and len(warns) >= 2):
            floor = MANY_WARNINGS_FLOOR
        floor = max([floor] + [f.floor for f in warns if f.floor])
    return floor


def score_checks(checks: Mapping[str, CheckResult]) -> Scored:
    flags = collect_flags(checks)
    if _is_recognised(flags):   # CEX listed / trusted list / Jupiter verified: warnings are informational only
        flags = [f.model_copy(update={"severity": "info"}) if f.severity == "warning" else f for f in flags]
        flags.sort(key=lambda f: _SEV_ORDER[f.severity])
    ok = [c for c in checks.values() if c.status == "ok" and c.risk is not None]
    confidence = round(sum(c.weight for c in ok), 4)
    base: Optional[int] = None
    if confidence > 0:
        base = round(sum(c.risk * c.weight for c in ok) / confidence)

    critical = [f for f in flags if f.severity == "critical"]
    if critical:
        verdict, score = "ass", max(CRITICAL_FLOOR, base or 0)
    elif confidence < MIN_CONFIDENCE:
        verdict, score = "unknown", None
    else:
        score = max(base, floor_for(flags))
        verdict = "gas" if score < GAS_MAX else "caution" if score < ASS_MIN else "ass"
    return Scored(verdict, score, round(confidence, 2), _summary(verdict, score, checks, flags, critical), flags)


def _phrase(msg: str) -> str:
    """Flag message -> lower-case clause without the final full stop."""
    msg = msg.strip().rstrip(".")
    return msg[0].lower() + msg[1:] if len(msg) > 1 and msg[1].islower() else msg


def _top(flags: list[Flag], n: int = 3) -> str:
    """Top flags (already ordered critical, warning) as 'a; b; c'."""
    parts = [_phrase(f.message) for f in flags[:n]]
    if len(flags) > n:
        parts.append(f"{len(flags) - n} more")
    return "; ".join(parts)


def _summary(verdict, score, checks, flags, critical) -> str:
    warnings = [f for f in flags if f.severity == "warning"]
    serious = critical + warnings
    if verdict == "ass":
        why = _top(serious) if serious else _riskiest(checks)
        return f"High risk ({score}/100): {why}."
    if verdict == "unknown":
        bad = [c.label for c in checks.values() if c.status != "ok"]
        return ("Not enough data to judge: " + ", ".join(bad) + " could not be checked. Try again shortly."
                if bad else "Not enough data to judge this token.")
    if verdict == "caution":
        why = _top(serious) if serious else _riskiest(checks)
        return f"Caution ({score}/100): {why}."
    if warnings:   # gas, but a discounted (recognised or established token) warning is present
        return f"Low risk ({score}/100), but note: {_top(warnings)}."
    note = " (some checks unavailable)" if any(c.status != "ok" for c in checks.values()) else ""
    return f"Looks fine ({score}/100): no major red flags found{note}."


def _riskiest(checks) -> str:
    ok = [c for c in checks.values() if c.status == "ok" and c.risk is not None]
    if not ok:
        return "insufficient data."
    c = max(ok, key=lambda c: c.risk * c.weight)
    return f"{c.label.lower()}: {c.summary}"
