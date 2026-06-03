import re


def validate_address(chain: str, address: str) -> bool:
    if chain == "ethereum":
        return bool(re.fullmatch(r"0x[a-fA-F0-9]{40}", address))
    if chain == "solana":
        return bool(re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{32,44}", address))
    return False


def detect_chain(address: str) -> str | None:
    if re.fullmatch(r"0x[a-fA-F0-9]{40}", address):
        return "ethereum"
    if re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{32,44}", address):
        return "solana"
    return None
