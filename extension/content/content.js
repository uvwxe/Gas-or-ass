// Gas or Ass content script (classic script; cannot import modules).
// Auto-checks only the page's main token; other addresses get a small "check" chip.
(() => {
  'use strict'
  if (window.__goaLoaded) return
  window.__goaLoaded = true

  const EVM_G = /(?<![0-9A-Za-z_])0x[0-9a-fA-F]{40}(?![0-9A-Za-z_])/g
  const SOL_G = /(?<![0-9A-Za-z_])[1-9A-HJ-NP-Za-km-z]{32,44}(?![0-9A-Za-z_])/g
  const EVM_FULL = /^0x[0-9a-fA-F]{40}$/
  const SOL_FULL = /^[1-9A-HJ-NP-Za-km-z]{32,44}$/
  const SLUGS = { ethereum: 'ethereum', bsc: 'bsc', base: 'base', solana: 'solana' }
  const EXPLORERS = {
    'etherscan.io': 'ethereum',
    'bscscan.com': 'bsc',
    'basescan.org': 'base',
    'solscan.io': 'solana',
  }
  const MAX_CHIPS = 60
  const CONCURRENCY = 2
  const DEFAULT_WEB = 'http://localhost:5173'

  let webUrl = DEFAULT_WEB
  try {
    chrome.storage.local.get(['web_url'], (d) => { if (d && d.web_url) webUrl = d.web_url })
    chrome.storage.onChanged.addListener((ch) => { if (ch.web_url && ch.web_url.newValue) webUrl = ch.web_url.newValue })
  } catch (e) { /* context invalidated */ }

  // ---------- address helpers ----------
  function solLike(s) { return SOL_FULL.test(s) && /[0-9]/.test(s) && /[A-Za-z]/.test(s) }
  function kindOf(s) {
    if (EVM_FULL.test(s)) return 'evm'
    if (solLike(s)) return 'solana'
    return null
  }
  function extract(text) {
    const out = []
    if (!text || text.length > 2000) return out
    for (const m of text.matchAll(EVM_G)) out.push({ kind: 'evm', address: m[0] })
    for (const m of text.matchAll(SOL_G)) if (solLike(m[0])) out.push({ kind: 'solana', address: m[0] })
    return out
  }
  function hostKey() {
    return location.hostname.replace(/^www\./, '')
  }
  function pageEvmChain() {
    const h = hostKey()
    if (EXPLORERS[h] && EXPLORERS[h] !== 'solana') return EXPLORERS[h]
    const parts = location.pathname.split('/').filter(Boolean)
    if (h === 'dexscreener.com' && SLUGS[parts[0]]) return SLUGS[parts[0]]
    if (h === 'birdeye.so') {
      const c = new URLSearchParams(location.search).get('chain')
      if (c && SLUGS[c]) return SLUGS[c]
    }
    return undefined
  }
  function infoFor(kind, address) {
    const chain = kind === 'solana' ? 'solana' : pageEvmChain()
    const norm = kind === 'evm' ? address.toLowerCase() : address
    return { kind, address: norm, chain, key: (chain || 'auto') + ':' + norm }
  }
  function addrFromHref(href) {
    try {
      const u = new URL(href, location.href)
      const m = u.pathname.match(/\/(?:token|address)\/([^/?#]+)/)
      if (!m) return null
      const seg = decodeURIComponent(m[1])
      const k = kindOf(seg)
      return k ? { kind: k, address: seg, host: u.hostname.replace(/^www\./, '') } : null
    } catch (e) { return null }
  }

  // ---------- main token ----------
  let urlSince = Date.now()
  function detectMain() {
    const h = hostKey()
    const parts = location.pathname.split('/').filter(Boolean)
    if (EXPLORERS[h] && parts[0] === 'token' && parts[1]) {
      const k = kindOf(parts[1])
      if (k) return infoFor(k, parts[1])
    }
    if (h === 'birdeye.so' && parts[0] === 'token' && parts[1]) {
      const k = kindOf(parts[1])
      if (k) return infoFor(k, parts[1])
    }
    if (h === 'dexscreener.com' && parts.length >= 2) {
      // URL holds the pair address. Prefer the token address from an explorer link on the page.
      for (const a of document.querySelectorAll('a[href*="/token/"]')) {
        const r = addrFromHref(a.href)
        if (r && EXPLORERS[r.host]) {
          const chain = EXPLORERS[r.host]
          const norm = r.kind === 'evm' ? r.address.toLowerCase() : r.address
          return { kind: r.kind, address: norm, chain, key: chain + ':' + norm }
        }
      }
      if (Date.now() - urlSince > 4000) {
        const k = kindOf(parts[1])
        if (k) {
          const slug = SLUGS[parts[0]]
          const info = infoFor(k, parts[1])
          if (slug) { info.chain = slug; info.key = slug + ':' + info.address }
          return info
        }
      }
    }
    return null
  }

  // ---------- check state + queue (concurrency 2) ----------
  const states = new Map()
  const queue = []
  let active = 0
  function pump() {
    while (active < CONCURRENCY && queue.length) {
      const job = queue.shift()
      active++
      job().finally(() => { active--; pump() })
    }
  }
  function getState(info) {
    let st = states.get(info.key)
    if (!st) {
      st = { info, status: 'idle', result: null, error: null, subs: new Set() }
      states.set(info.key, st)
    }
    return st
  }
  function notify(st) { for (const fn of st.subs) fn(st) }
  async function callApi(info) {
    try {
      const r = await chrome.runtime.sendMessage({ type: 'CHECK', address: info.address, chain: info.chain })
      return r || { ok: false, error: 'No response from extension.' }
    } catch (e) {
      return { ok: false, error: 'Extension unavailable (reload the page): ' + ((e && e.message) || e) }
    }
  }
  function request(info) {
    const st = getState(info)
    if (st.status === 'loading' || st.status === 'done') return st
    st.status = 'loading'
    st.error = null
    notify(st)
    queue.push(async () => {
      const r = await callApi(info)
      if (r.ok) { st.status = 'done'; st.result = r.result } else { st.status = 'error'; st.error = r.error || 'Check failed' }
      notify(st)
      if (mainInfo && mainInfo.key === info.key) reportMain(st)
    })
    pump()
    return st
  }

  // ---------- UI (shadow DOM) ----------
  const CHIP_CSS = `
    :host { all: initial; display: inline-block; vertical-align: middle; margin: 0 4px; }
    :host(.float) { position: fixed; right: 12px; bottom: 12px; z-index: 2147483646; margin: 0; }
    button { font: 600 11px/16px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; padding: 0 6px;
      border: 1px solid #9ca3af; border-radius: 3px; background: #f3f4f6; color: #374151; cursor: pointer; white-space: nowrap; }
    button:hover { filter: brightness(0.95); }
    .gas { background: #dcfce7; border-color: #16a34a; color: #14532d; }
    .caution { background: #fef3c7; border-color: #d97706; color: #78350f; }
    .ass { background: #fee2e2; border-color: #dc2626; color: #7f1d1d; }
    .unknown, .error { background: #f3f4f6; border-color: #6b7280; color: #374151; }
    .loading { opacity: .7; cursor: progress; }
    @media (prefers-color-scheme: dark) {
      button { background: #1f2937; color: #d1d5db; border-color: #6b7280; }
      .gas { background: #052e16; border-color: #22c55e; color: #bbf7d0; }
      .caution { background: #451a03; border-color: #f59e0b; color: #fde68a; }
      .ass { background: #450a0a; border-color: #ef4444; color: #fecaca; }
      .unknown, .error { background: #1f2937; border-color: #6b7280; color: #d1d5db; }
    }`
  const PANEL_CSS = `
    :host { all: initial; position: fixed; z-index: 2147483647; display: none; }
    :host(.open) { display: block; }
    .p { width: 320px; box-sizing: border-box; padding: 10px 12px; font: 12px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif;
      background: #fff; color: #111827; border: 1px solid #9ca3af; border-radius: 6px; box-shadow: 0 6px 24px rgba(0,0,0,.25); }
    .row { display: flex; gap: 8px; align-items: baseline; justify-content: space-between; }
    .mono { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
    .dim { color: #6b7280; }
    .v { font: 700 16px/1.2 ui-monospace, monospace; }
    .gas { color: #15803d; } .caution { color: #b45309; } .ass { color: #b91c1c; } .unknown { color: #6b7280; }
    .sum { margin: 6px 0; }
    ul { margin: 6px 0; padding: 0; list-style: none; }
    li { margin: 2px 0; padding-left: 8px; border-left: 3px solid #9ca3af; }
    li.critical { border-color: #dc2626; } li.warning { border-color: #d97706; } li.info { border-color: #9ca3af; }
    .foot { display: flex; justify-content: space-between; margin-top: 8px; }
    a { color: #1d4ed8; } button { font: inherit; cursor: pointer; }
    @media (prefers-color-scheme: dark) {
      .p { background: #111827; color: #e5e7eb; border-color: #4b5563; }
      .dim { color: #9ca3af; } .gas { color: #4ade80; } .caution { color: #fbbf24; } .ass { color: #f87171; }
      a { color: #93c5fd; }
    }`

  function el(tag, props, ...kids) {
    const n = document.createElement(tag)
    if (props) for (const k in props) {
      if (k === 'class') n.className = props[k]
      else n[k] = props[k]
    }
    for (const c of kids) if (c != null) n.append(c)
    return n
  }
  function styleEl(css) { const s = document.createElement('style'); s.textContent = css; return s }

  function chipText(st) {
    if (st.status === 'idle') return 'check'
    if (st.status === 'loading') return '…'
    if (st.status === 'error') return 'retry'
    const r = st.result
    const label = { gas: 'GAS', caution: 'CAUTION', ass: 'ASS' }[r.verdict] || '?'
    const score = typeof r.score === 'number' ? r.score : '–'
    const conf = typeof r.confidence === 'number' ? Math.round(r.confidence * 100) + '%' : '–'
    return label + ' ' + score + ' · ' + conf
  }

  function makeChip(info, floating) {
    const host = document.createElement('goa-chip')
    if (floating) { host.className = 'float'; host.dataset.main = '1' }
    const root = host.attachShadow({ mode: 'open' })
    const btn = el('button', { type: 'button' })
    root.append(styleEl(CHIP_CSS), btn)
    const st = getState(info)
    const render = () => {
      btn.textContent = chipText(st)
      btn.className = st.status === 'done' ? st.result.verdict : st.status === 'idle' ? '' : st.status
      btn.title = st.status === 'done'
        ? 'Gas or Ass: risk score ' + (st.result.score == null ? 'n/a' : st.result.score + '/100') + ', confidence ' +
          Math.round((st.result.confidence || 0) * 100) + '%. Click for details.'
        : st.status === 'error' ? st.error + ' (click for details)'
        : st.status === 'loading' ? 'Checking…' : 'Check this address with Gas or Ass'
    }
    st.subs.add(render)
    render()
    btn.addEventListener('click', (e) => {
      e.preventDefault()
      e.stopPropagation()
      if (st.status === 'idle') request(info)
      else if (st.status === 'done' || st.status === 'error') togglePanel(host, st)
    })
    host._goaDispose = () => st.subs.delete(render)
    return host
  }

  // single panel for the whole page
  let panelHost = null, panelBody = null, panelFor = null
  function ensurePanel() {
    if (panelHost) return
    panelHost = document.createElement('goa-panel')
    const root = panelHost.attachShadow({ mode: 'open' })
    panelBody = el('div', { class: 'p' })
    root.append(styleEl(PANEL_CSS), panelBody)
    document.documentElement.append(panelHost)
    document.addEventListener('click', (e) => {
      if (!panelHost.classList.contains('open')) return
      const path = e.composedPath()
      if (!path.includes(panelHost) && !path.some((n) => n.localName === 'goa-chip')) closePanel()
    }, true)
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closePanel() }, true)
  }
  function closePanel() {
    if (panelHost) panelHost.classList.remove('open')
    panelFor = null
  }
  function reportLink(r) {
    try {
      const u = new URL(webUrl)
      u.searchParams.set('a', r.address)
      u.searchParams.set('c', r.chain)
      return u.toString()
    } catch (e) { return null }
  }
  function togglePanel(anchor, st) {
    ensurePanel()
    if (panelFor === anchor && panelHost.classList.contains('open')) return closePanel()
    panelFor = anchor
    panelBody.replaceChildren()
    if (st.status === 'error') {
      panelBody.append(
        el('div', { class: 'v ass' }, 'Check failed'),
        el('p', { class: 'sum' }, st.error),
        el('div', { class: 'foot' },
          el('button', { type: 'button', onclick: () => { closePanel(); request(st.info) } }, 'Retry'),
          el('button', { type: 'button', onclick: closePanel }, 'Close')))
    } else {
      const r = st.result
      const sym = r.market && r.market.symbol ? r.market.symbol + ' · ' : ''
      panelBody.append(
        el('div', { class: 'row dim mono' }, el('span', null, sym + r.chain), el('span', null, r.address.slice(0, 6) + '\u2026' + r.address.slice(-4))),
        el('div', { class: 'row' },
          el('span', { class: 'v ' + r.verdict }, { gas: 'GAS', caution: 'CAUTION', ass: 'ASS' }[r.verdict] || 'UNKNOWN'),
          el('span', { class: 'mono' }, 'risk ' + (r.score == null ? 'n/a' : r.score + '/100') +
            ' · conf ' + Math.round((r.confidence || 0) * 100) + '%')),
        el('p', { class: 'sum' }, r.summary || ''))
      const flags = (r.flags || []).slice(0, 5)
      if (flags.length) {
        const ul = el('ul')
        for (const f of flags) ul.append(el('li', { class: f.severity }, f.message))
        panelBody.append(ul)
      }
      const foot = el('div', { class: 'foot' })
      const href = reportLink(r)
      if (href) foot.append(el('a', { href, target: '_blank', rel: 'noopener noreferrer' }, 'Open full report'))
      foot.append(el('button', { type: 'button', onclick: closePanel }, 'Close'))
      panelBody.append(foot)
    }
    panelHost.classList.add('open')
    const rect = anchor.getBoundingClientRect()
    const h = panelBody.offsetHeight || 200
    let top = rect.bottom + 6
    if (top + h > innerHeight - 8) top = Math.max(8, rect.top - h - 6)
    panelHost.style.left = Math.max(8, Math.min(rect.left, innerWidth - 336)) + 'px'
    panelHost.style.top = top + 'px'
  }

  // ---------- main token handling ----------
  let mainInfo = null
  let floatChip = null
  function reportMain(st) {
    const verdict = st && st.status === 'done' ? st.result.verdict : null
    try { chrome.runtime.sendMessage({ type: 'MAIN_VERDICT', verdict }).catch(() => {}) } catch (e) { /* ignore */ }
  }
  function setMain(info) {
    if ((info && mainInfo && info.key === mainInfo.key) || (!info && !mainInfo)) return
    if (floatChip) { floatChip._goaDispose && floatChip._goaDispose(); floatChip.remove(); floatChip = null }
    mainInfo = info
    if (!info) return reportMain(null)
    floatChip = makeChip(info, true)
    document.documentElement.append(floatChip)
    const st = request(info)
    if (st.status === 'done') reportMain(st)
  }

  // ---------- scanning ----------
  let chipped = new WeakSet()
  let chipCount = 0
  const CTX_SELECTOR = 'a[href*="/token/"], a[href*="/address/"], code, [data-address], [data-contract], [data-token], [data-clipboard-text]'

  function candidates(root) {
    const found = []
    for (const node of root.querySelectorAll(CTX_SELECTOR)) {
      if (node.closest('goa-chip, goa-panel') || chipped.has(node)) continue
      let hit = null
      if (node.localName === 'a' && /\/(?:token|address)\//.test(node.getAttribute('href') || '')) {
        const r = addrFromHref(node.href)
        if (r) hit = r
      }
      if (!hit && node.localName === 'code') hit = extract(node.textContent)[0] || null
      if (!hit) {
        for (const attr of ['data-address', 'data-contract', 'data-token', 'data-clipboard-text']) {
          const v = (node.getAttribute(attr) || '').trim()
          const k = v && kindOf(v)
          if (k) { hit = { kind: k, address: v }; break }
        }
      }
      if (hit) found.push({ node, kind: hit.kind, address: hit.address })
    }
    return found
  }

  function scan() {
    if (document.hidden) return
    setMain(detectMain())
    for (const c of candidates(document)) {
      if (chipCount >= MAX_CHIPS) break
      if (!c.node.offsetParent && c.node.localName !== 'body') continue
      chipped.add(c.node)
      const info = infoFor(c.kind, c.address)
      const chip = makeChip(info, false)
      const anchorEl = c.node.closest('a') || c.node
      anchorEl.after(chip)
      chipCount++
      if (mainInfo && mainInfo.key === info.key) request(info)
    }
  }

  // ---------- observer, debounce, URL change ----------
  let timer = null
  function schedule() {
    clearTimeout(timer)
    timer = setTimeout(scan, 800)
  }
  const isOurs = (n) => n.nodeType === 1 && /^goa-/.test(n.localName)
  const observer = new MutationObserver((muts) => {
    for (const m of muts) {
      if (isOurs(m.target) || (m.target.closest && m.target.closest('goa-chip, goa-panel'))) continue
      for (const n of m.addedNodes) {
        if (isOurs(n)) continue
        if (n.nodeType === 1 || n.nodeType === 3) return schedule()
      }
    }
  })
  function observe() { if (document.body) observer.observe(document.body, { childList: true, subtree: true }) }

  let lastHref = location.href
  function checkUrl() {
    if (location.href === lastHref) return false
    lastHref = location.href
    urlSince = Date.now()
    document.querySelectorAll('goa-chip').forEach((c) => { c._goaDispose && c._goaDispose(); c.remove() })
    floatChip = null
    mainInfo = null
    chipped = new WeakSet()
    chipCount = 0
    closePanel()
    reportMain(null)
    schedule()
    return true
  }
  window.addEventListener('popstate', checkUrl)
  window.addEventListener('hashchange', checkUrl)
  setInterval(() => { if (!document.hidden) checkUrl() }, 1000)

  document.addEventListener('visibilitychange', () => {
    if (document.hidden) {
      observer.disconnect()
      clearTimeout(timer)
    } else {
      observe()
      checkUrl()
      schedule()
    }
  })

  try {
    chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
      if (sender.id !== chrome.runtime.id || !msg || msg.type !== 'GET_MAIN_TOKEN') return false
      const m = detectMain()
      sendResponse(m ? { address: m.address, chain: m.chain || null } : null)
      return false
    })
  } catch (e) { /* ignore */ }

  if (!document.hidden) observe()
  schedule()
})()
