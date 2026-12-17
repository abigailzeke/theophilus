// What the conversation draws of an earlier session on a page read
// before, once the App has learnt that the session could not be saved.

import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { EarlierMessage, ServerMessage } from '../../src/lib/api'
import type { GivenPage } from './fake'

const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  held.fake = fake()
  return { store: held.fake.store, api: held.fake.api }
})

const flush = async () => {
  for (let round = 0; round < 5; round += 1) {
    await new Promise((resolve) => setTimeout(resolve, 0))
    await nextTick()
  }
}

afterEach(() => {
  document.body.innerHTML = ''
})

const START = Date.UTC(2026, 11, 9, 21)
const at = (minutes: number) => new Date(START + minutes * 60000).toISOString()

function run(session: string, count: number, from: number): EarlierMessage[] {
  return Array.from({ length: count }, (_, index) => ({ session, sender: index % 2 ? 'agent' : 'user', text: `${session}, message ${index + 1}`, time: at(from + index) }))
}

describe('the plaques of an earlier session', () => {
  it('never says a session is being taken into the memory while it says, at the end, that the same session could not be saved', async () => {
    await import('../../src/app')
    const made = held.fake!
    made.store.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines', photo: null }
    const said = [...run('s-1', 40, 0), ...run('s-2', 40, 24 * 60)]
    const newest = [...said].reverse()
    const states = { 's-1': { consolidation: 'pending' as const, wrapped_up_at: null }, 's-2': { consolidation: 'pending' as const, wrapped_up_at: null } }
    const page = (from: number, before: string | null): GivenPage => {
      const messages = newest.slice(from, from + 30)
      return { messages, sessions: Object.fromEntries(messages.map((message) => [message.session, states[message.session as 's-1' | 's-2']])), before }
    }
    const today: ServerMessage[] = [{ id: 't1', sender: 'user', text: 'Morning!', time: at(3 * 24 * 60) }]
    made.world.messages = { session: 'today', messages: today, earlier: page(0, 'c1') }
    made.world.pages = { c1: page(30, 'c2'), c2: page(60, null) }
    await made.store.readMessages()
    await made.store.readEarlier()
    await made.store.readEarlier()
    expect(made.store.state.earlier?.messages.length).toBe(80)
    // s-1's work fails; s-2 waits behind it, still pending. The App reads
    // again, as it does on waking: the unsaved sessions name s-1.
    made.world.unsaved = [{ id: 's-1', wrapped_up_at: '2026-12-10T21:40:03+08:00' }]
    await made.store.refresh()
    const { default: ConversationView } = await import('../../src/components/ConversationView.vue')
    const root = document.createElement('div')
    document.body.append(root)
    const app = createApp(ConversationView)
    app.mount(root)
    await flush()
    const taking = [...root.querySelectorAll('[data-testid=session-says]')].filter((plaque) => plaque.textContent?.includes('Updating memory')).length
    const unsaved = root.querySelectorAll('[data-testid=unsaved-says]').length
    app.unmount()
    // s-2 alone is being taken in; s-1 is said once, as not saved.
    expect({ taking, unsaved }).toEqual({ taking: 1, unsaved: 1 })
  })
})
