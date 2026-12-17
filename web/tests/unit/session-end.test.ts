// The line where an earlier session ended says when it ended, with its
// time under it, as a message's stands: "Memory
// updated" once the memory has it, by whom where the memory keeps it, and
// "Updating memory…" while it is being updated, with no time under it
// where the server gives no time or one that does not read as a time. The
// time stays known: after New session in this App, after a retry of a
// failed session, after a notice of the memory from another device and on
// every page and reading after, a time once given is never taken away by a
// reading that gives none.

import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { EarlierMessage, NoticeHandlers, NoticesOutcome, ServerMessage } from '../../src/lib/api'
import { plain } from '../../src/lib/grants'
import { GATHER } from '../../src/lib/live'
import { sentenceOf, type LogValue } from '../../src/lib/log'
import { clockTime, sessionWhen } from '../../src/lib/when'
import { W } from '../../src/lib/words'
import { fake, settle, type GivenPage, type GivenSession } from './fake'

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

// The hour a day starts: four in the morning of 13 December 2026, in
// Singapore, as the server writes it.
const AT_FOUR = '2026-12-13T04:00:00+08:00'
const LATER = '2026-12-13T21:15:42+08:00'
const START = Date.UTC(2026, 11, 12, 13)
const at = (minutes: number) => new Date(START + minutes * 60000).toISOString()

// A session's messages, oldest first, the user's and the agent's in turn.
function run(session: string, count: number, from = 0): EarlierMessage[] {
  return Array.from({ length: count }, (_, index) => {
    const message: EarlierMessage = { session, sender: index % 2 ? 'agent' : 'user', text: `${session}, message ${index + 1}`, time: at(from + index) }
    return index % 2 ? message : { ...message, id: `${session}/m-${index}` }
  })
}

// A page of the messages given, as the server gives it, newest first,
// with where each session stands.
function page(said: EarlierMessage[], sessions: Record<string, GivenSession>, before: string | null = null): GivenPage {
  return { messages: [...said].reverse(), sessions, before }
}

const TODAY: ServerMessage[] = [{ id: 't1', sender: 'user', text: 'Morning!', time: at(24 * 60) }]

// A plaque as it is shown: its words, and the time under it, or none.
const under = (when: string | null) => (when ? ` | ${clockTime(new Date(when), undefined, false)}` : '')
const kept = (when: string | null) => `${W.earlier.kept}${under(when)}`
const taking = (when: string | null) => `${W.earlier.taking}${under(when)}`

// A fake of its own, with the names confirmed.
function fresh() {
  const made = fake()
  made.store.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines', photo: null }
  return made
}

describe('the words', () => {
  it('say what the memory says of the update, by whom where it keeps who, and no time', () => {
    expect(sessionWhen(AT_FOUR, 'Asia/Singapore')).toBe('Sunday 13 December at 04:00')
    expect(W.earlier.keptByYou).toBe('Memory updated by you')
    expect(W.earlier.keptAutomatically).toBe('Memory updated automatically')
    expect(W.earlier.kept).toBe('Memory updated')
    expect(W.earlier.taking).toBe('Updating memory…')
  })
})

describe('the store', () => {
  it('keeps the time of the session just wrapped up by New session as soon as it reads it, and shows nothing of it before', async () => {
    const made = fresh()
    made.world.messages = { session: 'open', messages: [...TODAY].reverse(), earlier: page(run('s-1', 2), { 's-1': { consolidation: 'done', wrapped_up_at: AT_FOUR } }) }
    await made.store.readMessages()
    made.store.state.streaming = false
    let open: () => void = () => {}
    made.world.messagesGate = new Promise<void>((resolve) => (open = resolve))
    const wrapped = [...run('s-1', 2), ...TODAY.map(({ id, sender, text, time }) => ({ session: 'open', sender, text, time, ...(id ? { id } : {}) }))]
    made.world.messages = {
      session: null,
      messages: [],
      earlier: page(wrapped, { 's-1': { consolidation: 'done', wrapped_up_at: AT_FOUR }, open: { consolidation: 'pending', wrapped_up_at: LATER } }),
    }
    const pressed = made.store.newSession()
    await settle()
    // Between the wrap-up and its reading: nothing of the earlier messages.
    expect(made.store.state.earlier).toBeNull()
    expect(made.store.state.renewing).toBe(true)
    open()
    await pressed
    made.world.messagesGate = null
    expect(made.store.state.earlier?.sessions.open).toEqual({ consolidation: 'pending', wrappedUpAt: LATER, wrappedUpBy: null })
    expect(made.store.state.earlier?.sessions['s-1']).toEqual({ consolidation: 'done', wrappedUpAt: AT_FOUR, wrappedUpBy: null })
  })

  it('never loses a time a reading gave when a later reading gives none', async () => {
    const made = fresh()
    const said = run('s-1', 4)
    made.world.messages = { session: 'open', messages: [...TODAY].reverse(), earlier: page(said, { 's-1': { consolidation: 'pending', wrapped_up_at: AT_FOUR } }) }
    await made.store.readMessages()
    made.world.messages = { session: 'open', messages: [...TODAY].reverse(), earlier: page(said, { 's-1': { consolidation: 'done', wrapped_up_at: null } }) }
    await made.store.readMessages()
    expect(made.store.state.earlier?.sessions['s-1']).toEqual({ consolidation: 'done', wrappedUpAt: AT_FOUR, wrappedUpBy: null })
    // Nor one that does not read as a time.
    made.world.messages = { session: 'open', messages: [...TODAY].reverse(), earlier: page(said, { 's-1': { consolidation: 'done', wrapped_up_at: 'yesterday' } }) }
    await made.store.readMessages()
    expect(made.store.state.earlier?.sessions['s-1'].wrappedUpAt).toBe(AT_FOUR)
    // A later time the server gives is taken.
    made.world.messages = { session: 'open', messages: [...TODAY].reverse(), earlier: page(said, { 's-1': { consolidation: 'done', wrapped_up_at: LATER } }) }
    await made.store.readMessages()
    expect(made.store.state.earlier?.sessions['s-1'].wrappedUpAt).toBe(LATER)
  })

  it('never loses a time when the earlier messages are begun again, as after New session', async () => {
    const made = fresh()
    made.world.messages = { session: 'open', messages: [...TODAY].reverse(), earlier: page(run('s-1', 2), { 's-1': { consolidation: 'done', wrapped_up_at: AT_FOUR } }) }
    await made.store.readMessages()
    made.store.state.streaming = false
    // The reading after New session gives s-1 with no time.
    made.world.messages = { session: null, messages: [], earlier: page(run('s-1', 2), { 's-1': { consolidation: 'done', wrapped_up_at: null } }) }
    await made.store.newSession()
    expect(made.store.state.earlier?.sessions['s-1']).toEqual({ consolidation: 'done', wrappedUpAt: AT_FOUR, wrappedUpBy: null })
  })

  it('keeps a time on a page before that gives the same session none', async () => {
    const made = fresh()
    const said = run('s-1', 40)
    made.world.messages = { session: 'open', messages: [...TODAY].reverse(), earlier: page(said.slice(10), { 's-1': { consolidation: 'done', wrapped_up_at: AT_FOUR } }, 'c1') }
    made.world.pages = { c1: page(said.slice(0, 10), { 's-1': { consolidation: 'done', wrapped_up_at: null } }) }
    await made.store.readMessages()
    await made.store.readEarlier()
    expect(made.store.state.earlier?.messages).toHaveLength(40)
    expect(made.store.state.earlier?.sessions['s-1']).toEqual({ consolidation: 'done', wrappedUpAt: AT_FOUR, wrappedUpBy: null })
  })

  it('says a retried session pending with the time its line said, between the answer and the reading after, and after it', async () => {
    const made = fresh()
    const said = run('s-1', 4)
    made.world.messages = { session: 'open', messages: [...TODAY].reverse(), earlier: page(said, { 's-1': { consolidation: 'failed', wrapped_up_at: AT_FOUR } }) }
    made.world.unsaved = [{ id: 's-1', wrapped_up_at: AT_FOUR }]
    await made.store.readMessages()
    await made.store.readUnsaved()
    made.world.unsaved = []
    // The reading after the retry gives it pending, with no time.
    made.world.messages = { session: 'open', messages: [...TODAY].reverse(), earlier: page(said, { 's-1': { consolidation: 'pending', wrapped_up_at: null } }) }
    let open: () => void = () => {}
    made.world.messagesGate = new Promise<void>((resolve) => (open = resolve))
    const retried = made.store.retryUnsaved({ id: 's-1', wrapped_up_at: AT_FOUR }, sessionWhen(AT_FOUR))
    await settle()
    expect(made.store.state.earlier?.sessions['s-1']).toEqual({ consolidation: 'pending', wrappedUpAt: AT_FOUR, wrappedUpBy: null })
    open()
    await retried
    made.world.messagesGate = null
    expect(made.store.state.earlier?.sessions['s-1']).toEqual({ consolidation: 'pending', wrappedUpAt: AT_FOUR, wrappedUpBy: null })
  })

  it('takes the time the unsaved session’s line said for a retry, when no reading had given one', async () => {
    const made = fresh()
    const said = run('s-1', 4)
    // Its page had it pending, with no time; the unsaved sessions name it.
    made.world.messages = { session: 'open', messages: [...TODAY].reverse(), earlier: page(said, { 's-1': { consolidation: 'pending', wrapped_up_at: null } }) }
    await made.store.readMessages()
    let open: () => void = () => {}
    made.world.messagesGate = new Promise<void>((resolve) => (open = resolve))
    const retried = made.store.retryUnsaved({ id: 's-1', wrapped_up_at: LATER }, sessionWhen(LATER))
    await settle()
    expect(made.store.state.earlier?.sessions['s-1']).toEqual({ consolidation: 'pending', wrappedUpAt: LATER, wrappedUpBy: null })
    open()
    await retried
    made.world.messagesGate = null
  })
})

// A device with a stream of notices the test drives, as the live tests
// have it: the server announces a notice, and the stream carries it.
function device() {
  const made = fresh()
  const server = { number: 0 }
  const streams: Array<{ handlers: NoticeHandlers }> = []
  made.api.notices = (handlers: NoticeHandlers, signal?: AbortSignal) =>
    new Promise<NoticesOutcome>((resolve) => {
      streams.push({ handlers })
      signal?.addEventListener('abort', () => resolve({ kind: 'ended' }))
      handlers.heard?.()
    })
  const numbered = <T,>(read: () => Promise<T>) => async () => {
    const number = server.number
    const result = (await read()) as { ok: boolean }
    return (result.ok ? { ...result, notice: number } : result) as T
  }
  made.api.messages = numbered(made.api.messages)
  made.api.unsavedSessions = numbered(made.api.unsavedSessions)
  const stream = () => streams[streams.length - 1]
  const announce = (kind: string) => {
    server.number += 1
    stream().handlers.notice?.(server.number, kind)
  }
  return { ...made, announce, open: () => stream().handlers.open?.(server.number) }
}

describe('a notice of the memory from another device', () => {
  it('reads the session again, says when it ended once it is saved, and keeps the time if the reading gives none', async () => {
    const one = device()
    const said = run('s-1', 4)
    one.world.messages = { session: 'open', messages: [...TODAY].reverse(), earlier: page(said, { 's-1': { consolidation: 'pending', wrapped_up_at: AT_FOUR } }) }
    await one.store.start()
    await settle()
    one.open()
    one.advance(GATHER)
    await settle()
    expect(one.store.state.earlier?.sessions['s-1']).toEqual({ consolidation: 'pending', wrappedUpAt: AT_FOUR, wrappedUpBy: null })
    one.world.messages = { session: 'open', messages: [...TODAY].reverse(), earlier: page(said, { 's-1': { consolidation: 'done', wrapped_up_at: null } }) }
    const reads = one.calls.messages
    one.announce('memory')
    one.advance(GATHER)
    await settle()
    expect(one.calls.messages).toBe(reads + 1)
    expect(one.store.state.earlier?.sessions['s-1']).toEqual({ consolidation: 'done', wrappedUpAt: AT_FOUR, wrappedUpBy: null })
    one.store.hide()
  })

  it('gives a session wrapped up on another device its time with the reading the notice makes', async () => {
    const one = device()
    one.world.messages = { session: 'open', messages: [...TODAY].reverse(), earlier: page(run('s-1', 2), { 's-1': { consolidation: 'done', wrapped_up_at: AT_FOUR } }) }
    await one.store.start()
    await settle()
    one.open()
    one.advance(GATHER)
    await settle()
    // Wrapped up on the Mac: the open session is earlier now.
    const wrapped = [...run('s-1', 2), ...TODAY.map(({ id, sender, text, time }) => ({ session: 'open', sender, text, time, ...(id ? { id } : {}) }))]
    one.world.messages = { session: null, messages: [], earlier: page(wrapped, { 's-1': { consolidation: 'done', wrapped_up_at: AT_FOUR }, open: { consolidation: 'pending', wrapped_up_at: LATER } }) }
    one.announce('session')
    one.advance(GATHER)
    await settle()
    expect(one.store.state.session).toBeNull()
    expect(one.store.state.earlier?.sessions.open).toEqual({ consolidation: 'pending', wrappedUpAt: LATER, wrappedUpBy: null })
    one.store.hide()
  })
})

function mounted(component: Parameters<typeof createApp>[0]) {
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp(component)
  app.mount(root)
  return { root, app }
}

// The conversation drawn from what the held fake's server holds.
async function drawn(said: EarlierMessage[], sessions: Record<string, GivenSession>, unsaved: Array<{ id: string; wrapped_up_at: string }> = []) {
  await import('../../src/app')
  const made = held.fake!
  made.store.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines', photo: null }
  made.store.state.earlier = null
  made.world.unsaved = unsaved
  await made.store.readUnsaved()
  made.world.messages = { session: 'open', messages: [...TODAY].reverse(), earlier: page(said, sessions) }
  await made.store.readMessages()
  const { default: ConversationView } = await import('../../src/components/ConversationView.vue')
  const { root, app } = mounted(ConversationView)
  await flush()
  return { root, app, made }
}

// Each plaque where the memory was updated: its words, and its time under it.
const plaques = (root: Element) =>
  [...root.querySelectorAll('[data-testid=earlier] [data-testid=session-end]')].map((end) => {
    const words = end.querySelector('[data-testid=session-says]')?.textContent?.trim() ?? ''
    const stamp = end.querySelector('[data-testid=stamp]')?.textContent?.trim()
    return stamp ? `${words} | ${stamp}` : words
  })

describe('the line where a session ended', () => {
  it('says what the memory says of it, with its time under it as a message’s, and no name', async () => {
    const said = [...run('s-a', 2), ...run('s-b', 2, 60), ...run('s-c', 2, 120), ...run('s-d', 2, 180)]
    const { root, app } = await drawn(said, {
      's-a': { consolidation: 'done', wrapped_up_at: AT_FOUR },
      's-b': { consolidation: 'pending', wrapped_up_at: LATER },
      's-c': { consolidation: 'done', wrapped_up_at: null },
      's-d': { consolidation: 'pending', wrapped_up_at: '2026-12-13T04:00:00' },
    })
    const lines = plaques(root)
    const plaque = root.querySelector('[data-testid=earlier] [data-testid=session-says]')
    const stamp = root.querySelector('[data-testid=earlier] [data-testid=session-end] [data-testid=stamp] time')
    app.unmount()
    expect(lines).toEqual([kept(AT_FOUR), taking(LATER), kept(null), taking(null)])
    expect(lines[0]).toMatch(/^Memory updated \| \d\d:\d\d$/)
    expect([...(plaque?.children ?? [])].map((child) => child.getAttribute('data-testid'))).toEqual(['note-says'])
    expect(plaque?.querySelector('bdi')).toBeNull()
    expect(stamp?.getAttribute('datetime')).toBe(new Date(AT_FOUR).toISOString())
  })

  it('leaves the line of a failed session its own words, its time and its control', async () => {
    const { root, app } = await drawn(run('s-1', 2), { 's-1': { consolidation: 'failed', wrapped_up_at: AT_FOUR } }, [{ id: 's-1', wrapped_up_at: AT_FOUR }])
    const line = root.querySelector('[data-testid=earlier] [data-testid=session-unsaved] [data-testid=unsaved-says]')?.textContent?.trim()
    const control = root.querySelector('[data-testid=earlier] [data-testid=session-unsaved] button')?.textContent?.trim()
    const plaques = root.querySelectorAll('[data-testid=earlier] [data-testid=session-says]').length
    app.unmount()
    expect(line).toBe(W.unsaved.line(sessionWhen(AT_FOUR)))
    expect(control).toBe(W.unsaved.retry)
    expect(plaques).toBe(0)
  })

  it('shows the time a retry kept, as soon as the server answers, under the session’s messages', async () => {
    const said = run('s-1', 2)
    const { root, app, made } = await drawn(said, { 's-1': { consolidation: 'failed', wrapped_up_at: AT_FOUR } }, [{ id: 's-1', wrapped_up_at: AT_FOUR }])
    made.world.unsaved = []
    let open: () => void = () => {}
    made.world.messagesGate = new Promise<void>((resolve) => (open = resolve))
    made.world.messages = { session: 'open', messages: [...TODAY].reverse(), earlier: page(said, { 's-1': { consolidation: 'pending', wrapped_up_at: null } }) }
    ;(root.querySelector('[data-testid=earlier] [data-testid=session-unsaved] button') as HTMLButtonElement).click()
    await flush()
    const between = plaques(root)
    open()
    await flush()
    made.world.messagesGate = null
    const after = plaques(root)
    app.unmount()
    expect(between).toEqual([taking(AT_FOUR)])
    expect(after).toEqual([taking(AT_FOUR)])
  })
})

describe('its entry in the log', () => {
  const says = (fields: Record<string, LogValue>) =>
    plain(
      sentenceOf({
        id: 1,
        time: '2026-12-13T09:12:00.000+08:00',
        level: 'debug',
        component: 'api_server',
        name: 'memory.consolidation_begun',
        message_id: null,
        session: 'yesterday',
        task: null,
        duration_ms: 3,
        outcome: 'ok',
        repeated: 1,
        last_time: null,
        fields: Object.entries(fields),
      }),
    )

  it('says whether a time was found', () => {
    expect(says({ present: true })).toBe('Read when a session ended.')
    expect(says({ present: false })).toBe('Checked when a session ended: no time found.')
    expect(says({})).toBe('Read when a session ended.')
  })
})
