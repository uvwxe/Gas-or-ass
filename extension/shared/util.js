// Shared by the service worker (ES module), popup and options pages.
// The content script is a classic script and keeps its own small copies of the
// address regexes and the report-URL builder (it cannot import modules).

export const DEFAULT_API_URL = 'http://localhost:8000'
export const DEFAULT_WEB_URL = 'http://localhost:5173'
export const CHAINS = ['ethereum', 'bsc', 'base', 'solana']

// Strict boundaries: not preceded or followed by a word character, so a 0x + 64 hex
// transaction hash never yields a 40-hex "address".
export const EVM_RE = /^0x[0-9a-fA-F]{40}$/
export const SOL_RE = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/

export function addressKind(addr) {
  if (typeof addr !== 'string') return null
  const a = addr.trim()
  if (EVM_RE.test(a)) return 'evm'
  if (SOL_RE.test(a)) return 'solana'
  return null
}

export function normalizeAddress(addr) {
  const a = String(addr || '').trim()
  return addressKind(a) === 'evm' ? a.toLowerCase() : a
}

// Returns {ok, url, origin} or {ok:false, error}. Keeps origin + path, drops query/hash.
export function parseBaseUrl(input) {
  let u
  try {
    u = new URL(String(input || '').trim())
  } catch (e) {
    return { ok: false, error: 'Not a valid URL (include http:// or https://).' }
  }
  if (u.protocol !== 'http:' && u.protocol !== 'https:') {
    return { ok: false, error: 'Only http:// and https:// URLs are allowed.' }
  }
  if (u.username || u.password) {
    return { ok: false, error: 'URLs with embedded credentials are not allowed.' }
  }
  return { ok: true, url: u.origin + u.pathname.replace(/\/+$/, ''), origin: u.origin }
}

export async function getSettings() {
  const data = await chrome.storage.local.get(['api_url', 'web_url'])
  const api = parseBaseUrl(data.api_url)
  const web = parseBaseUrl(data.web_url)
  return {
    apiUrl: api.ok ? api.url : DEFAULT_API_URL,
    webUrl: web.ok ? web.url : DEFAULT_WEB_URL,
  }
}

export function reportUrl(webUrl, address, chain) {
  try {
    const u = new URL(webUrl)
    u.searchParams.set('a', address)
    if (chain) u.searchParams.set('c', chain)
    return u.toString()
  } catch (e) {
    return null
  }
}

// Only http(s) links from API data ever become hrefs.
export function safeHref(href) {
  try {
    const u = new URL(href)
    return u.protocol === 'https:' || u.protocol === 'http:' ? u.toString() : null
  } catch (e) {
    return null
  }
}

export function shortAddr(a) {
  return a && a.length > 14 ? a.slice(0, 6) + '…' + a.slice(-4) : a || ''
}

export function fmtUsd(n) {
  if (n == null || isNaN(n)) return '–'
  const abs = Math.abs(n)
  if (abs >= 1e9) return '$' + (n / 1e9).toFixed(2) + 'B'
  if (abs >= 1e6) return '$' + (n / 1e6).toFixed(2) + 'M'
  if (abs >= 1e3) return '$' + (n / 1e3).toFixed(1) + 'K'
  if (abs >= 1) return '$' + n.toFixed(2)
  if (abs === 0) return '$0'
  return '$' + n.toPrecision(3)
}

export function verdictLabel(v) {
  return { gas: 'GAS', caution: 'CAUTION', ass: 'ASS' }[v] || 'UNKNOWN'
}
