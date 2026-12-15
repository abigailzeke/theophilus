// Loggia's checks that need no browser: the question "Update now" asks,
// once taken away, and the day's labels when two clocks disagree.

import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ServerMessage } from '../../src/lib/api'

const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  held.fake = fake()
  return { store: held.fake.store, api: held.fake.api }
})

async function theFake() {
  await import('../../src/app')
  return held.fake!
}

const flush = async () => {
  for (let round = 0; round < 5; round += 1) {
    await new Promise((resolve) => setTimeout(resolve, 0))
    await nextTick()
  }
}

afterEach(() => {
  document.body.innerHTML = ''
})

function mounted(component: Parameters<typeof createApp>[0], props: Record<string, unknown> = {}) {
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp(component, props)
  app.mount(root)
  return { root, app }
}

const MESSAGES: ServerMessage[] = [
  { id: 'a1', sender: 'user', text: 'Plan my mornings.', time: '2026-12-12T09:00:00Z' },
  { id: null, sender: 'agent', text: 'Gladly.', time: '2026-12-12T09:00:20Z' },
]

// New session's confirmation, in Settings, is now the question "Update now"
// asks at the top of the conversation: the same checks, of the question that
// took its place.
describe('the question “Update now” asks, once it has been taken away', () => {
  async function opened() {
    const fake = await theFake()
    fake.world.messages = { session: 's1', messages: [...MESSAGES].reverse() }
    fake.world.memory = { latest: 'done', updated_at: '2026-12-12T04:00:00Z', day_start_hour: 4, next_update_at: '2026-12-13T04:00:00Z' }
    fake.store.state.streaming = false
    fake.store.state.wrapping = false
    // jsdom has no matchMedia: a device with a keyboard and a pointer.
    window.matchMedia = ((query: string) => ({ matches: query.includes('hover') || query.includes('fine'), media: query })) as unknown as typeof window.matchMedia
    const { default: App } = await import('../../src/App.vue')
    const { root, app } = mounted(App)
    await flush()
    return { root, app, fake }
  }

  // Asked, then held (a reply, or the conversation emptied by a wrap-up
  // elsewhere), then free again: nobody pressed Update now a second time,
  // so the question does not come back on its own.
  it('does not come back by itself when Update now can be pressed again', async () => {
    const { root, app, fake } = await opened()
    ;(root.querySelector('#update-now') as HTMLButtonElement).click()
    await flush()
    expect(root.querySelector('#update-question')).not.toBeNull()
    fake.store.state.streaming = true
    await flush()
    expect(root.querySelector('#update-question')).toBeNull()
    fake.store.state.streaming = false
    await flush()
    const back = root.querySelector('#update-question')
    const held = root.querySelector('#update-now')?.getAttribute('aria-disabled')
    app.unmount()
    expect(back).toBeNull()
    expect(held).toBeNull()
  })

  // While it was shown the focus was on Cancel; when it goes, the focus is
  // not dropped to the page, but goes back to Update now.
  it('puts the focus back on Update now when it is taken away', async () => {
    const { root, app, fake } = await opened()
    ;(root.querySelector('#update-now') as HTMLButtonElement).click()
    await flush()
    expect(document.activeElement?.id).toBe('update-cancel')
    fake.store.state.streaming = true
    await flush()
    const focused = document.activeElement?.id
    fake.store.state.streaming = false
    app.unmount()
    expect(focused).toBe('update-now')
  })
})

describe('the day’s labels, when the phone’s clock and the server’s disagree', () => {
  afterEach(() => {
    vi.useRealTimers()
  })

  // The server's clock is a minute ahead of the phone's, across midnight:
  // the server kept the agent's last reply at 00:00:30, and the phone draws
  // the user's next message at 23:59:50 by its own clock. The conversation
  // reads down: a day already labelled "Today" is never followed by a
  // label for the day before it.
  it('never labels a day below one that comes after it', async () => {
    const { buildEntries } = await import('../../src/lib/conversation')
    const { marksAcross } = await import('../../src/lib/timeline')
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-12-12T23:59:50Z'))
    const server: ServerMessage[] = [
      { id: 'a1', sender: 'user', text: 'Is it late?', time: '2026-12-13T00:00:10Z' },
      { id: null, sender: 'agent', text: 'Just past midnight.', time: '2026-12-13T00:00:30Z' },
    ]
    const pending = [{ key: 'k-p1', id: 'p1', text: 'Good night.', status: 'streaming' as const, reply: '', failure: null, afterWrapUp: false, waits: 0 }]
    const entries = buildEntries(server, pending, [])
    const now = new Date('2026-12-13T00:00:40Z')
    const marks = marksAcross(entries.map((entry) => ({ entry })), now, 'UTC')
    const labels = entries.map((entry) => marks.get(entry.key)?.day?.label).filter((label): label is string => Boolean(label))
    expect(labels).toEqual(['Today'])
  })
})
