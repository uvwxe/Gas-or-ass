import { h } from '../dom.js'
import { shortAddr } from '../format.js'

export function renderLoading(address, chain) {
  return h('div', { class: 'status-box loading', role: 'status' },
    h('strong', null, 'Checking '), h('code', null, shortAddr(address, 10, 6)),
    chain ? ` on ${chain}` : ' (chain auto-detect)',
    h('span', { class: 'muted' }, ' … six checks run in parallel, a cold lookup can take 5 to 10 s.'),
  )
}

export function renderError(err) {
  const kind = err.kind || 'http'
  const title = { network: 'Backend unreachable', rate_limit: 'Rate limited', http: 'Check failed' }[kind] || 'Check failed'
  return h('div', { class: `status-box error e-${kind}`, role: 'alert' },
    h('strong', { class: 'err-title' }, title),
    h('p', { class: 'err-detail' }, err.detail || err.message || 'Unknown error'),
    err.status ? h('p', { class: 'muted' }, `HTTP ${err.status}`) : null,
  )
}

export function renderEmpty() {
  return h('div', { class: 'status-box empty' },
    h('p', null, h('strong', null, 'Paste a token contract address above.'), ' It checks as soon as you paste or press Enter.'),
    h('ul', { class: 'tips' },
      h('li', null, 'EVM (0x…) on Ethereum, BSC or Base, or Solana (base58). Leave chain on Auto to detect it.'),
      h('li', null, h('kbd', null, '/'), ' focuses the box, ', h('kbd', null, 'Esc'), ' clears it.'),
      h('li', null, 'Low confidence or UNKNOWN means too few checks completed. It is not a safe result.'),
    ),
  )
}
