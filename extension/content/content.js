(function() {
  'use strict'

  var ETH_PATTERN = /0x[a-fA-F0-9]{40}/g
  var SOL_PATTERN = /\b[1-9A-HJ-NP-Za-km-z]{32,44}\b/g

  var processedAddresses = new Set()
  var scanTimeout = null
  var pageChain = detectChain()

  function detectChain() {
    var host = window.location.hostname
    if (host.indexOf('solscan') !== -1 || host.indexOf('birdeye') !== -1) return 'solana'
    if (host.indexOf('dexscreener') !== -1) {
      return window.location.pathname.indexOf('/solana') === 0 ? 'solana' : 'ethereum'
    }
    if (host.indexOf('etherscan') !== -1) return 'ethereum'
    if (host.indexOf('coinmarketcap') !== -1) {
      var h1 = document.querySelector('h1')
      var h1Text = h1 ? h1.textContent : ''
      return h1Text.toLowerCase().indexOf('solana') !== -1 ? 'solana' : 'ethereum'
    }
    if (host.indexOf('coingecko') !== -1) return 'ethereum'
    return 'ethereum'
  }

  function findAddresses() {
    var pattern = pageChain === 'solana' ? SOL_PATTERN : ETH_PATTERN

    var selectors = [
      'a[href*="/token/"]',
      'a[href*="/address/"]',
      'a[href*="/explorer/"]',
      'span[class*="address"]',
      'span[class*="hash"]',
      'code',
      'td',
      'div[class*="token"]',
      'div[class*="contract"]'
    ]

    var found = new Set()

    for (var i = 0; i < selectors.length; i++) {
      try {
        var elements = document.querySelectorAll(selectors[i])
        for (var j = 0; j < elements.length; j++) {
          var el = elements[j]
          var text = el.textContent || el.href || ''
          var matches = text.match(pattern)
          if (matches) {
            for (var k = 0; k < matches.length; k++) {
              var addr = matches[k]
              if (addr.length >= 32 && !processedAddresses.has(addr)) {
                found.add(addr)
              }
            }
          }
        }
      } catch (e) {
        continue
      }
    }

    return Array.from(found).slice(0, 20)
  }

  function injectBadge(element, address) {
    var badge = document.createElement('span')
    badge.className = 'goa-badge goa-badge--loading'
    badge.textContent = '...'

    var tooltip = document.createElement('span')
    tooltip.className = 'goa-tooltip'
    tooltip.textContent = 'Checking...'
    badge.appendChild(tooltip)

    element.style.position = element.style.position || 'relative'
    element.appendChild(badge)

    processedAddresses.add(address)

    chrome.runtime.sendMessage(
      { type: 'CHECK_TOKEN', chain: pageChain, address: address },
      function(response) {
        if (chrome.runtime.lastError || (response && response.error)) {
          badge.classList.remove('goa-badge--loading')
          tooltip.textContent = (response && response.error) || 'Check failed'
          setTimeout(function() { badge.remove() }, 3000)
          return
        }

        badge.classList.remove('goa-badge--loading')

        if (response.verdict === 'gas') {
          badge.classList.add('goa-badge--gas')
          badge.childNodes[0].textContent = '\u2705 GAS'
          tooltip.textContent = 'Score: ' + response.score + '/100 \u2014 Looks safe'
        } else if (response.verdict === 'caution') {
          badge.classList.add('goa-badge--caution')
          badge.childNodes[0].textContent = '\u26A0\uFE0F CAUTION'
          tooltip.textContent = 'Score: ' + response.score + '/100 \u2014 Risk factors found'
        } else {
          badge.classList.add('goa-badge--ass')
          badge.childNodes[0].textContent = '\uD83D\uDCA9 ASS'
          tooltip.textContent = 'Score: ' + response.score + '/100 \u2014 Likely scam'
        }

        badge.addEventListener('click', function(e) {
          e.preventDefault()
          e.stopPropagation()
          window.open(
            'https://github.com/uvwxe/Gas-or-ass#-check-any-token-' + pageChain + '-' + address,
            '_blank'
          )
        })
      }
    )
  }

  function scanAndInject() {
    var addresses = findAddresses()
    var pattern = pageChain === 'solana' ? SOL_PATTERN : ETH_PATTERN

    for (var i = 0; i < addresses.length; i++) {
      var addr = addresses[i]
      var elements = document.querySelectorAll('a[href*="/token/"], a[href*="/address/"], span[class*="address"], span[class*="hash"], code, td')
      for (var j = 0; j < elements.length; j++) {
        var el = elements[j]
        if (el.querySelector('.goa-badge')) continue
        var text = el.textContent || ''
        if (text.indexOf(addr) !== -1 && el.offsetParent !== null) {
          injectBadge(el, addr)
          break
        }
      }
    }
  }

  function scheduleScan() {
    if (scanTimeout) clearTimeout(scanTimeout)
    scanTimeout = setTimeout(scanAndInject, 1000)
  }

  scheduleScan()

  var observer = new MutationObserver(function() {
    scheduleScan()
  })
  observer.observe(document.body, { childList: true, subtree: true })
})()
