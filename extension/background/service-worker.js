import { CHAINS, EVM_RE, SOL_RE, getSettings } from '../shared/util.js'

const CACHE_KEY = 'result_cache_v2'
const CACHE_MAX = 200
const TTL_MS = 10 * 60 * 1000
const TTL_LOW_CONF_MS = 60 * 1000
const FETCH_TIMEOUT_MS = 30000

const store = chrome.storage.session || chrome.storage.local

// ---- cache (LRU, TTL) -------------------------------------------------------
let lock = Promise.resolve()
function withLock(fn) {
  const p = lock.then(fn)
  lock = p.catch(() => {})
  return p
}

function cacheGet(key) {
  return withLock(async () => {
    const all = (await store.get(CACHE_KEY))[CACHE_KEY] || {}
    const e = all[key]
    if (!e) return null
    if (Date.now() - e.t > e.ttl) {
      delete all[key]
      await store.set({ [CACHE_KEY]: all })
      return null
    }
    e.u = Date.now()
    await store.set({ [CACHE_KEY]: all })
    return e.d
  })
}

function cachePut(keys, data, ttl) {
  return withLock(async () => {
    const all = (await store.get(CACHE_KEY))[CACHE_KEY] || {}
    const now = Date.now()
    for (const k of keys) all[k] = { d: data, t: now, u: now, ttl }
    const names = Object.keys(all)
    if (names.length > CACHE_MAX) {
      names.sort((a, b) => all[a].u - all[b].u)
      for (const n of names.slice(0, names.length - CACHE_MAX)) delete all[n]
    }
    await store.set({ [CACHE_KEY]: all })
  })
}

// ---- validation -------------------------------------------------------------
function validateRequest(msg) {
  const address = typeof msg.address === 'string' ? msg.address.trim() : ''
  let chain = msg.chain == null || msg.chain === '' ? null : msg.chain
  if (chain !== null && !CHAINS.includes(chain)) return { error: 'Unsupported chain: ' + String(chain).slice(0, 20) }
  const evm = EVM_RE.test(address)
  const sol = SOL_RE.test(address)
  if (!evm && !sol) return { error: 'Not a valid EVM or Solana address.' }
  if (evm && chain === 'solana') return { error: 'EVM address cannot be checked on Solana.' }
  if (sol && !evm && chain && chain !== 'solana') return { error: 'Solana address cannot be checked on ' + chain + '.' }
  return { address: evm ? address.toLowerCase() : address, chain: chain || (sol && !evm ? 'solana' : null) }
}

// ---- fetching ---------------------------------------------------------------
async function errorDetail(res) {
  let detail = ''
  try {
    const body = await res.json()
    if (body && typeof body.detail === 'string') detail = body.detail
  } catch (e) { /* not JSON */ }
  return detail || res.statusText || 'HTTP ' + res.status
}

async function fetchCheck(address, chain) {
  const { apiUrl } = await getSettings()
  let res
  try {
    const opts = { signal: AbortSignal.timeout(FETCH_TIMEOUT_MS) }
    if (chain) {
      res = await fetch(`${apiUrl}/check/${encodeURIComponent(chain)}/${encodeURIComponent(address)}`, opts)
    } else {
      res = await fetch(`${apiUrl}/check`, {
        ...opts,
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ address }),
      })
    }
  } catch (e) {
    const why = e && e.name === 'TimeoutError' ? 'timed out' : (e && e.message) || 'network error'
    return { ok: false, error: `Cannot reach API at ${apiUrl} (${why}). Check the API URL in settings.` }
  }
  if (!res.ok) {
    const detail = await errorDetail(res)
    let error = `${res.status}: ${detail}`
    const out = { ok: false, status: res.status }
    if (res.status === 429) {
      const ra = parseInt(res.headers.get('Retry-After') || '', 10)
      if (ra > 0) {
        out.retryAfter = ra
        error = `Rate limited: ${detail} Try again in ${ra}s.`
      }
    }
    out.error = error
    return out
  }
  let json
  try {
    json = await res.json()
  } catch (e) {
    return { ok: false, error: 'API returned invalid JSON.' }
  }
  if (!json || typeof json !== 'object' || !json.verdict) return { ok: false, error: 'Unexpected API response shape.' }
  return { ok: true, result: json }
}

const inflight = new Map()

async function handleCheck(msg) {
  const v = validateRequest(msg)
  if (v.error) return { ok: false, error: v.error }
  const key = `${v.chain || 'auto'}:${v.address}`
  const hit = await cacheGet(key)
  if (hit) return { ok: true, result: hit, cachedByExtension: true }
  if (inflight.has(key)) return inflight.get(key)
  const p = (async () => {
    const out = await fetchCheck(v.address, v.chain)
    if (out.ok) {
      const r = out.result
      const ttl = typeof r.confidence === 'number' && r.confidence < 0.5 ? TTL_LOW_CONF_MS : TTL_MS
      const keys = new Set([key, `${r.chain}:${v.address}`])
      await cachePut([...keys], r, ttl)
    }
    return out
  })()
  inflight.set(key, p)
  try {
    return await p
  } finally {
    inflight.delete(key)
  }
}

// ---- action badge per tab ---------------------------------------------------
const BADGE = {
  gas: { text: 'GAS', color: '#15803d' },
  caution: { text: 'WARN', color: '#b45309' },
  ass: { text: 'ASS', color: '#b91c1c' },
  unknown: { text: '?', color: '#6b7280' },
}

async function setTabBadge(tabId, verdict) {
  const b = BADGE[verdict]
  try {
    await chrome.action.setBadgeText({ tabId, text: b ? b.text : '' })
    if (b) await chrome.action.setBadgeBackgroundColor({ tabId, color: b.color })
  } catch (e) { /* tab closed */ }
}

// ---- messaging --------------------------------------------------------------
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (!sender || sender.id !== chrome.runtime.id || !message || typeof message !== 'object') return false
  if (message.type === 'CHECK') {
    handleCheck(message)
      .then(sendResponse)
      .catch((e) => sendResponse({ ok: false, error: (e && e.message) || 'Unexpected error' }))
    return true
  }
  if (message.type === 'MAIN_VERDICT' && sender.tab && typeof sender.tab.id === 'number') {
    const verdict = typeof message.verdict === 'string' ? message.verdict : null
    setTabBadge(sender.tab.id, verdict).then(() => sendResponse({ ok: true }))
    return true
  }
  return false
})
