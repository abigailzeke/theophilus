// The appearance chosen on this device. The module that keeps
// and applies it; the script that applies it before the first paint, held
// to the module; the page, which runs that script before anything else is
// drawn; the theme, whose Dark is the system's dark, and the old
// stylesheet, which draws the screens not yet rebuilt until X1 takes it
// out; and the theme colours of the page and the manifest, held to the
// theme's ground.

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import PAGE from '../../index.html?raw'
import MANIFEST from '../../public/manifest.webmanifest?raw'
import SCRIPT from '../../public/appearance.js?raw'
import STYLES from '../../src/styles.css?raw'
import THEME_CSS from '../../src/theme.css?raw'
import { APPEARANCE_KEY, appearanceKept, appliedAppearance, applyAppearance, chooseAppearance, followAppearance, readAppearance, type Appearance } from '../../src/lib/appearance'

const COMMENTS = /\/\*[\s\S]*?\*\//g
const THEME = THEME_CSS.replace(COMMENTS, '')

// What each block headed `head` holds, between its braces, in order.
function bodies(css: string, head: string): string[] {
  const found = []
  for (let at = css.indexOf(`${head} {`); at !== -1; at = css.indexOf(`${head} {`, at + 1)) {
    const open = at + head.length + 1
    let depth = 0
    for (let end = open; end < css.length; end += 1) {
      if (css[end] === '{') depth += 1
      if (css[end] === '}' && --depth === 0) {
        found.push(css.slice(open + 1, end))
        break
      }
    }
  }
  return found
}

const body = (css: string, head: string) => bodies(css, head)[0] ?? ''

// A block's own rules, as property and value, without its comments or the
// blocks inside it.
function declarations(block: string): Record<string, string> {
  let own = block.replace(COMMENTS, '')
  for (let inner = own.replace(/[^;{}]*\{[^{}]*\}/g, ''); inner !== own; inner = own.replace(/[^;{}]*\{[^{}]*\}/g, '')) own = inner
  const found: Record<string, string> = {}
  for (const [, name, value] of own.matchAll(/(--[\w-]+|color-scheme)\s*:\s*([^;]+);/g)) found[name] = value.trim()
  return found
}

// The theme's tokens: light, as @theme and the theme layer's roots give
// them, and dark, as the dark variant changes them; and the page's own rule.
const THEME_ROOTS = bodies(body(THEME, '@layer theme'), ':root')
const LIGHT: Record<string, string> = Object.assign(declarations(body(THEME, '@theme')), ...THEME_ROOTS.map(declarations))
const DARK: Record<string, string> = Object.assign({}, ...THEME_ROOTS.map((root) => declarations(body(root, '@variant dark'))))
const HTML = body(body(THEME, '@layer base'), 'html')

// A token's value, its var() followed to the end, in light or in dark.
function resolved(name: string, dark = false): string | undefined {
  const tokens = dark ? { ...LIGHT, ...DARK } : LIGHT
  let value = tokens[name]
  for (let named = /^var\((--[\w-]+)\)$/.exec(value ?? ''); named; named = /^var\((--[\w-]+)\)$/.exec(value ?? '')) value = tokens[named[1]]
  return value
}
const GROUND = resolved('--color-background')
const DARK_GROUND = resolved('--color-background', true)

// The old stylesheet's tokens: the light ones of :root, and the system's
// dark.
const STYLES_DARK_BLOCK = /@media \(prefers-color-scheme: dark\) \{\s*([^{]+)\{([^}]*)\}\s*\}/.exec(STYLES)
const STYLES_DARK = declarations(STYLES_DARK_BLOCK?.[2] ?? '')

// The page's own head, as index.html gives it, without its scripts.
function pageHead() {
  const parsed = new DOMParser().parseFromString(PAGE, 'text/html')
  for (const script of parsed.querySelectorAll('script')) script.remove()
  document.head.innerHTML = parsed.head.innerHTML
  document.documentElement.removeAttribute('data-theme')
}

// What a choice changes, as the page then stands.
function shown() {
  return {
    theme: document.documentElement.getAttribute('data-theme'),
    scheme: document.querySelector('meta[name="color-scheme"]')?.getAttribute('content'),
    colours: [...document.querySelectorAll('meta[name="theme-color"]')].map((meta) => [meta.getAttribute('content'), meta.getAttribute('media')]),
  }
}

beforeEach(() => {
  localStorage.clear()
  pageHead()
})

afterEach(() => {
  vi.restoreAllMocks()
  localStorage.clear()
  document.head.innerHTML = ''
  document.documentElement.removeAttribute('data-theme')
})

describe('the choice kept on this device', () => {
  it('is System when nothing is kept, or what is kept is no choice', () => {
    expect(readAppearance()).toBe('system')
    for (const [kept, read] of [
      ['light', 'light'],
      ['dark', 'dark'],
      ['system', 'system'],
      ['Dark', 'system'],
      ['purple', 'system'],
      ['', 'system'],
    ] as const) {
      localStorage.setItem(APPEARANCE_KEY, kept)
      expect(readAppearance()).toBe(read)
    }
  })

  it('is System when the browser refuses its storage', () => {
    vi.spyOn(window, 'localStorage', 'get').mockImplementation(() => {
      throw new DOMException('The operation is insecure.', 'SecurityError')
    })
    expect(readAppearance()).toBe('system')
  })

  it('is kept by a choice, and forgotten by System', () => {
    expect(chooseAppearance('dark')).toBe(true)
    expect(localStorage.getItem(APPEARANCE_KEY)).toBe('dark')
    expect(chooseAppearance('light')).toBe(true)
    expect(localStorage.getItem(APPEARANCE_KEY)).toBe('light')
    expect(chooseAppearance('system')).toBe(true)
    expect(localStorage.getItem(APPEARANCE_KEY)).toBeNull()
  })

  it('still applies a choice that the browser will not keep, and says it was not kept', () => {
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new DOMException('The quota has been exceeded.', 'QuotaExceededError')
    })
    expect(chooseAppearance('dark')).toBe(false)
    expect(document.documentElement.getAttribute('data-theme')).toBe('dark')
  })
})

describe('the look the page has, and whether the last choice was kept', () => {
  it('is the look applied to the page, whatever the storage holds', () => {
    localStorage.setItem(APPEARANCE_KEY, 'light')
    expect(appliedAppearance()).toBe('system')
    applyAppearance('dark')
    expect(appliedAppearance()).toBe('dark')
    document.documentElement.setAttribute('data-theme', 'purple')
    expect(appliedAppearance()).toBe('system')
  })

  it('says a choice was not kept until one is, and a choice followed from another tab was kept', () => {
    const refused = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new DOMException('The quota has been exceeded.', 'QuotaExceededError')
    })
    chooseAppearance('dark')
    expect([appearanceKept(), appliedAppearance()]).toEqual([false, 'dark'])
    refused.mockRestore()
    chooseAppearance('light')
    expect(appearanceKept()).toBe(true)
    const stop = followAppearance()
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new DOMException('The quota has been exceeded.', 'QuotaExceededError')
    })
    chooseAppearance('dark')
    expect(appearanceKept()).toBe(false)
    window.dispatchEvent(new StorageEvent('storage', { key: APPEARANCE_KEY, newValue: 'light' }))
    expect(appearanceKept()).toBe(true)
    stop()
  })
})

describe('a choice applied', () => {
  const SYSTEM = {
    theme: null,
    scheme: 'light dark',
    colours: [
      [GROUND, '(prefers-color-scheme: light)'],
      [DARK_GROUND, '(prefers-color-scheme: dark)'],
    ],
  }

  it('leaves the page to the system under System', () => {
    applyAppearance('system')
    expect(shown()).toEqual(SYSTEM)
  })

  it('marks the root with Light or Dark, says it as the page’s color-scheme, and makes that theme’s colour hold', () => {
    applyAppearance('dark')
    expect(shown()).toEqual({
      theme: 'dark',
      scheme: 'dark',
      colours: [
        [GROUND, 'not all'],
        [DARK_GROUND, 'all'],
      ],
    })
    applyAppearance('light')
    expect(shown()).toEqual({
      theme: 'light',
      scheme: 'light',
      colours: [
        [GROUND, 'all'],
        [DARK_GROUND, 'not all'],
      ],
    })
  })

  it('gives the page back to the system when System is chosen again', () => {
    applyAppearance('dark')
    applyAppearance('light')
    applyAppearance('system')
    expect(shown()).toEqual(SYSTEM)
  })

  it('follows a choice made in another tab, and stops when told', () => {
    const told: Appearance[] = []
    const stop = followAppearance((choice) => told.push(choice))
    localStorage.setItem(APPEARANCE_KEY, 'dark')
    window.dispatchEvent(new StorageEvent('storage', { key: APPEARANCE_KEY, newValue: 'dark' }))
    expect(document.documentElement.getAttribute('data-theme')).toBe('dark')
    // Another key changed: nothing to follow.
    window.dispatchEvent(new StorageEvent('storage', { key: 'something.else', newValue: 'x' }))
    // The storage cleared, in another tab: System.
    localStorage.clear()
    window.dispatchEvent(new StorageEvent('storage', { key: null }))
    expect(document.documentElement.getAttribute('data-theme')).toBeNull()
    stop()
    localStorage.setItem(APPEARANCE_KEY, 'light')
    window.dispatchEvent(new StorageEvent('storage', { key: APPEARANCE_KEY, newValue: 'light' }))
    expect(document.documentElement.getAttribute('data-theme')).toBeNull()
    expect(told).toEqual(['dark', 'system'])
  })
})

describe('the script that applies the choice before the first paint', () => {
  const run = () => new Function(SCRIPT)()

  it('applies each choice exactly as the App does', () => {
    for (const choice of ['light', 'dark', 'system'] as const) {
      pageHead()
      if (choice !== 'system') localStorage.setItem(APPEARANCE_KEY, choice)
      else localStorage.removeItem(APPEARANCE_KEY)
      run()
      const byScript = shown()
      pageHead()
      applyAppearance(choice)
      expect(byScript, choice).toEqual(shown())
    }
  })

  it('changes nothing when what is kept is no choice, or the storage is refused', () => {
    localStorage.setItem(APPEARANCE_KEY, 'purple')
    run()
    expect(document.documentElement.hasAttribute('data-theme')).toBe(false)
    vi.spyOn(window, 'localStorage', 'get').mockImplementation(() => {
      throw new DOMException('The operation is insecure.', 'SecurityError')
    })
    expect(run).not.toThrow()
    expect(document.documentElement.hasAttribute('data-theme')).toBe(false)
  })

  it('is a classic script in the page’s head, after the metas it changes and before any stylesheet or other script', () => {
    const parsed = new DOMParser().parseFromString(PAGE, 'text/html')
    const head = [...parsed.head.children]
    const at = head.findIndex((element) => element.tagName === 'SCRIPT' && element.getAttribute('src') === '/appearance.js')
    expect(at).toBeGreaterThan(-1)
    const script = head[at]
    expect(['type', 'async', 'defer'].filter((name) => script.hasAttribute(name))).toEqual([])
    const before = head.slice(0, at)
    expect(before.filter((element) => element.matches('meta[name="color-scheme"], meta[name="theme-color"]')).length).toBe(3)
    expect(before.some((element) => element.matches('link[rel="stylesheet"], script, style'))).toBe(false)
    expect(parsed.querySelectorAll('script:not([src])').length).toBe(0)
  })
})

describe('the theme', () => {
  it('is dark when the system is dark and Light is not chosen, and whenever Dark is chosen', () => {
    expect(body(THEME, '@custom-variant dark').replace(/\s+/g, ' ').trim()).toBe(
      "@media (prefers-color-scheme: dark) { &:not([data-theme='light'], [data-theme='light'] *) { @slot; } } &:where([data-theme='dark'], [data-theme='dark'] *) { @slot; }",
    )
    expect(THEME.match(/prefers-color-scheme/g)?.length).toBe(1)
  })

  it('gives Dark the same tokens as the system’s dark, each one a token of light, and each choice its color-scheme', () => {
    // One set of dark tokens, and the page's color-scheme: the variant
    // gives each to both ways of being dark.
    expect(THEME.match(/@variant dark/g)?.length).toBe(2)
    expect(Object.keys(DARK).length).toBeGreaterThan(20)
    expect(Object.keys(DARK).filter((name) => !(name in LIGHT))).toEqual([])
    expect(declarations(HTML)['color-scheme']).toBe('light')
    expect(declarations(body(HTML, '@variant dark'))).toEqual({ 'color-scheme': 'dark' })
  })
})

describe('the old stylesheet, until X1 takes it out', () => {
  const dark = /:root\[data-theme='dark'\] \{([^}]*)\}/.exec(STYLES)
  const light = /:root\[data-theme='light'\] \{([^}]*)\}/.exec(STYLES)

  it('follows the system’s dark unless Light is chosen', () => {
    expect(STYLES_DARK_BLOCK?.[1].trim()).toBe(":root:not([data-theme='light'])")
    expect(STYLES.match(/prefers-color-scheme/g)?.length).toBe(1)
  })

  it('gives Dark the same tokens as the system’s dark, and each choice its color-scheme', () => {
    expect(Object.keys(STYLES_DARK).length).toBeGreaterThan(20)
    expect(declarations(dark?.[1] ?? '')).toEqual({ 'color-scheme': 'dark', ...STYLES_DARK })
    expect(declarations(light?.[1] ?? '')).toEqual({ 'color-scheme': 'light' })
  })
})

describe('the colours the browser and the installed App are given', () => {
  it('are the theme’s ground: in each theme, and behind the launch screen', () => {
    for (const token of [GROUND, DARK_GROUND]) expect(token).toMatch(/^#[0-9a-f]{6}$/i)
    const page = new DOMParser().parseFromString(PAGE, 'text/html')
    expect([...page.querySelectorAll('meta[name="theme-color"]')].map((meta) => [meta.getAttribute('media'), meta.getAttribute('content')])).toEqual([
      ['(prefers-color-scheme: light)', GROUND],
      ['(prefers-color-scheme: dark)', DARK_GROUND],
    ])
    const manifest = JSON.parse(MANIFEST) as Record<string, unknown>
    expect({ theme: manifest.theme_color, background: manifest.background_color }).toEqual({ theme: GROUND, background: GROUND })
  })
})
