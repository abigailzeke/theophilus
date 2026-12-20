// The conversation brought back to a message from its log, as jsdom sees
// it, over a scroller whose heights the test sets: where the conversation
// is short enough to show whole, so that nothing scrolls and no scroll is
// heard, it still follows a reply that arrives afterwards and grows past
// what it shows, as it did before the way back placed the message; where
// the message's control is gone, it is found by the message it names, or,
// where the message has left the page, the view stays and the focus goes
// to the conversation itself.

import { createApp, nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Pending } from '../../src/lib/store'

const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  held.fake = fake()
  return { store: held.fake.store, api: held.fake.api }
})

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['requestAnimationFrame', 'cancelAnimationFrame', 'performance'] })
  // jsdom has no scrollIntoView; a conversation shown whole cannot move.
  Element.prototype.scrollIntoView = () => {}
})
afterEach(() => {
  vi.useRealTimers()
  document.body.innerHTML = ''
})

const pending = (reply: string): Pending => ({
  key: 'k-p1',
  id: 'p1',
  text: 'Write out the whole day.',
  status: 'answered',
  reply,
  failure: null,
  afterWrapUp: false,
  waits: 0,
})

describe('the conversation brought back to a message from its log', () => {
  it('follows a reply that arrives afterwards, where the conversation was shown whole', async () => {
    await import('../../src/app')
    const fake = held.fake!
    fake.store.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines', photo: null }
    fake.store.state.pending = [pending('The morning.\n\n')]
    const { default: ConversationView } = await import('../../src/components/ConversationView.vue')
    const root = document.createElement('div')
    document.body.append(root)
    const app = createApp(ConversationView)
    const view = app.mount(root) as unknown as { backTo: (id: string) => void }
    await nextTick()
    const scroller = root.querySelector<HTMLElement>('[data-testid=conversation-view]')!
    let place = 0
    let tall = 600
    Object.defineProperties(scroller, {
      clientHeight: { get: () => 600 },
      scrollHeight: { get: () => tall },
      scrollTop: { get: () => place, set: (value: number) => (place = Math.max(0, Math.min(tall - 600, value))) },
    })
    // The message's control, as the App names it by its id.
    root.querySelector('[data-place] [data-testid=message-text]')!.id = 'more-k-p1'
    view.backTo('more-k-p1')
    await nextTick()
    await nextTick()
    vi.advanceTimersToNextFrame()
    tall += 400
    fake.store.state.pending = [pending('The morning.\n\nThe afternoon.\n\n')]
    await nextTick()
    await nextTick()
    vi.advanceTimersToNextFrame()
    await nextTick()
    const below = scroller.scrollHeight - scroller.scrollTop - 600
    app.unmount()
    fake.store.state.pending = []
    expect(below).toBe(0)
  })
})

describe('the way back to a message whose control is gone', () => {
  async function shown() {
    await import('../../src/app')
    const fake = held.fake!
    fake.store.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines', photo: null }
    fake.store.state.pending = [pending('The morning.\n\n')]
    const { default: ConversationView } = await import('../../src/components/ConversationView.vue')
    const root = document.createElement('div')
    document.body.append(root)
    const app = createApp(ConversationView)
    const view = app.mount(root) as unknown as { backTo: (control: string, options?: { message?: { about: string; reply: boolean } }) => void }
    await nextTick()
    const scroller = root.querySelector<HTMLElement>('[data-testid=conversation-view]')!
    let place = 0
    Object.defineProperties(scroller, {
      clientHeight: { get: () => 600 },
      scrollHeight: { get: () => 1600 },
      scrollTop: { get: () => place, set: (value: number) => (place = Math.max(0, Math.min(1000, value))) },
    })
    place = 1000
    return { fake, root, app, view, scroller, place: () => place }
  }

  it('takes no focus at rest, and where the message has left the page leaves the view where it is and gives the focus to the conversation itself, for that moment alone', async () => {
    const { fake, app, view, scroller, place } = await shown()
    const rest = scroller.getAttribute('tabindex')
    view.backTo('more-gone', { message: { about: 'gone', reply: false } })
    await nextTick()
    await nextTick()
    await nextTick()
    const held = { focus: document.activeElement === scroller, tabindex: scroller.getAttribute('tabindex'), place: place() }
    scroller.blur()
    await nextTick()
    const after = scroller.getAttribute('tabindex')
    app.unmount()
    fake.store.state.pending = []
    expect({ rest, held, after }).toEqual({ rest: null, held: { focus: true, tabindex: '-1', place: 1000 }, after: null })
  })

  it('finds a message sent on this device by its id and its side, once it has taken the server’s key', async () => {
    const { fake, root, app, view } = await shown()
    const sent = root.querySelector('[data-testid=user-message] [data-testid=message-more]')?.id
    fake.store.state.server = [{ id: 'p1', sender: 'user', text: 'Write out the whole day.', time: new Date().toISOString() }]
    await nextTick()
    const now = root.querySelector('[data-testid=user-message] [data-testid=message-more]')?.id
    view.backTo(sent!, { message: { about: 'p1', reply: false } })
    await nextTick()
    await nextTick()
    const focused = document.activeElement?.id
    app.unmount()
    fake.store.state.pending = []
    fake.store.state.server = []
    expect({ sent, now, focused }).toEqual({ sent: 'more-k-p1', now: 'more-s0', focused: 'more-s0' })
  })
})
