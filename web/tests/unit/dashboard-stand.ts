// The dashboard's page for its own tests, held as whoever holds it will: given
// panels of tools nobody has heard of, taking each change it asks for at once,
// or none. Nothing is laid out by jsdom, so the wall's grid is as it is said
// here, of one column or of two, and a finger's points are the wall's own.

import { h, nextTick, reactive } from 'vue'
import { vi } from 'vitest'
import DashboardPage from '../../src/components/DashboardPage.vue'
import type { HeldPanel, NotKept, PanelSize } from '../../src/lib/dashboard'
import { heldPanel } from './held-panel'
import { mount, pastTheMountingMillisecond, settle } from './kit-mount'
import { madeUp, NOW, type Given } from './made-up-panels'

const COLUMN = { one: 240, two: 358 }
let width = COLUMN.two
let tall = 0

// What every browser gives the page and its wall, and jsdom does not.
export function layOut(columns: keyof typeof COLUMN = 'two') {
  width = COLUMN[columns]
  tall = 0
  Object.assign(Element.prototype, { animate: vi.fn(), getAnimations: () => [], setPointerCapture: vi.fn(), releasePointerCapture: vi.fn(), hasPointerCapture: () => true, scrollIntoView: vi.fn() })
  if (!('inert' in HTMLElement.prototype)) Object.defineProperty(HTMLElement.prototype, 'inert', { get(this: Element) { return this.hasAttribute('inert') }, set(this: Element, is: boolean) { this.toggleAttribute('inert', is) } })
  const styled = window.getComputedStyle.bind(window)
  vi.spyOn(window, 'getComputedStyle').mockImplementation((element) => new Proxy(styled(element), { get: (style, name) => ({ gridAutoRows: '60px', rowGap: '12px', columnGap: '12px', fontSize: '16px' })[name as string] ?? Reflect.get(style, name) }))
  vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(() => width)
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function (this: Element) {
    if (this.matches('[data-slot=wall]')) return new DOMRect(0, 0, width, 5000)
    return new DOMRect(0, 0, 0, this.matches('[data-testid=dashboard]') ? tall : 0)
  })
}
// How high the page is said to be.
export const standHigh = (height: number) => void (tall = height)

const KINDS = ['text', 'list', 'questions', 'pairs', 'meter', 'status', 'schedule', 'none']
let made = 0
// A panel nobody has heard of, by a tool of its own, that could be read; or
// with more said of it.
export function unheard(more: Given = {}): HeldPanel {
  const kind = KINDS[made % KINDS.length]!
  const given = madeUp({ kind, lead: 'title', state: 'connected', without: null })
  made += 1
  return heldPanel({ ...given, id: `${given.id as string}-${made}`, title: `${given.title as string} ${made}`, rows: null, failure: null, reason: null, at: NOW, unanswered: false, ...more })
}
// Panels of these sizes.
export const board = (...sizes: PanelSize[]): HeldPanel[] => sizes.map((size) => unheard({ size, count: 3, state: 'connected', blocks: [{ kind: 'status', tone: 'good', text: 'xa' }] }))
export const away = (panels: readonly HeldPanel[]): HeldPanel[] => panels.map((panel) => ({ ...panel, shown: false }))
// A change of a panel that was not kept, for a reason that has no words here;
// or with more said of it.
export const lost = ({ id, title }: HeldPanel, more: Partial<NotKept> = {}): NotKept => ({ of: 'panel', id, title, failure: 'xfailure', ...more })

type OfThePage = InstanceType<typeof DashboardPage>['$props']
type PageProps = { -readonly [Name in keyof OfThePage]: OfThePage[Name] }
// `again` is what whoever holds the page gives once what was not kept is asked
// for again.
export async function stand(given: Partial<PageProps> & { panels: readonly HeldPanel[] }, takes = true, again: () => Partial<PageProps> = () => ({})) {
  const props = reactive({ phase: 'shown', failure: null, now: NOW, agent: 'Lark', takesReplies: true, arranges: true, arranging: false, ...given }) as PageProps
  const said: unknown[][] = []
  const change = (id: string, more: Partial<HeldPanel>) => {
    if (takes) props.panels = props.panels.map((panel) => (panel.id === id ? { ...panel, ...more } : panel))
  }
  const page = await mount(() => h(DashboardPage, {
    ...props,
    onOpen: (id: string) => said.push(['open', id]),
    onReply: (question: unknown) => said.push(['reply', question]),
    onRetry: () => said.push(['retry']),
    onEdit: () => {
      said.push(['edit'])
      if (takes) props.arranging = true
    },
    onArrange: (order: readonly string[], id: string) => {
      said.push(['arrange', [...order], id])
      if (takes) props.panels = order.map((id) => props.panels.find((panel) => panel.id === id)!)
    },
    onSize: (id: string, size: PanelSize) => {
      said.push(['size', id, size])
      change(id, { size })
    },
    onChoose: (id: string, shown: boolean) => {
      said.push(['choose', id, shown])
      change(id, { shown })
    },
    onNoted: () => said.push(['noted']),
    onAgain: () => {
      said.push(['again'])
      Object.assign(props, again())
    },
  }))
  const all = (handle: string) => [...page.root.querySelectorAll<HTMLElement>(`[data-testid=${handle}]`)]
  const one = (handle: string) => all(handle)[0] ?? null
  const tile = (id: string) => all('dashboard-tile').find((each) => each.dataset.panel === id)!
  const pick = (id: string) => tile(id).querySelector<HTMLElement>('[data-testid=tile-pick]')!
  // A press by a pointer, or, with none, by a key, which gives the focus to
  // what it presses. It comes later than the millisecond in which that may have
  // been drawn, in which Vue passes over the second of the two listeners that the
  // kit's button has for it; a clock that a test holds stands still, and is not
  // waited for.
  const press = async (element: HTMLElement, by: 'pointer' | 'key' = 'pointer') => {
    if (!vi.isFakeTimers()) await pastTheMountingMillisecond()
    if (by === 'key') element.focus()
    element.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, detail: by === 'key' ? 0 : 1 }))
    await nextTick()
    await nextTick()
  }
  const point = (element: HTMLElement | Window, type: string, x = 0, y = 0) => element.dispatchEvent(new PointerEvent(type, { bubbles: true, pointerId: 1, isPrimary: true, pointerType: 'touch', button: 0, buttons: 1, clientX: x, clientY: y }))
  return { ...page, props, said, all, one, tile, pick, press, point, settle }
}

// The handle of what has the focus, and the panel it is about.
export function focus(): string {
  const { activeElement: at } = document
  if (!(at instanceof HTMLElement) || at === document.body) return 'nothing'
  return [at.dataset.testid ?? at.getAttribute('aria-label') ?? at.textContent, at.closest<HTMLElement>('[data-panel]')?.dataset.panel].filter(Boolean).join(' of ')
}
