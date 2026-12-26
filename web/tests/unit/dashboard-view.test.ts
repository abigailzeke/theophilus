// The dashboard's view (DashboardView.vue), as jsdom sees it, over the App's
// one dashboard and the fake API: its row in the place that the frame gives
// it, and the way back that says; that it has the dashboard read as it opens,
// and once more as a share's window starts again; each of the states given
// through to its page, and Retry held until the answer; and that nothing on it
// can be pressed but a tile, Retry and the way back. How it stands in the App
// is held by frame-under-the-top.test.ts, and how it looks, by
// e2e/dashboard.mjs. Then a panel opened from its tile, whose modal dialog is a
// stand-in's (modal-dialogs.ts): what is read while it is open; asked for
// again; where the focus is once it has closed; and one that goes meanwhile.

import { h, nextTick, ref } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Result } from '../../src/lib/api'
import { settle } from './fake'
import { mount, pastTheMountingMillisecond } from './kit-mount'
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
const QUESTIONS = { size: 'wide', rows: 1, count: 2, blocks: [{ kind: 'questions', items: [{ number: 1, question: 'Which night?' }, { number: 2, question: 'Which train?' }] }] }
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
const answerNow = (): Result<unknown> => ({ ok: true, data: structuredClone(held.fake!.world.dashboard) })

let made: Awaited<ReturnType<typeof mount>> | null = null
async function opened() {
  const said: string[] = []
  const isShown = ref(true)
  made = await mount(() => [h('div', { id: 'views-row' }), ...(isShown.value ? [h(DashboardView, { agent: 'Rowan', top: '#views-row', onBack: () => said.push('back') })] : [])])
  await settle()
  const { root } = made
  const part = (name: string) => root.querySelector<HTMLElement>(`[data-testid=${name}]`)
  return {
    root,
    said,
    part,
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
})
afterEach(async () => {
  vi.useRealTimers()
  made?.unmount()
  made = null
  held.fake!.store.state.phase = 'opening'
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
    seen.push(view.words('dashboard-failed'))
    const again = later()
    await view.press(view.part('dashboard-failed')!.querySelector('button'))
    seen.push(Boolean(view.part('dashboard-loading')))
    await again(refused('settings_unreadable'))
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
    await ready(panel('one'), panel('two'))
    held.fake!.world.dashboardReads.push(UNREACHABLE)
    const view = await opened()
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
      seen.push(notice())
    }
    expect([seen, view.tiles()]).toEqual([[[true, null], [true, 'true'], [true, null], [true, 'true'], [null, null]], ['one', 'two']])
  })

  it('offers nothing to press but a tile, Retry and the way back: neither arranging, nor a reply, nor a control that would do nothing', async () => {
    await ready(panel('one', { failure: 'failed', blocks: [] }), panel('two', { failure: 'failed', blocks: [] }), panel('asked', QUESTIONS), panel('away', { shown: false, blocks: [] }))
    const view = await opened()
    const controls = [...view.root.querySelectorAll<HTMLElement>('button, a, input, select, textarea')]
    expect(controls.map((control) => control.dataset.testid ?? control.dataset.slot).toSorted()).toEqual(['block-more', 'button', 'dashboard-back', 'tile-title', 'tile-title', 'tile-title'])
    expect([view.part('dashboard-edit'), view.root.querySelector('[data-slot=block-reply]')]).toEqual([null, null])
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

  it('offers no reply, and nothing to press but what closes it, and what asks for it again where it could not be read', async () => {
    await ready(...panels())
    const view = await opened()
    await view.press(tile(view, 'three'))
    const controls = () => [...view.part('panel-dialog')!.querySelectorAll('button, a')].map((control) => (control as HTMLElement).dataset.testid)
    const seen = [controls()]
    await again(panel('three', { ...QUESTIONS, blocks: [], failure: 'queue_unread' }))
    seen.push(controls())
    expect(seen).toEqual([['panel-close'], ['panel-refresh', 'panel-close']])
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
