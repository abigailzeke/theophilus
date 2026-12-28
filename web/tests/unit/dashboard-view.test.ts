// The dashboard's view (DashboardView.vue), as jsdom sees it, over the App's
// one dashboard and the fake API: its row in the place that the frame gives
// it, and the way back that says; that it has the dashboard read as it opens,
// and once more as a share's window starts again; each of the states given
// through to its page, and Retry held until the answer; that nothing on it can
// be pressed but a tile, a question, Retry, the way back and Edit; and arranging,
// from Edit to Done, with each change asked of the server once. How it stands
// in the App is held by frame-under-the-top.test.ts, what the App does with a
// question that was pressed, by answering.test.ts, and how it looks, by
// e2e/dashboard.mjs. Then a panel opened from its tile, whose modal dialog is a
// stand-in's (modal-dialogs.ts): what is read while it is open; asked for
// again; where the focus is once it has closed; and one that goes meanwhile.
// A file, pressed in its panel: what is said with it, and the way back to it. And
// a question, pressed on its tile and in its panel: what is quoted, and what is
// marked.

import { h, nextTick, ref } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Result } from '../../src/lib/api'
import type { AttachedFile } from '../../src/lib/files'
import type { PanelStanding } from '../../src/lib/panel-standing'
import { WAITS } from '../../src/lib/waits'
import { layOut } from './dashboard-stand'
import { settle } from './fake'
import { mount, pastTheMountingMillisecond } from './kit-mount'
import { desktop, media } from './media'
import { modalDialogs } from './modal-dialogs'

const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  held.fake = fake()
  return { store: held.fake.store, api: held.fake.api }
})
const { dashboard } = await import('../../src/dashboard')
const { default: DashboardView } = await import('../../src/components/DashboardView.vue')

type Given = Record<string, unknown>
const panel = (id: string, more: Given = {}) => ({ id, title: `The ${id}`, shown: true, tool: null, state: null, size: 'small', blocks: [{ kind: 'text', text: `What ${id} holds.` }, { kind: 'text', text: 'And more.' }], failure: null, ...more })
const question = (number: number, words: string, more: Given = {}) => ({ number, revision: 1, asks: 'answer', question: words, ...more })
const asking = (...items: Given[]) => ({ size: 'wide', rows: 3, count: items.length, blocks: [{ kind: 'questions', items }] })
const QUESTIONS = { ...asking(question(1, 'Which night?'), question(2, 'Which train?')), rows: 1 }
const LISTED = [['trips/map.png', 'image/png'], ['trips/day-2.md', 'text/markdown']].map(([path, type]) => ({ title: path.split('/')[1], file: path, media_type: type, bytes: 2048, changed: '2026-12-23T19:31:07.123456789+00:00' }))
const FILES = { kind: 'list', items: [...LISTED, { title: 'boat.zip', file: 'boat.zip', refused: 'unsupported_type' }] }
const UNREACHABLE: Result<unknown> = { ok: false, kind: 'unreachable' }
const refused = (error: string): Result<unknown> => ({ ok: false, kind: 'refused', status: 500, error, message: '' })

// The App ready, its server with the panels given.
async function ready(...panels: Given[]) {
  const { world, store } = held.fake!
  Object.assign(world, { dashboard: { panels }, dashboardReads: [], dashboardRead: 0 })
  store.state.phase = 'ready'
  await settle()
}
// An answer to the next read, when the test says.
function later() {
  let give: (answer: Result<unknown>) => void = () => {}
  held.fake!.world.dashboardReads.push(new Promise((resolve) => (give = resolve)))
  return async (answer: Result<unknown>) => {
    give(answer)
    await settle()
  }
}
// A clock that goes on by itself, and that a test can have pass the second in
// which nothing is said of a read that failed, and then one more that fails so.
const heldClock = () => void vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'], shouldAdvanceTime: true, advanceTimeDelta: 1 })
async function failsAgain(answer: Result<unknown>) {
  held.fake!.world.dashboardReads.push(answer)
  await vi.advanceTimersByTimeAsync(WAITS[0])
  await settle()
}
const answerNow = (): Result<unknown> => ({ ok: true, data: structuredClone(held.fake!.world.dashboard) })

let made: Awaited<ReturnType<typeof mount>> | null = null
async function opened() {
  const said: unknown[] = []
  const isShown = ref(true)
  const it = ref<InstanceType<typeof DashboardView> | null>(null)
  made = await mount(() => [h('div', { id: 'views-row' }), ...(isShown.value ? [h(DashboardView, { ref: it, agent: 'Rowan', top: '#views-row', onBack: () => said.push('back'), onView: ({ id }: AttachedFile) => said.push(`view ${id}`), onRead: ({ id }: AttachedFile, stood: PanelStanding) => said.push(`read ${id}`, stood), onReply: ({ panel, number }: { panel: string; number: number }) => said.push(`reply to ${number} of ${panel}`) })] : [])])
  await settle()
  const { root } = made
  const part = (name: string) => root.querySelector<HTMLElement>(`[data-testid=${name}]`)
  return {
    root,
    said,
    part,
    it: () => it.value!,
    words: (name: string) => part(name)?.textContent?.replace(/[\u2068\u2069]/g, '').trim() ?? null,
    tiles: () => [...root.querySelectorAll<HTMLElement>('[data-testid=dashboard-tile]')].map((tile) => tile.dataset.panel),
    press: async (element: Element | null) => {
      ;(element as HTMLElement).click()
      await nextTick()
      await nextTick()
    },
    close: async () => {
      isShown.value = false
      await settle()
    },
  }
}
let dialogs: ReturnType<typeof modalDialogs>
beforeEach(() => {
  dialogs = modalDialogs()
  Object.assign(Element.prototype, { scrollIntoView: vi.fn(), getAnimations: () => [], animate: vi.fn() })
  // An attribute with a property of its own, as every browser has it, by which
  // one that is false is not there.
  if (!('inert' in HTMLElement.prototype)) Object.defineProperty(HTMLElement.prototype, 'inert', { get(this: Element) { return this.hasAttribute('inert') }, set(this: Element, is: boolean) { this.toggleAttribute('inert', is) } })
})
afterEach(async () => {
  vi.useRealTimers()
  made?.unmount()
  made = null
  held.fake!.store.state.phase = 'opening'
  for (const thing of [...held.fake!.store.quoted.state.things]) held.fake!.store.quoted.remove(thing)
  await settle()
  dialogs.end()
})

describe('the dashboard’s view', () => {
  it('has its row in the place it is given in the top, opens with the focus on its title there, and says the way back', async () => {
    await ready(panel('one'))
    const view = await opened()
    const row = view.root.querySelector('#views-row')!
    expect([row.contains(view.part('dashboard-top')), view.part('dashboard-view')!.contains(view.part('dashboard-title')), document.activeElement === view.part('dashboard-title')]).toEqual([true, false, true])
    await view.press(view.part('dashboard-back'))
    expect(view.said).toEqual(['back'])
    // And it leaves nothing there as it goes.
    await view.close()
    expect(row.childElementCount).toBe(0)
  })

  it('has the title give way once the page is scrolled, and not at its beginning', async () => {
    await ready(panel('one'))
    const view = await opened()
    const seen = []
    for (const top of [0, 8, 9, 400, 0]) {
      const scroller = view.part('dashboard-view')!
      scroller.scrollTop = top
      scroller.dispatchEvent(new Event('scroll'))
      await nextTick()
      seen.push(view.part('dashboard-title')!.classList.contains('opacity-0'))
    }
    expect(seen).toEqual([false, false, true, true, false])
  })

  it('has the dashboard read afresh as it opens, with what is held drawn meanwhile, and reads nothing by itself or once it is closed', async () => {
    await ready(panel('one'))
    const { world, store } = held.fake!
    const before = world.dashboardRead
    world.dashboard = { panels: [panel('one'), panel('two')] }
    const give = later()
    const view = await opened()
    const seen = [[view.tiles(), world.dashboardRead - before]]
    await give(answerNow())
    seen.push([view.tiles(), world.dashboardRead - before])
    await view.close()
    // It is held still, by whom it was held before.
    expect([seen, world.dashboardRead - before, dashboard.state.panels.length]).toEqual([[[['one'], 1], [['one', 'two'], 1]], 1, 2])
    store.state.dashboardNoticed += 1
    await settle()
    expect(world.dashboardRead - before).toBe(2)
  })

  it('has it read once more as a share’s window starts again, by the App’s clock, and not again and again where that read fails', async () => {
    vi.useFakeTimers({ toFake: ['Date', 'setInterval', 'clearInterval'], now: new Date('2027-04-15T08:16:00Z') })
    const week = (resets: string) => panel('one', { blocks: [{ kind: 'meter', label: 'Week', share: 0.9, resets_at: resets }] })
    await ready(week('2027-04-15T08:17:10Z'))
    const { world } = held.fake!
    await opened()
    const seen = [world.dashboardRead]
    const turn = async () => {
      vi.advanceTimersByTime(30_000)
      await settle()
      seen.push(world.dashboardRead)
    }
    await turn()
    await turn()
    world.dashboardReads.push(UNREACHABLE)
    for (let time = 0; time < 3; time += 1) await turn()
    // Once it is read again, a later window of its own is waited for.
    world.dashboard = { panels: [week('2027-04-15T08:21:00Z')] }
    dashboard.refresh()
    await settle()
    for (let time = 0; time < 5; time += 1) await turn()
    const [first, ...rest] = seen
    expect(rest.map((count) => count - first)).toEqual([0, 0, 1, 1, 1, 2, 2, 2, 2, 3])
  })
})

describe('what its page is given', () => {
  it('is each state of the dashboard: read for the first time; not loaded, and why, with Retry; and its panels, or that none is shown', async () => {
    heldClock()
    held.fake!.world.dashboardReads = []
    const give = later()
    held.fake!.store.state.phase = 'ready'
    await settle()
    held.fake!.world.dashboard = { panels: [panel('one')] }
    const next = later()
    const view = await opened()
    const seen: unknown[] = [Boolean(view.part('dashboard-loading'))]
    // The read that was out, and the one that its opening asked for.
    await give(UNREACHABLE)
    await next(UNREACHABLE)
    await failsAgain(UNREACHABLE)
    seen.push(view.words('dashboard-failed'))
    const again = later()
    await view.press(view.part('dashboard-failed')!.querySelector('button'))
    seen.push(Boolean(view.part('dashboard-loading')))
    await again(refused('settings_unreadable'))
    await failsAgain(refused('settings_unreadable'))
    seen.push(view.words('dashboard-failed'))
    await view.press(view.part('dashboard-failed')!.querySelector('button'))
    await settle()
    seen.push(view.tiles())
    held.fake!.world.dashboard = { panels: [panel('one', { shown: false, blocks: [] })] }
    dashboard.refresh()
    await settle()
    seen.push(view.words('dashboard-empty'))
    expect(seen).toEqual([true, 'Could not load the dashboard. The server is not responding.Retry', true, 'Could not load the dashboard. The settings file cannot be read.Retry', ['one'], 'No panels are shown.'])
  })

  it('is that the server is not reached, over its panels, and Retry held from the press until the answer', async () => {
    heldClock()
    await ready(panel('one'), panel('two'))
    held.fake!.world.dashboardReads.push(UNREACHABLE)
    const view = await opened()
    await failsAgain(UNREACHABLE)
    const retry = () => view.part('dashboard-notice')!.querySelector('button')!
    const notice = () => [view.part('dashboard-notice')?.querySelector('[role=alert]')?.textContent?.startsWith('The server is not responding. As of today at ') ?? null, view.part('dashboard-notice') && retry().getAttribute('aria-disabled')]
    const seen = [notice()]
    const { world } = held.fake!
    for (const answer of [UNREACHABLE, answerNow()]) {
      const [give, before] = [later(), world.dashboardRead]
      await view.press(retry())
      seen.push(notice())
      await view.press(retry())
      expect(world.dashboardRead - before).toBe(1)
      await give(answer)
      if (answer === UNREACHABLE) await failsAgain(answer)
      seen.push(notice())
    }
    expect([seen, view.tiles()]).toEqual([[[true, null], [true, 'true'], [true, null], [true, 'true'], [null, null]], ['one', 'two']])
  })

  it('offers nothing to press but a tile, a question, Retry, the way back and Edit: no control that would do nothing', async () => {
    await ready(panel('one', { failure: 'failed', blocks: [] }), panel('two', { failure: 'failed', blocks: [] }), panel('asked', QUESTIONS), panel('away', { shown: false, blocks: [] }))
    const view = await opened()
    const controls = [...view.root.querySelectorAll<HTMLElement>('button, a, input, select, textarea')]
    expect(controls.map((control) => control.dataset.testid ?? control.dataset.slot ?? control.getAttribute('aria-label')?.replace(/[\u2068\u2069]/g, '')).toSorted()).toEqual(['Reply: Which night?', 'block-more', 'button', 'dashboard-back', 'dashboard-edit', 'tile-title', 'tile-title', 'tile-title'])
  })
})

describe('arranging', () => {
  type View = Awaited<ReturnType<typeof opened>>
  beforeEach(() => layOut())
  afterEach(() => void vi.restoreAllMocks())
  // Edit or Done pressed, once its first moments are over.
  const turn = async (view: View) => {
    const press = new MouseEvent('click', { bubbles: true, cancelable: true })
    Object.defineProperty(press, 'timeStamp', { value: performance.now() + 1000 })
    view.part('dashboard-edit')!.dispatchEvent(press)
    await nextTick()
    await nextTick()
  }
  const control = (view: View) => view.words('dashboard-edit')
  const pick = async (view: View, id: string) => view.press([...view.root.querySelectorAll<HTMLElement>('[data-testid=tile-pick]')].find((each) => each.closest<HTMLElement>('[data-panel]')!.dataset.panel === id)!)
  const isSaving = (view: View) => view.part('dashboard-edit')!.querySelector('[data-slot=spinner]') !== null
  const PANELS = [panel('one', { size: 'small' }), panel('two', QUESTIONS), panel('three'), panel('away', { shown: false, blocks: [] })]

  it('begins by Edit, while a press on a tile or on a question of it picks the tile, and opens and quotes nothing, with no way back; and ends by Done', async () => {
    await ready(...PANELS)
    const view = await opened()
    const seen = [[control(view), Boolean(view.part('dashboard-back')), Boolean(view.part('arrange-hint'))]]
    await turn(view)
    seen.push([control(view), Boolean(view.part('dashboard-back')), Boolean(view.part('arrange-hint'))])
    const answers = [...view.root.querySelectorAll<HTMLElement>('[data-testid=dashboard-tile] :is(button, a)')].filter((each) => !each.closest('[inert]')).map((each) => each.dataset.testid)
    await pick(view, 'two')
    const picked = view.part('arrange-bar')!.querySelector('bdi')!.textContent
    await turn(view)
    seen.push([control(view), Boolean(view.part('dashboard-back')), Boolean(view.part('arrange-bar'))])
    expect([seen, answers, picked, view.said, view.part('panel-dialog')]).toEqual([[['Edit', true, false], ['Done', false, true], ['Edit', true, false]], Array(3).fill('tile-pick'), 'The two', [], null])
  })

  it('asks the server once for an order, a size, a hide and a show, each in its turn, with what was asked for there at once and still as each is answered; and Done has a spinner until the last answer', async () => {
    // Each small, so that they are drawn in their order.
    const SMALL = PANELS.map((each) => ({ ...each, size: 'small' }))
    await ready(...SMALL)
    const { world } = held.fake!
    const gives: ((answer: Result<unknown>) => void)[] = []
    Object.assign(world, { chosen: [], arranged: [], dashboardWrites: Array.from({ length: 4 }, () => new Promise<Result<unknown>>((resolve) => gives.push(resolve))) })
    const view = await opened()
    await turn(view)
    await pick(view, 'one')
    const now = () => [view.tiles().join(' '), dashboard.state.panels.find(({ id }) => id === 'one')!.size, isSaving(view)]
    const [seen, asked] = [[now()], [] as string[][]]
    for (const press of ['arrange-later', 'arrange-tall', 'arrange-hide']) {
      await view.press(view.part(press))
      seen.push(now())
    }
    await view.press(view.part('not-shown')!.querySelector('[data-panel=away]'))
    const last = now()
    const [ONE, TWO, THREE, AWAY] = SMALL
    const [SIZED, HIDDEN] = [{ ...ONE!, size: 'tall' }, { ...ONE!, size: 'tall', shown: false, blocks: [] }]
    const answers = [[TWO, ONE, THREE, AWAY], [TWO, SIZED, THREE, AWAY], [TWO, HIDDEN, THREE, AWAY], [TWO, HIDDEN, THREE, panel('away')]]
    for (const [at, panels] of answers.entries()) {
      await settle()
      asked.push([...world.arranged.map((order) => order.join(' ')), ...world.chosen.map(({ id, ...sets }) => `${id} ${Object.values(sets)[0]}`)])
      expect(now()).toEqual(last)
      // Any reading made meanwhile has what the server had by then.
      world.dashboard = { panels: panels as Given[] }
      gives[at]!(answerNow())
    }
    await settle()
    expect(seen).toEqual([['one two three', 'small', false], ['two one three', 'small', true], ['two one three', 'tall', true], ['two three', 'tall', true]])
    expect([last, now()]).toEqual([['two three away', 'tall', true], ['two three away', 'tall', false]])
    const ALL = ['two one three away', 'one tall', 'one false', 'away true']
    expect(asked).toEqual([1, 2, 3, 4].map((count) => ALL.slice(0, count)))
  })

  it('has a change that the server refuses gone, with why over the bar, and asked for again by its Retry', async () => {
    await ready(...PANELS)
    const { world } = held.fake!
    Object.assign(world, { chosen: [], dashboardWrites: [refused('failed')] })
    const view = await opened()
    await turn(view)
    await pick(view, 'one')
    await view.press(view.part('arrange-wide'))
    await settle()
    const sizeNow = () => [view.part('arrange-bar')!.querySelector('[aria-pressed=true]')!.getAttribute('aria-label'), view.part('dashboard-refused')?.querySelector('[role=alert]')?.textContent ?? null]
    const gone = sizeNow()
    await pastTheMountingMillisecond()
    await view.press(view.part('dashboard-refused')!.querySelector('button'))
    await settle()
    expect([gone, sizeNow(), world.chosen]).toEqual([['Small', 'Could not save the change.'], ['Wide', null], Array(2).fill({ id: 'one', size: 'wide' })])
  })

  it('is offered by no control before there is a dashboard, nor where that could not be loaded, and is as soon as it is', async () => {
    heldClock()
    held.fake!.world.dashboardReads = []
    const give = later()
    held.fake!.store.state.phase = 'ready'
    await settle()
    held.fake!.world.dashboard = { panels: PANELS }
    const next = later()
    const view = await opened()
    const seen = [[Boolean(view.part('dashboard-loading')), control(view)]]
    await give(UNREACHABLE)
    await next(UNREACHABLE)
    await failsAgain(UNREACHABLE)
    seen.push([Boolean(view.part('dashboard-failed')), control(view)])
    await view.press(view.part('dashboard-failed')!.querySelector('button'))
    await settle()
    seen.push([view.tiles().length === 3, control(view)])
    expect(seen).toEqual([[true, null], [true, null], [true, 'Edit']])
  })

  it('is over once the view is left, which opens again to be read, with what was asked for', async () => {
    await ready(...PANELS)
    held.fake!.world.dashboardWrites = []
    const first = await opened()
    await turn(first)
    await pick(first, 'one')
    await first.press(first.part('arrange-later'))
    await first.close()
    made!.unmount()
    const view = await opened()
    expect([control(view), view.part('arrange-bar'), view.tiles(), view.part('dashboard-back') !== null]).toEqual(['Edit', null, ['two', 'one', 'three'], true])
  })
})

describe('a panel opened', () => {
  const TOOL = { tool: 'connection:trains', kind: 'connection' }
  const line = (text: string) => [{ kind: 'text', text }, { kind: 'text', text: 'And more.' }]
  type View = Awaited<ReturnType<typeof opened>>
  const tile = (view: View, id: string) => [...view.root.querySelectorAll<HTMLElement>('[data-testid=dashboard-tile]')].find((each) => each.dataset.panel === id)?.querySelector('button') ?? null
  const close = async (view: View) => {
    await pastTheMountingMillisecond()
    view.part('panel-close')!.click()
    await settle()
  }
  const focus = () => (document.activeElement as HTMLElement | null)?.dataset.testid ?? document.activeElement?.localName ?? null
  // The dashboard read again, as at a notice.
  const again = async (...panels: Given[]) => {
    held.fake!.world.dashboard = { panels }
    held.fake!.store.state.dashboardNoticed += 1
    await settle()
  }
  const panels = () => [panel('one'), panel('two', { ...TOOL, state: 'connected' }), panel('three', QUESTIONS)]

  it('is that of the tile that was pressed, drawn as it is held, so that what is read while it is open is there at once, and is on the page until it has closed', async () => {
    await ready(...panels())
    const view = await opened()
    const seen = []
    for (const id of ['one', 'two', 'three']) {
      await view.press(tile(view, id))
      seen.push(view.words('panel-dialog')!.startsWith(`The ${id}`))
      await close(view)
      seen.push(view.part('panel-dialog'))
    }
    await view.press(tile(view, 'one'))
    await again(panel('one', { blocks: line('Newer.') }))
    seen.push(view.words('panel-dialog')!.includes('Newer.'), dialogs.opened - dialogs.closed)
    // While it closes, before it has said so.
    await pastTheMountingMillisecond()
    view.part('panel-close')!.click()
    seen.push(Boolean(view.part('panel-dialog')))
    await settle()
    expect([...seen, view.part('panel-dialog')]).toEqual([true, null, true, null, true, null, true, 1, true, null])
  })

  it('offers a reply to each question of it and each file of it that opens, and nothing else to press but what closes it, and what asks for it again where it could not be read', async () => {
    await ready(panel('three', { ...QUESTIONS, blocks: [...QUESTIONS.blocks, FILES] }))
    const view = await opened()
    await view.press(tile(view, 'three'))
    const controls = () => [...view.part('panel-dialog')!.querySelectorAll('button, a')].map((control) => (control as HTMLElement).dataset.testid ?? control.getAttribute('aria-label')?.replace(/[\u2068\u2069]/g, '') ?? control.querySelector('bdi')!.textContent)
    const seen = [controls()]
    await again(panel('three', { ...QUESTIONS, blocks: [], failure: 'queue_unread' }))
    seen.push(controls())
    const held = ['Reply: Which night?', 'Reply: Which train?', 'map.png', 'day-2.md']
    expect(seen).toEqual([[...held, 'panel-close'], ['panel-refresh', ...held, 'panel-close']])
  })

  it('is asked for again by its ID, held until the answer, with nothing said of the page', async () => {
    await ready(...panels())
    const view = await opened()
    await view.press(tile(view, 'one'))
    await again(panel('one', { blocks: [], failure: 'failed' }), panel('two'))
    const give = later()
    await pastTheMountingMillisecond()
    await view.press(view.part('panel-refresh'))
    const during = [view.part('panel-refresh')!.getAttribute('aria-disabled'), dashboard.state.refreshing, dashboard.state.panels.map(({ refreshing }) => refreshing)]
    held.fake!.world.dashboard = { panels: [panel('one', { blocks: line('Newer.') })] }
    await give(answerNow())
    expect([during, view.part('panel-refresh'), view.words('panel-dialog')!.includes('Newer.')]).toEqual([['true', false, [true, false]], null, true])
  })

  it('gives the focus, once it has closed, to the tile it was opened from, though the browser gives it to nothing', async () => {
    await ready(...panels())
    const view = await opened()
    // A tap focuses nothing in Safari on a phone.
    ;(document.activeElement as HTMLElement).blur()
    await view.press(tile(view, 'two'))
    await close(view)
    expect(document.activeElement).toBe(tile(view, 'two'))
  })

  it.each([
    ['from the dashboard', () => [panel('one')]],
    ['from what is shown of it', () => [panel('one'), panel('two', { ...TOOL, state: 'connected', shown: false, blocks: [] })]],
  ])('that goes %s while it is open stays as it was last shown, with its age, says by its title that it has gone, and cannot be asked for again; it is itself again once it is back, and closed, the focus is on the page’s title', async (_how, gone) => {
    const tool = (more: Given = {}) => panel('two', { ...TOOL, state: 'connected', title: 'Notes', blocks: line('What it held last.'), ...more })
    await ready(panel('one'), tool())
    const view = await opened()
    await view.press(tile(view, 'two'))
    const seen = () => [view.words('panel-why'), view.words('panel-dialog')!.includes('What it held last.'), Boolean(view.part('panel-refresh'))]
    const all = [seen()]
    await again(...gone())
    all.push(seen())
    // A later read without it changes nothing of that.
    await again(...gone())
    all.push(seen())
    await again(panel('one'), tool())
    all.push(seen())
    await again(...gone())
    const why = view.words('panel-why')
    await close(view)
    expect(all.map(([why, ...rest]) => [(why as string | null)?.replace(/ As of .*$/, '') ?? null, ...rest])).toEqual([[null, true, false], ['Notes is no longer on the dashboard.', true, false], ['Notes is no longer on the dashboard.', true, false], [null, true, false]])
    expect([/ As of today at \d\d:\d\d$/.test(why!), view.part('panel-dialog'), focus()]).toEqual([true, null, 'dashboard-title'])
  })

  it.each(['connected', 'needs sign-in', 'failed', 'pending', 'disabled', 'not seen'])('that has gone says so of a tool that was %s, which is not itself why', async (state) => {
    await ready(panel('two', { ...TOOL, state, blocks: [], ...(state === 'failed' && { failure: 'failed' }) }))
    const view = await opened()
    await view.press(tile(view, 'two'))
    await again()
    expect([view.words('panel-why')!.startsWith('The two is no longer on the dashboard.'), view.part('panel-refresh')]).toEqual([true, null])
  })

  it('has the focus on its title where the control that asks for it again had it as the panel went', async () => {
    await ready(panel('two', { ...TOOL, state: 'connected', blocks: [], failure: 'failed' }))
    const view = await opened()
    await view.press(tile(view, 'two'))
    view.part('panel-refresh')!.focus()
    const before = focus()
    await again()
    expect([before, view.part('panel-dialog')!.querySelector('h2') === document.activeElement]).toEqual(['panel-refresh', true])
  })
})

describe('a file in an opened panel', () => {
  type View = Awaited<ReturnType<typeof opened>>
  const tile = (view: View, id: string) => [...view.root.querySelectorAll<HTMLElement>('[data-testid=dashboard-tile]')].find((each) => each.dataset.panel === id)!.querySelector('button')
  const row = (view: View, words: string) => [...view.part('panel-dialog')!.querySelectorAll<HTMLElement>('li a')].find((link) => link.textContent!.includes(words))!
  const again = async (...panels: Given[]) => {
    held.fake!.world.dashboard = { panels }
    held.fake!.store.state.dashboardNoticed += 1
    await settle()
  }
  const listing = (more: Given = {}) => panel('two', { title: 'Notes', blocks: [FILES], ...more })
  const close = async (view: View) => {
    await pastTheMountingMillisecond()
    view.part('panel-close')!.click()
    await settle()
  }
  beforeEach(() => void media(desktop))

  it('that is pressed is said, a picture to be viewed, and Markdown to be read with where it stood: its panel, its path, and how far the page and the panel were scrolled; and the panel stays open', async () => {
    await ready(panel('one'), listing())
    const view = await opened()
    view.part('dashboard-view')!.scrollTop = 420
    await view.press(tile(view, 'two'))
    view.part('panel-body')!.scrollTop = 70
    await pastTheMountingMillisecond()
    await view.press(row(view, 'map.png'))
    await view.press(row(view, 'day-2.md'))
    expect([view.said, view.part('panel-dialog') !== null]).toEqual([['view trips/map.png', 'read trips/day-2.md', { panel: 'two', file: 'trips/day-2.md', page: 420, scrolled: 70 }], true])
  })

  const STOOD: PanelStanding = { panel: 'two', file: 'trips/day-2.md', page: 420, scrolled: 70 }
  // What the way back finds: whether the panel is open, how far each is
  // scrolled, what has the focus, and what the page says.
  const found = (view: View) => {
    const at = document.activeElement as HTMLElement
    const focused = at === view.part('dashboard-title') ? 'the page’s title' : at === view.part('panel-dialog')?.querySelector('h2') ? 'the panel’s title' : at.querySelector('bdi')?.textContent
    return [view.part('panel-dialog') !== null, view.part('dashboard-view')!.scrollTop, view.part('panel-body')?.scrollTop ?? null, focused, view.words('dashboard-refused')]
  }

  it('is where the way back leads: its panel open again, the page and the panel scrolled as they were, with the focus on its row, and, once that is closed, on its tile', async () => {
    await ready(panel('one'), listing())
    const view = await opened()
    view.it().backToPanel(STOOD)
    await settle()
    const back = found(view)
    await close(view)
    expect([back, view.part('panel-dialog'), document.activeElement === tile(view, 'two')]).toEqual([[true, 420, 70, 'day-2.md', null], null, true])
  })

  it.each([
    ['is there no more', [LISTED[0]]],
    ['opens no more', [LISTED[0], { title: 'day-2.md', file: 'trips/day-2.md', refused: 'gone' }]],
  ])('that %s has the way back lead to its panel’s title, as it is then or a moment later', async (_how, items) => {
    const without = listing({ blocks: [{ kind: 'list', items }] })
    await ready(panel('one'), without)
    let view = await opened()
    view.it().backToPanel(STOOD)
    await settle()
    const seen = [found(view)]
    made!.unmount()
    // It is there as the view comes, and gone by the view's own fresh read.
    await again(panel('one'), listing())
    const give = later()
    view = await opened()
    view.it().backToPanel(STOOD)
    await settle()
    seen.push(found(view))
    held.fake!.world.dashboard = { panels: [panel('one'), without] }
    await give(answerNow())
    seen.push(found(view))
    expect(seen).toEqual([[true, 420, 70, 'the panel’s title', null], [true, 420, 70, 'day-2.md', null], [true, 420, 70, 'the panel’s title', null]])
  })

  it.each([
    ['has gone', () => [panel('one')]],
    ['was hidden', () => [panel('one'), listing({ shown: false, blocks: [] })]],
  ])('whose panel %s has the way back open none, with the focus on the page’s title, and the page says so by its title until the user goes on, and not while the server is not reached', async (_how, gone) => {
    heldClock()
    await ready(panel('one'), listing())
    await again(...gone())
    held.fake!.world.dashboardReads.push(UNREACHABLE)
    const view = await opened()
    await failsAgain(UNREACHABLE)
    view.it().backToPanel(STOOD)
    await settle()
    const seen = [found(view)]
    expect(view.words('dashboard-notice')).toContain('The server is not responding.')
    await again(...gone())
    seen.push(found(view))
    expect([view.part('dashboard-notice'), view.part('dashboard-refused')!.querySelector('button')]).toEqual([null, null])
    await view.press(tile(view, 'one'))
    seen.push(found(view))
    const said = 'Notes is no longer on the dashboard.'
    expect(seen).toEqual([[false, 420, null, 'the page’s title', null], [false, 420, null, 'the page’s title', said], [true, 420, 0, 'the panel’s title', null]])
  })

  it('whose panel has gone, and is shown again after the way back, has that open by no hand but the user’s', async () => {
    await ready(panel('one'))
    const view = await opened()
    view.it().backToPanel(STOOD)
    await settle()
    await again(panel('one'), listing())
    expect([view.tiles(), found(view)]).toEqual([['one', 'two'], [false, 420, null, 'the page’s title', null]])
  })
})

// From where a question is pressed: its tile, or its panel opened.
describe.each([['on its tile', false], ['in its panel', true]])('a question %s', (_where, inPanel) => {
  const { store } = held.fake!
  type View = Awaited<ReturnType<typeof opened>>
  const at = (view: View, id: string) => (inPanel ? view.part('panel-dialog') : [...view.root.querySelectorAll<HTMLElement>('[data-testid=dashboard-tile]')].find((each) => each.dataset.panel === id))!
  const rows = (view: View, id: string) => [...at(view, id).querySelectorAll<HTMLElement>('[data-slot=block-question]')]
  const row = (view: View, id: string, words: string) => rows(view, id).find((each) => each.textContent!.includes(words))!
  const states = (view: View, id: string) => rows(view, id).map((each) => [each.querySelector('bdi')!.textContent, each.dataset.state, each.querySelector('[data-slot=block-stands]')?.textContent?.trim() ?? null])
  const show = async (view: View, id: string) => {
    if (inPanel) await view.press([...view.root.querySelectorAll<HTMLElement>('[data-testid=dashboard-tile]')].find((each) => each.dataset.panel === id)!.querySelector('button'))
    await pastTheMountingMillisecond()
  }
  const again = async (...panels: Given[]) => {
    held.fake!.world.dashboard = { panels }
    store.state.dashboardNoticed += 1
    await settle()
  }

  it('that is pressed is quoted as its panel shows it, said by its panel and its number, and marked', async () => {
    await ready(panel('one', asking(question(1, 'Another?'))), panel('two', asking(question(1, 'Which night?', { revision: 4, suggestion: 'Tuesday' }), question(2, 'Which train?'))))
    const view = await opened()
    await show(view, 'two')
    await view.press(row(view, 'two', 'Which night?').querySelector('button'))
    expect(view.said).toEqual(['reply to 1 of two'])
    expect(store.quoted.state.things).toEqual([{ panel: 'two', number: 1, revision: 4, words: 'Which night?', file: null, asks: { suggestion: 'Tuesday' }, answer: '', accepted: null }])
    expect(states(view, 'two')).toEqual([['Which night?', 'quoted', 'In your message'], ['Which train?', 'asked', null]])
  })

  it('is marked by its panel, and not where another panel has its number', async () => {
    await ready(panel('one', asking(question(1, 'Another?'))), panel('two', asking(question(1, 'Which night?'))))
    store.quoted.quote({ panel: 'one', number: 1, revision: 1, words: 'Another?', file: null, asks: { suggestion: null }, answer: '', accepted: null })
    const view = await opened()
    await show(view, 'two')
    expect(states(view, 'two')).toEqual([['Which night?', 'asked', null]])
  })

  it('that is marked quotes nothing anew at a press, and says so all the same', async () => {
    await ready(panel('two', asking(question(1, 'Which night?', { suggestion: 'Tuesday' }))))
    const view = await opened()
    await show(view, 'two')
    await view.press(row(view, 'two', 'Which night?').querySelector('button'))
    store.quoted.answer({ panel: 'two', number: 1 }, 'Friday')
    await view.press(row(view, 'two', 'Which night?').querySelector('button'))
    expect([view.said, store.quoted.state.things.map(({ answer }) => answer)]).toEqual([['reply to 1 of two', 'reply to 1 of two'], ['Friday']])
  })

  it('that has changed since it was quoted is marked no more, and a press puts the new one in its place, with the answer kept', async () => {
    await ready(panel('two', asking(question(1, 'Which night?'), question(2, 'Which train?'))))
    const view = await opened()
    await show(view, 'two')
    for (const words of ['Which night?', 'Which train?']) await view.press(row(view, 'two', words).querySelector('button'))
    store.quoted.answer({ panel: 'two', number: 1 }, 'Friday')
    await again(panel('two', asking(question(1, 'Which evening?', { revision: 2 }), question(2, 'Which train?'))))
    const before = states(view, 'two')
    // What stands in the message never changes by itself.
    const held = store.quoted.state.things.map(({ words, revision, answer }) => [words, revision, answer])
    await view.press(row(view, 'two', 'Which evening?').querySelector('button'))
    expect([before, held]).toEqual([[['Which evening?', 'asked', null], ['Which train?', 'quoted', 'In your message']], [['Which night?', 1, 'Friday'], ['Which train?', 1, '']]])
    expect(store.quoted.state.things.map(({ words, revision, answer }) => [words, revision, answer])).toEqual([['Which evening?', 2, 'Friday'], ['Which train?', 1, '']])
    expect(states(view, 'two').map(([, state]) => state)).toEqual(['quoted', 'quoted'])
  })

  it('past the tenth is not quoted, and says so all the same', async () => {
    await ready(panel('two', asking(question(1, 'Which night?'))))
    for (let number = 1; number <= 10; number += 1) store.quoted.quote({ panel: 'one', number, revision: 1, words: `Question ${number}?`, file: null, asks: { suggestion: null }, answer: '', accepted: null })
    const view = await opened()
    await show(view, 'two')
    await view.press(row(view, 'two', 'Which night?').querySelector('button'))
    expect([view.said, store.quoted.state.things.length, store.quoted.state.sentences, states(view, 'two')]).toEqual([['reply to 1 of two'], 10, ['A message can quote at most 10 items.'], [['Which night?', 'asked', null]]])
  })

  it('that is answered has no control; one that had the focus as it was answered gives it to its panel’s title, or to its tile', async () => {
    await ready(panel('two', asking(question(1, 'Which night?'), question(2, 'Which train?'))))
    const view = await opened()
    await show(view, 'two')
    row(view, 'two', 'Which night?').querySelector('button')!.focus()
    await again(panel('two', asking(question(1, 'Which night?', { answered: true }), question(2, 'Which train?'))))
    const focused = document.activeElement
    expect([row(view, 'two', 'Which night?').querySelector('button'), focused === at(view, 'two').querySelector(inPanel ? 'h2' : 'button'), focused?.localName]).toEqual([null, true, inPanel ? 'h2' : 'button'])
    // One that has the focus still keeps it.
    row(view, 'two', 'Which train?').querySelector('button')!.focus()
    await again(panel('two', asking(question(1, 'Which night?', { answered: true }), question(2, 'Which train, then?', { revision: 2 }))))
    expect(document.activeElement).toBe(row(view, 'two', 'Which train, then?').querySelector('button'))
  })
})

describe('a question of a panel that goes while it is open', () => {
  it('is quoted as the panel was last shown', async () => {
    await ready(panel('two', asking(question(1, 'Which night?', { revision: 3 }))))
    const view = await opened()
    await view.press(view.root.querySelector('[data-testid=tile-title]'))
    held.fake!.world.dashboard = { panels: [] }
    held.fake!.store.state.dashboardNoticed += 1
    await settle()
    await view.press(view.part('panel-dialog')!.querySelector('[data-slot=block-question] button'))
    expect([view.said, held.fake!.store.quoted.state.things.map(({ words, revision }) => [words, revision])]).toEqual([['reply to 1 of two'], [['Which night?', 3]]])
  })
})
