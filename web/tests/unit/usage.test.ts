// The account's usage in the App, with nothing drawn: GET /api/usage as
// lib/api.ts reads it; the reading shaped and kept by the store, and the
// one it offers to draw, none past its reset by this device's clock; and
// the reading made again on reply_ended and memory, on the device that
// sent the message too, and when the stream opens (lib/live.ts).

import { describe, expect, it } from 'vitest'
import { createApi, type NoticeHandlers, type NoticesOutcome } from '../../src/lib/api'
import { GATHER, READS_FOR } from '../../src/lib/live'
import { usageOf, usageToDraw, type Usage } from '../../src/lib/store'
import { fake, settle } from './fake'

// A reading as the server gives it, and as the store keeps it; a moment
// before its reset, and its reset.
const READING = { usage: { window: 604800, used: 0.42, resets_at: '2026-12-21T09:00:00+08:00' } }
const KEPT: Usage = { window: 604800, used: 0.42, resetsAt: '2026-12-21T09:00:00+08:00' }
const BEFORE = new Date('2026-12-21T08:59:59+08:00')
const RESET = new Date('2026-12-21T09:00:00+08:00')

describe('the usage read', () => {
  function recorded(body: unknown, status = 200, headers: Record<string, string> = {}) {
    const asked: Array<{ path: string; method: string | undefined; body: unknown }> = []
    const fetcher = (async (input: RequestInfo | URL, init?: RequestInit) => {
      asked.push({ path: String(input), method: init?.method, body: init?.body })
      return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json', ...headers } })
    }) as typeof fetch
    return { asked, api: createApi(fetcher) }
  }

  it('asks GET /api/usage, and gives its answer with the notice number it carries', async () => {
    const { asked, api } = recorded(READING, 200, { 'Theophilus-Notice': '7' })
    expect(await api.usage()).toEqual({ ok: true, data: READING, notice: 7 })
    expect(asked).toEqual([{ path: '/api/usage', method: 'GET', body: undefined }])
  })

  it('gives none as the server says it', async () => {
    const { api } = recorded({ usage: null })
    expect(await api.usage()).toEqual({ ok: true, data: { usage: null } })
  })

  it('gives a refusal as the server says it', async () => {
    const { api } = recorded({ error: 'failed', message: 'Something went wrong.' }, 500)
    expect(await api.usage()).toEqual({ ok: false, kind: 'refused', status: 500, error: 'failed', message: 'Something went wrong.' })
  })
})

describe('the usage shaped', () => {
  it('keeps the window, the share spent and when it resets', () => {
    expect(usageOf(READING)).toEqual(KEPT)
    expect(usageOf({ usage: { ...READING.usage, used: 0 } })?.used).toBe(0)
    expect(usageOf({ usage: { ...READING.usage, used: 1 } })?.used).toBe(1)
  })

  it('is none when the server has none', () => {
    expect(usageOf({ usage: null })).toBeNull()
  })

  it.each([
    ['no body', null],
    ['a body not an object', 'usage'],
    ['no usage', {}],
    ['a usage not an object', { usage: 'week' }],
    ['no window', { usage: { used: 0.42, resets_at: KEPT.resetsAt } }],
    ['a window of none', { usage: { ...READING.usage, window: 0 } }],
    ['a window in part', { usage: { ...READING.usage, window: 604800.5 } }],
    ['a window as text', { usage: { ...READING.usage, window: '604800' } }],
    ['no share', { usage: { window: 604800, resets_at: KEPT.resetsAt } }],
    ['a share below 0', { usage: { ...READING.usage, used: -0.01 } }],
    ['a share above 1', { usage: { ...READING.usage, used: 1.01 } }],
    ['a share as text', { usage: { ...READING.usage, used: '0.42' } }],
    ['a share true', { usage: { ...READING.usage, used: true } }],
    ['no reset', { usage: { window: 604800, used: 0.42 } }],
    ['a reset not a time', { usage: { ...READING.usage, resets_at: 'Monday' } }],
    ['a reset in seconds', { usage: { ...READING.usage, resets_at: 1767517200 } }],
    ['a reset in no month', { usage: { ...READING.usage, resets_at: '2026-13-01T09:00:00+08:00' } }],
  ])('is none for %s', (_name, given) => {
    expect(usageOf(given)).toBeNull()
  })
})

describe('the usage to draw', () => {
  it('is the reading until it resets, by this device’s clock', () => {
    expect(usageToDraw(KEPT, BEFORE)).toEqual(KEPT)
  })

  it('is none once the window has started again', () => {
    expect(usageToDraw(KEPT, RESET)).toBeNull()
    expect(usageToDraw(KEPT, new Date('2026-12-28T09:00:00+08:00'))).toBeNull()
  })

  it('is none when the server has none', () => {
    expect(usageToDraw(null, BEFORE)).toBeNull()
  })
})

describe('the store', () => {
  it('reads the usage as it starts, keeps it, and offers it to draw until it resets', async () => {
    const made = fake()
    made.world.usage = READING
    await made.store.start()
    await settle()
    expect(made.world.usageRead).toBe(1)
    expect(made.store.state.usage).toEqual(KEPT)
    expect(made.store.drawnUsage(BEFORE)).toEqual(KEPT)
    expect(made.store.drawnUsage(RESET)).toBeNull()
    // Past its reset, the reading is still kept, and drawn no more.
    expect(made.store.state.usage).toEqual(KEPT)
  })

  it('keeps none, and offers none, when the server has none', async () => {
    const made = fake()
    await made.store.start()
    await settle()
    expect(made.world.usageRead).toBe(1)
    expect(made.store.state.usage).toBeNull()
    expect(made.store.drawnUsage(BEFORE)).toBeNull()
  })

  it('takes none from the server in place of the reading it kept', async () => {
    const made = fake()
    made.world.usage = READING
    await made.store.start()
    await settle()
    made.world.usage = { usage: null }
    await made.store.readUsage()
    expect(made.store.state.usage).toBeNull()
  })

  it('keeps the last reading when a read fails', async () => {
    const made = fake()
    made.world.usage = READING
    await made.store.start()
    await settle()
    made.world.usageAnswer = { ok: false, kind: 'unreachable' }
    await made.store.readUsage()
    expect(made.store.state.usage).toEqual(KEPT)
  })

  it('applies only the newest read', async () => {
    const made = fake()
    const served = made.api.usage
    let open: () => void = () => {}
    const gate = new Promise<void>((resolve) => (open = resolve))
    made.api.usage = async () => {
      await gate
      return { ok: true, data: { usage: { ...READING.usage, used: 0.1 } } }
    }
    const older = made.store.readUsage()
    made.api.usage = served
    made.world.usage = READING
    await made.store.readUsage()
    open()
    await older
    expect(made.store.state.usage).toEqual(KEPT)
  })
})

// A device with a stream of notices the test drives, whose reads each say
// the number the server holds as it is made, as in live.test.ts.
function device() {
  const made = fake()
  const server = { number: 0 }
  const streams: NoticeHandlers[] = []
  made.api.notices = (handlers, signal) =>
    new Promise<NoticesOutcome>((resolve) => {
      signal?.addEventListener('abort', () => resolve({ kind: 'ended' }))
      streams.push(handlers)
      handlers.heard?.()
    })
  const numbered = <T,>(read: () => Promise<T>) => async () => {
    const at = server.number
    const result = (await read()) as { ok: boolean }
    return (result.ok ? { ...result, notice: at } : result) as T
  }
  made.api.messages = numbered(made.api.messages)
  made.api.permissions = numbered(made.api.permissions)
  made.api.unsavedSessions = numbered(made.api.unsavedSessions)
  made.api.memory = numbered(made.api.memory)
  made.api.models = numbered(made.api.models)
  made.api.names = numbered(made.api.names)
  made.api.usage = numbered(made.api.usage)
  const announce = (kind: string) => {
    server.number += 1
    streams[streams.length - 1].notice?.(server.number, kind)
  }
  const open = () => streams[streams.length - 1].open?.(server.number)
  return { ...made, server, announce, open }
}

async function opened() {
  const one = device()
  one.world.usage = READING
  await one.store.start()
  await settle()
  one.open()
  one.advance(GATHER)
  await settle()
  return one
}

describe('the usage read again', () => {
  it('is asked for by reply_ended and memory alone', () => {
    const kinds = Object.entries(READS_FOR).filter(([, reads]) => reads.includes('usage'))
    expect(kinds.map(([kind]) => kind)).toEqual(['reply_ended', 'memory'])
  })

  it.each(['reply_ended', 'memory'])('on %s, once for notices that come together', async (kind) => {
    const one = await opened()
    const read = one.world.usageRead
    one.world.usage = { usage: { ...READING.usage, used: 0.5 } }
    one.announce(kind)
    one.announce(kind)
    one.advance(GATHER)
    await settle()
    expect(one.world.usageRead).toBe(read + 1)
    expect(one.store.state.usage?.used).toBe(0.5)
  })

  it('on no other notice', async () => {
    const one = await opened()
    const read = one.world.usageRead
    for (const kind of ['message', 'reply_begun', 'permission', 'session', 'names', 'settings', 'servers']) one.announce(kind)
    one.advance(GATHER)
    await settle()
    expect(one.world.usageRead).toBe(read)
  })

  it('when the stream opens on a number its last read does not hold, and not otherwise', async () => {
    const held = device()
    await held.store.start()
    await settle()
    const read = held.world.usageRead
    held.open()
    held.advance(GATHER)
    await settle()
    expect(held.world.usageRead).toBe(read)
    const behind = device()
    await behind.store.start()
    await settle()
    behind.server.number = 2
    behind.open()
    behind.advance(GATHER)
    await settle()
    expect(behind.world.usageRead).toBe(read + 1)
  })

  it.each([
    ['a reply', { kind: 'reply', text: 'Five days, then.', contextTokens: 900, contextWindow: 200000 } as const],
    ['a refusal', { kind: 'error', error: 'provider_unavailable', message: 'The provider could not take the message.' } as const],
  ])('on the device that sent the message, at the end of its own turn with %s, which reads nothing more of the conversation', async (_name, outcome) => {
    const one = await opened()
    const read = { usage: one.world.usageRead, messages: one.calls.messages }
    one.world.steps.push(async (_id, _text, handlers) => {
      handlers.notice?.(one.server.number)
      handlers.started?.()
      one.announce('message')
      one.announce('reply_begun')
      one.announce('message')
      one.announce('reply_ended')
      return outcome
    })
    one.store.send('How much of the week is spent?')
    await settle()
    one.advance(GATHER)
    await settle()
    expect(one.world.usageRead).toBe(read.usage + 1)
    expect(one.calls.messages).toBe(read.messages)
  })

  it('on the device that sent the message, by its own reply_ended heard after its stream ended', async () => {
    const one = await opened()
    const read = { usage: one.world.usageRead, messages: one.calls.messages }
    one.world.steps.push(async (_id, _text, handlers) => {
      handlers.notice?.(one.server.number)
      handlers.started?.()
      one.announce('message')
      return { kind: 'reply', text: 'Five days, then.', contextTokens: 900, contextWindow: 200000 }
    })
    one.store.send('How much of the week is spent?')
    await settle()
    one.advance(GATHER)
    await settle()
    expect(one.world.usageRead).toBe(read.usage)
    one.announce('reply_ended')
    one.advance(GATHER)
    await settle()
    expect(one.world.usageRead).toBe(read.usage + 1)
    expect(one.calls.messages).toBe(read.messages)
  })
})
