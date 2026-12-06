// Backend client. Contract: docs/API.md (v2).
//
// Base URL resolution:
//   VITE_API_URL set          -> that URL (needs CORS on the backend)
//   `npm run dev` (no var)    -> same-origin `/api`, proxied to localhost:8000 by vite.config.js
//   `npm run build` (no var)  -> http://localhost:8000
// VITE_MOCK=1 serves built-in fixtures and never touches the network (dev only).

import { fmtDuration } from './format.js'

const env = import.meta.env || {}
const DEFAULT_BACKEND = 'http://localhost:8000'

export const BASE_URL = (env.VITE_API_URL || (env.DEV ? '/api' : DEFAULT_BACKEND)).replace(/\/+$/, '')
/** What we tell the user when the backend is down (the proxy path is not meaningful to them). */
export const BACKEND_LABEL = env.VITE_API_URL ? BASE_URL : DEFAULT_BACKEND

export class ApiError extends Error {
  constructor(kind, detail, extra = {}) {
    super(detail)
    this.kind = kind // 'network' | 'rate_limit' | 'http' | 'abort'
    this.detail = detail
    Object.assign(this, extra)
  }
}

async function request(path, { method = 'GET', body, signal } = {}) {
  let res
  try {
    res = await fetch(BASE_URL + path, {
      method,
      signal,
      headers: body ? { 'Content-Type': 'application/json', Accept: 'application/json' } : { Accept: 'application/json' },
      body: body ? JSON.stringify(body) : undefined,
    })
  } catch (e) {
    if (e && e.name === 'AbortError') throw new ApiError('abort', 'Cancelled')
    throw new ApiError(
      'network',
      `Cannot reach the backend at ${BACKEND_LABEL}. Start it with: cd backend && uvicorn main:app --host 127.0.0.1 --port 8000`,
    )
  }

  let data = null
  try {
    data = await res.json()
  } catch (e) {
    if (e && e.name === 'AbortError') throw new ApiError('abort', 'Cancelled')
  }

  if (!res.ok) {
    const detail = data && typeof data.detail === 'string' ? data.detail : `Server error (HTTP ${res.status})`
    if (res.status === 429) {
      const ra = Number(res.headers.get('Retry-After'))
      const retryAfter = Number.isFinite(ra) && ra > 0 ? ra : null
      const when = retryAfter ? ` Try again in ${fmtDuration(retryAfter)}.` : ' Try again later.'
      throw new ApiError('rate_limit', detail + when, { status: 429, retryAfter })
    }
    throw new ApiError('http', detail, { status: res.status })
  }
  if (data === null) throw new ApiError('http', 'The backend returned a response that is not JSON.', { status: res.status })
  return data
}

/** POST /check. `chain` empty/null = let the backend auto-detect. */
export async function checkToken({ address, chain, refresh = false, signal }) {
  if (import.meta.env.DEV && import.meta.env.VITE_MOCK) return (await import('./fixtures/index.js')).mockCheck(address, chain, refresh)
  const body = { address, refresh: Boolean(refresh) }
  if (chain) body.chain = chain
  return request('/check', { method: 'POST', body, signal })
}

/** GET /recent. Failure is non-fatal for the UI, so callers should catch. */
export async function fetchRecent(limit = 20, signal) {
  if (import.meta.env.DEV && import.meta.env.VITE_MOCK) return (await import('./fixtures/index.js')).mockRecent()
  const data = await request(`/recent?limit=${limit}`, { signal })
  return Array.isArray(data) ? data : []
}
