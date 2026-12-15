// "Update now" once this device's own turn is over, when the device read
// the messages while that turn ran.

import { describe, expect, it } from 'vitest'
import type { NoticeHandlers, NoticesOutcome, Outcome } from '../../src/lib/api'
import { GATHER } from '../../src/lib/live'
import { updateHeld } from '../../src/lib/top'
import { fake, settle } from './fake'

const user = (id: string, text = 'Plan Florence.') => ({ id, sender: 'user' as const, text, time: '2026-12-12T21:00:00.000+08:00' })
const agent = (text = 'Five days, then.') => ({ id: null, sender: 'agent' as const, text, time: '2026-12-12T21:00:05.000+08:00' })
const earlierUser = { session: 's0', sender: 'user' as const, text: 'Plan Rome.', time: '2026-12-11T21:00:00.000+08:00', id: 'e-1' }

// A device whose stream of notices the test drives, and whose every read
// says the number the server holds as it is made, as the server's do.
function device() {
  const made = fake()
  const server = { number: 0 }
  const streams: Array<{ handlers: NoticeHandlers }> = []
  made.api.notices = (handlers, signal) =>
    new Promise<NoticesOutcome>((resolve) => {
      signal?.addEventListener('abort', () => resolve({ kind: 'ended' }))
      streams.push({ handlers })
      handlers.heard?.()
    })
  const numbered = <T,>(read: () => Promise<T>) => async () => {
    const at = server.number
    const result = (await read()) as { ok: boolean }
    return (result.ok ? { ...result, notice: at } : result) as T
  }
  made.api.messages = numbered(made.api.messages)
  made.api.permissions = numbered(made.api.permissions)
  made.api.memory = numbered(made.api.memory)
  made.api.models = numbered(made.api.models)
  made.api.unsavedSessions = numbered(made.api.unsavedSessions)
  made.api.names = numbered(made.api.names)
  const stream = () => streams[streams.length - 1]
  const announce = (kind: string) => {
    server.number += 1
    stream().handlers.notice?.(server.number, kind)
  }
  const open = () => stream().handlers.open?.(server.number)
  return { ...made, server, announce, open }
}

async function opened(before: (one: ReturnType<typeof device>) => void = () => {}) {
  const one = device()
  before(one)
  await one.store.start()
  await settle()
  one.open()
  one.advance(GATHER)
  await settle()
  return one
}

const REPLY: Outcome = { kind: 'reply', text: 'Five days, then.', contextTokens: 900, contextWindow: 200000 }

// This device sends a message. While its turn runs, `during` makes the
// device read the messages, which then say its own message is being
// answered. The turn ends with `ending`, its reply unless a test gives
// another, and the server's reply_ended.
async function ownTurn(one: ReturnType<typeof device>, during: () => Promise<void>, ending: Outcome = REPLY) {
  one.world.steps.push(async (id, _text, handlers) => {
    handlers.notice?.(one.server.number)
    handlers.started?.()
    one.announce('message')
    one.announce('reply_begun')
    one.world.messages = { ...one.world.messages, messages: [user(id)], answering: id }
    await during()
    await settle()
    one.world.messages = { ...one.world.messages, messages: ending.kind === 'reply' ? [agent(), user(id)] : [user(id)], answering: null }
    one.announce('reply_ended')
    return ending
  })
  one.store.send('Plan Florence.')
  await settle()
  // Half a minute on, with nothing else happening.
  for (let second = 0; second < 30; second += 1) {
    one.advance(1000)
    await settle()
  }
}

describe('"Update now", after this device’s own reply', () => {
  it('is no longer held once the reply is in, when the App woke during the turn with its stream alive', async () => {
    const one = await opened()
    await ownTurn(one, () => one.store.wake())
    expect(one.store.state.streaming).toBe(false)
    expect(one.store.state.answering).toBeNull()
    expect(updateHeld(one.store.state)).toBe(false)
  })

  it('is no longer held once the reply is in, when an earlier session was retried during the turn', async () => {
    const one = await opened((made) => {
      made.world.messages = {
        session: 's1',
        messages: [],
        earlier: { messages: [earlierUser], sessions: { s0: { consolidation: 'failed', wrapped_up_at: '2026-12-11T21:40:03+08:00' } }, before: null },
      }
      made.world.unsaved = [{ id: 's0', wrapped_up_at: '2026-12-11T21:40:03+08:00' }]
    })
    await ownTurn(one, () => one.store.retryUnsaved({ id: 's0', wrapped_up_at: '2026-12-11T21:40:03+08:00' }, 'Friday 11 December at 21:40'))
    expect(one.store.state.streaming).toBe(false)
    expect(one.store.state.answering).toBeNull()
    expect(updateHeld(one.store.state)).toBe(false)
  })

  it('is no longer held once the turn has ended with an error, when the App woke during the turn', async () => {
    const one = await opened()
    await ownTurn(one, () => one.store.wake(), { kind: 'error', error: 'call_failed', message: 'The model could not be reached.' })
    expect(one.store.state.answering).toBeNull()
    expect(updateHeld(one.store.state)).toBe(false)
  })

  it('is no longer held once the reply is in, when a reading made during the turn arrives after it', async () => {
    const one = await opened()
    const read = one.api.messages
    let arrive: () => void = () => {}
    const arrived = new Promise<void>((resolve) => (arrive = resolve))
    await ownTurn(one, async () => {
      // Made while the server answers this message, and answered only once
      // the reply is in.
      one.api.messages = async () => {
        const result = await read()
        await arrived
        return result
      }
      void one.store.wake()
      await settle()
      one.api.messages = read
    })
    arrive()
    await settle()
    expect(one.store.state.answering).toBeNull()
    expect(updateHeld(one.store.state)).toBe(false)
  })

  it('is no longer held, as a control: with no read during the turn', async () => {
    const one = await opened()
    await ownTurn(one, async () => {})
    expect(one.store.state.answering).toBeNull()
    expect(updateHeld(one.store.state)).toBe(false)
  })
})
