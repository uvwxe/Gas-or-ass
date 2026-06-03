import httpx
from config import RUGCHECK_BASE, DEXSCREENER_BASE


async def check_social_score(chain: str, address: str, client: httpx.AsyncClient) -> dict:
    if chain == "solana":
        return await _check_social_solana(address, client)
    return await _check_social_ethereum(address, client)


async def _check_social_solana(address: str, client: httpx.AsyncClient) -> dict:
    try:
        r = await client.get(f"{RUGCHECK_BASE}/tokens/{address}/report", timeout=10)
        r.raise_for_status()
        data = r.json()
        token_meta = data.get("tokenMeta", {}) or data.get("token", {})
        score = 0
        reasons = []

        website = token_meta.get("website", "") or token_meta.get("extensions", {}).get("website", "")
        twitter = token_meta.get("twitter", "") or token_meta.get("extensions", {}).get("twitter", "")
        telegram = token_meta.get("telegram", "") or token_meta.get("extensions", {}).get("telegram", "")

        if not website and not twitter and not telegram:
            return {"status": "ok", "score": 30, "detail": "No social media or website found — high risk"}

        if website:
            reasons.append("website")
        else:
            score += 15
        if twitter:
            reasons.append("Twitter")
        else:
            score += 10
        if telegram:
            reasons.append("Telegram")
        else:
            score += 5

        if reasons:
            return {"status": "ok", "score": score, "detail": f"Social presence: {', '.join(reasons)}"}
        return {"status": "ok", "score": 30, "detail": "No verifiable social accounts"}
    except httpx.HTTPStatusError as e:
        return {"status": "error", "score": 0, "detail": f"Could not check social score: HTTP {e.response.status_code}"}
    except httpx.TimeoutException:
        return {"status": "error", "score": 0, "detail": "Could not check social score: request timed out"}
    except Exception as e:
        return {"status": "error", "score": 0, "detail": f"Could not check social score: {e}"}


async def _check_social_ethereum(address: str, client: httpx.AsyncClient) -> dict:
    try:
        r = await client.get(f"{DEXSCREENER_BASE}/latest/dex/tokens/{address}", timeout=10)
        r.raise_for_status()
        data = r.json()
        pairs = data.get("pairs")
        if not pairs or len(pairs) == 0:
            return {"status": "ok", "score": 35, "detail": "Token not listed on DexScreener — likely no socials"}
        score = 0
        twitter = None
        website = None
        tg = None
        for pair in pairs:
            info = pair.get("info", {})
            if not twitter:
                twitter = info.get("socials", [{}])[0].get("url", "") if info.get("socials") else ""
            if not website:
                website = info.get("websites", [{}])[0].get("url", "") if info.get("websites") else ""
            if not tg:
                tg = info.get("socials", [{}])[1].get("url", "") if len(info.get("socials", [])) > 1 else ""

        reasons = []
        if website:
            reasons.append("website")
        else:
            score += 15
        if twitter:
            reasons.append("Twitter")
        else:
            score += 10
        if tg:
            reasons.append("Telegram")
        else:
            score += 5

        if reasons:
            return {"status": "ok", "score": score, "detail": f"Social presence: {', '.join(reasons)}"}
        return {"status": "ok", "score": 30, "detail": "No social accounts detected on paired DEX"}
    except httpx.HTTPStatusError as e:
        return {"status": "error", "score": 0, "detail": f"Could not check social score: HTTP {e.response.status_code}"}
    except httpx.TimeoutException:
        return {"status": "error", "score": 0, "detail": "Could not check social score: request timed out"}
    except Exception as e:
        return {"status": "error", "score": 0, "detail": f"Could not check social score: {e}"}
