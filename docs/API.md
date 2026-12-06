# Gas or Ass — API v2

Base URL: `http://localhost:8000` by default (set `VITE_API_URL` for the web app and the extension's options page to change it).

All error responses are JSON `{"detail": "<human readable string>"}`. `detail` is ALWAYS a string (validation errors are flattened).

## Chains

| id         | kind   | chain id (EVM) |
|------------|--------|----------------|
| `ethereum` | evm    | 1              |
| `bsc`      | evm    | 56             |
| `base`     | evm    | 8453           |
| `solana`   | solana | –              |

An EVM address looks the same on every EVM chain. When the caller does not give a chain for a `0x…` address, the backend asks DexScreener which chain the token trades on and picks the chain with the most USD liquidity, falling back to `ethereum`.

## Endpoints

### `GET /health`
`{"status": "ok", "version": "2.0.0"}`

### `POST /detect`
Request: `{"address": "<string>"}` (whitespace is trimmed)
Response: `{"address": "<trimmed>", "kind": "evm" | "solana" | null, "valid": bool}`

### `POST /check`
Request: `{"address": "<string>", "chain": "<chain id, optional>", "refresh": false}`
- `chain` is optional; see Chains above.
- `refresh: true` bypasses the cache (this still counts against the rate limit).

### `GET /check/{chain}/{address}`
The same check, with an explicit chain. The query parameter `?refresh=1` bypasses the cache.

Status codes: `200` result, `400` bad address or chain, `429` rate limited (`Retry-After` header in seconds), `502` only if *every* data source failed AND no market data exists (normally partial failures still return 200 with `verdict: "unknown"` or lower confidence).

### `GET /recent?limit=20`
The most recent checks across all users (no personal data): `[{address, chain, verdict, score, symbol, checked_at}]`.

## CheckResponse

```jsonc
{
  "api_version": 2,
  "address": "0x…",                 // as given (EVM addresses are lowercased; Solana addresses keep their case)
  "chain": "ethereum",
  "verdict": "gas" | "caution" | "ass" | "unknown",
  "score": 0-100 | null,            // RISK: higher = worse. null when verdict is "unknown"
  "confidence": 0.0-1.0,            // sum of the weights of checks with status "ok"
  "summary": "One-sentence plain-English reason for the verdict",
  "flags": [                        // ordered with critical first, then warning, then info
    {"severity": "critical" | "warning" | "info", "check": "<check key>", "message": "…"}
  ],
  "market": {                       // null if the token has no DEX pairs
    "name": "…", "symbol": "…",
    "price_usd": 1.23 | null,
    "liquidity_usd": 12345.6 | null,  // summed across all pairs on this chain
    "fdv_usd": … | null,
    "volume_24h_usd": … | null,
    "price_change_24h_pct": … | null,
    "pair_count": 3,
    "pair_created_at": "ISO-8601" | null,  // oldest pair
    "dex": "uniswap" | null,               // DEX of the deepest pair
    "pair_url": "https://dexscreener.com/…" | null
  },
  "checks": {
    "<key>": {
      "label": "Liquidity",           // display name
      "status": "ok" | "error" | "unavailable",
                                      // error = a source failed or timed out; unavailable = not applicable or needs an API key
      "risk": 0-100 | null,           // null unless status == "ok"
      "weight": 0.25,                 // base weight (weights sum to 1.0)
      "summary": "Short human sentence",
      "evidence": [ {"label": "Top 10 holders", "value": "43.2%"} ],  // raw facts behind the summary; values are display strings
      "sources": [ {"name": "GoPlus", "url": "https://…" | null} ]
    }
  },
  "links": {"explorer": "https://etherscan.io/token/…", "dexscreener": "https://dexscreener.com/…", "rugcheck": "https://rugcheck.xyz/tokens/…" | null},
  "meta": {"checked_at": "ISO-8601 UTC", "cached": false, "cache_age_seconds": 0, "duration_ms": 1830}
}
```

### Check keys and weights

| key        | label        | weight | what it measures |
|------------|--------------|--------|------------------|
| `trading`  | Trading      | 0.25   | honeypot simulation, buy/sell tax, transfer restrictions |
| `liquidity`| Liquidity    | 0.25   | USD depth, LP locked or burned % |
| `contract` | Contract     | 0.20   | EVM: owner renounced, mintable, proxy, blacklist, hidden owner, source verified. Solana: mint and freeze authority |
| `holders`  | Holders      | 0.15   | top-1 and top-10 share of supply (excluding LP, burn and known locker addresses where the source flags them), holder count |
| `deployer` | Deployer     | 0.10   | creator's share of supply, creator's history of rugs/honeypots where the source exposes it |
| `socials`  | Socials      | 0.05   | website and socials listed on DexScreener |

### Scoring rules

1. `confidence = sum(weight of checks with status "ok")`.
2. `score = round( sum(risk*weight over ok checks) / confidence )` when confidence > 0.
3. Any `critical` flag (e.g. confirmed honeypot, sell tax ≥ 50%, can't sell, Solana freeze authority still active) → verdict `ass`, and score is at least 80.
4. Otherwise, if confidence < 0.5 → verdict `unknown`, and score is `null`.
5. Otherwise score < 30 → `gas`, 30–59 → `caution`, ≥ 60 → `ass`.
6. A failed check NEVER counts as safe.

### Caching
Results are cached by `(chain, address)` for `CACHE_TTL_SECONDS` (default 900). Solana addresses are case-sensitive and must not be lowercased. Results with confidence < 0.5 are cached for only 60 s.

### Rate limiting
Per client IP, `RATE_LIMIT_PER_DAY` fresh (uncached) checks per UTC day (default 50; 0 = unlimited). Cached responses are free. `X-Forwarded-For` is trusted only when `TRUST_PROXY=1`.
