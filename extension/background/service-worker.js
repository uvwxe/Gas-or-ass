const API_URL = 'http://localhost:8000'
const FREE_LIMIT = 3

function getKey(chain, address) {
  return `check_${chain}_${address}`
}

function getToday() {
  return new Date().toISOString().slice(0, 10)
}

async function getDailyCount() {
  const data = await chrome.storage.local.get(['daily_checks', 'daily_date'])
  const today = getToday()
  if (data.daily_date !== today) {
    await chrome.storage.local.set({ daily_checks: 0, daily_date: today })
    return 0
  }
  return data.daily_checks || 0
}

async function incrementDailyCount() {
  const count = await getDailyCount()
  await chrome.storage.local.set({ daily_checks: count + 1, daily_date: getToday() })
}

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message.type === 'CHECK_TOKEN') {
    handleCheckToken(message.chain, message.address, message.force)
      .then(sendResponse)
      .catch(err => sendResponse({ error: err.message }))
    return true
  }
  if (message.type === 'GET_STATS') {
    getDailyCount().then(count => sendResponse({ used: count, limit: FREE_LIMIT }))
    return true
  }
  return false
})

async function handleCheckToken(chain, address, force) {
  const count = await getDailyCount()
  if (count >= FREE_LIMIT && !force) {
    return { error: `Rate limited: ${FREE_LIMIT} free checks/day used. Upgrade to premium.` }
  }

  const cacheKey = getKey(chain, address)
  const cache = await chrome.storage.local.get([cacheKey])
  if (cache[cacheKey] && !force) {
    const entry = cache[cacheKey]
    const age = Date.now() - entry.timestamp
    if (age < 14400000) {
      return entry.data
    }
  }

  const premium = await chrome.storage.local.get(['premium_key'])
  const headers = {}
  if (premium.premium_key) {
    headers['x-api-key'] = premium.premium_key
  }

  try {
    const res = await fetch(`${API_URL}/check/${chain}/${address}`, { headers })
    if (!res.ok) {
      return { error: `Server error: ${res.status}` }
    }
    const json = await res.json()
    await chrome.storage.local.set({
      [cacheKey]: { data: json, timestamp: Date.now() }
    })
    await incrementDailyCount()
    return json
  } catch (e) {
    return { error: `Network error \u2014 backend may be offline (${API_URL})` }
  }
}
