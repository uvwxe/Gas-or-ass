import { h, extLink } from '../dom.js'
import { riskLevel } from '../format.js'

const STATUS = {
  ok: { tag: 'OK', text: 'Checked' },
  error: { tag: 'ERROR', text: 'Source failed. Not counted as safe.' },
  unavailable: { tag: 'N/A', text: 'Not applicable or needs an API key.' },
}

export function renderCheck(key, c, open) {
  const status = STATUS[c.status] ? c.status : 'error'
  const ok = status === 'ok' && typeof c.risk === 'number'
  const level = ok ? riskLevel(c.risk) : 'none'

  const bar = ok
    ? h('div', { class: `bar r-${level}`, role: 'img', 'aria-label': `Risk ${c.risk} of 100` },
        h('div', { class: 'bar-fill', style: `width:${Math.max(2, c.risk)}%` }))
    : h('div', { class: `bar bar-void s-${status}`, role: 'img', 'aria-label': 'No risk score for this check' })

  const evidence = c.evidence && c.evidence.length
    ? h('table', { class: 'evidence' },
        h('caption', { class: 'sr' }, `${c.label} evidence`),
        h('tbody', null, c.evidence.map((e) => h('tr', null, h('th', { scope: 'row' }, e.label), h('td', { class: 'num' }, e.value)))))
    : h('p', { class: 'muted ev-empty' }, status === 'ok' ? 'No evidence rows provided.' : 'No evidence: ' + STATUS[status].text)

  const sources = c.sources && c.sources.length
    ? h('p', { class: 'sources' }, 'Sources: ',
        c.sources.map((s, i) => [i ? ' · ' : '', s.url ? extLink(s.url, s.name) : s.name]))
    : null

  const pct = Math.round((c.weight || 0) * 100)
  const d = h('details', { class: `check s-${status}`, 'data-key': key, open: open ? true : null },
    h('summary', null,
      h('span', { class: 'check-name' }, c.label || key),
      h('span', { class: `status st-${status}` }, STATUS[status].tag),
      bar,
      h('span', { class: `risk-num num r-${level}` }, ok ? String(c.risk) : '—'),
      h('span', { class: 'weight num', title: 'Share of the confidence and score' }, `w ${pct}%`),
    ),
    h('div', { class: 'check-body' },
      h('p', { class: 'check-sum' }, c.summary || ''),
      evidence,
      sources,
    ),
  )
  return d
}

export function renderChecks(r, onToggleAll) {
  const entries = Object.entries(r.checks || {})
  const list = h('div', { class: 'checks' }, entries.map(([k, c]) => renderCheck(k, c, true)))
  const btn = h('button', { type: 'button', class: 'btn btn-sm', onclick: () => {
    const ds = [...list.querySelectorAll('details')]
    const anyClosed = ds.some((d) => !d.open)
    ds.forEach((d) => { d.open = anyClosed })
    btn.textContent = anyClosed ? 'Collapse all' : 'Expand all'
    onToggleAll && onToggleAll()
  } }, 'Collapse all')
  return h('section', { class: 'panel', 'aria-labelledby': 'chk-h' },
    h('div', { class: 'panel-head' }, h('h2', { id: 'chk-h', class: 'panel-h' }, 'Checks ', h('span', { class: 'count' }, String(entries.length))), btn),
    list,
  )
}
