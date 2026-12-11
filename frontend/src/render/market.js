import { h, extLink } from '../dom.js'
import { fmtAge, fmtPct, fmtPrice, fmtUsd } from '../format.js'

function cell(k, v, cls) {
  return h('div', { class: 'cell' }, h('dt', null, k), h('dd', { class: 'num ' + (cls || '') }, v))
}

export function renderMarket(r) {
  const m = r.market
  const l = r.links || {}
  const linkRow = (pairUrl) => h('div', { class: 'links' },
    pairUrl ? extLink(pairUrl, 'Open pair', 'btn btn-link') : null,
    extLink(l.explorer, 'Explorer', 'btn btn-link'),
    extLink(l.dexscreener, 'DexScreener', 'btn btn-link'),
    l.rugcheck ? extLink(l.rugcheck, 'RugCheck', 'btn btn-link') : null,
  )

  if (!m) {
    return h('section', { class: 'panel', 'aria-labelledby': 'mkt-h' },
      h('h2', { id: 'mkt-h', class: 'panel-h' }, 'Market'),
      h('p', { class: 'muted pad' }, 'No DEX pairs found for this token on this chain, so there is no market data.'),
      linkRow(null),
    )
  }
  const ch = m.price_change_24h_pct
  const chCls = typeof ch !== 'number' ? '' : ch > 0 ? 'up' : ch < 0 ? 'down' : ''
  return h('section', { class: 'panel', 'aria-labelledby': 'mkt-h' },
    h('h2', { id: 'mkt-h', class: 'panel-h' }, 'Market'),
    h('dl', { class: 'strip' },
      cell('Price', fmtPrice(m.price_usd)),
      cell('Liquidity', fmtUsd(m.liquidity_usd)),
      cell('FDV', fmtUsd(m.fdv_usd)),
      cell('Vol 24h', fmtUsd(m.volume_24h_usd)),
      cell('24h', fmtPct(ch, { sign: true }), chCls),
      cell('Pair age', m.pair_created_at ? fmtAge(m.pair_created_at) : '—'),
      cell('Pairs', m.pair_count != null ? String(m.pair_count) : '—'),
      cell('DEX', m.dex || '—'),
    ),
    linkRow(m.pair_url),
  )
}
