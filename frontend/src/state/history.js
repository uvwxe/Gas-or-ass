// Local history of the user's own checks (localStorage). Newest first, unique per (chain, address).

const KEY = 'gas-or-ass:history:v2'
const MAX = 50

function storage() {
  try {
    return globalThis.localStorage || null
  } catch {
    return null
  }
}

export function entryFromResult(r, now = new Date()) {
  return {
    address: r.address,
    chain: r.chain,
    verdict: r.verdict,
    score: r.score ?? null,
    confidence: typeof r.confidence === 'number' ? r.confidence : null,
    symbol: (r.market && r.market.symbol) || null,
    checked_at: (r.meta && r.meta.checked_at) || now.toISOString(),
  }
}

export function loadHistory(store = storage()) {
  if (!store) return []
  try {
    const raw = JSON.parse(store.getItem(KEY) || '[]')
    return Array.isArray(raw) ? raw.filter((e) => e && typeof e.address === 'string' && typeof e.chain === 'string') : []
  } catch {
    return []
  }
}

export function addHistory(entry, store = storage()) {
  const same = (e) => e.chain === entry.chain && e.address === entry.address
  const list = [entry, ...loadHistory(store).filter((e) => !same(e))].slice(0, MAX)
  try {
    if (store) store.setItem(KEY, JSON.stringify(list))
  } catch {
    /* quota or private mode: history is a convenience only */
  }
  return list
}

export function clearHistory(store = storage()) {
  try {
    if (store) store.removeItem(KEY)
  } catch {
    /* ignore */
  }
  return []
}
