import httpx
from config import ETHERSCAN_API_KEY, SOLSCAN_API_KEY, BIRDEYE_API_KEY, RUGCHECK_BASE, DEXSCREENER_BASE, BIRDEYE_BASE


async def check_liquidity_lock(chain: str, address: str, client: httpx.AsyncClient) -> dict:
    if chain == "solana":
        return await _check_liquidity_solana(address, client)
    return await _check_liquidity_ethereum(address, client)


async def _check_liquidity_solana(address: str, client: httpx.AsyncClient) -> dict:
    try:
        r = await client.get(f"{RUGCHECK_BASE}/tokens/{address}/report", timeout=10)
        r.raise_for_status()
        data = r.json()
        markets = data.get("markets", [])
        if not markets:
            return {"status": "ok", "score": 25, "detail": "No liquidity data found"}
        first_market = markets[0]
        lp = first_market.get("lp", {})
        if not lp:
            return {"status": "ok", "score": 25, "detail": "No liquidity pool data found"}
        lp_locked = lp.get("lpLocked", False)
        if lp_locked:
            return {"status": "ok", "score": 0, "detail": "LP tokens locked"}
        unlock_time = lp.get("lpUnlockTime")
        if unlock_time:
            return {"status": "ok", "score": 30, "detail": f"LP tokens not locked — unlock time: {unlock_time}"}
        return {"status": "ok", "score": 40, "detail": "LP tokens unlocked — dev can pull liquidity"}
    except httpx.HTTPStatusError as e:
        return {"status": "error", "score": 0, "detail": f"Could not check liquidity: HTTP {e.response.status_code}"}
    except httpx.TimeoutException:
        return {"status": "error", "score": 0, "detail": "Could not check liquidity: request timed out"}
    except Exception as e:
        return {"status": "error", "score": 0, "detail": f"Could not check liquidity: {e}"}


async def _check_liquidity_ethereum(address: str, client: httpx.AsyncClient) -> dict:
    try:
        r = await client.get(f"{DEXSCREENER_BASE}/latest/dex/tokens/{address}", timeout=10)
        r.raise_for_status()
        data = r.json()
        pairs = data.get("pairs")
        if not pairs or not isinstance(pairs, list) or len(pairs) == 0:
            return {"status": "ok", "score": 40, "detail": "No trading pairs found — no liquidity detected"}
        total_liquidity = 0.0
        for pair in pairs:
            liq = pair.get("liquidity", {})
            usd = liq.get("usd", 0)
            if usd is not None:
                total_liquidity += float(usd)
        if total_liquidity > 10000:
            return {"status": "ok", "score": 10, "detail": f"Deep liquidity: ${total_liquidity:,.0f} across {len(pairs)} pairs"}
        elif total_liquidity > 0:
            return {"status": "ok", "score": 30, "detail": f"Low liquidity: ${total_liquidity:,.0f} — easy to manipulate price"}
        return {"status": "ok", "score": 40, "detail": "No liquidity found across any pair"}
    except httpx.HTTPStatusError as e:
        return {"status": "error", "score": 0, "detail": f"Could not check liquidity: HTTP {e.response.status_code}"}
    except httpx.TimeoutException:
        return {"status": "error", "score": 0, "detail": "Could not check liquidity: request timed out"}
    except Exception as e:
        return {"status": "error", "score": 0, "detail": f"Could not check liquidity: {e}"}
