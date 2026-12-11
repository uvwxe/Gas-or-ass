import { DEFAULT_API_URL, DEFAULT_WEB_URL, parseBaseUrl, getSettings } from '../shared/util.js'

const apiInput = document.getElementById('api-url')
const webInput = document.getElementById('web-url')
const testResult = document.getElementById('test-result')
const saveResult = document.getElementById('save-result')

function say(node, text, cls) {
  node.textContent = text
  node.className = cls || ''
}

async function load() {
  const s = await getSettings()
  apiInput.value = s.apiUrl
  webInput.value = s.webUrl
}

document.getElementById('test').addEventListener('click', async () => {
  const p = parseBaseUrl(apiInput.value)
  if (!p.ok) return say(testResult, p.error, 'err')
  say(testResult, 'Testing…', 'dim')
  const t0 = performance.now()
  try {
    const res = await fetch(p.url + '/health', { signal: AbortSignal.timeout(8000) })
    const ms = Math.round(performance.now() - t0)
    if (!res.ok) return say(testResult, `HTTP ${res.status} from /health`, 'err')
    const body = await res.json().catch(() => null)
    if (!body || body.status !== 'ok') return say(testResult, 'Reached the server, but /health did not return {"status":"ok"}.', 'err')
    say(testResult, `OK — API version ${body.version || '?'} (${ms} ms)`, 'ok-msg')
  } catch (e) {
    const hint = e && e.name === 'TimeoutError' ? 'timed out' : 'failed'
    say(testResult, `Request ${hint}: ${(e && e.message) || e}. If this is a new host, press Save first to grant access.`, 'err')
  }
})

document.getElementById('form').addEventListener('submit', async (e) => {
  e.preventDefault()
  const api = parseBaseUrl(apiInput.value)
  const web = parseBaseUrl(webInput.value)
  if (!api.ok) return say(saveResult, 'API URL: ' + api.error, 'err')
  if (!web.ok) return say(saveResult, 'Web app URL: ' + web.error, 'err')
  try {
    // Must run straight from the click so Chrome accepts it as a user gesture.
    const granted = await chrome.permissions.request({ origins: [api.origin + '/*'] })
    if (!granted) return say(saveResult, 'Permission to contact ' + api.origin + ' was denied. Settings not saved.', 'err')
  } catch (err) {
    return say(saveResult, 'Could not request permission: ' + ((err && err.message) || err), 'err')
  }
  await chrome.storage.local.set({ api_url: api.url, web_url: web.url })
  apiInput.value = api.url
  webInput.value = web.url
  say(saveResult, 'Saved.', 'ok-msg')
})

document.getElementById('reset').addEventListener('click', async () => {
  await chrome.storage.local.remove(['api_url', 'web_url'])
  apiInput.value = DEFAULT_API_URL
  webInput.value = DEFAULT_WEB_URL
  say(saveResult, 'Defaults restored.', 'ok-msg')
})

load()
