import { KY } from './i18n.ky'

/*
 * Kyrgyz interface without touching every component: the visible Russian UI
 * strings are swapped for their translation right in the DOM and restored when
 * the user switches back. Course content already comes from the API in the
 * chosen language, so it never matches the dictionary and stays as it is.
 * Code (pre, code, textarea) and form values are never touched.
 */

type Lang = 'ru' | 'ky'

const SKIP = new Set(['PRE', 'CODE', 'TEXTAREA', 'SCRIPT', 'STYLE', 'INPUT', 'SELECT'])
const ATTRS = ['placeholder', 'title', 'aria-label']
const CYRILLIC = /[А-Яа-яЁё]/

// "Задание {0}" style keys become regular expressions.
const patterns: [RegExp, string][] = Object.entries(KY)
  .filter(([key]) => /\{#?\d\}/.test(key))
  .map(([key, value]) => {
    // {0} matches any text, {#0} only a number.
    const source = key
      .split(/(\{#?\d\})/)
      .map((part, index) => {
        if (index % 2 === 0) return part.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
        return part.startsWith('{#') ? '(\\d+)' : '(.+?)'
      })
      .join('')
    return [new RegExp(`^${source}$`), value]
  })

let lang: Lang = 'ru'
const originals = new WeakMap<Node, string>()
const written = new WeakMap<Node, string>()
const attrOriginals = new WeakMap<Element, Record<string, string>>()

export function translate(text: string): string | null {
  const trimmed = text.trim()
  if (!trimmed || !CYRILLIC.test(trimmed)) return null
  const key = trimmed.replace(/\s+/g, ' ')
  let result = KY[key] ?? KY[trimmed]
  if (result === undefined) {
    for (const [regex, value] of patterns) {
      const match = regex.exec(key)
      if (match) {
        result = value.replace(/\{(\d)\}/g, (_, index) => {
          const piece = match[Number(index) + 1] ?? ''
          return translate(piece) ?? piece
        })
        break
      }
    }
  }
  if (result === undefined) return null
  return text.replace(trimmed, result)
}

function skipped(node: Node): boolean {
  for (let el = node.parentElement; el; el = el.parentElement) {
    if (SKIP.has(el.tagName) || el.isContentEditable || el.dataset.noTranslate !== undefined) return true
  }
  return false
}

function handleText(node: Text) {
  const value = node.nodeValue ?? ''
  if (written.get(node) === value) {
    if (lang === 'ru') {
      node.nodeValue = originals.get(node) ?? value
      written.delete(node)
    }
    return
  }
  // React (or the user) put fresh text here: it is the new original.
  originals.set(node, value)
  written.delete(node)
  if (lang !== 'ky' || skipped(node)) return
  const next = translate(value)
  if (next !== null && next !== value) {
    written.set(node, next)
    node.nodeValue = next
  }
}

function handleAttrs(el: Element) {
  const saved = attrOriginals.get(el) ?? {}
  for (const name of ATTRS) {
    const value = el.getAttribute(name)
    if (value === null) continue
    const marker = `data-ky-${name}`
    if (el.getAttribute(marker) === value) {
      if (lang === 'ru') {
        el.setAttribute(name, saved[name] ?? value)
        el.removeAttribute(marker)
      }
      continue
    }
    saved[name] = value
    if (lang !== 'ky') continue
    const next = translate(value)
    if (next !== null && next !== value) {
      el.setAttribute(marker, next)
      el.setAttribute(name, next)
    }
  }
  attrOriginals.set(el, saved)
}

function walk(root: Node) {
  if (root.nodeType === Node.TEXT_NODE) {
    handleText(root as Text)
    return
  }
  if (root.nodeType !== Node.ELEMENT_NODE) return
  const el = root as Element
  if (SKIP.has(el.tagName) && el.tagName !== 'TEXTAREA' && el.tagName !== 'INPUT') return
  handleAttrs(el)
  for (const child of Array.from(el.childNodes)) walk(child)
}

let observer: MutationObserver | null = null

export function setInterfaceLang(next: Lang) {
  lang = next
  document.documentElement.lang = next
  if (!observer) {
    observer = new MutationObserver((records) => {
      for (const record of records) {
        if (record.type === 'characterData') handleText(record.target as Text)
        else if (record.type === 'attributes') handleAttrs(record.target as Element)
        else record.addedNodes.forEach(walk)
      }
    })
    observer.observe(document.body, {
      subtree: true,
      childList: true,
      characterData: true,
      attributes: true,
      attributeFilter: ATTRS,
    })
  }
  walk(document.body)
}

/** For strings shown outside the DOM: confirm(), alert(), document.title. */
export function t(text: string): string {
  return lang === 'ky' ? translate(text) ?? text : text
}

/** Locale for dates and numbers in the current interface language. */
export function dateLocale(): string {
  return lang === 'ky' ? 'ky-KG' : 'ru-RU'
}
