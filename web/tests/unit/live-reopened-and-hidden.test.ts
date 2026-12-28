// The App kept live: once a stream opens again nothing is
// passed over as this device's own; a read made on a notice that fails is
// made again after the next wait, one at a time, for as long as it is
// needed; and a hidden page holds no stream, and reads once when shown.

import { describe, expect, it } from 'vitest'
import type { NoticeHandlers, NoticesOutcome } from '../../src/lib/api'
import { GATHER } from '../../src/lib/live'
import { WAITS } from '../../src/lib/waits'
import { fake, settle } from './fake'
import { named } from './named'

const user = (id: string, text = 'Plan Florence.') => ({ id, sender: 'user' as const, text, time: '2026-12-12T21:00:00.000+08:00' })
const agent = (text = 'Five days, then.') => ({ id: null, sender: 'agent' as const, text, time: '2026-12-12T21:00:05.000+08:00' })

function device() {
  const made = fake()
  const server = { number: 0 }
  const streams: Array<{ handlers: NoticeHandlers; end: () => void; aborted: boolean }> = []
  made.api.notices = (handlers, signal) =>
    new Promise<NoticesOutcome>((resolve) => {
      const stream = { handlers, end: () => resolve({ kind: 'ended' }), aborted: false }
      signal?.addEventListener('abort', () => {
        stream.aborted = true
        resolve({ kind: 'ended' })
      })
      streams.push(stream)
      handlers.heard?.()
    })
  const numbered = <T,>(read: () => Promise<T>) => async () => {
    const at = server.number
    const result = (await read()) as { ok: boolean }
    return (result.ok ? { ...result, notice: at } : result) as T
  }
  made.api.messages = numbered(made.api.messages)
  made.api.permissions = numbered(made.api.permissions)
  // The reads of the memory's updates and of the models are numbered as
  // the server numbers them.
  made.api.memory = numbered(made.api.memory!)
  made.api.models = numbered(made.api.models)
  made.api.unsavedSessions = numbered(made.api.unsavedSessions)
  made.api.names = numbered(made.api.names)
  const stream = () => streams[streams.length - 1]
  const announce = (kind: string) => {
    server.number += 1
    stream().handlers.notice?.(server.number, kind)
  }
  const open = () => stream().handlers.open?.(server.number)
  return { ...made, server, streams, stream, announce, open }
}

async function opened() {
  const one = device()
  await one.store.start()
  await settle()
  one.open()
  one.advance(GATHER)
  await settle()
  return one
}

async function seconds(one: ReturnType<typeof device>, count: number) {
  for (let n = 0; n < count; n += 1) {
    one.advance(1000)
    await settle()
  }
}

describe('a stream opened again', () => {
  it('while this device held its own turn passes nothing over afterwards', async () => {
    const one = await opened()
    one.world.steps.push(async (_id, _text, handlers) => {
      handlers.notice?.(one.server.number)
      one.announce('message')
      one.announce('reply_begun')
      // Its stream is closed and opened again within the turn; the turn's
      // last notices are announced while it is down.
      one.stream().end()
      await settle()
      one.server.number += 2
      one.advance(WAITS[0])
      await settle()
      one.open()
      return { kind: 'reply', text: 'Five days, then.', contextTokens: 1, contextWindow: 2 }
    })
    one.store.send('Plan.')
    await settle()
    one.advance(GATHER)
    await settle()
    const read = one.calls.messages
    one.world.messages = { session: 's1', messages: [agent('Booked.'), user('m-2', 'Book it.')], answering: null }
    one.announce('message')
    one.announce('reply_begun')
    one.advance(GATHER)
    await settle()
    expect(one.calls.messages).toBeGreaterThan(read)
  })
})

describe('a read that fails', () => {
  it('is made again after the wait, the waits growing, one at a time, until it is shown', async () => {
    const one = await opened()
    const reading = one.api.messages
    let failing = true
    const at: number[] = []
    one.api.messages = async () => {
      at.push(one.clock.time)
      if (failing) return { ok: false, kind: 'unreachable' }
      return reading()
    }
    one.announce('message')
    one.advance(GATHER)
    await settle()
    await seconds(one, 15)
    // Read on the notice, then after 1, 2, 4 and 8 seconds: no burst.
    expect(at.map((time) => time - at[0])).toEqual([0, 1000, 3000, 7000, 15000])
    failing = false
    await seconds(one, 16)
    expect(at.length).toBe(6)
    expect(one.store.state.banner).toBe(null)
    // Shown, it is not made again.
    await seconds(one, 60)
    expect(at.length).toBe(6)
  })

  it('that no notice needs is not made again', async () => {
    const one = await opened()
    let reads = 0
    one.api.messages = async () => {
      reads += 1
      return { ok: false, kind: 'unreachable' }
    }
    await one.store.refresh()
    await settle()
    await seconds(one, 60)
    expect(reads).toBe(1)
  })
})

describe('a hidden page', () => {
  it('closes its stream, reads nothing on a notice, and shown again reads once and opens it again', async () => {
    const one = await opened()
    const read = { ...one.calls }
    // A notice heard just before it is hidden is not read for while hidden.
    one.announce('message')
    one.store.hide()
    await settle()
    expect(one.streams[0].aborted).toBe(true)
    // No stream is opened again while hidden, whatever the waits.
    await seconds(one, 120)
    expect(one.streams.length).toBe(1)
    expect(one.calls).toEqual(read)
    await one.store.wake()
    await settle()
    expect(one.streams.length).toBe(2)
    expect(one.calls.messages).toBe(read.messages + 1)
    expect(one.calls.permissions).toBe(read.permissions + 1)
    expect(one.calls.unsaved).toBe(read.unsaved + 1)
    // The opening finds the reading the wake made holds it.
    one.open()
    one.advance(GATHER)
    await settle()
    expect(one.calls.messages).toBe(read.messages + 1)
  })

  it('that loads hidden opens no stream until it is shown', async () => {
    const was = Object.getOwnPropertyDescriptor(Document.prototype, 'visibilityState')
    Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => 'hidden' })
    try {
      const one = device()
      await one.store.start()
      await settle()
      expect(one.streams.length).toBe(0)
      Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => 'visible' })
      await one.store.wake()
      await settle()
      expect(one.streams.length).toBe(1)
    } finally {
      delete (document as unknown as Record<string, unknown>).visibilityState
      if (was) Object.defineProperty(Document.prototype, 'visibilityState', was)
    }
  })

  it('at the first start, shown again, reads the names and opens its stream', async () => {
    const one = device()
    one.api.names = async () => ({ ok: true, data: named({ confirmed: false, agent: 'Theo', user: null }), notice: one.server.number })
    await one.store.start()
    await settle()
    expect(one.store.state.phase).toBe('names')
    one.store.hide()
    await settle()
    let names = 0
    one.api.names = async () => {
      names += 1
      return { ok: true, data: named({ agent: 'Theo', user: 'Ana' }), notice: one.server.number }
    }
    await one.store.wake()
    await settle()
    expect(names).toBe(1)
    expect(one.store.state.phase).toBe('ready')
    expect(one.streams.length).toBe(2)
  })
})
