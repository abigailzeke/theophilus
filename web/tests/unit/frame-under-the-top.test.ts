// The App's frame: each view's scroller passes under the top, by the top's
// height, which the frame holds in --top-height, on itself, from what a
// ResizeObserver reports of the top's border box. jsdom lays nothing out,
// so this holds the classes each scroller is given, in the conversation,
// Settings, the log, the reader and the Files view, the height the
// frame keeps, and which part of each view keeps the room of a phone's home
// indicator; the drives e2e/under-the-top.mjs, e2e/reader.mjs and
// e2e/files-view.mjs hold what a browser draws of them.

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

// Every element of the App that wears any of the classes, by its handle,
// and whether the one that does wears all three.
function wearers(root: Element) {
  const found = [...root.querySelectorAll('*')].filter((element) => UNDER_TOP.some((name) => element.classList.contains(name)))
  return { who: found.map((element) => element.getAttribute('data-testid') ?? element.localName), whole: found.every((element) => UNDER_TOP.every((name) => element.classList.contains(name))) }
}

describe('the frame', () => {
  it('passes the scroller of the conversation, of Settings, of the log, of the reader and of the Files view under the top, and no other part of the App', async () => {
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
    mounted.unmount()
    expect({ conversation, settings, log, reader, files }).toEqual({
      conversation: { who: ['conversation-view'], whole: true },
      settings: { who: ['settings-page'], whole: true },
      log: { who: ['log-screen'], whole: true },
      reader: { who: ['reader-view'], whole: true, drawn: 'The week' },
      files: { who: ['files-view'], whole: true, drawn: 'plan.md' },
    })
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
    mounted.unmount()
    expect(seen).toEqual([[], [LESS_COVERED], [LESS_COVERED], 'none', ...Array.from({ length: 4 }, () => [[AT_ITS_END], [], 'none']).flat()])
  })

  it('holds the top’s height as its border box is reported, in --top-height on the frame, as it changes', async () => {
    const { root, mounted } = await app()
    const kept = () => (root.querySelector('[data-testid=app]') as HTMLElement).style.getPropertyValue('--top-height')
    const before = kept()
    report('[data-testid=top]', 69.5)
    const first = kept()
    report('[data-testid=top]', 61)
    const second = kept()
    mounted.unmount()
    expect({ before, first, second }).toEqual({ before: '', first: '69.5px', second: '61px' })
  })
})
