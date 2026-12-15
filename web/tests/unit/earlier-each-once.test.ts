// The whole conversation readable from the App: places where an earlier
// message could be shown twice, or the earlier messages already read lost.

import { describe, expect, it } from 'vitest'
import type { EarlierMessage, ServerMessage } from '../../src/lib/api'
import { buildEntries, earlierRuns } from '../../src/lib/conversation'
import { fake, settle, type GivenPage } from './fake'

const START = Date.UTC(2026, 11, 9, 21)
const at = (minutes: number) => new Date(START + minutes * 60000).toISOString()

function fresh() {
  const made = fake()
  made.store.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines', photo: null }
  return made
}

// Messages of one session, oldest first, a minute apart from the minute
// given.
function run(session: string, count: number, from: number): EarlierMessage[] {
  return Array.from({ length: count }, (_, index) => ({
    session,
    sender: index % 2 ? 'agent' : 'user',
    text: `${session}, message ${index + 1}`,
    time: at(from + index),
  }))
}

// Thirty to a page, newest first, each page with the cursor of the next.
function pagesOf(said: EarlierMessage[], prefix: string): GivenPage[] {
  const newest = [...said].reverse()
  const pages: GivenPage[] = []
  for (let start = 0; start < newest.length; start += 30) {
    const messages = newest.slice(start, start + 30)
    const sessions = Object.fromEntries(messages.map((message) => [message.session, { consolidation: 'done' as const, wrapped_up_at: null }]))
    pages.push({ messages, sessions, before: start + 30 < newest.length ? `${prefix}${pages.length + 1}` : null })
  }
  return pages
}

function serve(made: ReturnType<typeof fake>, said: EarlierMessage[], open: ServerMessage[], session: string | null, prefix: string) {
  const pages = pagesOf(said, prefix)
  made.world.messages = { session, messages: [...open].reverse(), earlier: pages[0] }
  made.world.pages = { ...made.world.pages, ...Object.fromEntries(pages.slice(1).map((page, index) => [`${prefix}${index + 1}`, page])) }
}

async function readAll(made: ReturnType<typeof fake>) {
  for (let pressed = 0; made.store.state.earlier?.before; pressed += 1) {
    await made.store.readEarlier()
    if (pressed > 50) throw new Error('the pages never end')
  }
}

describe('the earlier messages, each shown once', () => {
  it('shows a message of the session before once, when its reply failed and the session was wrapped up on another device', async () => {
    const made = fresh()
    const before = run('s-1', 6, 0)
    // The open session, s-2, holds the user's message, recorded, whose
    // reply failed.
    const asked: ServerMessage = { id: 'id1', sender: 'user', text: 'Is the Uffizi open early on a Sunday?', time: at(24 * 60) }
    serve(made, before, [], 's-2', 'a')
    await made.store.readMessages()
    made.world.steps.push(() => ({ kind: 'error', error: 'call_failed', message: 'The provider’s call failed.' }))
    made.store.send(asked.text)
    await settle()
    serve(made, before, [asked], 's-2', 'a')
    await made.store.readMessages()
    expect(made.store.state.pending.map((pending) => pending.status)).toEqual(['failed'])
    // The Scheduler, at the hour a day starts, or New session on another
    // device, wraps s-2 up: its message is now an earlier one.
    serve(made, [...before, { session: 's-2', sender: 'user', text: asked.text, time: asked.time }], [], null, 'b')
    await made.store.refresh()
    const earlier = earlierRuns(made.store.state.earlier?.messages ?? []).flatMap((each) => each.entries)
    const open = buildEntries(made.store.state.server, made.store.state.pending, made.store.state.notes)
    const shown = [...earlier, ...open].filter((entry) => entry.type === 'user' && entry.text === asked.text)
    // Once, muted among the earlier messages, and never again in the open
    // session with "Send again".
    expect(shown.length).toBe(1)
    expect(open.some((entry) => entry.type === 'user' && entry.pending !== null)).toBe(false)
  })

  it('keeps the pages already read when an open session of thirty messages or more is wrapped up on another device', async () => {
    const made = fresh()
    const before = [...run('s-1', 40, 0), ...run('s-2', 40, 24 * 60), ...run('s-3', 40, 2 * 24 * 60)]
    const open = run('s-4', 35, 3 * 24 * 60)
    const openOnServer: ServerMessage[] = open.map((message, index) => ({ id: message.sender === 'user' ? `o${index}` : null, sender: message.sender, text: message.text, time: message.time }))
    serve(made, before, openOnServer, 's-4', 'a')
    await made.store.readMessages()
    // The reader goes back to the conversation's first message.
    await readAll(made)
    expect(made.store.state.earlier?.messages.length).toBe(120)
    // s-4 is wrapped up elsewhere, and none is open: the first page is the
    // newest thirty, all of them s-4's.
    serve(made, [...before, ...open], [], null, 'b')
    await made.store.refresh()
    // Every message this device had read is still there, s-4's with them,
    // once each, and the reader's place with them.
    expect(made.store.state.earlier?.messages[0]).toEqual(before[0])
    expect(made.store.state.earlier?.messages.length).toBe(155)
  })

  it('holds two messages that differ only in being two, at a page’s edge', async () => {
    const made = fresh()
    // A user who says "Yes." twice, which the server recorded in the same
    // millisecond, the pages falling between the two.
    const said = run('s-1', 58, 0)
    const twice: EarlierMessage = { session: 's-1', sender: 'user', text: 'Yes.', time: at(100) }
    const all = [...said.slice(0, 29), twice, twice, ...said.slice(29)].map((message, index) => (index >= 31 ? { ...message, time: at(200 + index) } : message))
    serve(made, all, [], 's-2', 'a')
    await made.store.readMessages()
    await readAll(made)
    expect(made.store.state.earlier?.messages.length).toBe(all.length)
  })
})
