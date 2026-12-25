// A reply that was ended before it was whole, as the App says it: the words
// that were read stay, with a line under them that says why it ended; and a
// message of which nothing was kept says it where a failure is said, with
// Resend on the device that sent it. Each sentence from the stream, and from
// the server's messages, as after a reload or on another device, in the open
// session and among the earlier messages.

import { createApp, nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { send, type Outcome, type ServerMessage } from '../../src/lib/api'
import { buildEntries, earlierRuns } from '../../src/lib/conversation'
import { attached } from './attached'
import { fake, settle } from './fake'
import { named } from './named'

const KEPT = {
  stopped: 'This reply was stopped. Any changes the agent made remain.',
  silent: 'The agent stopped responding, so this reply is incomplete. Any changes it made remain.',
  timed_out: 'The agent reached the time limit, so this reply is incomplete. Any changes it made remain.',
  server_stopped: 'The server stopped, so this reply is incomplete. Any changes the agent made remain.',
}
const NOTHING_KEPT = {
  stopped: 'This message was stopped before a reply. Any changes the agent made remain.',
  silent: 'The agent stopped responding, so this message has no reply. Any changes it made remain.',
  timed_out: 'The agent reached the time limit, so this message has no reply. Any changes it made remain.',
  server_stopped: 'The server stopped, so this message has no reply. Any changes the agent made remain.',
}
type Cause = keyof typeof KEPT
const CAUSES = Object.keys(KEPT) as Cause[]

// The store the view draws from, a new one for each test.
const held = vi.hoisted(() => ({ fake: null as null | ReturnType<typeof import('./fake')['fake']> }))
vi.mock('../../src/app', () => ({
  get store() {
    return held.fake!.store
  },
  get api() {
    return held.fake!.api
  },
}))

let made: ReturnType<typeof fake>
beforeEach(() => {
  made = held.fake = fake()
  made.store.state.names = named()
  made.store.state.phase = 'ready'
})
afterEach(() => {
  document.body.innerHTML = ''
})

// What the page says of each message, oldest first, down to the lines that
// stand under it; and the buttons a failure has.
async function page() {
  const { default: ConversationView } = await import('../../src/components/ConversationView.vue')
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp(ConversationView)
  app.mount(root)
  await nextTick()
  const said = [...root.querySelectorAll('[data-testid=message-text], [data-testid=message-failure], [data-testid=reply-ended]')].map((each) => ({
    what: each.getAttribute('data-testid'),
    says: (each.querySelector('p')?.textContent ?? each.textContent ?? '').replace(/^(You|Rowan): /, '').trim(),
    buttons: [...each.querySelectorAll('button')].map((button) => button.textContent?.trim()),
    alert: each.getAttribute('role'),
  }))
  app.unmount()
  return said
}
const lines = (said: Awaited<ReturnType<typeof page>>) => said.filter((each) => each.what !== 'message-text')

const T = ['2026-12-25T10:00:00.000+08:00', '2026-12-25T10:00:01.000+08:00']
const asked = (ended: string | null = null): ServerMessage => ({ id: 'id1', sender: 'user', text: 'Plan the trip', time: T[0], ended })
const replied = (ended: string | null = null, text = 'The 08:12 '): ServerMessage => ({ id: null, sender: 'agent', text, time: T[1], ended })

// Sends a message whose reply streams `text` and is then ended.
async function ends(ended: string | null, text: string, given: Partial<Extract<Outcome, { kind: 'reply' }>> = {}) {
  made.world.steps.push((_id, _text, handlers) => {
    handlers.started?.()
    if (text) handlers.text?.(text)
    return { kind: 'reply', text, contextTokens: 5, contextWindow: 100, ...(ended === null ? {} : { ended }), ...given }
  })
  made.store.send('Plan the trip')
  await settle()
}

describe('a reply that was ended', () => {
  for (const cause of CAUSES) {
    it(`keeps its words, with why under them, on the device it was told to: ${cause}`, async () => {
      await ends(cause, 'The 08:12 ')
      expect(made.store.state.pending[0]).toMatchObject({ status: 'answered', reply: 'The 08:12 ', failure: null })
      expect(await page()).toMatchObject([
        { what: 'message-text', says: 'Plan the trip' },
        { what: 'message-text', says: 'The 08:12' },
        { what: 'reply-ended', says: KEPT[cause], buttons: [] },
      ])
    })

    it(`keeps them after a reload and on another device: ${cause}`, async () => {
      made.world.messages = { session: 's1', messages: [replied(cause), asked()] }
      await made.store.readMessages()
      expect(await page()).toMatchObject([{ says: 'Plan the trip' }, { says: 'The 08:12' }, { what: 'reply-ended', says: KEPT[cause] }])
    })

    it(`says of a message of which nothing was kept why, and sends it again with the same ID: ${cause}`, async () => {
      await ends(cause, '')
      expect(made.store.state.pending[0]).toMatchObject({ status: 'failed', failure: { sentence: NOTHING_KEPT[cause], action: 'send_again' } })
      expect(await page()).toMatchObject([
        { says: 'Plan the trip' },
        // The conversation's one status says it to who cannot see it.
        { what: 'message-failure', says: NOTHING_KEPT[cause], buttons: ['Resend'], alert: null },
      ])
      made.store.sendAgain(made.store.state.pending[0])
      await settle()
      expect(made.sent.map((each) => each.id)).toEqual(['id1', 'id1'])
      expect(made.store.state.pending[0]).toMatchObject({ status: 'answered', failure: null })
      expect(lines(await page())).toEqual([])
    })

    it(`says it after a reload and on another device, with nothing to press: ${cause}`, async () => {
      made.world.messages = { session: 's1', messages: [asked(cause)] }
      await made.store.readMessages()
      expect(await page()).toMatchObject([
        { says: 'Plan the trip' },
        // It is no news there, and a screen reader is told no alarm.
        { what: 'message-failure', says: NOTHING_KEPT[cause], buttons: [], alert: null },
      ])
    })
  }

  it('says it among the earlier messages as it did in the open session', async () => {
    const sessions = { s0: { consolidation: null, wrapped_up_at: null } }
    made.world.messages = {
      session: 's1',
      messages: [],
      earlier: { sessions, before: null, messages: [{ ...asked('silent'), id: 'e2' }, replied('stopped'), { ...asked(), id: 'e1' }].map((each) => ({ ...each, id: each.id ?? undefined, session: 's0', ended: each.ended ?? undefined })) },
    }
    await made.store.readMessages()
    expect(await page()).toMatchObject([
      { says: 'Plan the trip' },
      { says: 'The 08:12' },
      { what: 'reply-ended', says: KEPT.stopped },
      { says: 'Plan the trip' },
      { what: 'message-failure', says: NOTHING_KEPT.silent, buttons: [], alert: null },
    ])
  })

  it('keeps the line of a message as its session is wrapped up, and learns one it had not heard of', async () => {
    const page0 = (ended: string | undefined) => ({ sessions: { s1: { consolidation: null, wrapped_up_at: null } }, before: null, messages: [{ session: 's1', sender: 'user' as const, text: 'Plan the trip', time: T[0], id: 'id1', ended }] })
    for (const before of ['stopped', null]) {
      made = held.fake = fake()
      made.world.messages = { session: 's1', messages: [asked(before)] }
      await made.store.readMessages()
      made.world.messages = { session: null, messages: [], earlier: page0('stopped') }
      await made.store.readMessages()
      expect(earlierRuns(made.store.state.earlier!.messages)[0].entries).toMatchObject([{ failure: { sentence: NOTHING_KEPT.stopped, action: null } }])
    }
  })

  // An earlier page, its messages the newest first, as the server gives one.
  const earlier = (...messages: Array<ServerMessage & { session: string }>) => ({
    sessions: Object.fromEntries(messages.map((each) => [each.session, { consolidation: null, wrapped_up_at: null }])),
    before: null,
    messages: messages.map(({ id, ended, ...each }) => ({ ...each, id: id ?? undefined, ended: ended ?? undefined })),
  })
  const earlierLines = async () => lines(await page()).map((each) => each.says)

  it('learns of an earlier message how it was ended, where that is told only once it had been read', async () => {
    const told = (ended: string | null) => earlier({ ...replied(ended), session: 's0' }, { ...asked(), session: 's0' })
    made.world.messages = { session: null, messages: [], earlier: told(null) }
    await made.store.readMessages()
    expect(await earlierLines()).toEqual([])
    made.world.messages = { session: null, messages: [], earlier: told('stopped') }
    await made.store.readMessages()
    expect(await earlierLines()).toEqual([KEPT.stopped])
  })

  it('keeps the line of a message of a session that closes, though the page of earlier ones no longer reaches it', async () => {
    const before = { ...asked(), id: 'e0', text: 'Good morning.', session: 's0' }
    const last = { ...asked(), id: 'id2', text: 'And the hotel?' }
    made.world.messages = { session: 's1', messages: [last, replied('silent'), asked()], earlier: earlier(before) }
    await made.store.readMessages()
    made.world.messages = { session: null, messages: [], earlier: earlier({ ...last, session: 's1' }) }
    await made.store.readMessages()
    expect(made.store.state.earlier!.messages.map((each) => each.text)).toEqual(['Good morning.', 'Plan the trip', 'The 08:12 ', 'And the hotel?'])
    expect(await earlierLines()).toEqual([KEPT.silent])
  })

  it('shows no line for a word it does not know, whatever was kept', async () => {
    for (const word of ['abducted', 'constructor', 'toString', '']) {
      made = held.fake = fake()
      made.store.state.names = named()
      await ends(word, 'The 08:12 ')
      expect(lines(await page())).toEqual([])
      made.world.messages = { session: 's1', messages: [asked(word)] }
      await made.store.readMessages()
      made.store.state.pending = []
      expect(lines(await page())).toEqual([])
    }
  })

  it('is no line of a whole reply', async () => {
    await ends(null, 'The 08:12 is booked.')
    expect(lines(await page())).toEqual([])
  })

  it('leaves the words on the screen, drawn to the last piece, as it ends', async () => {
    let end = (_outcome: Outcome) => {}
    let say = (_piece: string) => {}
    made.world.steps.push((_id, _text, handlers) => {
      handlers.started?.()
      say = (piece) => handlers.text?.(piece)
      return new Promise((resolve) => (end = resolve))
    })
    made.store.send('Plan the trip')
    await settle()
    say('The 08:12 ')
    // Not drawn yet: it waits for its turn.
    say('from Pisa, th')
    const drawn = () => buildEntries(made.store.state.server, made.store.state.pending, []).at(-1)
    expect(drawn()).toMatchObject({ type: 'agent', text: 'The 08:12 ', streaming: true })
    end({ kind: 'reply', text: 'The 08:12 from Pisa, th', contextTokens: null, contextWindow: null, ended: 'timed_out' })
    await settle()
    expect(drawn()).toMatchObject({ type: 'agent', text: 'The 08:12 from Pisa, th', streaming: false, ended: KEPT.timed_out })
  })

  it('keeps a reply that has files and no words', async () => {
    const file = attached({ id: 'f1', name: 'plan.md', media_type: 'text/markdown', bytes: 9, width: null, height: null, direction: 'presented' })
    made.world.steps.push((_id, _text, handlers) => {
      handlers.started?.()
      handlers.file?.(file)
      return { kind: 'reply', text: '', contextTokens: null, contextWindow: null, ended: 'stopped' }
    })
    made.store.send('Plan the trip')
    await settle()
    expect(made.store.state.pending[0]).toMatchObject({ status: 'answered', failure: null, presented: [file] })
    expect(lines(await page())).toMatchObject([{ what: 'reply-ended', says: KEPT.stopped }])
  })

  it('leaves the context as it was where the agent was ended before it gave its two numbers', async () => {
    await ends(null, 'Booked.')
    for (const [tokens, window, shown] of [
      [null, null, { tokens: 5, window: 100 }],
      [7, null, { tokens: 5, window: 100 }],
      [7, 100, { tokens: 7, window: 100 }],
    ] as const) {
      await ends('stopped', 'And', { contextTokens: tokens, contextWindow: window })
      expect(made.store.state.context).toEqual(shown)
    }
  })

  it('says nothing of an earlier run of a message while it is being answered again', async () => {
    made.world.messages = { session: 's1', messages: [asked('stopped')], answering: 'id1' }
    await made.store.readMessages()
    expect(lines(await page())).toEqual([])
  })
})

describe('the stream of a reply', () => {
  const answer = (event: string) =>
    send(async () => new Response(`event: reply\ndata: ${event}\n\n`, { headers: { 'Content-Type': 'text/event-stream' } }), 'id1', 'Hi', [], {})

  it('says how it was ended, and nothing of it where it was whole', async () => {
    const reply = { kind: 'reply', text: 'The', contextTokens: null, contextWindow: null }
    expect(await answer('{"text": "The", "context_tokens": null, "context_window": null, "ended": "silent"}')).toEqual({ ...reply, ended: 'silent' })
    for (const ended of ['null', '7', '["stopped"]']) {
      expect(await answer(`{"text": "The", "context_tokens": null, "context_window": null, "ended": ${ended}}`)).toEqual(reply)
    }
  })
})
