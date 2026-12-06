// Dev-only fixtures built from docs/API.md. Used when `VITE_MOCK=1 npm run dev`, and by tests.
// Pure data, no Vite globals, so node can import it too.

const src = (name, url = null) => ({ name, url })

function check(label, weight, status, risk, summary, evidence = [], sources = []) {
  return { label, status, risk: status === 'ok' ? risk : null, weight, summary, evidence, sources }
}

const now = () => new Date().toISOString()

export function fixtureGas(address = '0xdac17f958d2ee523a2206206994597c13d831ec7') {
  return {
    api_version: 2,
    address,
    chain: 'ethereum',
    verdict: 'gas',
    score: 12,
    confidence: 1,
    summary: 'No red flags: sells simulate cleanly, deep locked liquidity and a renounced owner.',
    flags: [{ severity: 'info', check: 'holders', message: 'Top 10 holders own 43.2% of supply (mostly exchanges).' }],
    market: {
      name: 'Tether USD',
      symbol: 'USDT',
      price_usd: 1.0002,
      liquidity_usd: 184_500_000,
      fdv_usd: 83_400_000_000,
      volume_24h_usd: 612_000_000,
      price_change_24h_pct: 0.01,
      pair_count: 214,
      pair_created_at: '2020-06-14T08:21:00Z',
      dex: 'uniswap',
      pair_url: 'https://dexscreener.com/ethereum/0x3416cf6c708da44db2624d63ea0aaef7113527c6',
    },
    checks: {
      trading: check('Trading', 0.25, 'ok', 3, 'Buy and sell simulate fine, 0% tax.', [
        { label: 'Honeypot', value: 'no' },
        { label: 'Buy tax', value: '0%' },
        { label: 'Sell tax', value: '0%' },
      ], [src('GoPlus', 'https://gopluslabs.io'), src('honeypot.is', 'https://honeypot.is')]),
      liquidity: check('Liquidity', 0.25, 'ok', 8, 'Deep liquidity, mostly locked.', [
        { label: 'Liquidity (all pairs)', value: '$184.5M' },
        { label: 'LP locked or burned', value: '96.1%' },
      ], [src('DexScreener', 'https://dexscreener.com')]),
      contract: check('Contract', 0.2, 'ok', 20, 'Verified source; owner can blacklist addresses.', [
        { label: 'Source verified', value: 'yes' },
        { label: 'Owner renounced', value: 'no' },
        { label: 'Blacklist function', value: 'yes' },
        { label: 'Proxy', value: 'no' },
      ], [src('GoPlus', 'https://gopluslabs.io')]),
      holders: check('Holders', 0.15, 'ok', 15, 'Concentrated in a few known wallets.', [
        { label: 'Top 1 holder', value: '9.8%' },
        { label: 'Top 10 holders', value: '43.2%' },
        { label: 'Holder count', value: '7,412,090' },
      ], [src('GoPlus', 'https://gopluslabs.io')]),
      deployer: check('Deployer', 0.1, 'ok', 5, 'Creator holds under 1% and has no rug history.', [
        { label: 'Creator share', value: '0.4%' },
      ], [src('GoPlus', 'https://gopluslabs.io')]),
      socials: check('Socials', 0.05, 'ok', 10, 'Website and Twitter listed.', [
        { label: 'Website', value: 'tether.to' },
        { label: 'Twitter', value: 'yes' },
        { label: 'Telegram', value: 'no' },
      ], [src('DexScreener', 'https://dexscreener.com')]),
    },
    links: {
      explorer: 'https://etherscan.io/token/' + address,
      dexscreener: 'https://dexscreener.com/ethereum/' + address,
      rugcheck: null,
    },
    meta: { checked_at: now(), cached: true, cache_age_seconds: 240, duration_ms: 1830 },
  }
}

export function fixtureAss(address = '0x000000000000000000000000000000000000dead') {
  const r = fixtureGas(address)
  r.verdict = 'ass'
  r.score = 91
  r.confidence = 0.8
  r.summary = 'Confirmed honeypot: sells revert and the owner can still mint. Do not buy.'
  r.flags = [
    { severity: 'critical', check: 'trading', message: 'Honeypot: sell simulation reverted (cannot sell).' },
    { severity: 'critical', check: 'trading', message: 'Sell tax is 99%.' },
    { severity: 'warning', check: 'contract', message: 'Owner can mint new tokens.' },
    { severity: 'warning', check: 'liquidity', message: 'Only 0% of LP is locked or burned.' },
    { severity: 'info', check: 'socials', message: 'No website or socials listed.' },
  ]
  r.market = {
    name: 'SafeMoonRocket',
    symbol: 'SMR',
    price_usd: 0.00001234,
    liquidity_usd: 8_420,
    fdv_usd: 123_400,
    volume_24h_usd: 51_300,
    price_change_24h_pct: -62.4,
    pair_count: 1,
    pair_created_at: new Date(Date.now() - 6 * 3600 * 1000).toISOString(),
    dex: 'pancakeswap',
    pair_url: 'https://dexscreener.com/bsc/0xabc',
  }
  r.chain = 'bsc'
  r.checks.trading = check('Trading', 0.25, 'ok', 100, 'Honeypot: cannot sell.', [
    { label: 'Honeypot', value: 'yes' },
    { label: 'Sell simulation', value: 'reverted: TransferHelper: TRANSFER_FAILED' },
    { label: 'Buy tax', value: '0%' },
    { label: 'Sell tax', value: '99%' },
  ], [src('honeypot.is', 'https://honeypot.is'), src('GoPlus', 'https://gopluslabs.io')])
  r.checks.liquidity = check('Liquidity', 0.25, 'ok', 95, 'Shallow and unlocked.', [
    { label: 'Liquidity (all pairs)', value: '$8.4K' },
    { label: 'LP locked or burned', value: '0%' },
  ], [src('DexScreener')])
  r.checks.contract = check('Contract', 0.2, 'ok', 85, 'Mintable, owner not renounced, hidden owner.', [
    { label: 'Mintable', value: 'yes' },
    { label: 'Owner renounced', value: 'no' },
    { label: 'Hidden owner', value: 'yes' },
    { label: 'Source verified', value: 'no' },
  ], [src('GoPlus', 'https://gopluslabs.io')])
  r.checks.holders = check('Holders', 0.15, 'error', null, 'GoPlus timed out after 8 s. Not counted as safe.', [], [src('GoPlus', 'https://gopluslabs.io')])
  r.checks.deployer = check('Deployer', 0.1, 'ok', 70, 'Creator holds 31% of supply.', [{ label: 'Creator share', value: '31%' }], [src('GoPlus')])
  r.checks.socials = check('Socials', 0.05, 'unavailable', null, 'No pair metadata to read socials from.', [], [src('DexScreener')])
  r.links = { explorer: 'https://bscscan.com/token/' + address, dexscreener: 'https://dexscreener.com/bsc/' + address, rugcheck: null }
  r.meta = { checked_at: now(), cached: false, cache_age_seconds: 0, duration_ms: 4210 }
  return r
}

export function fixtureUnknown(address = 'So11111111111111111111111111111111111111112') {
  const r = fixtureGas(address)
  r.chain = 'solana'
  r.verdict = 'unknown'
  r.score = null
  r.confidence = 0.3
  r.summary = 'Not enough data to rate this token: only 2 of 6 checks completed.'
  r.flags = [{ severity: 'warning', check: 'contract', message: 'Mint authority could not be read.' }]
  r.market = null
  const down = (label, w) => check(label, w, 'error', null, 'RPC request timed out. Not counted as safe.', [], [src('Solana RPC')])
  r.checks.trading = check('Trading', 0.25, 'unavailable', null, 'Honeypot simulation is EVM only.', [], [])
  r.checks.liquidity = down('Liquidity', 0.25)
  r.checks.contract = down('Contract', 0.2)
  r.checks.holders = check('Holders', 0.15, 'ok', 40, 'Top 10 hold 52%.', [{ label: 'Top 10 holders', value: '52%' }], [src('RugCheck', 'https://rugcheck.xyz')])
  r.checks.deployer = check('Deployer', 0.1, 'ok', 20, 'Creator holds 2%.', [{ label: 'Creator share', value: '2%' }], [src('RugCheck', 'https://rugcheck.xyz')])
  r.checks.socials = check('Socials', 0.05, 'unavailable', null, 'No DEX pair, nothing to read.', [], [])
  r.links = { explorer: 'https://solscan.io/token/' + address, dexscreener: 'https://dexscreener.com/solana/' + address, rugcheck: 'https://rugcheck.xyz/tokens/' + address }
  r.meta = { checked_at: now(), cached: false, cache_age_seconds: 0, duration_ms: 9120 }
  return r
}

export function mockCheck(address, chain) {
  const a = (address || '').trim()
  return new Promise((resolve) => {
    setTimeout(() => {
      if (/dead$/i.test(a)) resolve(fixtureAss(a))
      else if (/^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(a) && !a.startsWith('0x')) resolve(fixtureUnknown(a))
      else resolve({ ...fixtureGas(a.toLowerCase()), chain: chain || 'ethereum' })
    }, 350)
  })
}

export function mockRecent() {
  const t = Date.now()
  return Promise.resolve([
    { address: '0x000000000000000000000000000000000000dead', chain: 'bsc', verdict: 'ass', score: 91, symbol: 'SMR', checked_at: new Date(t - 90e3).toISOString() },
    { address: '0xdac17f958d2ee523a2206206994597c13d831ec7', chain: 'ethereum', verdict: 'gas', score: 12, symbol: 'USDT', checked_at: new Date(t - 5 * 60e3).toISOString() },
    { address: 'So11111111111111111111111111111111111111112', chain: 'solana', verdict: 'unknown', score: null, symbol: null, checked_at: new Date(t - 3600e3).toISOString() },
  ])
}
