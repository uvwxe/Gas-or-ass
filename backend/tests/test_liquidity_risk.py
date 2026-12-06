"""Liquidity curve, pair-age flag and creator-history rules (no network)."""
import asyncio
import time

import pytest

from analyzers import deployer, liquidity
from context import SourceError
from scorer import score_checks


class FakeChain:
    def __init__(self, kind): self.kind, self.id = kind, "solana" if kind == "solana" else "ethereum"
    dexscreener_id, chain_id, explorer_token_url = "solana", 1, "https://x/"


class FakeCtx:
    address = "A" * 40

    def __init__(self, liq, age_h=None, kind="solana", gp=None, rc=None, n_pairs=1):
        self.chain = FakeChain(kind)
        created = int((time.time() - age_h * 3600) * 1000) if age_h is not None else None
        self._pairs = [{"dexId": "raydium", "liquidity": {"usd": liq / n_pairs}, "pairCreatedAt": created}
                       for _ in range(n_pairs)]
        self._gp, self._rc = gp or {}, rc or {}

    async def pairs(self): return self._pairs
    async def goplus(self): return self._gp
    async def rugcheck(self): return self._rc
    async def honeypot(self): raise SourceError("honeypot.is", "down")


def run(coro): return asyncio.run(coro)


def liq_check(liq, age_h=None, rc=None):
    return run(liquidity.analyze(FakeCtx(liq, age_h, rc=rc or {"markets": []})))


@pytest.mark.parametrize("liq,lo,hi", [(0, 100, 100), (9_500, 75, 90), (18_800, 55, 70), (100_000, 25, 40),
                                       (500_000, 5, 20), (50_000_000, 0, 5)])
# liquidity fully locked/burned: depth curve (90/70/40/20/8) minus the 10 point lock bonus
def test_liquidity_curve(liq, lo, hi):
    r = liq_check(liq, age_h=24 * 400, rc={"markets": [{"lp": {"baseUSD": 1, "quoteUSD": 1, "lpLockedPct": 100}}]})
    assert lo <= r.risk <= hi, (liq, r.risk)


def test_no_liquidity_is_risk_100_warning():
    r = liq_check(0)
    assert r.risk == 100
    assert any(f.severity == "warning" and f.message.startswith("No DEX liquidity") for f in r.flags)


def test_thin_liquidity_warns_and_is_high_risk():
    r = liq_check(9_500, age_h=24 * 30)
    assert r.risk >= 85 and any(f.severity == "warning" and "Very thin" in f.message for f in r.flags)
    r = liq_check(18_800, age_h=24 * 30)
    assert r.risk >= 65 and any(f.severity == "warning" for f in r.flags)


def test_lp_lock_lowers_risk():
    locked = {"markets": [{"lp": {"baseUSD": 1, "quoteUSD": 1, "lpLockedPct": 100}}]}
    assert liq_check(30_000, 24 * 30, locked).risk < liq_check(30_000, 24 * 30, {"markets": []}).risk


def test_pair_age_flags():
    new = liq_check(500_000, age_h=6)
    assert any(f.severity == "warning" and f.message == "Pair created 6 h ago" for f in new.flags)
    assert new.risk > liq_check(500_000, age_h=24 * 400).risk
    young = liq_check(500_000, age_h=72)
    assert [f.severity for f in young.flags if f.message.startswith("Pair created")] == ["info"]
    old = liq_check(500_000, age_h=24 * 30)
    assert not [f for f in old.flags if f.message.startswith("Pair created")]


def test_fresh_thin_token_is_never_gas():
    from models import CheckResult
    liq = liq_check(9_500, age_h=6)
    checks = {k: CheckResult(label=k, status="ok", risk=5, weight=w, summary="")
              for k, w in {"trading": .25, "contract": .2, "holders": .15, "deployer": .1, "socials": .05}.items()}
    checks["liquidity"] = liq
    s = score_checks(checks)
    assert s.verdict in ("caution", "ass") and "no major red flags" not in s.summary
    assert s.summary.startswith(("Caution", "High risk")) and "very thin liquidity" in s.summary


def dep(kind, age_h, liq, gp=None, rc=None):
    return run(deployer.analyze(FakeCtx(liq, age_h, kind=kind, gp=gp, rc=rc)))


def test_creator_honeypot_history_evm():
    gp = {"creator_address": "0x" + "1" * 40, "creator_percent": "0", "honeypot_with_same_creator": "3"}
    r = dep("evm", 24 * 3, 20_000, gp=gp)
    assert r.risk >= 85 and any(f.severity == "warning" and f.floor == 60 for f in r.flags)
    s = score_checks({"deployer": r, **{k: __import__("models").CheckResult(label=k, status="ok", risk=0, weight=w, summary="")
                                         for k, w in {"trading": .25, "liquidity": .25, "contract": .2, "holders": .15, "socials": .05}.items()}})
    assert s.verdict == "ass" and s.score >= 60 and "honeypot" in s.summary


def test_creator_history_softened_for_established_token():
    gp = {"creator_address": "0x" + "1" * 40, "creator_percent": "0", "honeypot_with_same_creator": "3"}
    r = dep("evm", 24 * 700, 5_000_000, gp=gp)
    assert r.risk == 40 and r.flags[0].severity == "warning" and r.flags[0].discounted and not r.flags[0].floor


def test_creator_rug_history_solana():
    rc = {"creator": "Cre4t0r", "risks": [{"name": "Creator history of rugged tokens", "level": "danger", "value": ""}]}
    r = dep("solana", 5, 18_000, rc=rc)
    assert r.risk >= 85 and any(f.severity == "warning" and f.floor == 60 for f in r.flags)
