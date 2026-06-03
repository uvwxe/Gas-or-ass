import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from models import CheckResponse, AnalysisResponse, ErrorResponse, CheckResult, Verdict, ThermalZone, DetectRequest, DetectResponse
from database import get_cached_result, save_result, get_daily_checks, increment_daily_checks
from utils.cache import is_cache_valid
from utils.rate_limit import check_rate_limit
from utils.chain_resolver import validate_address, detect_chain
from config import CACHE_TTL_SECONDS, FREE_CHECKS_PER_DAY

from analyzers.liquidity import check_liquidity_lock
from analyzers.holders import check_holder_concentration
from analyzers.honeypot import check_honeypot
from analyzers.contract import check_contract_renounced
from analyzers.dev_wallet import check_dev_activity
from analyzers.social import check_social_score
from scorer import compute_score
import hashlib
import asyncio

router = APIRouter(tags=["check"])

def get_session_id(request: Request) -> str:
    x_session = request.headers.get("x-session-id")
    return x_session or "anon"

def get_ip_hash(request: Request) -> str:
    ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "unknown")
    return hashlib.sha256(ip.encode()).hexdigest()[:16]


@router.post("/detect", response_model=DetectResponse)
async def detect(request: Request, body: DetectRequest):
    chain = detect_chain(body.address)
    return DetectResponse(
        address=body.address,
        chain=chain,
        valid=chain is not None
    )


async def _run_checks(chain: str, address: str, request: Request) -> CheckResponse:
    DB = request.app.state.db
    session_id = get_session_id(request)
    ip_hash = get_ip_hash(request)

    cached = await get_cached_result(DB, address, chain)
    if cached and is_cache_valid(cached["cached_at"]):
        import json
        return json.loads(cached["result_json"])

    allowed, remaining = await get_daily_checks(DB, session_id, ip_hash)
    if not allowed:
        raise HTTPException(429, detail=f"Free limit reached ({FREE_CHECKS_PER_DAY}/day). Upgrade to premium.")

    async with httpx.AsyncClient(timeout=10.0) as client:
        results = await asyncio.gather(
            check_liquidity_lock(chain, address, client),
            check_holder_concentration(chain, address, client),
            check_honeypot(chain, address, client),
            check_contract_renounced(chain, address, client),
            check_dev_activity(chain, address, client),
            check_social_score(chain, address, client),
            return_exceptions=True
        )

    keys = ["liquidity_lock", "holder_concentration", "honeypot", "contract_renounced", "dev_activity", "social_score"]
    checks_dict = {}
    for i, key in enumerate(keys):
        result = results[i]
        if isinstance(result, Exception):
            checks_dict[key] = CheckResult(status="error", score=0, detail=f"Analysis failed: {str(result)}")
        else:
            checks_dict[key] = CheckResult(**result)

    analysis = AnalysisResponse(**checks_dict)
    total_score, thermal_zone, verdict = compute_score(analysis)

    response = CheckResponse(
        address=address,
        chain=chain,
        verdict=verdict,
        score=total_score,
        thermal_zone=thermal_zone,
        checks=analysis,
        share_url=f"https://github.com/uvwxe/Gas-or-ass#-check-any-token-{chain}-{address}"
    )

    import json
    await save_result(DB, address, chain, response.model_dump_json())
    await increment_daily_checks(DB, session_id, ip_hash)

    return response


@router.get("/check/{chain}/{address}", response_model=CheckResponse)
async def check_token_get(chain: str, address: str, request: Request):
    chain = chain.lower()
    if chain not in ("ethereum", "solana"):
        raise HTTPException(400, detail="Chain must be 'ethereum' or 'solana'")
    if not validate_address(chain, address):
        raise HTTPException(400, detail=f"Invalid {chain} address format")
    return await _run_checks(chain, address, request)


class CheckRequest(BaseModel):
    address: str


@router.post("/check", response_model=CheckResponse)
async def check_token_post(request: Request, body: CheckRequest):
    address = body.address.strip()
    chain = detect_chain(address)
    if chain is None:
        raise HTTPException(400, detail="Unknown address format — must be a valid Ethereum (0x...) or Solana (base58) address")
    return await _run_checks(chain, address, request)
