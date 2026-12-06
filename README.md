# Gas or Ass

Token risk checker. Paste a token contract address and get a verdict (`gas`, `caution`, `ass`, or `unknown`) built from six risk checks. It supports Ethereum, BSC, Base and Solana.

## What it checks

Each check returns a risk score from 0 to 100 (higher is worse) and a weight. The weights add up to 1.0.

| Check | Weight | What it looks at | Data sources |
|---|---|---|---|
| Trading | 0.25 | Honeypot simulation, buy/sell tax, transfer restrictions | GoPlus, honeypot.is (EVM); GoPlus, RugCheck (Solana) |
| Liquidity | 0.25 | USD depth across pairs, LP locked or burned % | DexScreener, GoPlus, honeypot.is (EVM) or RugCheck (Solana) |
| Contract | 0.20 | EVM: owner renounced, mintable, proxy, blacklist, hidden owner, source verified. Solana: mint and freeze authority | GoPlus, honeypot.is or RugCheck, Etherscan (EVM, optional key) |
| Holders | 0.15 | Top-1 and top-10 share of supply (LP, burn and known locker addresses excluded where flagged), holder count | GoPlus (RugCheck on Solana) |
| Deployer | 0.10 | Creator's share of supply, creator's history of rugs or honeypots where the source exposes it | GoPlus (RugCheck on Solana) |
| Socials | 0.05 | Website and social links listed on the token's DEX page | DexScreener |

Market data (price, liquidity, volume, pair count) comes from DexScreener. Etherscan is optional. Without a key, the Etherscan evidence line shows as "unavailable" and nothing else changes.

### How the score works

- **Risk, not safety.** The score runs from 0 to 100 where higher means riskier. Under 30 is `gas`, 30 to 59 is `caution`, and 60 or more is `ass`.
- **Weighted average.** The score is the weighted average of the risk of every check that succeeded.
- **Confidence.** Confidence is the sum of the weights of the checks that succeeded (0.0 to 1.0). A check that failed or needs an API key does not count toward it.
- **Unknown verdict.** If confidence is below 0.5, the verdict is `unknown` and the score is `null`. The token was not checked well enough to judge.
- **Critical flags.** Some findings are critical, for example a confirmed honeypot, a sell tax of 50% or more, a token that cannot be sold, or an active Solana freeze authority. A critical flag forces the verdict to `ass` with a score of at least 80, even when confidence is low.
- **Failed checks are never safe.** A check whose source failed or timed out is left out of the score. It lowers confidence. It never counts as a 0 risk.
- **Warnings set a floor.** One warning means at least `caution` (score ≥ 30). Two warnings, or no DEX liquidity, give a score of at least 45. Three or more warnings, or a creator with a history of rugs or honeypots, give at least 60 (`ass`). The summary always names the top flags. It says "looks fine" only when no warning or critical flag exists.
- **Recognised tokens.** If a token is listed on a major exchange, on the GoPlus trusted list, or Jupiter-verified (Solana), some capability risks are discounted in the Trading, Liquidity, Contract and Holders checks. The matching flag says so.

## Run it locally

You need Python 3.11+ and Node 18+.

Backend (port 8000):

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # optional, see Configuration
uvicorn main:app --host 127.0.0.1 --port 8000
```

Frontend (port 5173), in a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Vite prints the URL. It is `http://127.0.0.1:5173` because the dev script binds to 127.0.0.1. In dev, the frontend sends its requests to `/api/*`. `vite.config.js` forwards them to `http://localhost:8000` and strips the `/api` prefix, so you do not need CORS for local use. Set `VITE_PROXY_TARGET` if the backend runs somewhere else.

## Configuration

Both `.env.example` files are optional. Every variable has a default.

Backend (`backend/.env`, loaded from the working directory):

| Variable | Default | Meaning |
|---|---|---|
| `ETHERSCAN_API_KEY` | empty | Etherscan V2 key. Adds the source-verified and proxy evidence to the Contract check on EVM chains |
| `DATABASE_PATH` | `./gasorass.db` | SQLite file for the cache, the rate limiter and `/recent` |
| `CACHE_TTL_SECONDS` | `900` | Seconds a result is cached per (chain, address). Results with confidence below 0.5 are cached for 60 s regardless |
| `RATE_LIMIT_PER_DAY` | `50` | Fresh (uncached) checks per client IP per UTC day. `0` means unlimited |
| `TRUST_PROXY` | `0` | Set to `1` only behind a reverse proxy you control. Then the last `X-Forwarded-For` entry is the client IP |
| `CORS_ORIGINS` | `*` | Comma-separated allowed origins, or `*` for any |
| `HTTP_TIMEOUT_SECONDS` | `8` | Timeout per upstream data source request (RugCheck gets 1.5x) |

Frontend (`frontend/.env.local`):

| Variable | Default | Meaning |
|---|---|---|
| `VITE_API_URL` | unset (production builds fall back to `http://localhost:8000`) | Backend URL the browser calls directly. Set it at build time for production. Leave it unset for `npm run dev` so the `/api` proxy is used |
| `VITE_PROXY_TARGET` | `http://localhost:8000` | Backend that the dev proxy forwards `/api` to. Read from the shell environment by `vite.config.js` |
| `VITE_MOCK` | unset | Set to `1` with `npm run dev` to use built-in fixtures and make no network calls |

Extension settings (API URL and web app URL) are stored in the browser, not in an env file. See the Chrome extension section.

## API

The backend exposes `POST /check`, `GET /check/{chain}/{address}`, `POST /detect`, `GET /recent` and `GET /health`. The full request and response shapes, error codes and scoring rules are in [docs/API.md](docs/API.md). A real response example is in [docs/examples/usdt.json](docs/examples/usdt.json).

```bash
curl -X POST http://127.0.0.1:8000/check \
  -H "Content-Type: application/json" \
  -d '{"address": "0xdAC17F958D2ee523a2206206994597C13D831ec7"}'
```

The response includes `verdict`, `score`, `confidence`, `summary`, `flags`, `market`, a `checks` object with one entry per check, and `links`.

## Chrome extension

The extension is a Chrome Manifest V3 extension in `extension/`. Its content script runs on DexScreener, Etherscan, BscScan, BaseScan, Solscan, CoinGecko, CoinMarketCap and Birdeye. On those pages, it checks the token the page is about and adds a verdict chip to other token addresses it finds. Each check result has an "Open full report" link to the web app. The popup can also check the address on your clipboard.

To load it:

1. Open `chrome://extensions` and turn on Developer mode.
2. Click "Load unpacked" and select the `extension/` folder.
3. Open the extension's options page (it opens in a tab). Set the **API URL** (default `http://localhost:8000`) and the **Web app URL** (default `http://localhost:5173`), then click Save.

Saving a custom API host asks Chrome for permission to contact it. Use "Test connection" to check the backend's `/health` endpoint. "Reset to defaults" restores both URLs.

## Development

Backend tests:

```bash
cd backend
pip install -r requirements-dev.txt
pytest -q
```

Frontend tests:

```bash
cd frontend
npm test
```

CI (`.github/workflows/ci.yml`) runs on every push and pull request. It runs the backend tests on Python 3.12, the frontend tests and build on Node 20, and checks that the extension manifest parses and its scripts pass `node --check`.

## Disclaimer

Gas or Ass shows risk signals from public data sources. It is not financial advice, it does not guarantee that a token is safe or unsafe, and its sources can be wrong, incomplete or out of date. Do your own research before you trade.
