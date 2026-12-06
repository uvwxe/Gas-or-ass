import { h } from '../dom.js'
import { chainName, confidenceLevel, fmtAgoIso, fmtConfidence, shortAddr } from '../format.js'
import { verdictOf } from './verdict.js'

function verdictPill(v) {
  const k = verdictOf(v)
  return h('span', { class: `pill p-${k}` }, k.toUpperCase())
}

/** GET /recent: {address, chain, verdict, score, symbol, checked_at} */
export function renderRecent(list, onOpen, error) {
  if (error) return h('p', { class: 'muted pad' }, 'Recent checks unavailable: ' + error)
  if (!list.length) return h('p', { class: 'muted pad' }, 'No checks yet.')
  return h('ul', { class: 'recent' }, list.map((e) =>
    h('li', null,
      h('button', { type: 'button', class: 'recent-btn', title: e.address, onclick: () => onOpen(e) },
        verdictPill(e.verdict),
        h('span', { class: 'r-sym' }, e.symbol || shortAddr(e.address)),
        h('span', { class: 'r-meta muted' }, `${chainName(e.chain)} · ${e.score == null ? 'n/a' : e.score} · ${fmtAgoIso(e.checked_at)}`),
      ))))
}

/** Compare table of the user's own history. */
export function renderHistory(list, onOpen, onClear) {
  if (!list.length) return h('p', { class: 'muted pad' }, 'Your checks will be listed here for comparison.')
  const rows = list.map((e) =>
    h('tr', null,
      h('th', { scope: 'row' }, h('button', { type: 'button', class: 'link-btn', title: e.address, onclick: () => onOpen(e) }, e.symbol || shortAddr(e.address))),
      h('td', null, chainName(e.chain)),
      h('td', null, verdictPill(e.verdict)),
      h('td', { class: 'num r' }, e.score == null ? 'n/a' : String(e.score)),
      h('td', { class: `num r conf-${confidenceLevel(e.confidence)}` }, fmtConfidence(e.confidence)),
      h('td', { class: 'muted nowrap' }, fmtAgoIso(e.checked_at)),
    ))
  return h('div', null,
    h('div', { class: 'table-wrap' },
      h('table', { class: 'history' },
        h('thead', null, h('tr', null,
          ['Token', 'Chain', 'Verdict'].map((t) => h('th', { scope: 'col' }, t)),
          ['Risk', 'Conf'].map((t) => h('th', { scope: 'col', class: 'r' }, t)),
          h('th', { scope: 'col' }, 'When'))),
        h('tbody', null, rows))),
    h('button', { type: 'button', class: 'btn btn-sm btn-quiet', onclick: onClear }, 'Clear history'),
  )
}
