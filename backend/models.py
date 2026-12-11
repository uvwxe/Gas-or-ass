"""Pydantic v2 models: the wire contract from docs/API.md."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

Severity = Literal["critical", "warning", "info"]
CheckStatus = Literal["ok", "error", "unavailable"]
Verdict = Literal["gas", "caution", "ass", "unknown"]


RECOGNISED_PREFIX = "Recognised token"   # info flags starting with this mark a recognised token (see scorer.py)


class Flag(BaseModel):
    severity: Severity
    check: str
    message: str
    # Internal scoring hints (never serialised): `discounted` warnings do not trigger score floors
    # (recognised or established tokens); `floor` is a minimum overall score this flag imposes.
    discounted: bool = Field(default=False, exclude=True)
    floor: Optional[int] = Field(default=None, exclude=True)


class Evidence(BaseModel):
    label: str
    value: str


class Source(BaseModel):
    name: str
    url: Optional[str] = None


class CheckResult(BaseModel):
    label: str
    status: CheckStatus
    risk: Optional[int] = Field(default=None, ge=0, le=100)
    weight: float
    summary: str
    evidence: list[Evidence] = Field(default_factory=list)
    sources: list[Source] = Field(default_factory=list)
    # Internal: flags raised by this check. Merged into CheckResponse.flags by the scorer.
    flags: list[Flag] = Field(default_factory=list, exclude=True)


class Market(BaseModel):
    name: Optional[str] = None
    symbol: Optional[str] = None
    price_usd: Optional[float] = None
    liquidity_usd: Optional[float] = None
    fdv_usd: Optional[float] = None
    volume_24h_usd: Optional[float] = None
    price_change_24h_pct: Optional[float] = None
    pair_count: int = 0
    pair_created_at: Optional[str] = None
    dex: Optional[str] = None
    pair_url: Optional[str] = None


class Links(BaseModel):
    explorer: Optional[str] = None
    dexscreener: Optional[str] = None
    rugcheck: Optional[str] = None


class Meta(BaseModel):
    checked_at: str
    cached: bool = False
    cache_age_seconds: int = 0
    duration_ms: int = 0


class CheckResponse(BaseModel):
    api_version: int = 2
    address: str
    chain: str
    verdict: Verdict
    score: Optional[int] = None
    confidence: float
    summary: str
    flags: list[Flag]
    market: Optional[Market] = None
    checks: dict[str, CheckResult]
    links: Links
    meta: Meta


class CheckRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    address: str
    chain: Optional[str] = None
    refresh: bool = False


class DetectRequest(BaseModel):
    address: str


class DetectResponse(BaseModel):
    address: str
    kind: Optional[Literal["evm", "solana"]] = None
    valid: bool


class RecentItem(BaseModel):
    address: str
    chain: str
    verdict: Verdict
    score: Optional[int] = None
    symbol: Optional[str] = None
    checked_at: str
