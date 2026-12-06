import json
from pathlib import Path

import pytest
import respx
from fastapi.testclient import TestClient

from config import Settings
from main import create_app

FIX = Path(__file__).parent / "fixtures"
USDT = "0xdAC17F958D2ee523a2206206994597C13D831ec7"
BRETT = "0x532f27101965dd16442E59d40670FaF5eBB142E4"
BONK = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"


def fx(name):
    return json.loads((FIX / name).read_text())


def mock_upstreams(mock: respx.MockRouter, fail=(), hp_usdt=None):
    """Mock every upstream from fixtures. `fail` = hosts to answer with HTTP 500."""
    def route(host, path_regex, data):
        r = mock.get(host=host, path__regex=path_regex)
        if host in fail:
            r.respond(500)
        else:
            r.respond(200, json=data)

    route("api.gopluslabs.io", r"/token_security/1$", fx("gp_usdt.json"))
    route("api.gopluslabs.io", r"/token_security/8453$", fx("gp_brett.json"))
    route("api.gopluslabs.io", r"/solana/token_security$", fx("gp_bonk.json"))
    mock.get(host="api.honeypot.is", params={"chainID": "1"}).respond(500 if "api.honeypot.is" in fail else 200, json=hp_usdt or fx("hp_usdt.json"))
    mock.get(host="api.honeypot.is", params={"chainID": "8453"}).respond(500 if "api.honeypot.is" in fail else 200, json=fx("hp_brett.json"))
    route("api.rugcheck.xyz", r"/report$", fx("rc_bonk.json"))
    route("api.dexscreener.com", r"/token-pairs/v1/ethereum/", fx("ds_usdt.json"))
    route("api.dexscreener.com", r"/token-pairs/v1/base/", fx("ds_brett.json"))
    route("api.dexscreener.com", r"/token-pairs/v1/solana/", fx("ds_bonk.json"))
    route("api.dexscreener.com", r"(?i)/latest/dex/tokens/0x532", fx("ds_any_brett.json"))
    route("api.dexscreener.com", r"(?i)/latest/dex/tokens/0xdac", {"pairs": fx("ds_usdt.json")})


@pytest.fixture
def make_client(tmp_path):
    clients = []

    def _make(**kw):
        s = Settings(database_path=str(tmp_path / "t.db"), **kw)
        c = TestClient(create_app(s))
        c.__enter__()
        clients.append(c)
        return c
    yield _make
    for c in clients:
        c.__exit__(None, None, None)


@pytest.fixture
def upstream():
    with respx.mock(assert_all_called=False) as m:
        mock_upstreams(m)
        yield m
