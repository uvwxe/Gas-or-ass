import httpx
from config import ETHERSCAN_API_KEY, RUGCHECK_BASE, DEXSCREENER_BASE


async def check_dev_activity(chain: str, address: str, client: httpx.AsyncClient) -> dict:
    if chain == "solana":
        return await _check_dev_solana(address, client)
    return await _check_dev_ethereum(address, client)


async def _check_dev_solana(address: str, client: httpx.AsyncClient) -> dict:
    try:
        r = await client.get(f"{RUGCHECK_BASE}/tokens/{address}/report", timeout=10)
        r.raise_for_status()
        data = r.json()
        creator = data.get("creator", "")
        if not creator:
            return {"status": "ok", "score": 25, "detail": "No creator wallet data available"}
        r2 = await client.get(f"{RUGCHECK_BASE}/tokens/{address}/report/summary", timeout=10)
        r2.raise_for_status()
        data2 = r2.json()
        token_risks = data2.get("risks", [])
        rugpull_score = data2.get("score", 0)
        if rugpull_score > 50:
            return {"status": "ok", "score": 45, "detail": f"Creator flagged: rugpull score {rugpull_score}/100"}
        if rugpull_score > 20:
            return {"status": "ok", "score": 25, "detail": f"Creator has moderate rugpull score: {rugpull_score}/100"}
        if len(token_risks) > 3:
            return {"status": "ok", "score": 30, "detail": f"Multiple risk flags: {len(token_risks)} warnings"}
        if len(token_risks) > 0:
            return {"status": "ok", "score": 15, "detail": f"{len(token_risks)} risk warning(s) on token"}
        return {"status": "ok", "score": 5, "detail": "No suspicious dev activity detected"}
    except httpx.HTTPStatusError as e:
        return {"status": "error", "score": 0, "detail": f"Could not check dev activity: HTTP {e.response.status_code}"}
    except httpx.TimeoutException:
        return {"status": "error", "score": 0, "detail": "Could not check dev activity: request timed out"}
    except Exception as e:
        return {"status": "error", "score": 0, "detail": f"Could not check dev activity: {e}"}


async def _check_dev_ethereum(address: str, client: httpx.AsyncClient) -> dict:
    try:
        r = await client.get(f"{DEXSCREENER_BASE}/latest/dex/tokens/{address}", timeout=10)
        r.raise_for_status()
        data = r.json()
        pairs = data.get("pairs")
        if not pairs or len(pairs) == 0:
            return {"status": "ok", "score": 30, "detail": "No trading pairs — token may not be launched yet"}

        created_at = None
        for pair in pairs:
            pair_created = pair.get("pairCreatedAt")
            if pair_created:
                if created_at is None or pair_created < created_at:
                    created_at = pair_created

        if not created_at:
            tx_list = []
            for pair in pairs:
                tx = pair.get("txns", {})
                buys = tx.get("h1", {}).get("buys", 0)
                sells = tx.get("h1", {}).get("sells", 0)
                tx_list.append({"buys": buys, "sells": sells})
            total_buys = sum(t["buys"] for t in tx_list)
            total_sells = sum(t["sells"] for t in tx_list)
            if total_buys > 0 and total_sells == 0:
                return {"status": "ok", "score": 15, "detail": "Buy-only activity — early stage or controlled trading"}
            ratio = total_sells / max(total_buys, 1)
            if ratio < 0.1:
                return {"status": "ok", "score": 10, "detail": f"Low sell activity — {total_sells} sells vs {total_buys} buys"}
            if ratio > 2:
                return {"status": "ok", "score": 35, "detail": f"High sell pressure — {total_sells} sells vs {total_buys} buys"}
            return {"status": "ok", "score": 10, "detail": f"Balanced: {total_sells} sells vs {total_buys} buys"}
        return {"status": "ok", "score": 10, "detail": "Normal trading activity detected"}
    except httpx.HTTPStatusError as e:
        return {"status": "error", "score": 0, "detail": f"Could not check dev activity: HTTP {e.response.status_code}"}
    except httpx.TimeoutException:
        return {"status": "error", "score": 0, "detail": "Could not check dev activity: request timed out"}
    except Exception as e:
        return {"status": "error", "score": 0, "detail": f"Could not check dev activity: {e}"}
