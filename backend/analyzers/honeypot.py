import httpx
from config import RUGCHECK_BASE, DEXSCREENER_BASE


async def check_honeypot(chain: str, address: str, client: httpx.AsyncClient) -> dict:
    if chain == "solana":
        return await _check_honeypot_solana(address, client)
    return await _check_honeypot_ethereum(address, client)


async def _check_honeypot_solana(address: str, client: httpx.AsyncClient) -> dict:
    try:
        r = await client.get(f"{RUGCHECK_BASE}/tokens/{address}/report", timeout=10)
        r.raise_for_status()
        data = r.json()
        risks = data.get("risks", [])
        for risk in risks:
            if risk.get("name", "").lower() in ("freeze authority still enabled", "large lp providers unlocked"):
                return {"status": "ok", "score": 35, "detail": f"Honeypot risk detected: {risk['name']}"}
        if data.get("freezeAuthority"):
            return {"status": "ok", "score": 45, "detail": "Freeze authority enabled — tokens can be frozen"}
        return {"status": "ok", "score": 5, "detail": "No honeypot indicators found"}
    except httpx.HTTPStatusError as e:
        return {"status": "error", "score": 0, "detail": f"Could not check honeypot: HTTP {e.response.status_code}"}
    except httpx.TimeoutException:
        return {"status": "error", "score": 0, "detail": "Could not check honeypot: request timed out"}
    except Exception as e:
        return {"status": "error", "score": 0, "detail": f"Could not check honeypot: {e}"}


async def _check_honeypot_ethereum(address: str, client: httpx.AsyncClient) -> dict:
    try:
        r = await client.get(
            f"https://api.honeypot.is/v2/IsHoneypot",
            params={"address": address, "chainID": 1},
            timeout=10,
        )
        r.raise_for_status()
        data = r.json()
        is_honeypot = data.get("honeypotResult", {}).get("isHoneypot", False)
        if is_honeypot:
            flags = data.get("honeypotResult", {}).get("flags", [])
            flag_names = [f.get("name", "") for f in flags] if flags else ["unknown"]
            return {"status": "ok", "score": 50, "detail": f"Honeypot detected: {', '.join(flag_names)}"}
        sim = data.get("simulationResult", {})
        buy_tax = sim.get("buyTax", 0)
        sell_tax = sim.get("sellTax", 0)
        if sell_tax and float(sell_tax) > 50:
            return {"status": "ok", "score": 40, "detail": f"High sell tax: {sell_tax}% — blocks selling"}
        if buy_tax or sell_tax:
            return {"status": "ok", "score": 15, "detail": f"Buy tax: {buy_tax}%, Sell tax: {sell_tax}%"}
        return {"status": "ok", "score": 5, "detail": "Not a honeypot — buy and sell supported"}
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            try:
                r2 = await client.get(f"{DEXSCREENER_BASE}/latest/dex/tokens/{address}", timeout=10)
                r2.raise_for_status()
                data2 = r2.json()
                pairs = data2.get("pairs")
                if not pairs or len(pairs) == 0:
                    return {"status": "ok", "score": 35, "detail": "Token not found on DEX — likely unreleased or honeypot"}
                return {"status": "ok", "score": 10, "detail": "Not flagged by honeypot detection (DexScreener fallback)"}
            except Exception:
                return {"status": "error", "score": 0, "detail": "Could not check honeypot: honeypot.is unavailable"}
        return {"status": "error", "score": 0, "detail": f"Could not check honeypot: HTTP {e.response.status_code}"}
    except httpx.TimeoutException:
        return {"status": "error", "score": 0, "detail": "Could not check honeypot: request timed out"}
    except Exception as e:
        return {"status": "error", "score": 0, "detail": f"Could not check honeypot: {e}"}
