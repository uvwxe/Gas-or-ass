// Plain-text (markdown-ish) report for pasting into Discord / Telegram.
import { chainName, fmtAge, fmtAgo, fmtConfidence, fmtPct, fmtPrice, fmtUsd } from './format.js'

const STATUS = { ok: 'OK', error: 'ERROR', unavailable: 'N/A' }

export function buildReport(r) {
  const m = r.market
  const sym = m && m.symbol ? m.symbol : 'Unknown token'
  const lines = []
  lines.push(`**${sym}${m && m.name && m.name !== m.symbol ? ` (${m.name})` : ''}** on ${chainName(r.chain)}`)
  lines.push('`' + r.address + '`')
  const score = typeof r.score === 'number' ? `risk ${r.score}/100` : 'risk n/a'
  lines.push(`Verdict: **${String(r.verdict).toUpperCase()}** | ${score} | confidence ${fmtConfidence(r.confidence)}`)
  if (r.verdict === 'unknown' || (typeof r.confidence === 'number' && r.confidence < 0.5)) {
    lines.push('WARNING: low confidence, too few checks completed to trust a score.')
  }
  if (r.summary) lines.push(r.summary)

  if (r.flags && r.flags.length) {
    lines.push('', '**Flags**')
    for (const f of r.flags) lines.push(`- [${String(f.severity).toUpperCase()}] ${f.message}`)
  }

  if (m) {
    lines.push('', '**Market**')
    const parts = [
      `price ${fmtPrice(m.price_usd)}`,
      `liq ${fmtUsd(m.liquidity_usd)}`,
      `FDV ${fmtUsd(m.fdv_usd)}`,
      `vol24h ${fmtUsd(m.volume_24h_usd)}`,
      `24h ${fmtPct(m.price_change_24h_pct, { sign: true })}`,
    ]
    if (m.pair_created_at) parts.push(`age ${fmtAge(m.pair_created_at)}`)
    if (m.pair_count != null) parts.push(`${m.pair_count} pair${m.pair_count === 1 ? '' : 's'}`)
    if (m.dex) parts.push(m.dex)
    lines.push(parts.join(' | '))
  }

  const checks = Object.values(r.checks || {})
  if (checks.length) {
    lines.push('', '**Checks**')
    for (const c of checks) {
      const risk = c.status === 'ok' && typeof c.risk === 'number' ? ` risk ${c.risk}` : ''
      lines.push(`- ${c.label}: ${STATUS[c.status] || c.status}${risk} (weight ${Math.round((c.weight || 0) * 100)}%) ${c.summary || ''}`.trimEnd())
    }
  }

  const l = r.links || {}
  const links = [l.explorer && `Explorer: ${l.explorer}`, l.dexscreener && `DexScreener: ${l.dexscreener}`, l.rugcheck && `RugCheck: ${l.rugcheck}`].filter(Boolean)
  if (links.length) lines.push('', ...links)

  const meta = r.meta || {}
  const age = meta.cached ? `cached ${fmtAgo(meta.cache_age_seconds)}` : 'fresh'
  lines.push('', `Checked ${meta.checked_at || 'n/a'} (${age}). Not financial advice.`)
  return lines.join('\n')
}

export function shareUrl(loc, address, chain) {
  const u = new URL(loc.origin + loc.pathname)
  u.searchParams.set('a', address)
  if (chain) u.searchParams.set('c', chain)
  return u.href
}
