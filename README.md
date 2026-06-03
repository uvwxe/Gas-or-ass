# Gas or Ass

Thermal risk rating for any token. Paste an Ethereum or Solana contract and get a verdict in under five seconds.

**[Live demo →](https://github.com/uvwxe/Gas-or-ass/releases/latest)** &nbsp;·&nbsp; **[Chrome extension →](https://github.com/uvwxe/Gas-or-ass/releases/latest)**

---

![hero](https://github.com/uvwxe/Gas-or-ass/raw/main/.github/hero.png)

## What it does

Six independent risk signals, one verdict:

| Signal | What it catches |
|---|---|
| Liquidity lock | Pulled liquidity is the #1 rug mechanic |
| Holder concentration | Top 10 wallets owning >60% of supply |
| Honeypot simulation | Contracts that block sells in a sandbox |
| Contract ownership | Renounced = safe. Still owned = exit liquidity at any time |
| Dev wallet activity | Wallets funded by the deployer |
| Social presence | Real community or 4,000 bot followers |

The output is a thermal score from 0 to 100. Low = gas (safe to trade). High = ass (stay away).

## Run it locally

You need Python 3.11+ and Node 18+.

```bash
# Backend (port 8000)
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS/Linux
pip install -r requirements.txt
uvicorn main:app --host 127.0.0.1 --port 8000

# Frontend (port 5173) — in a separate terminal
cd frontend
npm install
npm run dev
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173).

### API keys (optional)

Free tiers work for most checks. Add keys to `backend/.env` for higher rate limits:

```env
ETHERSCAN_API_KEY=...
BIRDEYE_API_KEY=...
```

Copy `backend/.env.example` to `backend/.env` to get started.

## Chrome extension

The extension injects a verdict badge next to any contract address on DexScreener, Etherscan, Solscan, CoinGecko, CoinMarketCap, and Birdeye.

**[Download from Releases →](https://github.com/uvwxe/Gas-or-ass/releases/latest)**

To install: download the `.zip` from the latest release, unzip it, then in Chrome go to `chrome://extensions`, enable Developer Mode, click "Load unpacked", and select the unzipped folder.

## Architecture

```
gas-or-ass/
  backend/           FastAPI + SQLite + 6 risk analyzers
    analyzers/       liquidity, holders, honeypot, contract, dev_wallet, social
    utils/           chain_resolver, cache, rate_limit
    main.py          FastAPI app
  frontend/          Vite + vanilla JS
    src/styles/      design tokens, hero, gauge, result
    src/main.js      state machine + animations
    src/api.js       fetch wrappers
  extension/         Chrome MV3 extension
    popup/           action popup with mini-gauge
    content/         injects badges on supported sites
    background/      service worker
    options/         settings page
```

## API

```bash
# Auto-detect chain and run all six checks
curl -X POST http://localhost:8000/check \
  -H "Content-Type: application/json" \
  -d '{"address": "0xdAC17F958D2ee523a2206206994597C13D831ec7"}'

# Just detect the chain
curl -X POST http://localhost:8000/detect \
  -H "Content-Type: application/json" \
  -d '{"address": "0xdAC17F958D2ee523a2206206994597C13D831ec7"}'
```

Free tier: 3 checks per day per IP. Cache TTL: 1 hour per (chain, address).

## License

MIT
