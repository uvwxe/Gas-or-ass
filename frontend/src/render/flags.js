import { h } from '../dom.js'

const LABEL = { critical: 'CRIT', warning: 'WARN', info: 'INFO' }
const ORDER = { critical: 0, warning: 1, info: 2 }

export function renderFlags(r) {
  const flags = [...(r.flags || [])].sort((a, b) => (ORDER[a.severity] ?? 3) - (ORDER[b.severity] ?? 3))
  const labels = Object.fromEntries(Object.entries(r.checks || {}).map(([k, c]) => [k, c.label]))
  return h('section', { class: 'panel', 'aria-labelledby': 'flags-h' },
    h('h2', { id: 'flags-h', class: 'panel-h' }, 'Flags ', h('span', { class: 'count' }, String(flags.length))),
    flags.length
      ? h('ul', { class: 'flags' }, flags.map((f) =>
          h('li', { class: `flag sev-${ORDER[f.severity] !== undefined ? f.severity : 'info'}` },
            h('span', { class: 'sev' }, LABEL[f.severity] || 'INFO'),
            h('span', { class: 'flag-check' }, labels[f.check] || f.check || ''),
            h('span', { class: 'flag-msg' }, f.message),
          )))
      : h('p', { class: 'muted pad' }, 'No flags raised. That is only meaningful if confidence is high.'),
  )
}
