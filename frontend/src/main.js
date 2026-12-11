import './style.css'
import { checkToken, fetchRecent, ApiError } from './api.js'
import { h } from './dom.js'
import { buildReport, shareUrl } from './report.js'
import { addHistory, clearHistory, entryFromResult, loadHistory } from './state/history.js'
import { renderVerdict } from './render/verdict.js'
import { renderFlags } from './render/flags.js'
import { renderMarket } from './render/market.js'
import { renderChecks } from './render/checks.js'
import { renderToolbar } from './render/toolbar.js'
import { renderHistory, renderRecent } from './render/lists.js'
import { renderEmpty, renderError, renderLoading } from './render/status.js'

const $ = (id) => document.getElementById(id)
const form = $('form')
const input = $('addr')
const chainSel = $('chain')
const goBtn = $('go')
const out = $('result')

let controller = null // AbortController of the in-flight check
let seq = 0 // request counter: only the latest request may render
let current = null // last rendered result

/* ---------- helpers ---------- */

let toastTimer
function toast(msg) {
  const t = $('toast')
  t.textContent = msg
  t.classList.add('show')
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => t.classList.remove('show'), 1800)
}

async function copy(text, okMsg) {
  try {
    await navigator.clipboard.writeText(text)
  } catch {
    const ta = h('textarea', { style: 'position:fixed;opacity:0' })
    ta.value = text
    document.body.appendChild(ta)
    ta.select()
    let ok = false
    try { ok = document.execCommand('copy') } catch { /* ignore */ }
    ta.remove()
    if (!ok) return toast('Copy failed. Select the text manually.')
  }
  toast(okMsg)
}

function setUrl(address, chain, mode) {
  const u = new URL(location.href)
  u.search = ''
  if (address) u.searchParams.set('a', address)
  if (chain) u.searchParams.set('c', chain)
  if (u.href === location.href) return
  history[mode === 'replace' ? 'replaceState' : 'pushState'](null, '', u)
}

/* ---------- core: run a check ---------- */

async function run({ address, chain, refresh = false, url = 'push' }) {
  address = (address || '').trim()
  if (!address) return
  if (controller) controller.abort()
  controller = new AbortController()
  const mine = ++seq
  const signal = controller.signal

  input.value = address
  chainSel.value = chain || ''
  if (url) setUrl(address, chain, url)
  current = null
  out.setAttribute('aria-busy', 'true')
  goBtn.textContent = 'Checking…'
  out.replaceChildren(renderLoading(address, chain))

  try {
    const r = await checkToken({ address, chain, refresh, signal })
    if (mine !== seq || signal.aborted) return // stale
    current = r
    show(r)
    // Pin the resolved chain in the URL so the link is reproducible.
    if (!chain && r.chain) setUrl(address, r.chain, 'replace')
    renderHistoryPanel(addHistory(entryFromResult(r)))
    loadRecent()
  } catch (e) {
    if (mine !== seq || (e instanceof ApiError && e.kind === 'abort')) return
    out.replaceChildren(renderError(e instanceof ApiError ? e : { kind: 'http', detail: 'Unexpected error: ' + (e && e.message) }))
  } finally {
    if (mine === seq) {
      out.setAttribute('aria-busy', 'false')
      goBtn.textContent = 'Check'
    }
  }
}

const actions = {
  copyAddress: (r) => copy(r.address, 'Address copied'),
  copyReport: (r) => copy(buildReport(r), 'Report copied'),
  copyLink: (r) => copy(shareUrl(location, r.address, r.chain), 'Link copied'),
  recheck: (r) => run({ address: r.address, chain: r.chain, refresh: true, url: 'replace' }),
}

function show(r) {
  out.replaceChildren(
    renderVerdict(r),
    renderToolbar(r, actions),
    renderFlags(r),
    renderMarket(r),
    renderChecks(r),
  )
  document.title = `${(r.market && r.market.symbol) || 'Token'} ${String(r.verdict).toUpperCase()} | Gas or Ass`
}

/* ---------- side lists ---------- */

const open = (e) => run({ address: e.address, chain: e.chain })

function renderHistoryPanel(list = loadHistory()) {
  $('history').replaceChildren(renderHistory(list, open, () => renderHistoryPanel(clearHistory())))
}

async function loadRecent() {
  try {
    $('recent').replaceChildren(renderRecent(await fetchRecent(20), open))
  } catch (e) {
    $('recent').replaceChildren(renderRecent([], open, e.detail || 'backend unreachable'))
  }
}

/* ---------- events ---------- */

form.addEventListener('submit', (ev) => {
  ev.preventDefault()
  run({ address: input.value, chain: chainSel.value }) // read live value, never stale state
})

input.addEventListener('paste', () => {
  // Value is only available after the paste event; read it then, not from earlier state.
  setTimeout(() => { if (input.value.trim()) form.requestSubmit() }, 0)
})

chainSel.addEventListener('change', () => { if (input.value.trim() && current) form.requestSubmit() })
$('recent-refresh').addEventListener('click', loadRecent)

function isTyping(el) {
  return el && (el.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName))
}

document.addEventListener('keydown', (ev) => {
  if (ev.key === '/' && !ev.ctrlKey && !ev.metaKey && !ev.altKey && !isTyping(document.activeElement)) {
    ev.preventDefault()
    input.focus()
    input.select()
  } else if (ev.key === 'Escape' && document.activeElement === input) {
    input.value = ''
  }
})

window.addEventListener('popstate', () => fromUrl('none'))

function fromUrl(urlMode) {
  const p = new URLSearchParams(location.search)
  const a = (p.get('a') || '').trim()
  if (a) run({ address: a, chain: p.get('c') || '', url: urlMode })
  else {
    if (controller) controller.abort()
    seq++
    current = null
    input.value = ''
    out.setAttribute('aria-busy', 'false')
    goBtn.textContent = 'Check'
    out.replaceChildren(renderEmpty())
    document.title = 'Gas or Ass: token risk checker'
  }
}

/* ---------- boot ---------- */
renderHistoryPanel()
loadRecent()
out.replaceChildren(renderEmpty())
input.focus()
if (new URLSearchParams(location.search).get('a')) fromUrl('replace')
