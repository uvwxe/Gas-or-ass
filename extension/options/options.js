(function() {
  var apiUrlInput = document.getElementById('api-url')
  var premiumKeyInput = document.getElementById('premium-key')
  var planBadge = document.getElementById('plan-badge')
  var usageCount = document.getElementById('usage-count')
  var saveBtn = document.getElementById('save-btn')
  var savedMsg = document.getElementById('saved-msg')

  function loadSettings() {
    chrome.storage.local.get(['api_url', 'premium_key'], function(data) {
      if (data.api_url) apiUrlInput.value = data.api_url
      if (data.premium_key) {
        premiumKeyInput.value = data.premium_key
        planBadge.textContent = 'Premium'
        planBadge.className = 'plan-badge plan-premium'
      }
    })
  }

  function loadUsage() {
    chrome.runtime.sendMessage({ type: 'GET_STATS' }, function(response) {
      if (response) {
        usageCount.textContent = response.used
      }
    })
  }

  saveBtn.addEventListener('click', function() {
    chrome.storage.local.set({
      api_url: apiUrlInput.value || 'http://localhost:8000',
      premium_key: premiumKeyInput.value
    }, function() {
      savedMsg.classList.add('show')
      setTimeout(function() { savedMsg.classList.remove('show') }, 2000)
      loadUsage()
    })
  })

  loadSettings()
  loadUsage()
})()
