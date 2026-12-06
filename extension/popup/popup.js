import { addressKind, getSettings, reportUrl, safeHref, shortAddr, fmtUsd, verdictLabel } from '../shared/util.js'

const $ = (id) => document.getElementById(id)
const input = $('address'), chainSel = $('chain'), status = $('status'), out = $('result'), checkBtn = $('check')

function h(tag, props, ...kids) {
  const n = document.createElement(tag)
  if (props) for (const k of Object.keys(props)) {
    if (k === 'class') n.className = props[k]
    else if (k === 'text') n.textContent = props[k]
    else n.setAttribute(k, props[k])
  }
  for (const c of kids) if (c != null && c !== false) n.append(c)
  return n
}

function setStatus(text, isError) {
  status.textContent = text || ''
  status.className = isError ? 'err' : 'dim'
}

async function send(msg) {
  try {
    const r = await chrome.runtime.sendMessage(msg)
    return r || { ok: false, error: 'No response from the extension background worker.' }
  } catch (e) {
    return { ok: false, error: 'Extension error: ' + ((e && e.message) || e) }
  }
}

function syncChain() {
  const kind = addressKind(input.value)
  for (const o of chainSel.options) {
    if (!o.value) o.disabled = false
    else o.disabled = (kind === 'solana' && o.value !== 'solana') || (kind === 'evm' && o.value === 'solana')
  }
  if (chainSel.selectedOptions[0].disabled) chainSel.value = kind === 'solana' ? 'solana' : ''
  if (kind === 'solana') chainSel.value = 'solana'
}

function renderResult(r, web) {
  out.replaceChildren()
  const conf = Math.round((r.confidence || 0) * 100)
  const m = r.market
  out.append(
    h('div', { class: 'head' },
      h('div', { class: 'verdict ' + r.verdict, text: verdictLabel(r.verdict) }),
      h('div', { class: 'meters' },
        h('div', { text: 'risk ' + (r.score == null ? 'n/a' : r.score + '/100') }),
        h('div', { class: 'dim', text: 'confidence ' + conf + '%' }))),
    h('div', { class: 'bar ' + r.verdict, title: 'Risk score' },
      h('i', { style: 'width:' + (typeof r.score === 'number' ? Math.max(0, Math.min(100, r.score)) : 0) + '%' })),
    h('div', { class: 'id mono dim' },
      h('span', { text: (m && m.symbol ? m.symbol + ' · ' : '') + r.chain }),
      h('span', { text: shortAddr(r.address), title: r.address })),
    h('p', { class: 'summary', text: r.summary || '' }))

  if (m) {
    const bits = [
      ['price', m.price_usd != null ? fmtUsd(m.price_usd) : null],
      ['liq', fmtUsd(m.liquidity_usd)],
      ['fdv', fmtUsd(m.fdv_usd)],
      ['vol24h', fmtUsd(m.volume_24h_usd)],
      ['24h', m.price_change_24h_pct != null ? (m.price_change_24h_pct > 0 ? '+' : '') + m.price_change_24h_pct.toFixed(1) + '%' : null],
      ['pairs', m.pair_count != null ? String(m.pair_count) : null],
    ].filter((b) => b[1] != null)
    out.append(h('div', { class: 'market' }, ...bits.map((b) => h('span', { text: b[0] + ' ' + b[1] }))))
  }

  const flags = r.flags || []
  if (flags.length) {
    out.append(h('h3', { text: 'Flags (' + flags.length + ')' }))
    const ul = h('ul', { class: 'flags' })
    for (const f of flags) {
      ul.append(h('li', { class: f.severity },
        h('span', { class: 'sev', text: f.severity }), document.createTextNode(f.message || '')))
    }
    out.append(ul)
  }

  const checks = r.checks || {}
  const keys = Object.keys(checks)
  if (keys.length) {
    out.append(h('h3', { text: 'Checks' }))
    for (const k of keys) {
      const c = checks[k]
      const d = h('details', { class: 'check' },
        h('summary', null,
          h('span', { text: c.label || k }),
          h('span', { class: 'pill ' + c.status, text: c.status === 'ok' && c.risk != null ? 'risk ' + c.risk : c.status }),
          h('span', { class: 'dim', text: c.summary || '' })))
      const ev = (c.evidence || [])
      const src = (c.sources || [])
      if (ev.length || src.length) {
        const box = h('div', { class: 'ev' })
        for (const e of ev) box.append(h('div', null, h('span', { text: e.label }), h('span', { text: e.value })))
        if (src.length) {
          const line = h('div', null, h('span', { text: 'sources' }))
          const span = h('span')
          src.forEach((s, i) => {
            const href = s.url && safeHref(s.url)
            if (i) span.append(', ')
            span.append(href ? h('a', { href, target: '_blank', rel: 'noopener noreferrer', text: s.name }) : document.createTextNode(s.name))
          })
          line.append(span)
          box.append(line)
        }
        d.append(box)
      }
      out.append(d)
    }
  }

  const links = h('div', { class: 'links' })
  const rep = reportUrl(web, r.address, r.chain)
  if (rep) links.append(h('a', { class: 'report', href: rep, target: '_blank', rel: 'noopener noreferrer', text: 'Open full report' }))
  const L = r.links || {}
  for (const [name, key] of [['Explorer', 'explorer'], ['DexScreener', 'dexscreener'], ['RugCheck', 'rugcheck']]) {
    const href = L[key] && safeHref(L[key])
    if (href) links.append(h('a', { href, target: '_blank', rel: 'noopener noreferrer', text: name }))
  }
  out.append(links)

  const meta = r.meta || {}
  const bits = []
  if (meta.checked_at) bits.push('checked ' + meta.checked_at.replace('T', ' ').replace(/\.\d+/, '').replace(/\+00:00$|Z$/, ' UTC'))
  if (meta.cached) bits.push('cached' + (meta.cache_age_seconds ? ' ' + meta.cache_age_seconds + 's' : ''))
  if (meta.duration_ms != null) bits.push(meta.duration_ms + ' ms')
  if (bits.length) out.append(h('div', { class: 'meta dim mono', text: bits.join(' · ') }))
  out.classList.remove('hidden')
}

async function runCheck() {
  const address = input.value.trim()
  if (!addressKind(address)) {
    out.classList.add('hidden')
    return setStatus('Enter a valid EVM (0x…, 42 chars) or Solana address.', true)
  }
  checkBtn.disabled = true
  setStatus('Checking…')
  const resp = await send({ type: 'CHECK', address, chain: chainSel.value || null })
  checkBtn.disabled = false
  if (!resp.ok || !resp.result) {
    out.classList.add('hidden')
    return setStatus(resp.error || 'Check failed.', true)
  }
  setStatus('')
  const { webUrl } = await getSettings()
  renderResult(resp.result, webUrl)
}

$('form').addEventListener('submit', (e) => { e.preventDefault(); runCheck() })
input.addEventListener('input', syncChain)
$('settings-link').addEventListener('click', (e) => { e.preventDefault(); chrome.runtime.openOptionsPage() })
$('paste').addEventListener('click', async () => {
  try {
    const text = (await navigator.clipboard.readText()).trim()
    if (!text) return setStatus('Clipboard is empty.', true)
    input.value = text
    syncChain()
    runCheck()
  } catch (e) {
    setStatus('Cannot read the clipboard: ' + ((e && e.message) || e), true)
  }
})

// Auto-check the main token of the active tab, if a content script is running there.
async function init() {
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true })
    if (!tab || tab.id == null) return
    const main = await chrome.tabs.sendMessage(tab.id, { type: 'GET_MAIN_TOKEN' })
    if (main && addressKind(main.address)) {
      input.value = main.address
      chainSel.value = main.chain || ''
      syncChain()
      runCheck()
    }
  } catch (e) { /* no content script on this tab */ }
}
init()
