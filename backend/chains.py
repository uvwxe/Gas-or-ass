"""Chain registry and address detection / normalisation."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

_EVM_RE = re.compile(r"^0x[0-9a-fA-F]{40}$")
_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
_B58_INDEX = {c: i for i, c in enumerate(_B58)}


@dataclass(frozen=True)
class Chain:
    id: str
    kind: str  # "evm" | "solana"
    chain_id: Optional[int]
    explorer_token_url: str
    dexscreener_id: str


CHAINS: dict[str, Chain] = {
    "ethereum": Chain("ethereum", "evm", 1, "https://etherscan.io/token/", "ethereum"),
    "bsc": Chain("bsc", "evm", 56, "https://bscscan.com/token/", "bsc"),
    "base": Chain("base", "evm", 8453, "https://basescan.org/token/", "base"),
    "solana": Chain("solana", "solana", None, "https://solscan.io/token/", "solana"),
}
EVM_CHAINS = [c for c in CHAINS.values() if c.kind == "evm"]


def _b58_decoded_len(s: str) -> Optional[int]:
    n = 0
    for ch in s:
        v = _B58_INDEX.get(ch)
        if v is None:
            return None
        n = n * 58 + v
    pad = len(s) - len(s.lstrip("1"))
    return pad + (n.bit_length() + 7) // 8 if n else pad


def detect_kind(address: str) -> Optional[str]:
    """Return "evm", "solana" or None. Expects an already trimmed address."""
    if _EVM_RE.match(address):
        return "evm"
    if 32 <= len(address) <= 44 and _b58_decoded_len(address) == 32:
        return "solana"
    return None


def normalize_address(address: str, kind: str) -> str:
    """EVM addresses are case-insensitive (lowercase); Solana is case-sensitive (kept as is)."""
    address = address.strip()
    return address.lower() if kind == "evm" else address


def cache_key(chain: str, address: str) -> str:
    kind = CHAINS[chain].kind
    return f"{chain}:{normalize_address(address, kind)}"
