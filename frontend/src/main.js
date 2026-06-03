import './styles/tokens.css'
import './styles/base.css'
import './styles/topbar.css'
import './styles/atmosphere.css'
import './styles/hero.css'
import './styles/result.css'
import './styles/rest.css'

import { checkToken, detectChainLocal } from './api.js'

/* ====================================================================
   State
   ==================================================================== */
const state = {
  chain: null,
  address: '',
  loading: false,
  result: null,
  allExpanded: false,
  revealQueue: new Set()
}

const $ = (id) => document.getElementById(id)
const els = {}

const CHECK_LABELS = {
  liquidity_lock:      'Liquidity lock',
  holder_concentration: 'Holder concentration',
  honeypot:            'Honeypot simulation',
  contract_renounced:  'Contract ownership',
  dev_activity:        'Dev wallet activity',
  social_score:        'Social presence'
}

const VERDICT_COPY = {
  gas:     { eyebrow: 'Looks safe to trade', desc: 'Liquidity is locked, holders are spread out, and the contract is renounced. Always size your position — but nothing here screams exit scam.' },
  caution: { eyebrow: 'Proceed carefully',   desc: 'A few risk signals are flashing. Most likely a real project with rough edges, but verify the flagged checks before committing size.' },
  ass:     { eyebrow: 'High-confidence rug',  desc: 'Multiple independent signals suggest a scam or imminent rug. The dev wallet is active, holders are concentrated, or the contract blocks sells. Stay away.' }
}

/* ====================================================================
   Reveal observer — anything with [data-reveal] fades in on intersect
   ==================================================================== */
function setupReveal() {
  const targets = document.querySelectorAll('[data-reveal]')
  const io = new IntersectionObserver((entries) => {
    entries.forEach((e) => {
      if (e.isIntersecting) {
        const parent = e.target.parentElement
        if (parent) {
          const siblings = [...parent.querySelectorAll('[data-reveal]')]
          const idx = siblings.indexOf(e.target)
          if (idx > 0) e.target.style.setProperty('--reveal-delay', String(idx * 90))
        }
        e.target.classList.add('is-in')
        io.unobserve(e.target)
      }
    })
  }, { threshold: 0.01, rootMargin: '0px 0px 0px 0px' })

  targets.forEach((t) => io.observe(t))

  // Fire once for anything already in viewport on load (above the fold)
  requestAnimationFrame(() => {
    targets.forEach((t) => {
      const r = t.getBoundingClientRect()
      if (r.top < window.innerHeight && r.bottom > 0 && !t.classList.contains('is-in')) {
        const parent = t.parentElement
        if (parent) {
          const siblings = [...parent.querySelectorAll('[data-reveal]')]
          const idx = siblings.indexOf(t)
          if (idx > 0) t.style.setProperty('--reveal-delay', String(idx * 90))
        }
        t.classList.add('is-in')
      }
    })
  })
}

/* ====================================================================
   Topbar scrolled state
   ==================================================================== */
function setupTopbar() {
  const tb = document.querySelector('.topbar')
  let last = 0
  const onScroll = () => {
    const y = window.scrollY
    if (y > 8 && last <= 8) tb.classList.add('is-scrolled')
    if (y <= 8 && last > 8)  tb.classList.remove('is-scrolled')
    last = y
  }
  window.addEventListener('scroll', onScroll, { passive: true })
  onScroll()
}

/* ====================================================================
   Composer — input + submit + chain badge
   ==================================================================== */
let debounceTimer = null
let debounceToken = 0

function setupComposer() {
  els.input = $('address-input')
  els.badge = $('chain-badge')
  els.submit = $('check-btn')
  els.meta = $('composer-meta')
  els.shell = document.querySelector('.composer-shell')
  els.form = $('composer')

  els.input.addEventListener('input', () => {
    if (debounceTimer) clearTimeout(debounceTimer)
    const myToken = ++debounceToken
    debounceTimer = setTimeout(() => {
      if (myToken === debounceToken) updateChainState()
    }, 280)
  })

  els.input.addEventListener('paste', () => {
    // Pastes fire after the value is set
    setTimeout(updateChainState, 0)
  })

  els.form.addEventListener('submit', (e) => {
    e.preventDefault()
    handleCheck()
  })

  // Keyboard shortcut: / focuses
  document.addEventListener('keydown', (e) => {
    if (e.key === '/' && document.activeElement !== els.input) {
      e.preventDefault()
      els.input.focus()
    }
  })
}

function updateChainState() {
  const addr = els.input.value.trim()
  state.address = addr
  const chain = detectChainLocal(addr)
  state.chain = chain

  if (!addr) {
    els.shell.dataset.state = 'idle'
    els.badge.classList.remove('is-in')
    els.submit.disabled = true
    els.meta.removeAttribute('data-tone')
    els.meta.textContent = ''
    return
  }

  if (chain) {
    els.shell.dataset.state = chain
    els.badge.dataset.chain = chain
    els.badge.textContent = chain === 'ethereum' ? 'ETH' : 'SOL'
    requestAnimationFrame(() => els.badge.classList.add('is-in'))
    els.submit.disabled = state.loading
    els.meta.removeAttribute('data-tone')
    els.meta.textContent = chain === 'ethereum'
      ? 'Ethereum mainnet detected'
      : 'Solana mainnet detected'
  } else {
    els.shell.dataset.state = 'invalid'
    els.badge.classList.remove('is-in')
    els.submit.disabled = true
    els.meta.dataset.tone = 'error'
    els.meta.textContent = 'Not a valid Ethereum (0x…) or Solana (base58) address'
  }
}

/* ====================================================================
   Check flow — loading state, then result
   ==================================================================== */
async function handleCheck() {
  if (state.loading) return
  if (!state.chain || !state.address) return

  state.loading = true
  els.submit.disabled = true
  els.submit.dataset.loading = 'true'
  els.shell.dataset.state = 'loading'

  // Reset result rail to loading state
  $('result').dataset.state = 'loading'
  showResultRail('loading')

  // Smooth scroll to the result so the user sees the action
  setTimeout(() => {
    $('result').scrollIntoView({ behavior: 'smooth', block: 'start' })
  }, 80)

  const data = await checkToken(state.address)

  state.loading = false
  els.submit.disabled = false
  els.submit.dataset.loading = 'false'
  updateChainState() // restore shell state

  if (data.error) {
    showError(data.error)
    // Reset result rail back to hidden
    $('result-rail').hidden = true
    $('breakdown').hidden = true
    $('result').dataset.state = 'empty'
    return
  }

  state.result = data
  renderResult(data)
}

function showError(msg) {
  els.meta.dataset.tone = 'error'
  els.meta.textContent = msg
  els.shell.dataset.state = 'invalid'
  els.shell.classList.remove('shake')
  void els.shell.offsetWidth
  els.shell.classList.add('shake')
}

/* ====================================================================
   Result rail — gauge + verdict
   ==================================================================== */
function showResultRail(stateName) {
  const rail = $('result-rail')
  rail.hidden = false

  if (stateName === 'loading') {
    rail.dataset.zone = 'caution'
    $('orb-field').dataset.zone = 'caution'
    setVerdict('loading', 'Reading the chain', VERDICT_COPY.caution.desc)
    animateScore(0, 0, 0) // 0 placeholder
  }
}

function setVerdict(zone, word, desc) {
  const v = $('verdict')
  v.dataset.state = zone
  $('verdict-word').textContent = word

  if (zone === 'loading') {
    v.querySelector('.verdict-eyebrow').textContent = 'Analyzing contract'
    $('verdict-desc').textContent = 'Six signals running in parallel. Hold tight.'
  } else {
    v.querySelector('.verdict-eyebrow').textContent = VERDICT_COPY[zone].eyebrow
    $('verdict-desc').textContent = desc || VERDICT_COPY[zone].desc
  }
}

function renderResult(data) {
  const zone = data.thermal_zone       // 'gas' | 'caution' | 'ass'
  const score = Number(data.score) || 0
  const word = data.verdict === 'gas'     ? 'gas'
             : data.verdict === 'caution' ? 'caution'
             :                               'ass'

  // Atmospheric color shift
  const rail = $('result-rail')
  rail.dataset.zone = zone
  rail.style.setProperty('--zone-soft', `color-mix(in srgb, var(--${zone === 'gas' ? 'teal' : zone === 'caution' ? 'amber' : 'coral'}) 8%, transparent)`)
  $('orb-field').dataset.zone = zone

  // Animate the gauge fill
  const fillPath = $('gauge-fill')
  // pathLength=100, so stroke-dasharray "X 100" fills X percent
  fillPath.style.strokeDasharray = `${score} 100`

  // Set the color stop on the gradient by adjusting fill color directly
  // (Simpler than rebuilding the gradient: use currentColor approach)
  const color = zone === 'gas' ? 'var(--teal)'
              : zone === 'caution' ? 'var(--amber)'
              : 'var(--coral)'
  fillPath.style.stroke = color
  fillPath.style.filter = `drop-shadow(0 0 12px color-mix(in srgb, ${color} 50%, transparent))`

  // Score number counter
  animateScore(0, score, 1400)

  // Score color
  $('gauge-score').style.color = `var(--${zone === 'gas' ? 'teal-deep' : zone === 'caution' ? 'amber-deep' : 'coral-deep'})`

  // Verdict reveal — set text first, then trigger the swap with stagger
  setVerdict(zone, word, data.description)

  // Ticks (subtle scale markers)
  renderTicks(score)

  // Breakdown
  renderBreakdown(data.checks || {})
}

/* ====================================================================
   Score counter — ease-out cubic, font-variant-numeric tabular
   ==================================================================== */
function animateScore(from, to, duration) {
  const el = $('gauge-score')
  const start = performance.now()
  const tick = (now) => {
    const t = Math.min(1, (now - start) / duration)
    const eased = 1 - Math.pow(1 - t, 3) // ease-out cubic
    const value = Math.round(from + (to - from) * eased)
    el.textContent = value
    if (t < 1) requestAnimationFrame(tick)
  }
  requestAnimationFrame(tick)
}

/* ====================================================================
   Gauge ticks — small markers under the arc
   ==================================================================== */
function renderTicks(score) {
  const g = $('gauge-ticks')
  g.innerHTML = ''
  // Semicircle: arc center (180, 200), radius 150
  // Path goes from 30,200 (180deg) to 330,200 (0deg), so 0% = left, 100% = right
  // We want 4 tick marks at 0, 25, 50, 75, 100
  const stops = [0, 25, 50, 75, 100]
  const cx = 180, cy = 200, r = 150
  stops.forEach((s) => {
    // Map s to angle: 0 = 180deg (left), 100 = 0deg (right)
    const angle = Math.PI - (s / 100) * Math.PI
    const x1 = cx + (r - 16) * Math.cos(angle)
    const y1 = cy - (r - 16) * Math.sin(angle)
    const x2 = cx + (r - 8) * Math.cos(angle)
    const y2 = cy - (r - 8) * Math.sin(angle)
    const line = document.createElementNS('http://www.w3.org/2000/svg', 'line')
    line.setAttribute('x1', x1); line.setAttribute('y1', y1)
    line.setAttribute('x2', x2); line.setAttribute('y2', y2)
    line.setAttribute('stroke', 'rgba(26, 26, 26, 0.18)')
    line.setAttribute('stroke-width', '1')
    g.appendChild(line)
  })
}

/* ====================================================================
   Breakdown — 6 check rows, staggered reveal
   ==================================================================== */
function renderBreakdown(checks) {
  const container = $('breakdown')
  const list = $('breakdown-list')
  const toggle = $('breakdown-toggle')
  list.innerHTML = ''

  container.hidden = false

  const keys = ['liquidity_lock', 'holder_concentration', 'honeypot', 'contract_renounced', 'dev_activity', 'social_score']

  keys.forEach((key, i) => {
    const check = checks[key]
    if (!check) return

    const score = Number(check.score) || 0
    const level = score <= 16 ? 'ok' : score <= 33 ? 'warn' : 'danger'
    const errored = check.status === 'error'

    const row = document.createElement('div')
    row.className = 'check-row is-stagger'
    row.style.setProperty('--stagger', String(i))
    row.dataset.level = level

    row.innerHTML = `
      <div class="check-row-header">
        <span class="check-name">${CHECK_LABELS[key] || key}${errored ? ' <span class="check-error">API error</span>' : ''}</span>
        <div class="check-micro" data-level="${errored ? 'ok' : level}">
          <div class="check-micro-fill" style="width:${Math.min(100, score / 50 * 100)}%"></div>
        </div>
        <span class="check-score" data-level="${errored ? 'ok' : level}">${score}/50</span>
        <span class="check-toggle" aria-hidden="true">›</span>
      </div>
      <div class="check-body">
        <div class="check-body-inner">
          <p class="check-detail">${escapeHtml(check.detail || 'No details returned.')}</p>
        </div>
      </div>
    `

    const header = row.querySelector('.check-row-header')
    header.addEventListener('click', () => {
      row.classList.toggle('is-open')
    })

    list.appendChild(row)
    // Trigger stagger
    setTimeout(() => row.classList.add('is-in'), 60 + i * 90)
  })

  state.allExpanded = false
  toggle.textContent = 'Expand all'
  toggle.onclick = () => {
    state.allExpanded = !state.allExpanded
    toggle.textContent = state.allExpanded ? 'Collapse all' : 'Expand all'
    list.querySelectorAll('.check-row').forEach((r) => r.classList.toggle('is-open', state.allExpanded))
  }
}

function escapeHtml(s) {
  const d = document.createElement('div')
  d.textContent = s || ''
  return d.innerHTML
}

/* ====================================================================
   Boot
   ==================================================================== */
function init() {
  setupReveal()
  setupTopbar()
  setupComposer()
  // Add the hero `is-in` class so the staggered title plays immediately
  setTimeout(() => document.getElementById('hero').classList.add('is-in'), 50)
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', init)
} else {
  init()
}
