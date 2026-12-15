// The App's appearance, chosen in Settings. "system" follows the system's
// light or dark setting as it changes; "light" and "dark" ignore it. The
// choice is stored on this device, in localStorage for the App's origin,
// and never sent to the server, so one phone may be dark while the Mac
// follows the system.
//
// public/appearance.js applies the stored choice from the page's head,
// before the first paint, so no screen is drawn in the wrong theme. This
// module applies a choice made while the App is open, or in another tab of
// the same origin. Both apply it the same way, which a unit test checks:
// - the root element's data-theme is the choice, absent for "system", so
//   the stylesheet follows the system;
// - the color-scheme meta states the choice;
// - of the theme-color metas, the one whose media names the choice
//   applies to every scheme, and the others to none.

export type Appearance = 'system' | 'light' | 'dark'

export const APPEARANCES: readonly Appearance[] = ['system', 'light', 'dark']

// The localStorage key for the choice.
export const APPEARANCE_KEY = 'theophilus.appearance'

// localStorage, or null if the browser refuses it: with storage turned
// off, reading window.localStorage throws.
function storage(): Storage | null {
  try {
    return window.localStorage
  } catch {
    return null
  }
}

const isAppearance = (value: unknown): value is Appearance => typeof value === 'string' && (APPEARANCES as readonly string[]).includes(value)

// The stored choice. Returns "system" when none is stored, the stored
// value is not a choice, or storage cannot be read.
export function readAppearance(): Appearance {
  try {
    const kept = storage()?.getItem(APPEARANCE_KEY)
    return isAppearance(kept) ? kept : 'system'
  } catch {
    return 'system'
  }
}

// Applies a choice to the page.
export function applyAppearance(choice: Appearance, doc: Document = document): void {
  const root = doc.documentElement
  if (choice === 'system') root.removeAttribute('data-theme')
  else root.setAttribute('data-theme', choice)
  const scheme = doc.querySelector('meta[name="color-scheme"]')
  if (scheme) {
    if (!scheme.hasAttribute('data-system')) scheme.setAttribute('data-system', scheme.getAttribute('content') ?? '')
    scheme.setAttribute('content', choice === 'system' ? (scheme.getAttribute('data-system') ?? '') : choice)
  }
  for (const meta of doc.querySelectorAll('meta[name="theme-color"]')) {
    if (!meta.hasAttribute('data-media')) meta.setAttribute('data-media', meta.getAttribute('media') ?? '')
    const media = meta.getAttribute('data-media') ?? ''
    if (choice === 'system') meta.setAttribute('media', media)
    else meta.setAttribute('media', media.includes(choice) ? 'all' : 'not all')
  }
}

// The appearance the page has now, which Settings shows: the root's
// data-theme, or "system". It is read from the page, not from storage,
// since storage may not hold a choice the browser refused to store.
export function appliedAppearance(doc: Document = document): Appearance {
  const theme = doc.documentElement.getAttribute('data-theme')
  return theme === 'light' || theme === 'dark' ? theme : 'system'
}

// Whether the last choice made on this page was stored. True until a store
// fails.
let lastKept = true
export function appearanceKept(): boolean {
  return lastKept
}

// Applies a choice and stores it. Returns whether it was stored: a browser
// may refuse storage or be out of room, and the choice then lasts only
// until the page is closed. "system" counts as stored when storage is
// refused, since refused storage holds no choice and the next page follows
// the system anyway.
export function chooseAppearance(choice: Appearance): boolean {
  applyAppearance(choice)
  lastKept = keep(choice)
  return lastKept
}

function keep(choice: Appearance): boolean {
  try {
    const kept = storage()
    if (!kept) return choice === 'system'
    if (choice === 'system') kept.removeItem(APPEARANCE_KEY)
    else kept.setItem(APPEARANCE_KEY, choice)
    return true
  } catch {
    return false
  }
}

// Applies choices made in another tab or window of the same origin, from
// the storage event. Returns a function that stops following.
export function followAppearance(chosen: (choice: Appearance) => void = () => undefined): () => void {
  const changed = (event: StorageEvent) => {
    if (event.key !== APPEARANCE_KEY && event.key !== null) return
    const choice = readAppearance()
    applyAppearance(choice)
    // A choice read from storage was stored.
    lastKept = true
    chosen(choice)
  }
  window.addEventListener('storage', changed)
  return () => window.removeEventListener('storage', changed)
}
