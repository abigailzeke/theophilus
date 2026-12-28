// A file opened from an opened panel of the dashboard, in the App, as jsdom sees
// it, whose modal dialogs are a stand-in's (modal-dialogs.ts): Markdown in the
// reader, whose way back is a circle with no word beside its arrow, named for the
// dashboard, and back, by it and by Escape, to the panel, open again, with the
// focus on the file's row, and its reading let go of; a picture in the viewer,
// over the panel, which stays open as that closes; a row that has gone meanwhile,
// and one that opens no more, told by the focus on the panel's title, by either
// way back; a panel that has gone, or was hidden, told by the page's notice, which
// is not there while the server is not reached and goes as the user goes on; and
// the conversation, the same element all the way, and beneath no other view. jsdom
// lays nothing out, so where the page, the panel and the row stand again is held
// in a browser, by e2e/dashboard.mjs.

import { createApp, nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Result } from '../../src/lib/api'
import { WAITS } from '../../src/lib/waits'
import { desktop, media } from './media'
import { modalDialogs } from './modal-dialogs'
import { named } from './named'

const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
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
  await new Promise((resolve) => setTimeout(resolve, 2))
}

type Given = Record<string, unknown>
const file = (path: string, type: string): Given => ({ title: path.split('/').at(-1), file: path, media_type: type, bytes: 11, changed: '2026-12-23T19:31:07.123456789+00:00' })
const PLAN = file('trips/plan.md', 'text/markdown')
const MAP = file('trips/map.png', 'image/png')
const panel = (id: string, more: Given = {}): Given => ({ id, title: `The ${id}`, shown: true, tool: null, state: null, blocks: [{ kind: 'text', text: 'A line.' }, { kind: 'text', text: 'And more.' }], failure: null, ...more })
const notes = (more: Given = {}, ...items: Given[]) => panel('two', { title: 'Notes', blocks: [{ kind: 'list', items: items.length ? items : [MAP, PLAN] }], ...more })
const UNREACHABLE: Result<unknown> = { ok: false, kind: 'unreachable' }

let dialogs: ReturnType<typeof modalDialogs>
let unmount = () => {}
beforeEach(() => {
  vi.stubGlobal('fetch', async () => new Response('# The week\n'))
  dialogs = modalDialogs()
  Object.assign(Element.prototype, { scrollIntoView: vi.fn(), getAnimations: () => [], animate: vi.fn() })
  if (!('inert' in HTMLElement.prototype)) Object.defineProperty(HTMLElement.prototype, 'inert', { get(this: Element) { return this.hasAttribute('inert') }, set(this: Element, is: boolean) { this.toggleAttribute('inert', is) } })
})
afterEach(() => {
  vi.useRealTimers()
  unmount()
  unmount = () => {}
  held.fake!.store.state.phase = 'opening'
  vi.unstubAllGlobals()
  dialogs.end()
  document.body.innerHTML = ''
})

async function app(...panels: Given[]) {
  await import('../../src/app')
  const { store, world } = held.fake!
  store.state.names = named()
  store.state.earlier = null
  world.messages = { session: 's1', messages: [{ id: 'm1', sender: 'user', text: 'Write the week up.', time: '2026-12-21T09:00:00+08:00' }], first_words: false }
  Object.assign(world, { dashboard: { panels }, dashboardReads: [] })
  media(desktop)
  const { default: App } = await import('../../src/App.vue')
  const root = document.createElement('div')
  document.body.append(root)
  const mounted = createApp(App)
  mounted.mount(root)
  unmount = () => mounted.unmount()
  await flush()
  const part = <T extends HTMLElement>(selector: string) => root.querySelector<T>(selector)
  const press = async (selector: string) => {
    part(selector)!.click()
    await flush()
  }
  const inPanel = () => part('[data-testid=panel-dialog]')
  const row = (words: string) => [...(inPanel()?.querySelectorAll<HTMLElement>('li a') ?? [])].find((link) => link.textContent!.includes(words)) ?? null
  return {
    root,
    part,
    press,
    inPanel,
    row,
    // The conversation's own element, drawn or not, or null where it is not on
    // the page.
    conversation: () => part('main[data-testid=conversation-view]'),
    async openPanel(id: string) {
      await press('#open-dashboard')
      await press(`[data-panel=${id}] button`)
    },
    async pressRow(words: string) {
      // A tap gives the focus to nothing in Safari on a phone.
      ;(document.activeElement as HTMLElement | null)?.blur()
      row(words)!.click()
      await flush()
    },
    // The dashboard read again, as at a notice, and answered with these panels,
    // or not at all.
    async again(...answer: Given[] | [Result<unknown>]) {
      const [first] = answer
      if (first && 'ok' in first) world.dashboardReads.push(first as Result<unknown>)
      else world.dashboard = { panels: answer as Given[] }
      store.state.dashboardNoticed += 1
      await flush()
    },
    shown: () => ['dashboard-view', 'reader-view', 'files-view', 'settings-page', 'log-screen'].filter((name) => part(`[data-testid=${name}]`)).join(' and ') || 'conversation',
    // What the way back finds: whether the panel is open, what has the focus,
    // and what the page says of a panel.
    found() {
      const at = document.activeElement!
      const focused = at === part('[data-testid=dashboard-title]') ? 'the page’s title' : at === inPanel()?.querySelector('h2') ? 'the panel’s title' : at.querySelector('bdi')?.textContent
      return [inPanel() !== null, focused, part('[data-testid=dashboard-refused]')?.textContent?.replace(/[\u2068\u2069]/g, '').trim() ?? null]
    },
  }
}
const CIRCLE = '#back-to-conversation'
const escape = () => document.activeElement!.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true }))

describe('a file opened from an opened panel, in the App', () => {
  it('is read in the reader, whose way back is a circle named for the dashboard, and that and Escape lead to its panel, open again, with the focus on its row; and the conversation is the same element all the way', async () => {
    const { part, press, openPanel, pressRow, inPanel, shown, found, conversation } = await app(panel('one'), notes())
    const before = conversation()
    await openPanel('two')
    const seen = []
    for (const how of ['circle', 'escape']) {
      await pressRow('plan.md')
      const way = part(CIRCLE)!
      seen.push([shown(), inPanel(), way.getAttribute('aria-label'), way.title, way.textContent!.trim(), way.dataset.size, conversation() === before, before!.style.display])
      if (how === 'circle') await press(CIRCLE)
      else {
        escape()
        await flush()
      }
      seen.push([shown(), ...found()])
    }
    const there = ['reader-view', null, 'Back to the dashboard', 'Back to the dashboard', '', 'round', true, 'none']
    const back = ['dashboard-view', true, 'plan.md', null]
    expect(seen).toEqual([there, back, there, back])
    // Its panel closed, the focus is on its tile, and the conversation is where
    // it was left.
    part('[data-testid=panel-close]')!.click()
    await flush()
    expect([inPanel(), document.activeElement === part('[data-panel=two] button')]).toEqual([null, true])
    await press('[data-testid=dashboard-back]')
    expect([shown(), conversation() === before, before!.style.display, before!.isConnected]).toEqual(['conversation', true, '', true])
  })

  it('has the conversation beneath the dashboard and what is read from there alone, and Settings, the log and Files drawn as they were', async () => {
    const { press, shown, conversation } = await app(panel('one'))
    const seen = []
    for (const [there, back] of [['#open-dashboard', '[data-testid=dashboard-back]'], ['#open-settings', CIRCLE], ['#open-files', CIRCLE]]) {
      await press(there)
      seen.push([shown(), conversation() !== null])
      await press(back)
      seen.push([shown(), conversation() !== null])
    }
    const HOME = ['conversation', true]
    expect(seen).toEqual([['dashboard-view', true], HOME, ['settings-page', false], HOME, ['files-view', false], HOME])
  })

  it('is, where it is a picture, viewed over the panel, which Escape there leaves open, and which has the focus on its row again as the viewer closes', async () => {
    const { part, openPanel, pressRow, shown, found } = await app(panel('one'), notes())
    await openPanel('two')
    await pressRow('map.png')
    const viewer = part<HTMLDialogElement>('[data-testid=picture-viewer]')!
    const seen: unknown[] = [[viewer.open, viewer.querySelector('[data-testid=viewer-name]')!.textContent, viewer.querySelector('img')!.getAttribute('src'), shown(), ...found()]]
    // Escape is the viewer's own there, which the browser closes by it.
    viewer.querySelector('button')!.focus()
    escape()
    await flush()
    seen.push([viewer.open, shown(), found()[0]])
    // It leaves the focus on nothing as it closes, as one may.
    ;(document.activeElement as HTMLElement).blur()
    viewer.close()
    await flush()
    seen.push([viewer.open, shown(), ...found()])
    expect(seen).toEqual([[true, 'map.png', `/api/outputs/trips%2Fmap.png?version=11-1798054267123456789`, 'dashboard-view', true, 'map.png', null], [true, 'dashboard-view', true], [false, 'dashboard-view', true, 'map.png', null]])
  })

  it.each([
    ['has moved, as a new file came before it', [file('trips/fares.md', 'text/markdown'), PLAN, MAP], 'map.png'],
    ['has gone', [PLAN], 'the panel’s title'],
    ['opens no more', [PLAN, { title: 'map.png', file: 'trips/map.png', refused: 'gone' }], 'the panel’s title'],
  ])('has the viewer leave the focus, as the way back from the reader does, where the row of its picture %s meanwhile', async (_how, items, focused) => {
    const { part, openPanel, pressRow, again, found, shown } = await app(panel('one'), notes())
    await openPanel('two')
    await pressRow('map.png')
    const viewer = part<HTMLDialogElement>('[data-testid=picture-viewer]')!
    // The viewer has it as the panel is read again, and leaves it on nothing as
    // it closes, as a browser does whose own way back has gone.
    viewer.querySelector('button')!.focus()
    await again(panel('one'), notes({}, ...items))
    ;(document.activeElement as HTMLElement).blur()
    viewer.close()
    await flush()
    expect([viewer.open, shown(), ...found()]).toEqual([false, 'dashboard-view', true, focused, null])
  })

  it('is let go of on the way back, its reading stopped where that is still on its way', async () => {
    const signals: AbortSignal[] = []
    vi.stubGlobal('fetch', (_input: string, { signal }: RequestInit) => new Promise(() => signals.push(signal!)))
    const { press, openPanel, pressRow, found } = await app(panel('one'), notes())
    await openPanel('two')
    await pressRow('plan.md')
    const seen = [signals.map(({ aborted }) => aborted)]
    await press(CIRCLE)
    seen.push(signals.map(({ aborted }) => aborted))
    expect([seen, found()]).toEqual([[[false], [true]], [true, 'plan.md', null]])
  })

  it.each([
    ['has gone', [MAP]],
    ['opens no more', [MAP, { title: 'plan.md', file: 'trips/plan.md', refused: 'gone' }]],
  ])('has the way back lead to its panel’s title where its row %s meanwhile', async (_how, items) => {
    const { press, openPanel, pressRow, again, found } = await app(panel('one'), notes())
    await openPanel('two')
    await pressRow('plan.md')
    await again(panel('one'), notes({}, ...items))
    await press(CIRCLE)
    expect(found()).toEqual([true, 'the panel’s title', null])
  })

  it.each([
    ['has gone', () => []],
    ['was hidden', () => [notes({ shown: false, blocks: [] })]],
  ])('has the way back open no panel where its own %s meanwhile, and the page says so by its title, not while the server is not reached, and until the user goes on', async (_how, gone) => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'], shouldAdvanceTime: true, advanceTimeDelta: 1 })
    const { part, press, openPanel, pressRow, again, found } = await app(panel('one'), notes())
    await openPanel('two')
    await pressRow('plan.md')
    await again(panel('one'), ...gone())
    // Twice, a second apart, so that it is said; and once more on the way back.
    await again(UNREACHABLE)
    held.fake!.world.dashboardReads.push(UNREACHABLE, UNREACHABLE)
    await vi.advanceTimersByTimeAsync(WAITS[0])
    await press(CIRCLE)
    const seen: unknown[][] = [[...found(), part('[data-testid=dashboard-notice]')?.textContent?.includes('The server is not responding.')]]
    await again(panel('one'), ...gone())
    seen.push([...found(), part('[data-testid=dashboard-notice]')])
    await press('[data-panel=one] button')
    seen.push([...found(), part('[data-testid=dashboard-notice]')])
    const said = 'Notes is no longer on the dashboard.'
    expect(seen).toEqual([[false, 'the page’s title', null, true], [false, 'the page’s title', said, null], [true, 'the panel’s title', null, null]])
  })
})
