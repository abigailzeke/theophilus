// The App's frame: each view's scroller passes under the top, by the top's
// height, and the conversation's under the foot, by the foot's, which the frame
// holds in --top-height and in --app-foot, on itself, from what a ResizeObserver
// reports of the border box of each. jsdom lays nothing out, so this holds the
// classes each scroller is given, in the conversation, Settings, the log, the
// reader, the Files view and the dashboard, the heights the frame keeps, what
// stands in the foot, and which part of each view keeps the room of a phone's
// home indicator; and the way to the dashboard and back, by each way there is,
// and out of arranging before that, by Escape. The drives
// e2e/under-the-top.mjs, e2e/under-the-box.mjs, e2e/reader.mjs,
// e2e/files-view.mjs and e2e/dashboard.mjs hold what a browser draws of them.

import { createApp, nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { AttachedFile } from '../../src/lib/files'
import { attached } from './attached'
import { desktop, media } from './media'
import { named } from './named'

const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
// The log's store reads from a server that never answers, so the log
// stands with its failure, which is enough to draw its scroller.
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  const { createLogApi } = await import('../../src/lib/api')
  const { createLogStore } = await import('../../src/lib/log')
  held.fake = fake()
  const logStore = createLogStore({ api: createLogApi(async () => Promise.reject(new Error('no server'))) })
  return { store: held.fake.store, api: held.fake.api, logStore }
})

const flush = async () => {
  for (let round = 0; round < 8; round += 1) {
    await new Promise((resolve) => setTimeout(resolve, 0))
    await nextTick()
  }
}

// A ResizeObserver whose callbacks the test calls, with the elements each
// observes.
const observers: { callback: ResizeObserverCallback; targets: Element[]; self: ResizeObserver }[] = []
class Observer implements ResizeObserver {
  private readonly held: (typeof observers)[number]
  constructor(callback: ResizeObserverCallback) {
    this.held = { callback, targets: [], self: this }
    observers.push(this.held)
  }
  observe(target: Element) {
    this.held.targets.push(target)
  }
  unobserve(target: Element) {
    this.held.targets = this.held.targets.filter((each) => each !== target)
  }
  disconnect() {
    this.held.targets = []
  }
}
const stub = globalThis.ResizeObserver
beforeEach(() => {
  globalThis.ResizeObserver = Observer
  // The reader's one read of a document's bytes.
  vi.stubGlobal('fetch', async () => new Response('# The week\n'))
})
afterEach(() => {
  globalThis.ResizeObserver = stub
  vi.unstubAllGlobals()
  observers.length = 0
  document.body.innerHTML = ''
})

// A Markdown file her message carries, which opens in the reader.
const PLAN: AttachedFile = attached({ id: 'a1b2c3d4e5f60718', name: 'plan.md', media_type: 'text/markdown', bytes: 11, width: null, height: null, direction: 'sent' })

// Reports `height` as the border box of every observed element that
// matches `selector`.
function report(selector: string, height: number) {
  for (const { callback, targets, self } of observers) {
    const entries = targets.filter((target) => target.matches(selector)).map((target) => ({ target, borderBoxSize: [{ blockSize: height, inlineSize: 390 }] }) as unknown as ResizeObserverEntry)
    if (entries.length) callback(entries, self)
  }
}

async function app() {
  await import('../../src/app')
  const made = held.fake!
  made.store.state.names = named()
  made.store.state.earlier = null
  made.world.messages = { session: 's1', messages: [{ id: 'a1', sender: 'user', text: 'Hello', time: '2026-12-13T21:14:00+08:00', files: [PLAN] }], first_words: false }
  media(desktop)
  const { default: App } = await import('../../src/App.vue')
  const root = document.createElement('div')
  document.body.append(root)
  const mounted = createApp(App)
  mounted.mount(root)
  await flush()
  return { root, mounted }
}

const UNDER_TOP = ['-mt-[var(--top-height,0px)]', 'pt-[var(--top-height,0px)]', 'scroll-pt-[var(--top-height,0px)]']
const UNDER_FOOT = ['-mb-[var(--app-foot,0px)]', 'pb-[var(--app-foot,0px)]', 'scroll-pb-[var(--app-foot,0px)]']

// Every element of the App that wears any of the classes, by its handle,
// and whether the one that does wears all three.
function wearers(root: Element, classes = UNDER_TOP) {
  const found = [...root.querySelectorAll('*')].filter((element) => classes.some((name) => element.classList.contains(name)))
  return { who: found.map((element) => element.getAttribute('data-testid') ?? element.localName), whole: found.every((element) => classes.every((name) => element.classList.contains(name))) }
}

describe('the frame', () => {
  it('passes the scroller of the conversation, of Settings, of the log, of the reader, of the Files view and of the dashboard under the top, and no other part of the App', async () => {
    const { root, mounted } = await app()
    const conversation = wearers(root)
    ;(root.querySelector('#open-settings') as HTMLButtonElement).click()
    await flush()
    const settings = wearers(root)
    ;(root.querySelector('#open-log') as HTMLButtonElement).click()
    await flush()
    const log = wearers(root)
    ;(root.querySelector('#back-to-conversation') as HTMLButtonElement).click()
    await flush()
    ;(root.querySelector('#back-to-conversation') as HTMLButtonElement).click()
    await flush()
    ;(root.querySelector('[data-testid=file-document]') as HTMLAnchorElement).click()
    await flush()
    const reader = { ...wearers(root), drawn: root.querySelector('[data-testid=reader-document] h1')?.textContent ?? null }
    ;(root.querySelector('#back-to-conversation') as HTMLButtonElement).click()
    await flush()
    held.fake!.world.outputs[''] = { files: [{ ...PLAN, folder: '', changed: '2026-12-13T21:15:00+08:00', cursor: `1797167700000000000.${PLAN.id}`, refused: null, direction: 'presented' }], before: null }
    ;(root.querySelector('#open-files') as HTMLButtonElement).click()
    await flush()
    const files = { ...wearers(root), drawn: root.querySelector('[data-testid=file-row-name]')?.textContent ?? null }
    ;(root.querySelector('#back-to-conversation') as HTMLButtonElement).click()
    await flush()
    ;(root.querySelector('#open-dashboard') as HTMLButtonElement).click()
    await flush()
    const dashboard = wearers(root)
    mounted.unmount()
    expect({ conversation, settings, log, reader, files, dashboard }).toEqual({
      conversation: { who: ['conversation-view'], whole: true },
      settings: { who: ['settings-page'], whole: true },
      log: { who: ['log-screen'], whole: true },
      reader: { who: ['reader-view'], whole: true, drawn: 'The week' },
      files: { who: ['files-view'], whole: true, drawn: 'plan.md' },
      // Beneath it the conversation is on the page still, and not drawn.
      dashboard: { who: ['conversation-view', 'dashboard-view'], whole: true },
    })
  })

  it('passes the conversation’s scroller under the foot, and no other view’s, beneath whatever other view it stays on the page', async () => {
    const { root, mounted } = await app()
    const press = async (selector: string) => {
      root.querySelector<HTMLElement>(selector)!.click()
      await flush()
    }
    const seen = [wearers(root, UNDER_FOOT)]
    for (const [open, close] of [['#open-settings', '#back-to-conversation'], ['[data-testid=file-document]', '#back-to-conversation'], ['#open-files', '#back-to-conversation'], ['#open-dashboard', '[data-testid=dashboard-back]']]) {
      await press(open!)
      seen.push(wearers(root, UNDER_FOOT))
      await press(close!)
    }
    mounted.unmount()
    const [conversation, none] = [{ who: ['conversation-view'], whole: true }, { who: [], whole: true }]
    expect(seen).toEqual([conversation, none, none, none, conversation])
  })

  it('has nothing in its foot but the question while that is asked, and the box again after it', async () => {
    const { root, mounted } = await app()
    // What the foot holds that is drawn, less its ground.
    const holds = () => [...root.querySelector('[data-testid=foot]')!.children].flatMap((each) => ((each as HTMLElement).style.display === 'none' || each.matches('[data-slot=scroll-edge]') ? [] : [[(each as HTMLElement).dataset.testid, ...[...each.children].map((part) => part.id || (part as HTMLElement).dataset.testid)]]))
    const seen = [holds()]
    for (const press of ['#update-now', '#update-cancel']) {
      root.querySelector<HTMLElement>(press)!.click()
      await flush()
      seen.push(holds())
    }
    const edges = [...root.querySelectorAll<HTMLElement>('[data-slot=scroll-edge]')].map(({ dataset }) => [dataset.testid, dataset.edge])
    mounted.unmount()
    const box = [['composer', 'composer-card']]
    expect([seen, edges]).toEqual([[box, [['foot-question', 'update-question']], box], [['top-ground', 'top'], ['foot-ground', 'bottom']]])
  })

  // The foot is the screen's own end in every view but the conversation, where
  // the box stands in it.
  it('leaves the room of a phone’s home indicator to what stands lowest in each view: the box, or the question in its place, less what a keyboard covers; and what each other view scrolls', async () => {
    const { root, mounted } = await app()
    const part = (name: string) => root.querySelector<HTMLElement>(`[data-testid=${name}]`)
    const keeps = (name: string) => [...(part(name)?.classList ?? [])].filter((each) => each.includes('safe-area-inset-bottom'))
    const LESS_COVERED = 'mb-[max(0px,calc(env(safe-area-inset-bottom)-var(--app-covered,0px)))]'
    const AT_ITS_END = 'pb-[calc(env(safe-area-inset-bottom)+--spacing(8))]'
    const seen: unknown[] = [keeps('foot'), keeps('composer')]
    ;(root.querySelector('#update-now') as HTMLButtonElement).click()
    await flush()
    seen.push(keeps('foot-question'), getComputedStyle(part('composer')!).display)
    ;(root.querySelector('#update-question button') as HTMLButtonElement).click()
    await flush()
    for (const [open, name] of [['#open-settings', 'settings-panel'], ['#open-log', 'log']]) {
      ;(root.querySelector(open) as HTMLButtonElement).click()
      await flush()
      seen.push(keeps(name), keeps('foot'), getComputedStyle(part('composer')!).display)
    }
    for (let time = 0; time < 2; time += 1) {
      ;(root.querySelector('#back-to-conversation') as HTMLButtonElement).click()
      await flush()
    }
    for (const [open, name] of [['[data-testid=file-document]', 'reader'], ['#open-files', 'files']]) {
      ;(root.querySelector(open) as HTMLButtonElement).click()
      await flush()
      seen.push(keeps(name), keeps('foot'), getComputedStyle(part('composer')!).display)
      ;(root.querySelector('#back-to-conversation') as HTMLButtonElement).click()
      await flush()
    }
    ;(root.querySelector('#open-dashboard') as HTMLButtonElement).click()
    await flush()
    seen.push(keeps('dashboard'), keeps('foot'), getComputedStyle(part('composer')!).display)
    mounted.unmount()
    expect(seen).toEqual([[], [LESS_COVERED], [LESS_COVERED], 'none', ...Array.from({ length: 5 }, () => [[AT_ITS_END], [], 'none']).flat()])
  })

  it.each([
    ['the top’s', '[data-testid=top]', '--top-height'],
    ['the foot’s', '[data-testid=foot]', '--app-foot'],
  ])('holds %s height as its border box is reported, in a property of its own on the frame, as it changes', async (_whose, part, name) => {
    const { root, mounted } = await app()
    const kept = () => (root.querySelector('[data-testid=app]') as HTMLElement).style.getPropertyValue(name)
    const before = kept()
    report(part, 69.5)
    const first = kept()
    report(part, 61)
    const second = kept()
    mounted.unmount()
    expect({ before, first, second }).toEqual({ before: '', first: '69.5px', second: '61px' })
  })

  it('has the dashboard’s row in the top, in place of the way back of the other views, and the ground there in the view’s own light alone', async () => {
    const { root, mounted } = await app()
    const top = () => {
      const header = root.querySelector('[data-testid=top]')!
      return [...header.querySelectorAll<HTMLElement>('[data-testid=conversation-top], [data-testid=top-row], [data-testid=dashboard-top]')].map(({ dataset }) => dataset.testid).concat(header.querySelector('[data-testid=top-ground]')!.className.includes('--color-lit') ? ['lit'] : [])
    }
    const seen = [top()]
    for (const press of ['#open-dashboard', '[data-testid=dashboard-back]', '#open-settings', '#back-to-conversation']) {
      root.querySelector<HTMLElement>(press)!.click()
      await flush()
      seen.push(top())
    }
    mounted.unmount()
    expect(seen).toEqual([['conversation-top'], ['dashboard-top', 'lit'], ['conversation-top'], ['top-row'], ['conversation-top']])
  })

  it.each([
    ['the way back', (root: Element) => root.querySelector<HTMLElement>('[data-testid=dashboard-back]')!.click()],
    ['Escape', () => void document.activeElement!.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true }))],
  ])('opens the dashboard with the focus on its title, and leaves it by %s for the conversation, the same one as before, with the focus on what opened it', async (_how, leave) => {
    const { root, mounted } = await app()
    const conversation = root.querySelector<HTMLElement>('[data-testid=conversation-view]')!
    const focus = () => (document.activeElement as HTMLElement).dataset.testid
    const seen: unknown[] = []
    for (let time = 0; time < 2; time += 1) {
      root.querySelector<HTMLElement>('#open-dashboard')!.click()
      await flush()
      seen.push([Boolean(root.querySelector('[data-testid=dashboard-view]')), conversation.style.display, focus()])
      leave(root)
      await flush()
      seen.push([Boolean(root.querySelector('[data-testid=dashboard-view]')), conversation.style.display, focus()])
    }
    const isSame = root.querySelector('[data-testid=conversation-view]') === conversation
    mounted.unmount()
    expect([seen, isSame]).toEqual([[[true, 'none', 'dashboard-title'], [false, '', 'open-dashboard'], [true, 'none', 'dashboard-title'], [false, '', 'open-dashboard']], true])
  })

  it('keeps the dashboard open at an Escape that a dialog over it takes, or that a part of it took first', async () => {
    const { root, mounted } = await app()
    root.querySelector<HTMLElement>('#open-dashboard')!.click()
    await flush()
    const dialog = root.querySelector('[data-testid=app]')!.appendChild(document.createElement('dialog'))
    const escape = () => new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true })
    dialog.dispatchEvent(escape())
    const taken = escape()
    taken.preventDefault()
    document.body.addEventListener('keydown', (event) => event.preventDefault(), { once: true, capture: true })
    root.querySelector('[data-testid=dashboard-view]')!.dispatchEvent(taken)
    await flush()
    const isOpen = Boolean(root.querySelector('[data-testid=dashboard-view]'))
    mounted.unmount()
    expect(isOpen).toBe(true)
  })

  // What has the focus as Escape is pressed: the title, as the view opens; the
  // control that began arranging; the one that picks a tile; and nothing, as
  // after a tap, where a key goes to the body.
  it.each([
    ['the title', () => {}, 'dashboard-title'],
    ['Done', (root: Element) => root.querySelector<HTMLElement>('[data-testid=dashboard-edit]')!.focus(), 'dashboard-edit'],
    ['a tile', (root: Element) => root.querySelector<HTMLElement>('[data-testid=tile-pick]')!.focus(), 'tile-title'],
    ['nothing', () => (document.activeElement as HTMLElement).blur(), undefined],
  ])('ends arranging by Escape, and leaves the dashboard by a second one, with the focus on %s, and keeps arranging at one that a dialog takes', async (_what, focusOn, after) => {
    Object.assign(Element.prototype, { getAnimations: () => [], animate: () => {} })
    // An attribute with a property of its own, as every browser has it.
    if (!('inert' in HTMLElement.prototype)) Object.defineProperty(HTMLElement.prototype, 'inert', { get(this: Element) { return this.hasAttribute('inert') }, set(this: Element, is: boolean) { this.toggleAttribute('inert', is) } })
    held.fake!.world.dashboard = { panels: [{ id: 'xone', title: 'Trains', shown: true, blocks: [{ kind: 'text', text: 'Two are late.' }], count: null }] }
    const { root, mounted } = await app()
    const escape = (at: Element = document.activeElement!) => void at.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true }))
    const now = () => [root.querySelector('[data-testid=dashboard-edit]')?.textContent ?? null, (document.activeElement as HTMLElement).dataset.testid]
    root.querySelector<HTMLElement>('#open-dashboard')!.click()
    await flush()
    root.querySelector<HTMLElement>('[data-testid=dashboard-edit]')!.click()
    await flush()
    focusOn(root)
    const dialog = root.querySelector('[data-testid=app]')!.appendChild(document.createElement('dialog'))
    escape(dialog)
    await flush()
    const seen = [now()[0]]
    for (let time = 0; time < 2; time += 1) {
      escape()
      await flush()
      seen.push(...now())
    }
    const isOpen = Boolean(root.querySelector('[data-testid=dashboard-view]'))
    mounted.unmount()
    expect([seen, isOpen]).toEqual([['Done', 'Edit', after, null, 'open-dashboard'], false])
  })

  it('has the number of what waits on the control that opens the dashboard, in every view the control stands in, by the one dashboard', async () => {
    const { root, mounted } = await app()
    const { world, store } = held.fake!
    const name = () => root.querySelector('#open-dashboard')!.getAttribute('aria-label')
    const seen = [name()]
    for (const count of [3, 128, null]) {
      world.dashboard = { panels: [{ id: 'xone', title: 'Trains', shown: true, blocks: [], count }] }
      store.state.dashboardNoticed += 1
      await flush()
      seen.push(name())
    }
    mounted.unmount()
    expect(seen).toEqual(['Dashboard', 'Dashboard, 3 for you', 'Dashboard, 128 for you', 'Dashboard'])
  })
})
