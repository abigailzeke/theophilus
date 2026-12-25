// The whole conversation, readable from the App: the earlier messages read
// from the server's pages strictly, held apart from the open session's
// messages, merged so that none is ever held twice or left out, drawn above
// the open session's, muted, a run for each session with a plaque where it
// ended that says what the memory says of it, with "Earlier messages" above
// them while any is older; a user's very first conversation as it was; and no
// more requests when the App opens.

import { createApp, nextTick } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { EarlierMessage, ServerMessage, SessionState } from '../../src/lib/api'
import { buildEntries, earlierRuns } from '../../src/lib/conversation'
import { plain } from '../../src/lib/grants'
import { sentenceOf, type LogValue } from '../../src/lib/log'
import { marksAcross } from '../../src/lib/timeline'
import { pageOf } from '../../src/lib/store'
import { W } from '../../src/lib/words'
import { fake, request, settle, type GivenMessages, type GivenPage, type GivenSession } from './fake'
import { named } from './named'

// The store the conversation is drawn from: the fake API's, held here so
// that each test can set what the server holds.
const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
vi.mock('../../src/app', async () => {
  const { fake } = await import('./fake')
  held.fake = fake()
  return { store: held.fake.store, api: held.fake.api }
})

// How many of the open session's messages a test has drawn, from the
// newest: all of them, unless it says fewer. The view counts all that it
// holds whatever is drawn.
const drawn = vi.hoisted(() => ({ most: Infinity }))
vi.mock('../../src/lib/conversation', async (original) => {
  const real = await original<typeof import('../../src/lib/conversation')>()
  const buildEntries: typeof real.buildEntries = (server, ...rest) => real.buildEntries(server.slice(-drawn.most), ...rest)
  return { ...real, buildEntries }
})

async function theFake() {
  await import('../../src/app')
  return held.fake!
}

const flush = async () => {
  for (let round = 0; round < 5; round += 1) {
    await new Promise((resolve) => setTimeout(resolve, 0))
    await nextTick()
  }
}

afterEach(() => {
  document.body.innerHTML = ''
  drawn.most = Infinity
})

// Nine in the evening of 9 December 2026, by UTC, and a time that many
// minutes from it, as the server writes a time.
const START = Date.UTC(2026, 11, 9, 21)
const at = (minutes: number) => new Date(START + minutes * 60000).toISOString()
const FIRST_WORDS = 'Hello Ines, I’m Rowan. I remember what you tell me, since every message is kept. How would you like me to be?'

// A conversation of sessions over days, oldest first: the agent's first
// words, then each session's messages, the user's and the agent's in turn.
function history(sessions: Array<[string, number, number]>): EarlierMessage[] {
  const said: EarlierMessage[] = [{ session: 's-0', sender: 'agent', text: FIRST_WORDS, time: at(0) }]
  let minute = 0
  for (const [session, count, day] of sessions) {
    minute = Math.max(minute, day * 24 * 60)
    for (let index = 0; index < count; index += 1) {
      minute += 1
      // The user's carry their conversation ID, as the server gives them.
      const message: EarlierMessage = { session, sender: index % 2 ? 'agent' : 'user', text: `${session}, message ${index + 1}`, time: at(minute) }
      said.push(index % 2 ? message : { ...message, id: `${session}/m-${index}` })
    }
  }
  return said
}

// The server's pages of a conversation's messages, oldest first in, newest
// first out, thirty to a page, each with the cursor of the page before it,
// and where each of its sessions stands.
function pagesOf(said: EarlierMessage[], states: Record<string, SessionState['consolidation']> = {}, size = 30): GivenPage[] {
  const newest = [...said].reverse()
  const pages: GivenPage[] = []
  for (let start = 0; start < newest.length || start === 0; start += size) {
    const messages = newest.slice(start, start + size)
    const sessions: Record<string, GivenSession> = {}
    for (const message of messages) sessions[message.session] = { consolidation: message.session in states ? states[message.session] : 'done', wrapped_up_at: states[message.session] === 'failed' ? '2026-12-11T21:40:03+08:00' : null }
    pages.push({ messages, sessions, before: start + size < newest.length ? `c${pages.length + 1}` : null })
    if (start + size >= newest.length) break
  }
  return pages
}

// A fake whose server holds the conversation given before the open
// session's messages, paged.
function serving(made: ReturnType<typeof fake>, said: EarlierMessage[], open: ServerMessage[] = [], states: Record<string, SessionState['consolidation']> = {}) {
  const pages = pagesOf(said, states)
  made.world.messages = { session: open.length ? 'open' : null, messages: [...open].reverse(), earlier: pages[0] }
  made.world.pages = Object.fromEntries(pages.slice(1).map((page, index) => [`c${index + 1}`, page]))
  return pages
}

const TODAY: ServerMessage[] = [
  { id: 't1', sender: 'user', text: 'Morning! Has the fare changed?', time: at(3 * 24 * 60 + 472) },
  { id: null, sender: 'agent', text: 'No: still €9.90.', time: at(3 * 24 * 60 + 472.2) },
]

// A fake of its own, for a test of the store alone.
function fresh() {
  const made = fake()
  made.store.state.names = named()
  return made
}

// Reads every page before the first, as the user pressing "Earlier
// messages" until it goes.
async function readAll(made: ReturnType<typeof fake>) {
  for (let pressed = 0; made.store.state.earlier?.before; pressed += 1) {
    await made.store.readEarlier()
    if (pressed > 50) throw new Error('the pages never end')
  }
}

const texts = (messages: Array<{ text: string }>) => messages.map((message) => message.text)

describe('a page of earlier messages, as the server gives it', () => {
  it('is held oldest first, with where each session stands', () => {
    const page = pageOf({
      messages: [
        { session: 's-1', sender: 'agent', text: 'Hi.', time: at(1), id: 'not kept' },
        { session: 's-1', sender: 'user', text: 'Hello.', time: at(0) },
      ],
      sessions: { 's-1': { consolidation: 'failed', wrapped_up_at: '2026-12-11T21:40:03+08:00' } },
      before: 'c1',
    })
    expect(page).toEqual({
      messages: [
        { session: 's-1', sender: 'user', text: 'Hello.', time: at(0) },
        { session: 's-1', sender: 'agent', text: 'Hi.', time: at(1) },
      ],
      sessions: { 's-1': { consolidation: 'failed', wrappedUpAt: '2026-12-11T21:40:03+08:00', wrappedUpBy: null } },
      before: 'c1',
    })
  })

  it('says no state for a word it does not know, so that nothing more is said than the server said', () => {
    const page = pageOf({ messages: [], sessions: { 's-1': { consolidation: 'kept' }, 's-2': null, 's-3': { consolidation: null } }, before: null })
    expect(page?.sessions).toEqual({
      's-1': { consolidation: null, wrappedUpAt: null, wrappedUpBy: null },
      's-2': { consolidation: null, wrappedUpAt: null, wrappedUpBy: null },
      's-3': { consolidation: null, wrappedUpAt: null, wrappedUpBy: null },
    })
  })

  it('is none when it is not of its shape', () => {
    const message = { session: 's-1', sender: 'user', text: 'Hello.', time: at(0) }
    const shapes: unknown[] = [
      undefined,
      null,
      'c1',
      { messages: [message], sessions: {} },
      { messages: [message], sessions: [], before: null },
      { messages: [message], sessions: {}, before: 1 },
      { messages: [{ ...message, sender: 'system' }], sessions: {}, before: null },
      { messages: [{ ...message, session: 1 }], sessions: {}, before: null },
      { messages: [{ ...message, text: 1 }], sessions: {}, before: null },
    ]
    for (const shape of shapes) expect(pageOf(shape)).toBeNull()
  })
})

describe('the store', () => {
  it('holds the earlier messages apart from the open session’s', async () => {
    const made = fresh()
    const said = history([['s-1', 9, 0]])
    serving(made, said, TODAY)
    await made.store.readMessages()
    expect(texts(made.store.state.server)).toEqual(texts(TODAY))
    expect(texts(made.store.state.earlier?.messages ?? [])).toEqual(texts(said))
    const drawn = buildEntries(made.store.state.server, made.store.state.pending, made.store.state.notes)
    expect(drawn.map((entry) => ('text' in entry ? entry.text : ''))).toEqual(texts(TODAY))
  })

  it('reads the whole conversation back to its first message, a page at a time, each message once', async () => {
    const made = fresh()
    // Pages that end inside sessions and between them.
    const said = history([['s-1', 20, 0], ['s-2', 9, 1], ['s-3', 21, 1], ['s-4', 40, 2], ['s-5', 3, 2]])
    serving(made, said, TODAY)
    await made.store.readMessages()
    await readAll(made)
    expect(made.world.asked).toEqual(['c1', 'c2', 'c3'])
    expect(made.store.state.earlier?.messages).toEqual(said)
    expect(made.store.state.earlier?.before).toBeNull()
    expect(made.store.state.earlier?.messages[0].text).toBe(FIRST_WORDS)
  })

  it('asks for no page once none is older, and for one page at a time', async () => {
    const made = fresh()
    serving(made, history([['s-1', 40, 0]]))
    await made.store.readMessages()
    let open: () => void = () => {}
    made.world.earlierGate = new Promise<void>((resolve) => (open = resolve))
    const first = made.store.readEarlier()
    const second = made.store.readEarlier()
    await settle()
    expect(made.world.asked).toEqual(['c1'])
    open()
    await Promise.all([first, second])
    made.world.earlierGate = null
    await made.store.readEarlier()
    expect(made.world.asked).toEqual(['c1'])
  })

  it('keeps the pages read when the messages are read again, and holds no message twice', async () => {
    const made = fresh()
    const said = history([['s-1', 50, 0], ['s-2', 20, 1]])
    serving(made, said, TODAY)
    await made.store.readMessages()
    await readAll(made)
    // A reading again, with the same first page: nothing changes.
    await made.store.readMessages()
    expect(made.store.state.earlier?.messages).toEqual(said)
    expect(made.store.state.earlier?.before).toBeNull()
    // The open session is wrapped up and none is open: its messages come
    // among the earlier ones, at their end, and the pages read stay.
    const now: EarlierMessage[] = [...said, ...TODAY.map(({ id, sender, text, time }) => ({ session: 'open', sender, text, time, ...(id ? { id } : {}) }))]
    made.world.messages = { session: null, messages: [], earlier: pagesOf(now)[0] }
    await made.store.readMessages()
    expect(made.store.state.earlier?.messages).toEqual(now)
    expect(new Set(made.store.state.earlier?.messages.map((message) => JSON.stringify([message.session, message.time, message.sender, message.text]))).size).toBe(now.length)
    expect(made.store.state.earlier?.before).toBeNull()
  })

  it('sets a first page in place by a whole run of messages, and never by one message alike', async () => {
    const made = fresh()
    const reply = (text: string, minute: number): EarlierMessage => ({ session: 's-1', sender: 'agent', text, time: at(minute) })
    made.world.messages = { session: null, messages: [], earlier: { messages: [reply('Three.', 3), reply('Two.', 2), reply('Yes.', 1)], sessions: {}, before: null } }
    await made.store.readMessages()
    // A page whose oldest message is alike in all it holds to the oldest
    // held, and whose others are not those held: it is not set among them.
    const other = [reply('Yes.', 1), reply('Five.', 5), reply('Six.', 6)]
    made.world.messages = { session: null, messages: [], earlier: { messages: [...other].reverse(), sessions: {}, before: null } }
    await made.store.readMessages()
    expect(made.store.state.earlier?.messages).toEqual(other)
  })

  it('begins the earlier messages again when the first page holds none of those held, and drops a page asked for before', async () => {
    const made = fresh()
    serving(made, history([['s-1', 40, 0]]))
    await made.store.readMessages()
    let open: () => void = () => {}
    made.world.earlierGate = new Promise<void>((resolve) => (open = resolve))
    const asked = made.store.readEarlier()
    await settle()
    // Meanwhile, a reading finds another conversation.
    const other = history([['t-1', 35, 5]]).slice(1)
    made.world.messages = { session: null, messages: [], earlier: pagesOf(other)[0] }
    await made.store.readMessages()
    open()
    await asked
    made.world.earlierGate = null
    expect(made.store.state.earlier?.messages).toEqual(other.slice(-30))
    expect(made.store.state.earlier?.before).toBe('c1')
  })

  it('holds no message twice when a page before overlaps those held', async () => {
    const made = fresh()
    const said = history([['s-1', 40, 0]])
    const pages = serving(made, said)
    await made.store.readMessages()
    // A page that holds again the oldest message held.
    made.world.pages.c1 = { ...pages[1], messages: [{ ...made.store.state.earlier!.messages[0] }, ...pages[1].messages] }
    await made.store.readEarlier()
    expect(made.store.state.earlier?.messages).toEqual(said)
  })

  it('holds no message twice when a page before overlaps from a reply, by the position of a message it holds by its ID', async () => {
    const made = fresh()
    const said = history([['s-1', 41, 0]])
    const pages = serving(made, said)
    await made.store.readMessages()
    // The oldest held is a reply, and the one after it a message of the
    // user's: a page that holds both again, at its newest end.
    const held = made.store.state.earlier!.messages
    expect([held[0].sender, held[1].sender]).toEqual(['agent', 'user'])
    made.world.pages.c1 = { ...pages[1], messages: [{ ...held[1] }, { ...held[0] }, ...pages[1].messages] }
    await made.store.readEarlier()
    expect(made.store.state.earlier?.messages).toEqual(said)
  })

  it('says why a page was not read, and reads it when asked again', async () => {
    const made = fresh()
    const said = history([['s-1', 40, 0]])
    const pages = serving(made, said)
    await made.store.readMessages()
    made.world.pages.c1 = { ok: false, kind: 'unreachable' }
    await made.store.readEarlier()
    expect(made.store.state.earlier?.sentence).toBe(W.serverSilent)
    made.world.pages.c1 = { ok: false, kind: 'refused', status: 400, error: 'bad_request', message: '' }
    await made.store.readEarlier()
    expect(made.store.state.earlier?.sentence).toBe(W.earlier.failed)
    made.world.pages.c1 = pages[1]
    await made.store.readEarlier()
    expect(made.store.state.earlier?.sentence).toBeNull()
    expect(made.store.state.earlier?.messages).toEqual(said)
  })

  it('ties a permission request to no earlier message', async () => {
    const made = fresh()
    serving(made, history([['s-1', 9, 0]]))
    made.world.permissions = [request('r-earlier')]
    await made.store.readMessages()
    await made.store.readPermissions()
    expect(made.store.state.requests.find((each) => each.request.id === 'r-earlier')?.after).toBeNull()
  })

  it('forgets the earlier messages at New session, and says nothing of an empty session until the server has answered', async () => {
    const made = fresh()
    serving(made, history([['s-1', 9, 0]]), TODAY)
    await made.store.readMessages()
    made.store.state.streaming = false
    let open: () => void = () => {}
    made.world.messagesGate = new Promise<void>((resolve) => (open = resolve))
    const wrapped: EarlierMessage[] = [...history([['s-1', 9, 0]]), ...TODAY.map(({ id, sender, text, time }) => ({ session: 'open', sender, text, time, ...(id ? { id } : {}) }))]
    made.world.messages = { session: null, messages: [], earlier: pagesOf(wrapped, { open: 'pending' })[0] }
    const pressed = made.store.newSession()
    await settle()
    expect(made.store.state.earlier).toBeNull()
    expect(made.store.state.renewing).toBe(true)
    open()
    await pressed
    made.world.messagesGate = null
    expect(made.store.state.renewing).toBe(false)
    expect(made.store.state.earlier?.messages).toEqual(wrapped)
    expect(made.store.state.earlier?.sessions.open).toEqual({ consolidation: 'pending', wrappedUpAt: null, wrappedUpBy: null })
    expect(made.store.state.server).toEqual([])
  })

  it('reads again with each reply while the session just before is taken into the memory, and not once it is kept', async () => {
    const made = fresh()
    const said = history([['s-1', 4, 0]])
    serving(made, said, [], { 's-1': 'pending' })
    await made.store.readMessages()
    made.store.state.streaming = false
    made.world.messages = { session: 's-2', messages: [], earlier: pagesOf(said, { 's-1': 'done' })[0] }
    const reads = made.calls.messages
    made.store.send('Morning!')
    await settle()
    expect(made.calls.messages).toBe(reads + 1)
    expect(made.store.state.earlier?.sessions['s-1'].consolidation).toBe('done')
    made.store.send('And the hotel?')
    await settle()
    expect(made.calls.messages).toBe(reads + 1)
  })

  it('takes a retry of an earlier session’s work as the server answers it, reads again, and adds no line at the end', async () => {
    const made = fresh()
    const said = history([['s-1', 4, 0]])
    serving(made, said, [], { 's-1': 'failed' })
    made.world.unsaved = [{ id: 's-1', wrapped_up_at: '2026-12-11T21:40:03+08:00' }]
    await made.store.readMessages()
    await made.store.readUnsaved()
    made.world.unsaved = []
    const reads = made.calls.messages
    await made.store.retryUnsaved({ id: 's-1', wrapped_up_at: '2026-12-11T21:40:03+08:00' }, 'Friday 11 December at 21:40')
    expect(made.calls.messages).toBe(reads + 1)
    expect(made.store.state.notes).toEqual([])
    // The server's reading again still had it failed: it says so.
    expect(made.store.state.earlier?.sessions['s-1'].consolidation).toBe('failed')
  })

  it('says pending once a retry is answered, until the server says otherwise', async () => {
    const made = fresh()
    const said = history([['s-1', 4, 0]])
    serving(made, said, [], { 's-1': 'failed' })
    await made.store.readMessages()
    let open: () => void = () => {}
    made.world.messagesGate = new Promise<void>((resolve) => (open = resolve))
    const retried = made.store.retryUnsaved({ id: 's-1', wrapped_up_at: '' }, 'then')
    await settle()
    // With the time its page gave.
    expect(made.store.state.earlier?.sessions['s-1']).toEqual({ consolidation: 'pending', wrappedUpAt: '2026-12-11T21:40:03+08:00', wrappedUpBy: null })
    open()
    await retried
    made.world.messagesGate = null
  })

  it('takes a retry of a shown session that the unsaved sessions name as made where its messages are, whatever its page said', async () => {
    const made = fresh()
    // Its page said it was being taken in; its work has failed since.
    serving(made, history([['s-1', 4, 0]]), [], { 's-1': 'pending' })
    made.world.unsaved = [{ id: 's-1', wrapped_up_at: '2026-12-11T21:40:03+08:00' }]
    await made.store.readMessages()
    await made.store.readUnsaved()
    made.world.unsaved = []
    const reads = made.calls.messages
    await made.store.retryUnsaved({ id: 's-1', wrapped_up_at: '2026-12-11T21:40:03+08:00' }, 'Friday 11 December at 21:40')
    expect(made.calls.messages).toBe(reads + 1)
    expect(made.store.state.notes).toEqual([])
  })

  it('says a retry of an unsaved session that is not shown at the end, as it did', async () => {
    const made = fresh()
    serving(made, history([['s-1', 4, 0]]))
    await made.store.readMessages()
    const reads = made.calls.messages
    await made.store.retryUnsaved({ id: 'older', wrapped_up_at: '2026-12-09T21:40:03+08:00' }, 'Wednesday 9 December at 21:40')
    expect(made.calls.messages).toBe(reads)
    expect(made.store.state.notes.map((note) => note.lead)).toEqual([W.unsaved.retried('Wednesday 9 December at 21:40')])
  })

  it('makes no more requests when the App opens than it did', async () => {
    const counts = async (messages: GivenMessages) => {
      const made = fake()
      made.world.messages = messages
      await made.store.start()
      return { ...made.calls }
    }
    const without = await counts({ session: 's2', messages: [...TODAY].reverse() })
    const withEarlier = await counts({ session: 's2', messages: [...TODAY].reverse(), earlier: pagesOf(history([['s-1', 70, 0]]))[0] })
    expect(withEarlier).toEqual(without)
    // One read of the memory's updates, and one of the usage, earlier
    // messages or none.
    expect(withEarlier).toEqual({ messages: 1, permissions: 1, unsaved: 1, firstWords: 0, earlier: 0, memory: 1, newSession: 0, usage: 1 })
  })
})

describe('the runs of earlier messages', () => {
  it('are one for each session in turn, belonging to no message of the user’s, with their own day’s labels and times', () => {
    const said = history([['s-1', 3, 0], ['s-2', 2, 1]])
    const runs = earlierRuns(said)
    expect(runs.map((run) => [run.session, run.entries.length])).toEqual([
      ['s-0', 1],
      ['s-1', 3],
      ['s-2', 2],
    ])
    const entries = runs.flatMap((run) => run.entries)
    expect(entries.every((entry) => entry.type !== 'note' && entry.about === null)).toBe(true)
    expect(entries.every((entry) => entry.type !== 'user' || (entry.status === null && entry.pending === null && entry.failure === null))).toBe(true)
    const now = new Date(START + 2 * 24 * 3600000)
    const days = runs.map((run) => {
      const marks = marksAcross(run.entries.map((entry) => ({ entry })), now, 'UTC')
      return run.entries.map((entry) => marks.get(entry.key)?.day?.label ?? null)
    })
    expect(days).toEqual([['Wednesday 9 December'], ['Wednesday 9 December', null, null], ['Yesterday', null]])
  })

  it('give two messages alike in all they hold two keys', () => {
    const twice: EarlierMessage = { session: 's-1', sender: 'user', text: 'Yes.', time: at(5) }
    const keys = earlierRuns([twice, { ...twice }]).flatMap((run) => run.entries.map((entry) => entry.key))
    expect(new Set(keys).size).toBe(2)
  })

  it('keep each message’s key when older messages come above it', () => {
    const said = history([['s-1', 40, 0]])
    const later = earlierRuns(said.slice(10)).flatMap((run) => run.entries.map((entry) => entry.key))
    const whole = earlierRuns(said).flatMap((run) => run.entries.map((entry) => entry.key))
    expect(whole.slice(10)).toEqual(later)
    expect(new Set(whole).size).toBe(whole.length)
  })
})

function mounted(component: Parameters<typeof createApp>[0], props: Record<string, unknown> = {}) {
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp(component, props)
  app.mount(root)
  return { root, app }
}

// The held fake, with nothing left of an earlier test, and the names
// confirmed.
async function clean() {
  const made = await theFake()
  made.world.unsaved = []
  await made.store.readUnsaved()
  made.store.state.pending.splice(0)
  made.store.state.notes.splice(0)
  made.store.state.requests.splice(0)
  made.store.state.earlier = null
  made.store.state.renewing = false
  made.store.state.names = named()
  return made
}

// The conversation drawn from what the server holds.
async function conversation(said: EarlierMessage[], open: ServerMessage[] = [], states: Record<string, SessionState['consolidation']> = {}) {
  const made = await clean()
  serving(made, said, open, states)
  await made.store.readMessages()
  const { default: ConversationView } = await import('../../src/components/ConversationView.vue')
  const { root, app } = mounted(ConversationView)
  await flush()
  return { root, app, made }
}

const shownTexts = (root: Element, where: string) => [...root.querySelectorAll(where)].map((element) => element.textContent?.replace(/\s+/g, ' ').trim())

describe('the conversation, with its earlier messages', () => {
  it('draws them above the open session’s, oldest first, muted and named, with "Earlier messages" above while any is older', async () => {
    const said = history([['s-1', 50, 0]])
    const { root, app, made } = await conversation(said, TODAY)
    const before = {
      shown: shownTexts(root, '[data-testid=earlier] [data-testid=message-text]'),
      control: root.querySelector('#earlier-messages')?.textContent?.trim(),
      label: root.querySelector('section[data-testid=earlier]')?.getAttribute('aria-label'),
      opening: root.querySelector('[data-testid=opening]'),
      firstToday: [...root.querySelectorAll('[data-testid=message-text]')].findIndex((bubble) => !bubble.closest('[data-testid=earlier]')),
    }
    ;(root.querySelector('#earlier-messages') as HTMLButtonElement).click()
    await flush()
    const after = {
      shown: shownTexts(root, '[data-testid=earlier] [data-testid=message-text]'),
      control: root.querySelector('#earlier-messages'),
      opening: root.querySelector('[data-testid=opening] [data-testid=opening-name]')?.textContent,
    }
    app.unmount()
    expect(before.shown).toEqual(said.slice(-30).map((message) => `${message.sender === 'user' ? 'You' : 'Rowan'}: ${message.text}`))
    expect(before.control).toBe('Show earlier messages')
    expect(before.label).toBe(W.earlier.label)
    expect(before.opening).toBeNull()
    expect(before.firstToday).toBe(30)
    expect(made.world.asked).toEqual(['c1'])
    // The whole conversation is there now, the first words first, under
    // the portrait and the name: the control has gone.
    expect(after.shown).toEqual(said.map((message) => `${message.sender === 'user' ? 'You' : 'Rowan'}: ${message.text}`))
    expect(after.control).toBeNull()
    expect(after.opening).toBe('Rowan')
  })

  it('puts a plaque where each session ended, saying what the memory says of it, and none for a session not wrapped up', async () => {
    const said = history([['s-1', 3, 0], ['s-2', 2, 1], ['s-3', 2, 1]])
    const { root, app } = await conversation(said, TODAY, { 's-0': 'done', 's-1': 'pending', 's-2': 'failed', 's-3': null })
    const order = [...root.querySelectorAll('[data-testid=earlier] :is([data-testid=user-message], [data-testid=agent-message]), [data-testid=earlier] [data-testid=session-says], [data-testid=earlier] [data-testid=session-unsaved]')].map((element) =>
      element.matches(':is([data-testid=user-message], [data-testid=agent-message])') ? 'message' : element.matches('[data-testid=session-says]') ? element.textContent?.trim() : 'unsaved',
    )
    const plaque = root.querySelector('[data-testid=session-says]')
    app.unmount()
    expect(order).toEqual([
      'message',
      'Memory updated',
      'message',
      'message',
      'message',
      'Updating memory…',
      'message',
      'message',
      'unsaved',
      'message',
      'message',
    ])
    // One run of text, with no name in it: the memory was updated, and
    // with no time given, none stands under it.
    expect([...(plaque?.children ?? [])].map((child) => child.getAttribute('data-testid'))).toEqual(['note-says'])
    expect(plaque?.querySelector('bdi')).toBeNull()
    expect(plaque?.parentElement?.querySelector('[data-testid=stamp]')).toBeNull()
  })

  it('says of a failed session what it says of an unsaved one, with its control there, and not again at the end', async () => {
    const made = await clean()
    made.world.unsaved = [
      { id: 'older', wrapped_up_at: '2026-12-08T21:40:03+08:00' },
      { id: 's-1', wrapped_up_at: '2026-12-11T21:40:03+08:00' },
    ]
    await made.store.readUnsaved()
    serving(made, history([['s-1', 3, 0]]), [], { 's-1': 'failed' })
    await made.store.readMessages()
    const { default: ConversationView } = await import('../../src/components/ConversationView.vue')
    const { root, app } = mounted(ConversationView)
    await flush()
    const plaque = root.querySelector('[data-testid=earlier] [data-testid=session-unsaved]')
    const lines = shownTexts(root, '[data-testid=unsaved-says]')
    app.unmount()
    made.world.unsaved = []
    await made.store.readUnsaved()
    expect(plaque?.querySelector('[data-testid=unsaved-says]')?.textContent).toMatch(/^The memory update of Friday 11 December at \d\d:\d\d failed\.$/)
    expect(plaque?.querySelector('button')?.textContent?.trim()).toBe(W.unsaved.retry)
    expect(lines).toHaveLength(2)
    expect(lines.filter((line) => line?.includes('Friday 11 December'))).toHaveLength(1)
  })

  it('offers nothing to tap, answer or send again on an earlier message', async () => {
    const { root, app } = await conversation(history([['s-1', 4, 0]]))
    const controls = root.querySelectorAll('[data-testid=earlier] button, [data-testid=earlier] [data-testid=message-more], [data-testid=earlier] [role=button]').length
    ;(root.querySelector('[data-testid=earlier] [data-testid=user-message] [data-testid=message-text]') as HTMLElement).click()
    ;(root.querySelector('[data-testid=earlier] [data-testid=agent-message] [data-testid=message-text]') as HTMLElement).click()
    await nextTick()
    const menu = root.querySelector('[data-testid=message-menu]')
    const failure = root.querySelector('[data-testid=earlier] [data-testid=message-failure], [data-testid=earlier] [data-testid=message-status]')
    app.unmount()
    expect(controls).toBe(0)
    expect(menu).toBeNull()
    expect(failure).toBeNull()
  })

  it('replaces the line for an empty session', async () => {
    const { root, app } = await conversation(history([['s-1', 4, 0]]))
    const none = root.querySelector('[data-testid=conversation-none]')
    app.unmount()
    expect(none).toBeNull()
  })

  it('says nothing of an empty session after New session until the server has said whether there are earlier messages', async () => {
    const made = await clean()
    made.world.messages = { session: null, messages: [], earlier: { messages: [], sessions: {}, before: null } }
    await made.store.readMessages()
    const { default: ConversationView } = await import('../../src/components/ConversationView.vue')
    const { root, app } = mounted(ConversationView)
    await flush()
    made.store.state.renewing = true
    await nextTick()
    const waiting = root.querySelector('[data-testid=conversation-none]')
    made.store.state.renewing = false
    await nextTick()
    const answered = root.querySelector('[data-testid=conversation-none]')?.textContent
    // Nor of one that cannot be read, whatever the reason, or with none.
    const shut = []
    for (const reason of ['key_missing', '']) {
      made.store.state.shut = reason
      await nextTick()
      shut.push(root.querySelector('[data-testid=conversation-none]'))
    }
    made.store.state.shut = null
    // Nor of one that lacks something that was recorded.
    made.store.state.behind = 'pending'
    await nextTick()
    const behind = root.querySelector('[data-testid=conversation-none]')
    app.unmount()
    expect(waiting).toBeNull()
    expect(answered).toBe(W.conversation.none)
    expect(shut).toEqual([null, null])
    expect(behind).toBeNull()
  })

  it('draws a user’s very first conversation as it did, with nothing earlier', async () => {
    const made = await clean()
    const draw = async (messages: GivenMessages) => {
      made.store.state.earlier = null
      made.world.messages = messages
      await made.store.readMessages()
      const { default: ConversationView } = await import('../../src/components/ConversationView.vue')
      const { root, app } = mounted(ConversationView)
      await flush()
      const html = root.innerHTML
      const seen = { none: root.querySelector('[data-testid=conversation-none]')?.textContent, earlier: root.querySelector('[data-testid=earlier], [data-testid=earlier-more], [data-testid=session-says]'), opening: root.querySelector('[data-testid=opening]') !== null }
      app.unmount()
      return { html, seen }
    }
    const as = await draw({ session: null, messages: [] })
    const nothing = await draw({ session: null, messages: [], earlier: { messages: [], sessions: {}, before: null } })
    expect(nothing.seen).toEqual({ none: W.conversation.none, earlier: null, opening: true })
    expect(nothing.html).toBe(as.html)
  })

  it('draws an earlier reply as its Markdown, its links muted with it', async () => {
    const { root, app } = await conversation([{ session: 's-1', sender: 'agent', text: 'See **the fares** at [the site](https://fares.example.com).', time: at(1) }])
    const strong = root.querySelector('[data-testid=earlier] [data-testid=reply-text] strong')?.textContent
    const link = root.querySelector('[data-testid=earlier] [data-testid=reply-text] a')?.getAttribute('href')
    app.unmount()
    expect(strong).toBe('the fares')
    expect(link).toBe('https://fares.example.com')
  })
})

describe('its entry in the log', () => {
  const says = (fields: Record<string, LogValue>) =>
    plain(
      sentenceOf({
        id: 1,
        time: '2026-12-12T07:52:00.000+08:00',
        level: 'debug',
        component: 'api_server',
        name: 'memory.consolidation_state',
        message_id: null,
        session: 'yesterday',
        task: null,
        duration_ms: 2,
        outcome: 'ok',
        repeated: 1,
        last_time: null,
        fields: Object.entries(fields),
      }),
    )

  it('says whether the session was wrapped up and what the memory says of it', () => {
    expect(says({ wrapped: false })).toBe('Checked the memory update of a session: the session was not closed.')
    expect(says({ wrapped: true, result: 'done' })).toBe('Checked the memory update of a session: done.')
    expect(says({ wrapped: true, result: 'pending' })).toBe('Checked the memory update of a session: in progress.')
    expect(says({ wrapped: true, result: 'failed' })).toBe('Checked the memory update of a session: failed.')
    expect(says({ wrapped: true })).toBe('Checked the memory update of a session.')
  })
})

describe('the App’s notes, as a screen reader hears them', () => {
  // Each as it was at d3f8ef6: a note of one line alone is a paragraph, and
  // its words, where they have a handle, a span in it; a request's note and
  // an unsaved session's hold their line as a paragraph, with what stands
  // under it.
  const tags = (root: Element, note: string) => {
    const element = root.querySelector(`[data-testid=${note}]`)
    return element ? [element.localName, ...[...element.querySelectorAll('[data-testid$=-says]')].map((says) => `${says.getAttribute('data-testid')} ${says.localName}`)] : null
  }

  it('draws a session’s note, the newest messages’ note and the empty conversation’s as paragraphs, a request’s note and an unsaved session’s as groups', async () => {
    const ended = await conversation(history([['s-1', 4, 0]]), TODAY)
    const session = tags(ended.root, 'session-says')
    ended.app.unmount()
    // The note is over the thousand messages held, whichever are drawn.
    drawn.most = 2
    const newest = Array.from({ length: 1000 }, (_, index): ServerMessage => ({ id: index % 2 ? null : `n${index}`, sender: index % 2 ? 'agent' : 'user', text: `Message ${index + 1}`, time: at(index) }))
    const many = await conversation([], newest)
    many.made.store.state.notes.push({ key: 'n-retried', after: null, code: 'retried', lead: 'Retried.', doing: [], thing: null, saved: [], request: null, refused: false })
    many.made.store.state.unsaved = [{ id: 's-unsaved', wrapped_up_at: at(5) }]
    await nextTick()
    const seen = { session, newest: tags(many.root, 'newest-note'), request: tags(many.root, 'note-line'), unsaved: tags(many.root, 'unsaved') }
    many.app.unmount()
    many.made.store.state.unsaved = []
    const empty = await conversation([])
    const none = tags(empty.root, 'conversation-none')
    empty.app.unmount()
    expect({ ...seen, none }).toEqual({
      session: ['p', 'note-says span'],
      newest: ['p', 'note-says span'],
      none: ['p'],
      request: ['div', 'note-says p'],
      unsaved: ['div', 'unsaved-says p'],
    })
  })
})
