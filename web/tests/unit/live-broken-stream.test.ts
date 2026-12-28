// The App kept live (lib/live.ts and the store's use of it), when its
// stream of notices or a read fails.

import { describe, expect, it } from 'vitest'
import type { NoticeHandlers, NoticesOutcome } from '../../src/lib/api'
import { GATHER } from '../../src/lib/live'
import { WAITS } from '../../src/lib/waits'
import { fake, settle } from './fake'

const user = (id: string, text = 'Plan Florence.') => ({ id, sender: 'user' as const, text, time: '2026-12-12T21:00:00.000+08:00' })
const agent = (text = 'Five days, then.') => ({ id: null, sender: 'agent' as const, text, time: '2026-12-12T21:00:05.000+08:00' })

// The device of tests/unit/live.test.ts, as it is there.
function device() {
  const made = fake()
  const server = { number: 0 }
  const streams: Array<{ handlers: NoticeHandlers; end: (outcome?: NoticesOutcome) => void; aborted: boolean }> = []
  made.api.notices = (handlers, signal) =>
    new Promise<NoticesOutcome>((resolve) => {
      const stream = { handlers, end: (outcome: NoticesOutcome = { kind: 'ended' }) => resolve(outcome), aborted: false }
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
  // A notice announced while this device's stream is not open: nobody
  // hears it.
  const unheard = () => {
    server.number += 1
  }
  const open = () => stream().handlers.open?.(server.number)
  return { ...made, server, streams, stream, announce, unheard, open }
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

describe('the App kept live, when its stream or a read fails', () => {
  it('a device whose stream of notices broke during its own turn still shows the next message sent on another device', async () => {
    const one = await opened()
    one.world.messages = { session: 's1', messages: [user('m-1')], answering: null }
    one.world.steps.push(async (_id, _text, handlers) => {
      handlers.notice?.(one.server.number)
      handlers.started?.()
      one.announce('message')
      one.announce('reply_begun')
      // The stream of notices is closed by the server (replaced, behind,
      // or the network) while the reply is being written ...
      one.stream().end()
      await settle()
      handlers.text?.('Five days')
      // ... and the turn's own last notices are announced while it is down.
      one.unheard() // message
      one.unheard() // reply_ended
      return { kind: 'reply', text: 'Five days, then.', contextTokens: 900, contextWindow: 200000 }
    })
    one.store.send('Plan Florence.')
    await settle()
    // The stream is opened again after its wait, and catches up.
    one.advance(WAITS[0])
    await settle()
    one.open()
    one.advance(GATHER)
    await settle()
    const read = one.calls.messages
    // Later, the phone sends a message and has it answered: four notices.
    one.world.messages = { session: 's1', messages: [agent('Booked.'), user('m-2', 'Book it.'), agent(), user('m-1')], answering: null }
    one.announce('message')
    one.announce('reply_begun')
    one.advance(GATHER)
    await settle()
    one.announce('message')
    one.announce('reply_ended')
    one.advance(GATHER)
    await settle()
    // The Mac must read the conversation again; on 88cc585 it passes every
    // one of them over as its own turn's, and shows nothing of the phone's
    // message or its reply.
    expect(one.calls.messages).toBeGreaterThan(read)
  })

  it('a read made on a notice that fails while the stream stays open is made again', async () => {
    const one = await opened()
    const read = one.calls.messages
    // One reading of the messages fails, as on a moment without network or
    // a 502 from a proxy; the stream of notices itself stays open.
    const reading = one.api.messages
    let failing = true
    one.api.messages = async () => {
      if (failing) {
        failing = false
        one.calls.messages += 1
        return { ok: false, kind: 'unreachable' }
      }
      return reading()
    }
    one.world.messages = { session: 's1', messages: [agent(), user('m-1')], answering: null }
    one.announce('message')
    one.announce('reply_ended')
    one.advance(GATHER)
    await settle()
    expect(one.calls.messages).toBe(read + 1)
    // Nothing else happens: no notice, no wake. Within half a minute the
    // App must have tried again; on 88cc585 it never does, and shows the
    // conversation without the message, under "server silent", until the
    // next notice or wake.
    for (let n = 0; n < 30; n += 1) {
      one.advance(1000)
      await settle()
    }
    expect(one.calls.messages).toBeGreaterThan(read + 1)
    expect(one.store.state.server.length).toBe(2)
  })
})
