import copy

import respx

from conftest import BONK, BRETT, USDT, fx, mock_upstreams


def post(c, address, chain=None, refresh=False):
    body = {"address": address, "refresh": refresh}
    if chain:
        body["chain"] = chain
    return c.post("/check", json=body)


def test_health_and_detect(make_client):
    c = make_client()
    assert c.get("/health").json() == {"status": "ok", "version": "2.0.0"}
    assert c.post("/detect", json={"address": f"  {BONK} "}).json() == {"address": BONK, "kind": "solana", "valid": True}
    assert c.post("/detect", json={"address": "nope"}).json() == {"address": "nope", "kind": None, "valid": False}


def test_validation_error_is_string_detail(make_client):
    r = make_client().post("/check", json={})
    assert r.status_code == 400 and isinstance(r.json()["detail"], str)


def test_bad_inputs(make_client):
    c = make_client()
    assert post(c, "0x12").status_code == 400
    assert post(c, USDT, "dogechain").status_code == 400
    assert post(c, USDT, "solana").status_code == 400
    assert post(c, BONK, "ethereum").status_code == 400


def test_usdt_end_to_end(make_client, upstream):
    r = post(make_client(), USDT)
    assert r.status_code == 200
    d = r.json()
    assert d["chain"] == "ethereum" and d["address"] == USDT.lower()
    assert d["verdict"] in ("gas", "caution") and d["confidence"] == 1.0
    assert set(d["checks"]) == {"trading", "liquidity", "contract", "holders", "deployer", "socials"}
    assert all("flags" not in c for c in d["checks"].values())
    assert d["market"]["symbol"] == "USDT" and d["meta"]["cached"] is False
    assert d["checks"]["holders"]["evidence"]
    # no etherscan key: evidence unavailable, check still ok
    ev = {e["label"]: e["value"] for e in d["checks"]["contract"]["evidence"]}
    assert "unavailable" in ev["Etherscan verification"]
    assert d["checks"]["contract"]["status"] == "ok"
    # each URL fetched once: goplus/honeypot/dexscreener shared by all analyzers
    hits = [c.request.url.host for c in upstream.calls]
    assert hits.count("api.gopluslabs.io") == 1 and hits.count("api.honeypot.is") == 1
    assert hits.count("api.dexscreener.com") == 2  # auto-detect lookup + chain pairs, once each


def test_solana_case_preserved_and_cached(make_client, upstream):
    c = make_client()
    d = post(c, BONK).json()
    assert d["address"] == BONK and d["chain"] == "solana" and d["verdict"] == "gas"
    assert d["links"]["rugcheck"].endswith(BONK)
    assert d["checks"]["contract"]["summary"].startswith("Mint and freeze")
    d2 = post(c, BONK).json()
    assert d2["meta"]["cached"] is True
    # a differently-cased address is a different token, not a cache hit
    other = post(c, BONK.lower())
    assert other.status_code in (200, 400, 502) and (other.status_code != 200 or other.json()["meta"]["cached"] is False)


def test_autodetect_base(make_client, upstream):
    d = post(make_client(), BRETT).json()
    assert d["chain"] == "base" and d["verdict"] in ("gas", "caution")


def test_get_endpoint_and_recent(make_client, upstream):
    c = make_client()
    assert c.get(f"/check/base/{BRETT}").status_code == 200
    rec = c.get("/recent?limit=5").json()
    assert rec[0]["chain"] == "base" and rec[0]["symbol"] == "BRETT" and "ip" not in rec[0]


def test_honeypot_is_ass(make_client):
    hp = copy.deepcopy(fx("hp_usdt.json"))
    hp["honeypotResult"] = {"isHoneypot": True, "honeypotReason": "SELL_FAILED"}
    with respx.mock(assert_all_called=False) as m:
        mock_upstreams(m, hp_usdt=hp)
        d = post(make_client(), USDT).json()
    assert d["verdict"] == "ass" and d["score"] >= 80 and d["flags"][0]["severity"] == "critical"


def test_outage_never_gas_and_short_cache(make_client):
    with respx.mock(assert_all_called=False) as m:
        mock_upstreams(m, fail={"api.gopluslabs.io", "api.honeypot.is"})
        c = make_client()
        d = post(c, USDT).json()
    assert d["verdict"] == "unknown" and d["score"] is None and d["confidence"] < 0.5
    assert d["checks"]["trading"]["status"] == "error"
    assert "://" not in d["checks"]["trading"]["summary"]


def test_all_sources_down_is_502(make_client):
    with respx.mock(assert_all_called=False) as m:
        for h in ("api.gopluslabs.io", "api.honeypot.is", "api.dexscreener.com"):
            m.get(host=h).respond(500)
        r = post(make_client(), USDT, "ethereum")
    assert r.status_code == 502 and isinstance(r.json()["detail"], str)


def test_rate_limit_429(make_client, upstream):
    c = make_client(rate_limit_per_day=2)
    h = {"X-Session-Id": "spoof"}
    assert post(c, USDT, "ethereum", refresh=True).status_code == 200
    assert c.post("/check", json={"address": USDT, "refresh": True}, headers=h).status_code == 200
    r = c.post("/check", json={"address": USDT, "refresh": True}, headers={"X-Session-Id": "other"})
    assert r.status_code == 429
    assert int(r.headers["Retry-After"]) > 0
    assert "premium" not in r.json()["detail"].lower() and "upgrade" not in r.json()["detail"].lower()
    # cached responses are free
    assert post(c, USDT, "ethereum").status_code == 200


def test_xff_ignored_unless_trusted(make_client, upstream):
    c = make_client(rate_limit_per_day=1)
    assert c.post("/check", json={"address": USDT, "refresh": True}, headers={"X-Forwarded-For": "9.9.9.1"}).status_code == 200
    assert c.post("/check", json={"address": USDT, "refresh": True}, headers={"X-Forwarded-For": "9.9.9.2"}).status_code == 429
    t = make_client(rate_limit_per_day=1, trust_proxy=True)
    assert t.post("/check", json={"address": USDT, "refresh": True}, headers={"X-Forwarded-For": "9.9.9.1"}).status_code == 200
    assert t.post("/check", json={"address": USDT, "refresh": True}, headers={"X-Forwarded-For": "9.9.9.2"}).status_code == 200


def test_cors_exposes_retry_after(make_client):
    r = make_client().get("/health", headers={"Origin": "http://x.example"})
    assert r.headers["access-control-allow-origin"] == "*"
    assert "Retry-After" in r.headers["access-control-expose-headers"]
