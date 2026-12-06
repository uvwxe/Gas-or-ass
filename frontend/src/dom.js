import { safeUrl } from './format.js'

/**
 * Tiny hyperscript helper. Children that are strings/numbers become text nodes
 * (never parsed as HTML). `href` values are validated (http/https only).
 *   h('a', { class: 'x', href: url, onclick: fn }, 'text', h('b', null, 'more'))
 */
export function h(tag, attrs, ...children) {
  const el = document.createElement(tag)
  if (attrs) {
    for (const [k, v] of Object.entries(attrs)) {
      if (v === null || v === undefined || v === false) continue
      if (k === 'class') el.className = v
      else if (k.startsWith('on') && typeof v === 'function') el.addEventListener(k.slice(2), v)
      else if (k === 'href') {
        const safe = safeUrl(v)
        if (safe) el.setAttribute('href', safe)
      } else if (k === 'dataset') Object.assign(el.dataset, v)
      else if (v === true) el.setAttribute(k, '')
      else el.setAttribute(k, String(v))
    }
  }
  append(el, children)
  return el
}

function append(el, children) {
  for (const c of children) {
    if (c === null || c === undefined || c === false) continue
    if (Array.isArray(c)) append(el, c)
    else if (c instanceof Node) el.appendChild(c)
    else el.appendChild(document.createTextNode(String(c)))
  }
}

/** External link: validated href, new tab, no opener. Falls back to an inert span if the URL is unusable. */
export function extLink(url, text, cls) {
  if (!safeUrl(url)) return h('span', { class: cls ? cls + ' is-disabled' : 'is-disabled' }, text)
  return h('a', { href: url, target: '_blank', rel: 'noopener noreferrer', class: cls }, text)
}
