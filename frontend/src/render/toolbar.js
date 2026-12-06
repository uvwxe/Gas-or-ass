import { h } from '../dom.js'
import { fmtAgo, fmtAgoIso } from '../format.js'

export function cacheText(meta) {
  if (!meta) return ''
  if (meta.cached) return `cached ${fmtAgo(meta.cache_age_seconds)}`
  return 'fresh result' + (typeof meta.duration_ms === 'number' ? ` (${(meta.duration_ms / 1000).toFixed(1)} s)` : '')
}

export function renderToolbar(r, actions) {
  const meta = r.meta || {}
  const b = (label, fn, extra) => h('button', { type: 'button', class: 'btn' + (extra ? ' ' + extra : ''), onclick: fn }, label)
  return h('div', { class: 'toolbar', role: 'toolbar', 'aria-label': 'Result actions' },
    b('Copy address', () => actions.copyAddress(r)),
    b('Copy report', () => actions.copyReport(r)),
    b('Copy link', () => actions.copyLink(r)),
    b('Re-check', () => actions.recheck(r), 'btn-primary'),
    h('span', { class: 'cache-age' + (meta.cached ? ' is-cached' : '') },
      cacheText(meta),
      meta.checked_at ? h('span', { class: 'muted' }, ` · checked ${fmtAgoIso(meta.checked_at)}`) : null),
  )
}
