// The host the App makes stand out, readings of the messages that end out
// of order, a stream that never ends, and a refusal when the App opens.

import { describe, expect, it } from 'vitest'
import { splitUrl } from '../../src/lib/requests'
import { fake, settle } from './fake'

describe('the host the App makes stand out', () => {
  // Each is a URL whose host, as a browser's own URL reads it, is not the
  // text the App highlights as the host.
  const cases = [
    'http://2130706433:8000/api/grants',
    'http://0x7f.1/',
    'http://127.1/',
    'https://%65vil.example/',
    'https:evil.example/path',
    'https:/evil.example/path',
    'https:\\\\evil.example\\path',
    ' https://evil.example/',
  ]
  for (const given of cases) {
    it(`highlights the browser's own host for ${JSON.stringify(given)}`, () => {
      const browser = new URL(given).hostname
      const shown = splitUrl(given)?.host ?? null
      expect(shown).toBe(browser)
    })
  }
})

describe('readings of the messages that end out of order', () => {
  it('never puts back the session before "New session" when its reading ends last', async () => {
    const { store, world } = fake()
    world.messages = {
      session: 'old',
      messages: [{ id: 'a', sender: 'user', text: 'From the old session.', time: '2026-12-11T10:00:00.000+08:00' }],
    }
    let open = () => {}
    world.messagesGate = new Promise((resolve) => (open = resolve))
    const late = store.readMessages()
    world.messagesGate = null
    world.messages = { session: null, messages: [] }
    await store.newSession()
    await settle()
    expect(store.state.server).toEqual([])
    open()
    await late
    expect(store.state.session).toBeNull()
    expect(store.state.server).toEqual([])
  })
})

describe('a stream that never ends', () => {
  it('lets the user send again once the App wakes and finds the turn over', async () => {
    const { store, world } = fake()
    world.steps.push((_id, _text, handlers) => {
      handlers.started?.()
      return new Promise(() => {})
    })
    store.send('Hello')
    await settle()
    expect(store.state.streaming).toBe(true)
    world.messages = {
      session: 's1',
      messages: [
        { id: null, sender: 'agent', text: 'Hello to you.', time: '2026-12-11T10:00:01.000+08:00' },
        { id: 'id1', sender: 'user', text: 'Hello', time: '2026-12-11T10:00:00.000+08:00' },
      ],
    }
    await store.refresh()
    expect(store.state.streaming).toBe(false)
  })
})

describe('a refusal when the App opens', () => {
  it('is not said as the server not answering, when the server answered with a refusal of its host', async () => {
    const { store, api } = fake()
    api.names = async () => ({ ok: false, kind: 'refused', status: 421, error: 'host_refused', message: 'This server does not answer to that host name.' })
    await store.start()
    expect(store.state.phase).not.toBe('unreachable')
  })
})
