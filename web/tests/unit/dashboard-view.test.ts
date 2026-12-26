// The dashboard's view (DashboardView.vue), as jsdom sees it, over the App's
// one dashboard and the fake API: its row in the place that the frame gives
// it, and the way back that says; that it has the dashboard read as it opens,
// and once more as a share's window starts again; each of the states given
// through to its page, and Retry held until the answer; and that nothing on it
// can be pressed but a tile, Retry and the way back. How it stands in the App
// is held by frame-under-the-top.test.ts, and how it looks, by
// e2e/dashboard.mjs.

import { h, nextTick, ref } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Result } from '../../src/lib/api'
import { settle } from './fake'
import { mount } from './kit-mount'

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
beforeEach(() => {
  Object.assign(Element.prototype, { scrollIntoView: vi.fn(), getAnimations: () => [], animate: vi.fn() })
})
afterEach(async () => {
  vi.useRealTimers()
  made?.unmount()
  made = null
  held.fake!.store.state.phase = 'opening'
  await settle()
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
