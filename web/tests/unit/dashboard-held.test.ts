// The App's one dashboard (src/dashboard.ts), over the fake API: read once as
// the App is ready and not before, again at each notice of what a panel shows
// and by no clock but where a read of it failed, which no hidden page tries
// again and the stream of notices does as it opens; and held through every other
// view; so that the number on the message box is never a number of its own. And what its view has said of a
// change that was not kept, or of a panel that has gone, is let go of as that
// view closes, though the App holds the dashboard still.

import { createApp, nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Result } from '../../src/lib/api'
import { READS_FOR } from '../../src/lib/live'
import { desktop, media } from './media'
import { named } from './named'

const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  const { createLogApi } = await import('../../src/lib/api')
  const { createLogStore } = await import('../../src/lib/log')
  held.fake = fake()
  return { store: held.fake.store, api: held.fake.api, logStore: createLogStore({ api: createLogApi(async () => Promise.reject(new Error('no server'))) }) }
})

const panel = (count: number | null) => ({ id: 'xone', title: 'Trains', shown: true, blocks: [{ kind: 'text', text: 'Two are late.' }], count })
const flush = async () => {
  for (let round = 0; round < 8; round += 1) {
    await vi.advanceTimersByTimeAsync(0)
    await nextTick()
  }
}

let mounted: ReturnType<typeof createApp> | null = null
beforeEach(() => {
  vi.useFakeTimers()
  media(desktop)
  // Which a browser gives a tile's wall, and jsdom does not.
  Object.assign(Element.prototype, { getAnimations: () => [] })
})
afterEach(async () => {
  mounted?.unmount()
  mounted = null
  // The one dashboard outlives the App that a test mounts: it is let go of
  // here, for the next to have it read as its own App is ready.
  held.fake!.store.state.phase = 'opening'
  await flush()
  document.body.innerHTML = ''
  vi.restoreAllMocks()
  vi.useRealTimers()
})

// The App begun, over a server that has the panel given.
async function begun({ confirmed = true } = {}) {
  await import('../../src/app')
  const { world, store, api } = held.fake!
  Object.assign(world, { dashboard: { panels: [panel(3)] }, dashboardRead: 0, dashboardReads: [] })
  api.names = async () => ({ ok: true, data: { ...named(), confirmed } })
  const [{ default: App }, { dashboard }] = await Promise.all([import('../../src/App.vue'), import('../../src/dashboard')])
  const root = document.createElement('div')
  document.body.append(root)
  mounted = createApp(App)
  mounted.mount(root)
  await flush()
  const click = async (what: string) => {
    // Later than what is pressed was drawn, or Vue takes it for the press that
    // drew it; and past the first moments of a view.
    await vi.advanceTimersByTimeAsync(500)
    root.querySelector<HTMLElement>(what)!.click()
    await flush()
  }
  // What the dashboard's view says at its foot, from its opening to the way
  // back, once `meanwhile` is done in it.
  const visit = async (meanwhile = async () => {}) => {
    await click('#open-dashboard')
    const says = () => root.querySelector('[data-testid=dashboard-refused] [role=alert]')?.textContent?.replace(/[\u2068\u2069]/g, '') ?? null
    const before = says()
    await meanwhile()
    await flush()
    const said = [before, says()]
    await click('[data-testid=dashboard-back]')
    return said
  }
  return { root, world, store, dashboard, state: dashboard.state, press: (id: string) => click(`#${id}`), visit }
}
const REFUSED: Result<unknown> = { ok: false, kind: 'refused', status: 409, error: 'newer_version', message: '' }
const UNREACHABLE: Result<unknown> = { ok: false, kind: 'unreachable' }
// The page hidden, or shown again, as the browser says it.
async function hide(isHidden: boolean) {
  vi.spyOn(document, 'visibilityState', 'get').mockReturnValue(isHidden ? 'hidden' : 'visible')
  document.dispatchEvent(new Event('visibilitychange'))
  await flush()
}
const NEWER = 'The dashboard was saved by a newer version of Theophilus, and this version cannot change it.'

describe('the App’s one dashboard', () => {
  it('is not read before the names are confirmed, once as the App is ready, and let go of as it is so no more', async () => {
    const { world, store, state } = await begun({ confirmed: false })
    const seen = [[store.state.phase, world.dashboardRead, state.phase]]
    store.state.dashboardNoticed += 1
    await flush()
    seen.push([store.state.phase, world.dashboardRead, state.phase])
    store.state.phase = 'ready'
    await flush()
    seen.push([store.state.phase, world.dashboardRead, state.phase])
    store.state.phase = 'names'
    await flush()
    seen.push([store.state.phase, world.dashboardRead, state.phase])
    expect(seen).toEqual([['names', 0, 'reading'], ['names', 0, 'reading'], ['ready', 1, 'shown'], ['names', 1, 'reading']])
  })

  it('is read once more for each notice of what a panel shows, and not over three turns of the App’s clock with nothing noticed', async () => {
    const { world, store, state } = await begun()
    const [first, before] = [world.dashboardRead, store.state.dashboardNoticed]
    await vi.advanceTimersByTimeAsync(90_000)
    const [still, noticed] = [world.dashboardRead, store.state.dashboardNoticed - before]
    const kinds = Object.keys(READS_FOR).filter((kind) => READS_FOR[kind].includes('dashboard'))
    for (const [at] of kinds.entries()) {
      world.dashboard = { panels: [panel(at + 1)] }
      store.state.dashboardNoticed += 1
      await flush()
    }
    expect([first, noticed, still, kinds.length > 5, world.dashboardRead - still, state.waiting]).toEqual([1, 0, 1, true, kinds.length, kinds.length])
  })

  // A read that fails, once for each of the answers given, as a notice asks.
  const failing = async ({ world, store }: Awaited<ReturnType<typeof begun>>, ...answers: Result<unknown>[]) => {
    world.dashboardReads.push(...answers)
    store.state.dashboardNoticed += 1
    await flush()
    return world.dashboardRead
  }

  it('is read again by itself a second after a read that failed, and once as the stream of notices opens where it has failed since', async () => {
    const one = await begun()
    const { world, store, state } = one
    const first = await failing(one, UNREACHABLE)
    await vi.advanceTimersByTimeAsync(999)
    const seen = [world.dashboardRead - first]
    await vi.advanceTimersByTimeAsync(1)
    await flush()
    seen.push(world.dashboardRead - first)
    store.state.noticesOpened += 1
    await flush()
    seen.push(world.dashboardRead - first)
    const last = await failing(one, UNREACHABLE)
    world.dashboard = { panels: [panel(5)] }
    store.state.noticesOpened += 1
    await flush()
    const atOnce = [world.dashboardRead - last, state.waiting]
    await vi.advanceTimersByTimeAsync(120_000)
    expect([seen, atOnce, world.dashboardRead - last]).toEqual([[0, 1, 1], [1, 5], 1])
  })

  it('is not tried again while the page is hidden, and is read once as it is shown and the stream opens', async () => {
    const one = await begun()
    const { world, store, state } = one
    const first = await failing(one, UNREACHABLE)
    await hide(true)
    await vi.advanceTimersByTimeAsync(600_000)
    const hidden = world.dashboardRead - first
    world.dashboard = { panels: [panel(5)] }
    await hide(false)
    store.state.noticesOpened += 1
    await flush()
    await vi.advanceTimersByTimeAsync(120_000)
    expect([hidden, world.dashboardRead - first, state.waiting]).toEqual([0, 1, 5])
  })

  it('is read again every minute while it is on the screen and cannot be, never while the page is hidden, and once as it is shown again', async () => {
    const one = await begun()
    const { world, store, state } = one
    await one.visit(async () => {
      const first = await failing(one, ...Array(20).fill(UNREACHABLE))
      const seen: number[] = []
      const pass = async (milliseconds: number) => {
        await vi.advanceTimersByTimeAsync(milliseconds)
        await flush()
        seen.push(world.dashboardRead - first)
      }
      await pass(61_000)
      await pass(120_000)
      await hide(true)
      await pass(600_000)
      Object.assign(world, { dashboard: { panels: [panel(5)] }, dashboardReads: [] })
      await hide(false)
      await pass(0)
      // What was put off until then is not done a second time.
      store.state.noticesOpened += 1
      await hide(true)
      await hide(false)
      await pass(600_000)
      expect([seen, state.waiting]).toEqual([[6, 8, 8, 9, 9], 5])
    })
  })

  it('says that it could not be read once the page is shown again, though no stream opens', async () => {
    const one = await begun()
    const failures = () => one.state.panels.map(({ failure }) => failure)
    await failing(one, UNREACHABLE, UNREACHABLE)
    await hide(true)
    await vi.advanceTimersByTimeAsync(600_000)
    const hidden = failures()
    await hide(false)
    expect([hidden, failures()]).toEqual([[null], ['unreachable']])
  })

  it('is the same one through Settings and back, with nothing read for it', async () => {
    const { world, state, press } = await begun()
    const [panels, read] = [state.panels, world.dashboardRead]
    await press('open-settings')
    const inSettings = [state.panels === panels, state.waiting]
    await press('back-to-conversation')
    expect([inSettings, state.panels === panels, state.waiting, world.dashboardRead]).toEqual([[true, 3], true, 3, read])
  })

  it('says of a change that is refused while its view is open that it was not kept, there, and not at the next opening', async () => {
    const { world, dashboard, visit } = await begun()
    world.dashboardWrites.push(REFUSED)
    const seen = [await visit(() => dashboard.choose('xone', false)), await visit()]
    expect([seen, dashboard.state.notKept, dashboard.state.phase]).toEqual([[[null, NEWER], [null, null]], null, 'shown'])
  })

  it('says of one that is refused with no view open that it was not kept at the next opening, and not at the one after', async () => {
    const { world, dashboard, visit } = await begun()
    world.dashboardWrites.push(REFUSED)
    // Asked for in a view that was left before the answer.
    void dashboard.resize('xone', 'tall')
    await flush()
    expect([await visit(), await visit(), dashboard.state.notKept]).toEqual([[NEWER, NEWER], [null, null], null])
  })

  it('says of a panel that had gone on the way back that it has, until its view closes', async () => {
    const { world, store, dashboard, visit } = await begun()
    const said = await visit(async () => {
      world.dashboard = { panels: [] }
      store.state.dashboardNoticed += 1
      await flush()
      dashboard.tellGone('xone')
    })
    expect([said, await visit()]).toEqual([[null, 'Trains is no longer on the dashboard.'], [null, null]])
  })
})
