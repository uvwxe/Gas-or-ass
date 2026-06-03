var NAME_MAP = {
  liquidity_lock: 'Liquidity Lock',
  holder_concentration: 'Holder Concentration',
  honeypot: 'Honeypot Check',
  contract_renounced: 'Contract Renounced',
  dev_activity: 'Dev Wallet Activity',
  social_score: 'Social Presence'
}

var DESCRIPTIONS = {
  gas: 'This token looks safe to trade',
  caution: 'Proceed with caution \u2014 risk factors found',
  ass: 'This token is likely a scam or rug pull \u2014 stay away'
}

var chain = null
var loading = false
var debounceTimer = null

var el = {}
var allExpanded = false

function detectChain(addr) {
  if (/^0x[a-fA-F0-9]{40}$/.test(addr)) return 'ethereum'
  if (/^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(addr)) return 'solana'
  return null
}

document.addEventListener('DOMContentLoaded', function () {
  el.input = document.getElementById('address-input')
  el.badge = document.getElementById('chain-badge')
  el.checkBtn = document.getElementById('check-btn')
  el.error = document.getElementById('error-text')
  el.stats = document.getElementById('stats-line')
  el.result = document.getElementById('result-section')
  el.score = document.getElementById('thermal-score')
  el.pointer = document.getElementById('thermal-pointer')
  el.verdict = document.getElementById('verdict')
  el.verdictEmoji = document.getElementById('verdict-emoji')
  el.verdictLabel = document.getElementById('verdict-label')
  el.verdictDesc = document.getElementById('verdict-desc')
  el.breakdown = document.getElementById('breakdown')
  el.checkList = document.getElementById('check-list')
  el.toggleBtn = document.getElementById('breakdown-toggle')
  el.zones = document.querySelectorAll('.thermal-zone')
  el.body = document.querySelector('.popup-body')

  el.checkBtn.addEventListener('click', handleCheck)
  el.input.addEventListener('keydown', function (e) {
    if (e.key === 'Enter') handleCheck()
  })
  el.input.addEventListener('input', function () {
    if (debounceTimer) clearTimeout(debounceTimer)
    debounceTimer = setTimeout(updateChain, 300)
  })
  el.toggleBtn.addEventListener('click', toggleAll)

  document.getElementById('settings-link').addEventListener('click', function (e) {
    e.preventDefault()
    chrome.runtime.openOptionsPage()
  })

  refreshStats()
})

function updateChain() {
  var addr = el.input.value.trim()
  if (!addr) {
    chain = null
    el.badge.classList.add('hidden')
    el.error.textContent = ''
    return
  }
  var detected = detectChain(addr)
  if (detected) {
    chain = detected
    el.badge.textContent = detected === 'ethereum' ? 'ETH' : 'SOL'
    el.badge.className = 'popup-badge popup-badge--' + detected
    el.error.textContent = ''
  } else {
    chain = null
    el.badge.classList.add('hidden')
    el.error.textContent = 'Unknown address format \u2014 paste a valid Ethereum (0x...) or Solana (base58) address'
  }
}

function handleCheck() {
  if (loading) return
  var addr = el.input.value.trim()
  if (!addr) { showError('Please paste a contract address'); return }
  if (!chain) {
    showError('Unknown address format \u2014 paste a valid Ethereum (0x...) or Solana (base58) address')
    return
  }

  clearError()
  setLoading(true)
  el.result.classList.add('hidden')

  chrome.runtime.sendMessage({ type: 'CHECK_TOKEN', chain: chain, address: addr }, function (resp) {
    setLoading(false)
    if (chrome.runtime.lastError) { showError(chrome.runtime.lastError.message); return }
    if (resp.error) { showError(resp.error); return }
    renderResult(resp)
    refreshStats()
  })
}

function showError(msg) {
  el.error.textContent = msg
  el.input.classList.add('shake')
  setTimeout(function () { el.input.classList.remove('shake') }, 500)
  setTimeout(function () { if (el.error.textContent === msg) el.error.textContent = '' }, 4000)
}

function clearError() { el.error.textContent = '' }

function setLoading(state) {
  loading = state
  el.input.disabled = state
  el.checkBtn.disabled = state
  if (state) { el.body.classList.add('loading'); el.checkBtn.textContent = 'Checking\u2026' }
  else { el.body.classList.remove('loading'); el.checkBtn.textContent = 'Check Token \u2192' }
}

function renderResult(data) {
  var zone = data.thermal_zone
  var verdict = data.verdict
  var score = data.score

  el.score.style.color = 'var(--' + zone + ')'
  el.score.textContent = score
  el.pointer.style.left = score + '%'

  el.zones.forEach(function (z) { z.classList.remove('active') })
  if (zone === 'teal') document.querySelector('.thermal-zone--gas').classList.add('active')
  else if (zone === 'yellow') document.querySelector('.thermal-zone--caution').classList.add('active')
  else document.querySelector('.thermal-zone--ass').classList.add('active')

  el.verdict.className = 'verdict'
  el.verdict.classList.add('verdict--' + verdict)
  el.verdictEmoji.classList.remove('verdict-emoji--pulse')

  if (verdict === 'gas') {
    el.verdictEmoji.textContent = '\u2705'
    el.verdictLabel.textContent = 'GAS'
  } else if (verdict === 'caution') {
    el.verdictEmoji.textContent = '\u26A0\uFE0F'
    el.verdictLabel.textContent = 'CAUTION'
  } else {
    el.verdictEmoji.textContent = '\uD83D\uDCA9'
    el.verdictLabel.textContent = 'ASS'
    el.verdictEmoji.classList.add('verdict-emoji--pulse')
  }
  el.verdictDesc.textContent = DESCRIPTIONS[verdict]

  renderBreakdown(data.checks)

  el.result.classList.remove('hidden')
}

function renderBreakdown(checks) {
  allExpanded = false
  el.toggleBtn.textContent = 'Expand All'
  el.checkList.innerHTML = ''

  var keys = ['liquidity_lock', 'holder_concentration', 'honeypot', 'contract_renounced', 'dev_activity', 'social_score']

  keys.forEach(function (key) {
    var check = checks[key]
    if (!check) return

    var row = document.createElement('div')
    row.className = 'check-row'

    var header = document.createElement('div')
    header.className = 'check-row-header'

    var nameEl = document.createElement('span')
    nameEl.className = 'check-name'
    nameEl.textContent = NAME_MAP[key] || key

    var microBar = document.createElement('div')
    microBar.className = 'check-micro-bar'
    var fill = document.createElement('div')
    fill.className = 'check-micro-bar-fill'
    fill.style.width = (check.score / 50 * 100) + '%'
    fill.style.backgroundColor = check.score <= 16 ? 'var(--teal)' : check.score <= 33 ? 'var(--yellow)' : 'var(--coral)'
    microBar.appendChild(fill)

    var icon = document.createElement('span')
    icon.className = 'check-expand-icon'
    icon.textContent = '\u203A'

    header.appendChild(nameEl)
    header.appendChild(microBar)
    header.appendChild(icon)

    var body = document.createElement('div')
    body.className = 'check-row-body'
    body.innerHTML = '<p class="check-detail">' + escapeHtml(check.detail || '') + '</p><p class="check-score-label">Risk score: ' + check.score + '/50</p>'

    row.appendChild(header)
    row.appendChild(body)

    if (check.score > 25) {
      row.classList.add(check.score > 33 ? 'accent-coral' : 'accent-yellow')
    }

    header.addEventListener('click', function () {
      var exp = row.classList.contains('expanded')
      if (exp) { row.classList.remove('expanded'); body.style.display = 'none' }
      else { row.classList.add('expanded'); body.style.display = 'block' }
    })

    el.checkList.appendChild(row)
  })
}

function toggleAll() {
  allExpanded = !allExpanded
  el.toggleBtn.textContent = allExpanded ? 'Collapse All' : 'Expand All'
  el.checkList.querySelectorAll('.check-row').forEach(function (row) {
    var body = row.querySelector('.check-row-body')
    if (allExpanded) { row.classList.add('expanded'); body.style.display = 'block' }
    else { row.classList.remove('expanded'); body.style.display = 'none' }
  })
}

function refreshStats() {
  chrome.runtime.sendMessage({ type: 'GET_STATS' }, function (resp) {
    el.stats.textContent = (resp && resp.used != null ? resp.used : 0) + ' / ' + (resp && resp.limit ? resp.limit : 3) + ' checks used today'
  })
}

function escapeHtml(str) {
  var div = document.createElement('div')
  div.textContent = str || ''
  return div.innerHTML
}
