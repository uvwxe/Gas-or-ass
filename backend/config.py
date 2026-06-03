import os
from dotenv import load_dotenv

load_dotenv()

RUGCHECK_API_KEY = os.getenv("RUGCHECK_API_KEY", "")
ETHERSCAN_API_KEY = os.getenv("ETHERSCAN_API_KEY", "")
SOLSCAN_API_KEY = os.getenv("SOLSCAN_API_KEY", "")
BIRDEYE_API_KEY = os.getenv("BIRDEYE_API_KEY", "")
INFURA_PROJECT_ID = os.getenv("INFURA_PROJECT_ID", "")
HELIUS_API_KEY = os.getenv("HELIUS_API_KEY", "")
DATABASE_PATH = os.getenv("DATABASE_PATH", "./gasorass.db")
FREE_CHECKS_PER_DAY = int(os.getenv("FREE_CHECKS_PER_DAY", "3"))

CHAIN_CONFIGS = {
    "ethereum": {
        "rpc_url": f"https://mainnet.infura.io/v3/{INFURA_PROJECT_ID}" if INFURA_PROJECT_ID else "https://eth.llamarpc.com",
        "explorer_url": "https://etherscan.io",
        "explorer_api_url": "https://api.etherscan.io/api",
        "explorer_api_key_field": "ETHERSCAN_API_KEY",
        "native_token": "ETH",
    },
    "solana": {
        "rpc_url": f"https://mainnet.helius-rpc.com/?api-key={HELIUS_API_KEY}" if HELIUS_API_KEY else "https://api.mainnet-beta.solana.com",
        "explorer_url": "https://solscan.io",
        "explorer_api_url": "https://public-api.solscan.io",
        "explorer_api_key_field": "SOLSCAN_API_KEY",
        "native_token": "SOL",
    },
}

RUGCHECK_BASE = "https://api.rugcheck.xyz/v1"
DEXSCREENER_BASE = "https://api.dexscreener.com"
BIRDEYE_BASE = "https://public-api.birdeye.so"

CACHE_TTL_SECONDS = 14400
