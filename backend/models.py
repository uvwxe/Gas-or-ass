from enum import Enum
from pydantic import BaseModel


class Verdict(str, Enum):
    gas = "gas"
    caution = "caution"
    ass = "ass"


class ThermalZone(str, Enum):
    teal = "teal"
    yellow = "yellow"
    coral = "coral"


class CheckResult(BaseModel):
    status: str
    score: int
    detail: str


class AnalysisResponse(BaseModel):
    liquidity_lock: CheckResult
    holder_concentration: CheckResult
    honeypot: CheckResult
    contract_renounced: CheckResult
    dev_activity: CheckResult
    social_score: CheckResult


class CheckResponse(BaseModel):
    address: str
    chain: str
    verdict: Verdict
    score: int
    thermal_zone: ThermalZone
    checks: AnalysisResponse
    share_url: str


class ErrorResponse(BaseModel):
    error: str
    detail: str


class DetectRequest(BaseModel):
    address: str


class DetectResponse(BaseModel):
    address: str
    chain: str | None
    valid: bool
