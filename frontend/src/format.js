// Pure formatting helpers. No DOM, no Vite globals: unit-testable under node:test.

const dash = '—'

function isNum(n) {
  return typeof n === 'number' && Number.isFinite(n)
}

export function fmtCompact(n) {
  if (!isNum(n)) return dash
  const abs = Math.abs(n)
  const units = [
    [1e12, 'T'],
    [1e9, 'B'],
    [1e6, 'M'],
    [1e3, 'K'],
  ]
  for (const [size, suffix] of units) {
    if (abs >= size) {
      const v = n / size
      const s = Math.abs(v) >= 10 ? v.toFixed(1) : v.toFixed(2)
      return s.replace(/\.?0+$/, '') + suffix
    }
  }
  return n.toFixed(abs >= 100 ? 0 : 2).replace(/\.?0+$/, '') || '0'
}

export function fmtUsd(n) {
  if (!isNum(n)) return dash
  if (Math.abs(n) < 1000) return '$' + (n === 0 ? '0' : n.toFixed(2).replace(/\.?0+$/, ''))
  return (n < 0 ? '-$' : '$') + fmtCompact(Math.abs(n))
}

/** Token price: 4 significant digits for sub-dollar values, never scientific notation. */
export function fmtPrice(p) {
  if (!isNum(p)) return dash
  if (p === 0) return '$0'
  const abs = Math.abs(p)
  if (abs >= 1000) return '$' + p.toLocaleString('en-US', { maximumFractionDigits: 0 })
  if (abs >= 1) return '$' + p.toFixed(2)
  const decimals = Math.min(14, Math.max(2, -Math.floor(Math.log10(abs)) + 3))
  return '$' + p.toFixed(decimals)
}

export function fmtPct(n, { sign = false } = {}) {
  if (!isNum(n)) return dash
  const s = Math.abs(n) >= 100 ? n.toFixed(0) : n.toFixed(Math.abs(n) >= 10 ? 1 : 2)
  const trimmed = s.replace(/\.0+$/, '')
  return (sign && n > 0 ? '+' : '') + trimmed + '%'
}

export function fmtConfidence(c) {
  if (!isNum(c)) return dash
  return Math.round(c * 100) + '%'
}

/** Seconds -> "just now", "4 min ago", "3 h ago", "2 d ago". */
export function fmtAgo(seconds) {
  if (!isNum(seconds) || seconds < 0) return dash
  if (seconds < 10) return 'just now'
  if (seconds < 60) return Math.round(seconds) + ' s ago'
  if (seconds < 3600) return Math.round(seconds / 60) + ' min ago'
  if (seconds < 86400) return Math.round(seconds / 3600) + ' h ago'
  return Math.round(seconds / 86400) + ' d ago'
}

/** ISO timestamp -> relative text, using `now` (ms) for testability. */
export function fmtAgoIso(iso, now = Date.now()) {
  const t = Date.parse(iso)
  if (Number.isNaN(t)) return dash
  return fmtAgo(Math.max(0, (now - t) / 1000))
}

/** Age of a pair: "3 d", "5 h", "1 y 2 mo". */
export function fmtAge(iso, now = Date.now()) {
  const t = Date.parse(iso)
  if (Number.isNaN(t)) return dash
  const s = Math.max(0, (now - t) / 1000)
  if (s < 3600) return Math.max(1, Math.round(s / 60)) + ' min'
  if (s < 86400) return Math.round(s / 3600) + ' h'
  const d = s / 86400
  if (d < 60) return Math.floor(d) + ' d'
  if (d < 730) return Math.floor(d / 30) + ' mo'
  const y = Math.floor(d / 365)
  const mo = Math.floor((d - y * 365) / 30)
  return y + ' y' + (mo ? ' ' + mo + ' mo' : '')
}

export function fmtDuration(seconds) {
  if (!isNum(seconds) || seconds < 0) return dash
  const s = Math.round(seconds)
  if (s < 60) return s + ' s'
  if (s < 3600) return Math.floor(s / 60) + ' min' + (s % 60 ? ' ' + (s % 60) + ' s' : '')
  const h = Math.floor(s / 3600)
  const m = Math.round((s % 3600) / 60)
  return h + ' h' + (m ? ' ' + m + ' min' : '')
}

export function shortAddr(a, head = 6, tail = 4) {
  if (typeof a !== 'string') return ''
  return a.length <= head + tail + 1 ? a : a.slice(0, head) + '…' + a.slice(-tail)
}

/** Only http(s) URLs may reach an href. Returns the normalised URL or null. */
export function safeUrl(u) {
  if (typeof u !== 'string') return null
  try {
    const url = new URL(u)
    return url.protocol === 'http:' || url.protocol === 'https:' ? url.href : null
  } catch {
    return null
  }
}

export const CHAIN_NAMES = {
  ethereum: 'Ethereum',
  bsc: 'BSC',
  base: 'Base',
  solana: 'Solana',
}

export function chainName(c) {
  return CHAIN_NAMES[c] || c || dash
}

/** low (<0.5) confidence is the point where the backend stops giving a score. */
export function confidenceLevel(c) {
  if (!isNum(c)) return 'none'
  if (c < 0.5) return 'low'
  if (c < 0.8) return 'medium'
  return 'high'
}

export function riskLevel(r) {
  if (!isNum(r)) return 'none'
  if (r < 30) return 'low'
  if (r < 60) return 'mid'
  return 'high'
}
