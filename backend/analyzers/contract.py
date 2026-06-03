import httpx
from config import ETHERSCAN_API_KEY, RUGCHECK_BASE


async def check_contract_renounced(chain: str, address: str, client: httpx.AsyncClient) -> dict:
    if chain == "solana":
        return await _check_renounced_solana(address, client)
    return await _check_renounced_ethereum(address, client)


async def _check_renounced_solana(address: str, client: httpx.AsyncClient) -> dict:
    try:
        r = await client.get(f"{RUGCHECK_BASE}/tokens/{address}/report", timeout=10)
        r.raise_for_status()
        data = r.json()
        mint_authority = data.get("mintAuthority")
        freeze_authority = data.get("freezeAuthority")
        update_authority = data.get("updateAuthority")

        if not mint_authority and not update_authority:
            return {"status": "ok", "score": 0, "detail": "Contract fully renounced — no mint or update authority"}
        if not mint_authority:
            return {"status": "ok", "score": 10, "detail": "Mint authority renounced but update authority remains"}
        if not freeze_authority:
            return {"status": "ok", "score": 20, "detail": "Freeze authority renounced"}
        return {"status": "ok", "score": 35, "detail": "All authorities retained — dev can mint new tokens"}
    except httpx.HTTPStatusError as e:
        return {"status": "error", "score": 0, "detail": f"Could not check contract renunciation: HTTP {e.response.status_code}"}
    except httpx.TimeoutException:
        return {"status": "error", "score": 0, "detail": "Could not check contract renunciation: request timed out"}
    except Exception as e:
        return {"status": "error", "score": 0, "detail": f"Could not check contract renunciation: {e}"}


async def _check_renounced_ethereum(address: str, client: httpx.AsyncClient) -> dict:
    try:
        r = await client.get(
            "https://api.etherscan.io/api",
            params={
                "module": "account",
                "action": "txlist",
                "address": address,
                "page": 1,
                "offset": 5,
                "sort": "asc",
                "apikey": ETHERSCAN_API_KEY,
            },
            timeout=10,
        )
        r.raise_for_status()
        data = r.json()
        if data.get("status") != "1":
            return {"status": "error", "score": 0, "detail": "Could not fetch contract transactions from Etherscan"}
        txs = data.get("result", [])
        if not txs:
            return {"status": "ok", "score": 25, "detail": "No transaction history — ownership status unknown"}
        owner = txs[0].get("from", "").lower()

        zero_addr = "0x0000000000000000000000000000000000000000"
        if owner == zero_addr:
            return {"status": "ok", "score": 0, "detail": "Contract ownership renounced to zero address"}
        r2 = await client.get(
            "https://api.etherscan.io/api",
            params={
                "module": "contract",
                "action": "getabi",
                "address": address,
                "apikey": ETHERSCAN_API_KEY,
            },
            timeout=10,
        )
        r2.raise_for_status()
        data2 = r2.json()
        if data2.get("status") == "1":
            abi = data2.get("result", "")
            if "renounceOwnership" in abi.lower() or "transferownership" in abi.lower():
                return {"status": "ok", "score": 10, "detail": "Contract has renounce function but ownership may remain"}
        return {"status": "ok", "score": 30, "detail": "Ownership not renounced — dev can modify contract"}
    except httpx.HTTPStatusError as e:
        return {"status": "error", "score": 0, "detail": f"Could not check contract renunciation: HTTP {e.response.status_code}"}
    except httpx.TimeoutException:
        return {"status": "error", "score": 0, "detail": "Could not check contract renunciation: request timed out"}
    except Exception as e:
        return {"status": "error", "score": 0, "detail": f"Could not check contract renunciation: {e}"}
