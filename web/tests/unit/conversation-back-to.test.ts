// The conversation brought back to a message from its log, as jsdom sees
// it, over a scroller whose heights the test sets: where the conversation
// is short enough to show whole, so that nothing scrolls and no scroll is
// heard, it still follows a reply that arrives afterwards and grows past
// what it shows, as it did before the way back placed the message.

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
