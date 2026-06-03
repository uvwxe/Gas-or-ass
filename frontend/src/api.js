const BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

export async function checkToken(address) {
  try {
    const res = await fetch(`${BASE_URL}/check`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ address })
    })
    if (!res.ok) {
      const body = await res.json().catch(() => ({}))
      return { error: body.detail || `Server error: ${res.status}` }
    }
    return await res.json()
  } catch (e) {
    return { error: 'Network error — backend may be offline' }
  }
}

export async function detectChain(address) {
  try {
    const res = await fetch(`${BASE_URL}/detect`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ address })
    })
    if (!res.ok) return { address, chain: null, valid: false }
    return await res.json()
  } catch {
    return { address, chain: null, valid: false }
  }
}

export function detectChainLocal(address) {
  if (!address) return null
  const a = address.trim()
  if (/^0x[a-fA-F0-9]{40}$/.test(a)) return 'ethereum'
  if (/^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(a)) return 'solana'
  return null
}
