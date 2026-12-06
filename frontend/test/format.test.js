import test from 'node:test'
import assert from 'node:assert/strict'
import { fmtUsd, fmtPrice, fmtPct, fmtAgo, fmtAge, fmtDuration, safeUrl, confidenceLevel, fmtConfidence, shortAddr } from '../src/format.js'
import { buildReport, shareUrl } from '../src/report.js'
import { fixtureAss, fixtureUnknown } from '../src/fixtures/index.js'
import { addHistory, loadHistory, entryFromResult } from '../src/state/history.js'

test('fmtUsd compacts large numbers', () => {
  assert.equal(fmtUsd(1_234_567), '$1.23M')
  assert.equal(fmtUsd(184_500_000), '$184.5M')
  assert.equal(fmtUsd(8420), '$8.42K')
  assert.equal(fmtUsd(12.5), '$12.5')
  assert.equal(fmtUsd(83_400_000_000), '$83.4B')
  assert.equal(fmtUsd(null), '—')
})

test('fmtPrice keeps significant digits, no scientific notation', () => {
  assert.equal(fmtPrice(0.00001234), '$0.00001234')
  assert.equal(fmtPrice(1.0002), '$1.00')
  assert.equal(fmtPrice(2345.6), '$2,346')
  assert.equal(fmtPrice(0.5), '$0.5000')
  assert.equal(fmtPrice(undefined), '—')
})

test('fmtPct signs and trims', () => {
  assert.equal(fmtPct(-62.4, { sign: true }), '-62.4%')
  assert.equal(fmtPct(3.456, { sign: true }), '+3.46%')
  assert.equal(fmtPct(null), '—')
})

test('time formatting', () => {
  assert.equal(fmtAgo(240), '4 min ago')
  assert.equal(fmtAgo(2), 'just now')
  assert.equal(fmtAgo(7200), '2 h ago')
  const now = Date.parse('2026-01-10T00:00:00Z')
  assert.equal(fmtAge('2026-01-07T00:00:00Z', now), '3 d')
  assert.equal(fmtAge('2024-10-01T00:00:00Z', now), '15 mo')
  assert.equal(fmtAge('2023-10-01T00:00:00Z', now), '2 y 3 mo')
  assert.equal(fmtDuration(11520), '3 h 12 min')
  assert.equal(fmtDuration(45), '45 s')
})

test('safeUrl accepts only http(s)', () => {
  assert.equal(safeUrl('https://etherscan.io/token/0x1'), 'https://etherscan.io/token/0x1')
  assert.equal(safeUrl('javascript:alert(1)'), null)
  assert.equal(safeUrl('data:text/html,<b>x</b>'), null)
  assert.equal(safeUrl(null), null)
  assert.equal(safeUrl('not a url'), null)
})

test('confidence helpers', () => {
  assert.equal(confidenceLevel(0.3), 'low')
  assert.equal(confidenceLevel(0.5), 'medium')
  assert.equal(confidenceLevel(0.9), 'high')
  assert.equal(fmtConfidence(0.75), '75%')
  assert.equal(shortAddr('0xdac17f958d2ee523a2206206994597c13d831ec7'), '0xdac1…1ec7')
})

test('report: verdict, flags, failed checks are all present', () => {
  const t = buildReport(fixtureAss())
  assert.match(t, /Verdict: \*\*ASS\*\* \| risk 91\/100 \| confidence 80%/)
  assert.match(t, /\[CRITICAL\] Honeypot/)
  assert.match(t, /Holders: ERROR/)
  assert.match(t, /Socials: N\/A/)
  assert.match(t, /price \$0\.00001234/)
  assert.match(t, /Not financial advice/)
})

test('report: unknown verdict warns about low confidence and has no score', () => {
  const t = buildReport(fixtureUnknown())
  assert.match(t, /Verdict: \*\*UNKNOWN\*\* \| risk n\/a \| confidence 30%/)
  assert.match(t, /WARNING: low confidence/)
  assert.doesNotMatch(t, /\*\*Market\*\*/)
})

test('shareUrl builds ?a=&c=', () => {
  const u = shareUrl({ origin: 'http://x.test', pathname: '/' }, '0xabc', 'base')
  assert.equal(u, 'http://x.test/?a=0xabc&c=base')
})

test('history dedupes by chain+address, newest first', () => {
  const mem = new Map()
  const store = { getItem: (k) => mem.get(k) ?? null, setItem: (k, v) => mem.set(k, v), removeItem: (k) => mem.delete(k) }
  const a = entryFromResult(fixtureAss('0xaaa'))
  addHistory(a, store)
  addHistory(entryFromResult(fixtureUnknown('Sol1')), store)
  const list = addHistory({ ...a, score: 50 }, store)
  assert.equal(list.length, 2)
  assert.equal(list[0].score, 50)
  assert.equal(loadHistory(store).length, 2)
})
