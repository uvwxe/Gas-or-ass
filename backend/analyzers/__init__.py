"""Analyzers: each module exposes `async def analyze(ctx) -> CheckResult`."""
from __future__ import annotations

import asyncio
import logging

from context import DataContext
from models import CheckResult

from . import contract, deployer, holders, liquidity, socials, trading
from .base import LABELS, WEIGHTS, result

log = logging.getLogger("gasorass.analyzers")

ANALYZERS = {
    "trading": trading.analyze,
    "liquidity": liquidity.analyze,
    "contract": contract.analyze,
    "holders": holders.analyze,
    "deployer": deployer.analyze,
    "socials": socials.analyze,
}


async def _safe(key: str, fn, ctx: DataContext) -> CheckResult:
    try:
        return await fn(ctx)
    except Exception as e:  # never leak details (may contain URLs/keys); log the type only
        log.error("analyzer %s crashed: %s", key, type(e).__name__)
        return result(key, "error", "This check hit an unexpected internal error.")


async def run_all(ctx: DataContext) -> dict[str, CheckResult]:
    keys = list(ANALYZERS)
    out = await asyncio.gather(*(_safe(k, ANALYZERS[k], ctx) for k in keys))
    return dict(zip(keys, out))
