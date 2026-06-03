import httpx
from config import ETHERSCAN_API_KEY, SOLSCAN_API_KEY, RUGCHECK_BASE, DEXSCREENER_BASE


async def check_holder_concentration(chain: str, address: str, client: httpx.AsyncClient) -> dict:
    if chain == "solana":
        return await _check_holders_solana(address, client)
    return await _check_holders_ethereum(address, client)


async def _check_holders_solana(address: str, client: httpx.AsyncClient) -> dict:
    try:
        r = await client.get(f"{RUGCHECK_BASE}/tokens/{address}/report", timeout=10)
        r.raise_for_status()
        data = r.json()
        top_holders = data.get("topHolders", [])
        if not top_holders:
            return {"status": "ok", "score": 25, "detail": "No holder data available"}
        total_pct = sum(h.get("pct", 0) for h in top_holders[:10])
        owner_pct = top_holders[0].get("pct", 0) if top_holders else 0
        if owner_pct > 90:
            return {"status": "ok", "score": 50, "detail": f"Critical: owner holds {owner_pct:.1f}% — extreme rug risk"}
        elif owner_pct > 50:
            return {"status": "ok", "score": 40, "detail": f"Owner holds {owner_pct:.1f}% — high centralization"}
        elif total_pct > 80:
            return {"status": "ok", "score": 30, "detail": f"Top holders own {total_pct:.1f}% — concentrated supply"}
        elif total_pct > 50:
            return {"status": "ok", "score": 15, "detail": f"Moderate concentration: top holders at {total_pct:.1f}%"}
        return {"status": "ok", "score": 5, "detail": f"Supply distributed: top holders at {total_pct:.1f}%"}
    except httpx.HTTPStatusError as e:
        return {"status": "error", "score": 0, "detail": f"Could not check holders: HTTP {e.response.status_code}"}
    except httpx.TimeoutException:
        return {"status": "error", "score": 0, "detail": "Could not check holders: request timed out"}
    except Exception as e:
        return {"status": "error", "score": 0, "detail": f"Could not check holders: {e}"}


async def _check_holders_ethereum(address: str, client: httpx.AsyncClient) -> dict:
    try:
        r = await client.get(
            f"https://api.etherscan.io/api",
            params={
                "module": "token",
                "action": "tokenholderlist",
                "contractaddress": address,
                "page": 1,
                "offset": 10,
                "apikey": ETHERSCAN_API_KEY,
            },
            timeout=10,
        )
        r.raise_for_status()
        data = r.json()
        if data.get("status") != "1":
            return {"status": "error", "score": 0, "detail": "Could not fetch holder data from Etherscan"}
        holders = data.get("result", [])
        if not holders:
            return {"status": "ok", "score": 30, "detail": "No holder data — possible honeypot or new token"}
        total_supply = 0.0
        balances = []
        for h in holders:
            bal = float(h.get("TokenHolderQuantity", 0))
            balances.append(bal)
            total_supply += bal
        if total_supply == 0:
            return {"status": "ok", "score": 30, "detail": "Zero total supply — suspicious"}
        balances.sort(reverse=True)
        top10_pct = sum(balances[:10]) / total_supply * 100
        top1_pct = balances[0] / total_supply * 100
        if top1_pct > 80:
            return {"status": "ok", "score": 50, "detail": f"Critical: top holder owns {top1_pct:.1f}%"}
        elif top1_pct > 50:
            return {"status": "ok", "score": 40, "detail": f"Top holder owns {top1_pct:.1f}% — high centralization"}
        elif top10_pct > 80:
            return {"status": "ok", "score": 30, "detail": f"Top 10 holders own {top10_pct:.1f}%"}
        elif top10_pct > 50:
            return {"status": "ok", "score": 15, "detail": f"Moderate concentration: top 10 at {top10_pct:.1f}%"}
        return {"status": "ok", "score": 5, "detail": f"Supply distributed: top 10 at {top10_pct:.1f}%"}
    except httpx.HTTPStatusError as e:
        return {"status": "error", "score": 0, "detail": f"Could not check holders: HTTP {e.response.status_code}"}
    except httpx.TimeoutException:
        return {"status": "error", "score": 0, "detail": "Could not check holders: request timed out"}
    except Exception as e:
        return {"status": "error", "score": 0, "detail": f"Could not check holders: {e}"}
