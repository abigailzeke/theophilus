import { describe, expect, it } from 'vitest'
import type { StreamHandlers } from '../../src/lib/api'
import { STREAM_SILENCE } from '../../src/lib/store'
import { W } from '../../src/lib/words'
import { fake, settle } from './fake'

describe('a stream that falls silent', () => {
  it('is stopped as broken once it has given no byte for three times the server’s longest silence', async () => {
    const { store, world, sent, calls, advance } = fake()
    world.steps.push((_id, _text, handlers) => {
      handlers.started?.()
      return new Promise(() => {})
    })
    store.send('Hello')
    await settle()
    advance(STREAM_SILENCE)
    store.checkStream()
    expect(store.state.streaming).toBe(true)
    advance(1)
    store.checkStream()
    expect(store.state.streaming).toBe(false)
    await settle()
    expect(store.state.pending[0].failure).toEqual({ sentence: W.failure.broken, action: 'send_again' })
    expect(calls.messages).toBe(1)
    expect(calls.unsaved).toBe(1)
    store.sendAgain(store.state.pending[0])
    await settle()
    expect(sent[1].id).toBe(sent[0].id)
  })

  it('is kept while its keep-alive comments come', async () => {
    const { store, world, advance } = fake()
    let stream: StreamHandlers = {}
    world.steps.push((_id, _text, handlers) => {
      stream = handlers
      handlers.heard?.()
      handlers.started?.()
      return new Promise(() => {})
    })
    store.send('Hello')
    await settle()
    for (let beat = 0; beat < 6; beat += 1) {
      advance(15000)
      stream.heard?.()
      store.checkStream()
    }
    expect(store.state.streaming).toBe(true)
  })

  it('says nothing more once stopped, though its events come late', async () => {
    const { store, world, advance } = fake()
    let stream: StreamHandlers = {}
    world.steps.push((_id, _text, handlers) => {
      stream = handlers
      handlers.started?.()
      return new Promise(() => {})
    })
    store.send('Hello')
    await settle()
    advance(STREAM_SILENCE + 1)
    store.checkStream()
    await settle()
    stream.text?.('Too late.')
    advance(1000)
    expect(store.state.pending[0].reply).toBe('')
  })

  it('is forty-five seconds, three times the server’s keep-alive of fifteen', () => {
    expect(STREAM_SILENCE).toBe(45000)
  })
})

describe('"New session"', () => {
  it('shows none of the closed session’s messages, though the reading after it fails', async () => {
    const { store, world, api } = fake()
    world.messages = { session: 's1', messages: [{ id: 'a', sender: 'user', text: 'From the closed session.', time: '2026-12-11T10:00:00.000+08:00' }] }
    await store.readMessages()
    expect(store.state.server.length).toBe(1)
    api.messages = async () => ({ ok: false, kind: 'unreachable' })
    await store.newSession()
    expect(store.state.server).toEqual([])
    expect(store.state.session).toBeNull()
  })
})

describe('readings of the messages that end out of order', () => {
  it('never put back what a reading begun later has put there', async () => {
    const { store, world } = fake()
    world.messages = { session: 's1', messages: [{ id: 'a', sender: 'user', text: 'Older.', time: '2026-12-11T10:00:00.000+08:00' }] }
    let open = () => {}
    world.messagesGate = new Promise((resolve) => (open = resolve))
    const older = store.readMessages()
    world.messagesGate = null
    world.messages = {
      session: 's1',
      messages: [
        { id: 'b', sender: 'user', text: 'Newer.', time: '2026-12-11T10:01:00.000+08:00' },
        { id: 'a', sender: 'user', text: 'Older.', time: '2026-12-11T10:00:00.000+08:00' },
      ],
    }
    await store.readMessages()
    open()
    await older
    expect(store.state.server.map((message) => message.text)).toEqual(['Older.', 'Newer.'])
  })
})
