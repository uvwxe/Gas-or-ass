import asyncio

import pytest

from chains import cache_key, detect_kind, normalize_address
from db import Database

SOL = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
EVM = "0xdAC17F958D2ee523a2206206994597C13D831ec7"


def test_detect():
    assert detect_kind(EVM) == "evm"
    assert detect_kind(SOL) == "solana"
    assert detect_kind("0x123") is None
    assert detect_kind("0x" + "g" * 40) is None
    assert detect_kind("O" * 40) is None  # 'O' is not base58
    assert detect_kind("") is None


def test_normalize_keeps_solana_case():
    assert normalize_address(SOL, "solana") == SOL
    assert normalize_address(" " + EVM + " ", "evm") == EVM.lower()


def test_cache_key_case():
    assert cache_key("solana", SOL) == f"solana:{SOL}"
    assert cache_key("solana", SOL) != cache_key("solana", SOL.lower())
    assert cache_key("base", EVM) == cache_key("base", EVM.lower())
    assert cache_key("base", EVM) != cache_key("ethereum", EVM)


@pytest.fixture
async def db():
    d = Database(":memory:")
    await d.open()
    yield d
    await d.close()


async def test_rate_limit_atomic_concurrent(db):
    counts = await asyncio.gather(*(db.rate_hit("1.2.3.4") for _ in range(25)))
    assert sorted(counts) == list(range(1, 26))
    assert await db.rate_hit("5.6.7.8") == 1


async def test_rate_resets_per_day():
    t = [1_700_000_000.0]
    d = Database(":memory:", clock=lambda: t[0])
    await d.open()
    assert await d.rate_hit("ip") == 1 and await d.rate_hit("ip") == 2
    t[0] += 86400
    assert await d.rate_hit("ip") == 1
    await d.close()


async def test_cache_ttl_and_case(db):
    t = [1000.0]
    db.clock = lambda: t[0]
    await db.cache_put("solana:AbC", {"x": 1}, 60)
    assert (await db.cache_get("solana:AbC"))[0] == {"x": 1}
    assert await db.cache_get("solana:abc") is None
    t[0] += 61
    assert await db.cache_get("solana:AbC") is None
    await db.purge()
