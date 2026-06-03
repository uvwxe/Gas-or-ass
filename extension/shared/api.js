const API_URL = 'http://localhost:8000'

export async function checkToken(chain, address) {
  return new Promise((resolve) => {
    chrome.runtime.sendMessage(
      { type: 'CHECK_TOKEN', chain, address },
      (response) => {
        if (chrome.runtime.lastError) {
          resolve({ error: chrome.runtime.lastError.message })
          return
        }
        resolve(response || { error: 'No response from service worker' })
      }
    )
  })
}

export async function getStats() {
  return new Promise((resolve) => {
    chrome.runtime.sendMessage(
      { type: 'GET_STATS' },
      (response) => {
        if (chrome.runtime.lastError) {
          resolve({ used: 0, limit: 3 })
          return
        }
        resolve(response || { used: 0, limit: 3 })
      }
    )
  })
}

export async function getSettings() {
  return chrome.storage.local.get(['api_url', 'premium_key'])
}

export async function saveSettings(settings) {
  return chrome.storage.local.set(settings)
}
