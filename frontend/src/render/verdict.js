import { h } from '../dom.js'
import { chainName, confidenceLevel, fmtConfidence, shortAddr } from '../format.js'

const VERDICT_LABEL = { gas: 'GAS', caution: 'CAUTION', ass: 'ASS', unknown: 'UNKNOWN' }
const VERDICT_HINT = { gas: 'looks safe', caution: 'mixed signals', ass: 'high risk', unknown: 'not enough data' }

export function verdictOf(v) {
  return VERDICT_LABEL[v] ? v : 'unknown'
}

export function renderVerdict(r) {
  const verdict = verdictOf(r.verdict)
  const conf = typeof r.confidence === 'number' ? r.confidence : 0
  const level = confidenceLevel(r.confidence)
  const checks = Object.values(r.checks || {})
  const notOk = checks.filter((c) => c.status !== 'ok')
  const m = r.market

  const confBar = h('div', { class: 'meter', role: 'img', 'aria-label': `Confidence ${fmtConfidence(conf)}` },
    h('div', { class: 'meter-fill', style: `width:${Math.round(conf * 100)}%` }),
    h('div', { class: 'meter-mark', style: 'left:50%', title: 'Below 50% the backend withholds the score' }),
  )

  const warn =
    level === 'low' || verdict === 'unknown'
      ? h('div', { class: 'banner banner-warn', role: 'note' },
          h('strong', null, verdict === 'unknown' ? 'No verdict. ' : 'Low confidence. '),
          `Only ${fmtConfidence(conf)} of the weighted checks completed. ` +
            (verdict === 'unknown' ? 'Do not read this as safe.' : 'Treat the score as unreliable.'),
        )
      : null

  const failed = notOk.length
    ? h('p', { class: 'incomplete' },
        h('strong', null, `${checks.length - notOk.length} of ${checks.length} checks completed. `),
        'Not counted as safe: ',
        notOk.map((c, i) => [i ? ', ' : '', `${c.label} (${c.status === 'error' ? 'failed' : 'n/a'})`]),
      )
    : null

  return h('section', { class: `verdict v-${verdict}`, 'aria-label': 'Verdict' },
    h('div', { class: 'verdict-head' },
      h('div', { class: 'badge' },
        h('span', { class: 'badge-word' }, VERDICT_LABEL[verdict]),
        h('span', { class: 'badge-hint' }, VERDICT_HINT[verdict]),
      ),
      h('div', { class: 'stat' },
        h('span', { class: 'stat-k' }, 'Risk'),
        h('span', { class: 'stat-v num' + (r.score == null ? ' is-null' : '') },
          r.score == null ? 'n/a' : String(r.score),
          r.score == null ? null : h('span', { class: 'stat-of' }, '/100')),
        h('span', { class: 'stat-note' }, r.score == null ? 'withheld' : 'higher = worse'),
      ),
      h('div', { class: `stat conf-${level}` },
        h('span', { class: 'stat-k' }, 'Confidence'),
        h('span', { class: 'stat-v num' }, fmtConfidence(r.confidence)),
        confBar,
      ),
      h('div', { class: 'ident' },
        h('div', { class: 'ident-name' },
          h('strong', null, (m && m.symbol) || 'Unknown token'),
          m && m.name && m.name !== m.symbol ? h('span', { class: 'muted' }, ' ' + m.name) : null,
          h('span', { class: 'chip' }, chainName(r.chain)),
        ),
        h('code', { class: 'addr', title: r.address }, r.address),
      ),
    ),
    h('p', { class: 'summary' }, r.summary || 'No summary provided.'),
    warn,
    failed,
  )
}

export { shortAddr }
