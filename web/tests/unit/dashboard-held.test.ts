// The App's one dashboard (src/dashboard.ts), over the fake API: read once as
// the App is ready and not before, again at each notice of what a panel shows
// and by no clock, and held through every other view; so that the number on
// the message box is never a number of its own.

import { createApp, nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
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
})
afterEach(async () => {
  mounted?.unmount()
  mounted = null
  // The one dashboard outlives the App that a test mounts: it is let go of
  // here, for the next to have it read as its own App is ready.
  held.fake!.store.state.phase = 'opening'
  await flush()
  document.body.innerHTML = ''
  vi.useRealTimers()
})

// The App begun, over a server that has the panel given.
async function begun({ confirmed = true } = {}) {
  await import('../../src/app')
  const { world, store, api } = held.fake!
  Object.assign(world, { dashboard: { panels: [panel(3)] }, dashboardRead: 0 })
  api.names = async () => ({ ok: true, data: { ...named(), confirmed } })
  const [{ default: App }, { dashboard }] = await Promise.all([import('../../src/App.vue'), import('../../src/dashboard')])
  const root = document.createElement('div')
  document.body.append(root)
  mounted = createApp(App)
  mounted.mount(root)
  await flush()
  return { root, world, store, state: dashboard.state, press: async (id: string) => {
    // Later than what is pressed was drawn, or Vue takes it for the press that
    // drew it.
    await vi.advanceTimersByTimeAsync(10)
    root.querySelector<HTMLElement>(`#${id}`)!.click()
    await flush()
  } }
}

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

  it('is the same one through Settings and back, with nothing read for it', async () => {
    const { world, state, press } = await begun()
    const [panels, read] = [state.panels, world.dashboardRead]
    await press('open-settings')
    const inSettings = [state.panels === panels, state.waiting]
    await press('back-to-conversation')
    expect([inSettings, state.panels === panels, state.waiting, world.dashboardRead]).toEqual([[true, 3], true, 3, read])
  })
})
