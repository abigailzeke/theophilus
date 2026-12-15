import { describe, expect, it } from 'vitest'
import { W } from '../../src/lib/words'
import { fake, request, settle } from './fake'

describe('reading the messages', () => {
  it('fills the context bar from the two numbers the messages carry', async () => {
    const { store, world } = fake()
    world.messages = { session: 's1', messages: [], context_tokens: 182000, context_window: 1000000 }
    await store.readMessages()
    expect(store.state.context).toEqual({ tokens: 182000, window: 1000000 })
  })

  it('leaves the context bar empty when the open session has had no reply since the server started', async () => {
    const { store, world } = fake()
    store.send('Hello')
    await settle()
    expect(store.state.context).toEqual({ tokens: 100, window: 1000 })
    world.messages = { session: 's1', messages: [], context_tokens: null, context_window: null }
    await store.readMessages()
    expect(store.state.context).toBeNull()
  })

  it('never puts back the numbers from before a reply that came while it was reading', async () => {
    const { store, world } = fake()
    let open = () => {}
    world.messagesGate = new Promise((resolve) => (open = resolve))
    world.messages = { session: 's1', messages: [], context_tokens: 5, context_window: 1000 }
    const reading = store.readMessages()
    world.messagesGate = null
    store.send('Hello')
    await settle()
    expect(store.state.context).toEqual({ tokens: 100, window: 1000 })
    open()
    await reading
    expect(store.state.context).toEqual({ tokens: 100, window: 1000 })
  })
})

describe('a device that does not hold the stream', () => {
  it('reads the messages again when a waiting request leaves its list, and not otherwise', async () => {
    const { store, world, calls } = fake()
    world.permissions = [request('r1')]
    await store.readPermissions()
    await store.readPermissions()
    expect(calls.messages).toBe(0)
    world.permissions = []
    world.messages = {
      session: 's1',
      messages: [
        { id: null, sender: 'agent', text: 'Done, after the answer.', time: '2026-12-11T10:00:01.000+08:00' },
        { id: 'a', sender: 'user', text: 'Go on.', time: '2026-12-11T10:00:00.000+08:00' },
      ],
    }
    await store.readPermissions()
    expect(calls.messages).toBe(1)
    expect(store.state.server.map((message) => message.text)).toEqual(['Go on.', 'Done, after the answer.'])
    expect(store.state.notes.map((note) => note.lead)).toEqual([W.settled.gone])
  })
})
