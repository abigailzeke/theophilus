// A reply that was ended before it was whole, as the App says it: the words
// that were read stay, with a line under them, in the reply's own element, that
// says why it ended; and of a message of which nothing was kept the line stands
// in that one's, with Resend under it on the device that sent it. Each line has
// a mark, a weight and an ink of its own, by the server's word, and no role.
// Each from the stream, and from the server's messages, as after a reload or on
// another device, in the open session and among the earlier messages. And while
// it is being stopped the line says that, with the mark it will keep, in place
// of the dots and of "Sending…".

import { createApp, nextTick } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { send, type Outcome, type ServerMessage, type StreamHandlers } from '../../src/lib/api'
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
// The mark, by the name its icon now has, the weight and the ink of each.
const LOOK = {
  stopped: ['circle-stop', 'light', 'muted-foreground'],
  silent: ['circle-exclamation-point', 'medium', 'destructive'],
  timed_out: ['timer-off', 'medium', 'warning'],
  server_stopped: ['server-off', 'medium', 'warning'],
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
// stand under it, each with its look and in whose element it stands; and the
// buttons a failure has.
async function page() {
  const { default: ConversationView } = await import('../../src/components/ConversationView.vue')
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp(ConversationView)
  app.mount(root)
  await nextTick()
  const said = [...root.querySelectorAll('[data-testid=message-text], [data-testid=message-status], [data-testid=typing], [data-testid=message-failure], [data-testid=reply-ended]')].map((each) => {
    const classes = [...each.classList]
    const marks = [...(each.querySelector('svg')?.classList ?? [])]
    return {
      what: each.getAttribute('data-testid'),
      says: (each.textContent ?? '').replace(/^(You|Rowan): /, '').trim(),
      buttons: [...each.querySelectorAll('button')].map((button) => button.textContent?.trim()),
      alert: each.getAttribute('role'),
      ...(each.getAttribute('data-testid') === 'reply-ended' && {
        look: [marks.find((name) => /^lucide-.*(?<!-icon)$/.test(name))?.replace('lucide-', ''), classes.includes('font-medium') ? 'medium' : 'light', classes.find((name) => /^text-(?!sm|right)/.test(name))?.replace('text-', '')],
        of: each.parentElement?.getAttribute('data-testid'),
        place: each.hasAttribute('data-place'),
      }),
    }
  })
  app.unmount()
  return said
}
const line = (cause: Cause, isKept: boolean) => ({ what: 'reply-ended', says: (isKept ? KEPT : NOTHING_KEPT)[cause], buttons: [], alert: null, look: LOOK[cause], of: isKept ? 'agent-message' : 'user-message', place: false })
const RESEND = { what: 'message-failure', says: 'Resend', buttons: ['Resend'], alert: null }
const lines = (said: Awaited<ReturnType<typeof page>>) => said.filter((each) => each.what === 'message-failure' || each.what === 'reply-ended')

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
        line(cause, true),
      ])
    })

    it(`keeps them after a reload and on another device: ${cause}`, async () => {
      made.world.messages = { session: 's1', messages: [replied(cause), asked()] }
      await made.store.readMessages()
      expect(await page()).toMatchObject([{ says: 'Plan the trip' }, { says: 'The 08:12' }, line(cause, true)])
    })

    it(`says of a message of which nothing was kept why, and sends it again with the same ID: ${cause}`, async () => {
      await ends(cause, '')
      expect(made.store.state.pending[0]).toMatchObject({ status: 'failed', ended: cause, failure: { sentence: null, action: 'send_again' } })
      // The conversation's one status says it to who cannot see it.
      expect(await page()).toMatchObject([{ says: 'Plan the trip' }, line(cause, false), RESEND])
      made.store.sendAgain(made.store.state.pending[0])
      await settle()
      expect(made.sent.map((each) => each.id)).toEqual(['id1', 'id1'])
      expect(made.store.state.pending[0]).toMatchObject({ status: 'answered', failure: null })
      expect(lines(await page())).toEqual([])
    })

    it(`says it after a reload and on another device, with nothing to press: ${cause}`, async () => {
      made.world.messages = { session: 's1', messages: [asked(cause)] }
      await made.store.readMessages()
      expect(await page()).toMatchObject([{ says: 'Plan the trip' }, line(cause, false)])
    })

    it(`says it among the earlier messages as it did in the open session, of either: ${cause}`, async () => {
      const sessions = { s0: { consolidation: null, wrapped_up_at: null } }
      made.world.messages = {
        session: 's1',
        messages: [],
        earlier: { sessions, before: null, messages: [{ ...asked(cause), id: 'e2' }, replied(cause), { ...asked(), id: 'e1' }].map((each) => ({ ...each, id: each.id ?? undefined, session: 's0', ended: each.ended ?? undefined })) },
      }
      await made.store.readMessages()
      expect(await page()).toMatchObject([{ says: 'Plan the trip' }, { says: 'The 08:12' }, line(cause, true), { says: 'Plan the trip' }, line(cause, false)])
    })
  }

  it('keeps the line of a message as its session is wrapped up, and learns one it had not heard of', async () => {
    const page0 = (ended: string | undefined) => ({ sessions: { s1: { consolidation: null, wrapped_up_at: null } }, before: null, messages: [{ session: 's1', sender: 'user' as const, text: 'Plan the trip', time: T[0], id: 'id1', ended }] })
    for (const before of ['stopped', null]) {
      made = held.fake = fake()
      made.world.messages = { session: 's1', messages: [asked(before)] }
      await made.store.readMessages()
      made.world.messages = { session: null, messages: [], earlier: page0('stopped') }
      await made.store.readMessages()
      expect(earlierRuns(made.store.state.earlier!.messages)[0].entries).toMatchObject([{ failure: null, ended: 'stopped' }])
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
    expect(drawn()).toMatchObject({ type: 'agent', text: 'The 08:12 from Pisa, th', streaming: false, ended: 'timed_out' })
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

describe('a reply that is being stopped', () => {
  const stopping = (of: 'user-message' | 'agent-message') => ({ what: 'reply-ended', says: 'Stopping…', buttons: [], alert: null, look: LOOK.stopped, of, place: false })

  // Sends a message whose reply is told as far as `tell` does, and presses Stop.
  async function stopped(tell: (handlers: StreamHandlers) => void) {
    let end = (_outcome: Outcome) => {}
    made.world.steps.push((_id, _text, handlers) => {
      tell(handlers)
      return new Promise((resolve) => (end = resolve))
    })
    made.store.send('Plan the trip')
    await settle()
    const before = await page()
    await made.store.stop()
    const during = await page()
    end({ kind: 'reply', text: '', contextTokens: null, contextWindow: null, ended: 'stopped' })
    await settle()
    return { before, during, after: await page() }
  }

  it('says so under what is drawn of it, in place of the dots', async () => {
    const { before, during } = await stopped((handlers) => {
      handlers.started?.()
      handlers.text?.('The 08:12 is booked.')
    })
    expect(before).toMatchObject([{ says: 'Plan the trip' }, { what: 'message-text' }, { what: 'typing' }])
    expect(during).toMatchObject([{ says: 'Plan the trip' }, { what: 'message-text', says: 'The 08:12 is booked.' }, stopping('agent-message')])
  })

  it('says so under the user’s message where nothing of it is drawn, in place of the dots, and then why', async () => {
    const { before, during, after } = await stopped((handlers) => handlers.started?.())
    expect(before).toMatchObject([{ says: 'Plan the trip' }, { what: 'message-text' }, { what: 'typing' }])
    expect(during).toMatchObject([{ says: 'Plan the trip' }, stopping('user-message')])
    expect(after).toMatchObject([{ says: 'Plan the trip' }, line('stopped', false), RESEND])
  })

  it('says so in place of “Sending…” where the server had yet to record the message', async () => {
    const { before, during } = await stopped(() => {})
    expect(before).toMatchObject([{ says: 'Plan the trip' }, { what: 'message-status', says: 'Sending…' }])
    expect(during).toMatchObject([{ says: 'Plan the trip' }, stopping('user-message')])
  })

  it('says so under the user’s message on a device that only reads, in place of the dots', async () => {
    made.world.messages = { session: 's1', messages: [asked()], answering: 'id1' }
    await made.store.readMessages()
    const before = await page()
    await made.store.stop()
    expect(before).toMatchObject([{ says: 'Plan the trip' }, { what: 'message-text' }, { what: 'typing' }])
    expect(await page()).toMatchObject([{ says: 'Plan the trip' }, stopping('user-message')])
  })
})

describe('the time of a message that was stopped with nothing kept', () => {
  it('stands over the line from the press to the end, once the server has recorded it, and not before', async () => {
    const RECORDED = '2026-12-25T10:00:00.000+08:00'
    const seen = []
    for (const isRecorded of [true, false]) {
      made = held.fake = fake()
      made.store.state.names = named()
      let end = (_outcome: Outcome) => {}
      made.world.steps.push((_id, _text, handlers) => {
        if (isRecorded) handlers.recorded?.('user', RECORDED)
        if (isRecorded) handlers.started?.()
        return new Promise((resolve) => (end = resolve))
      })
      made.store.send('Plan the trip')
      await settle()
      await made.store.stop()
      const during = await stamps()
      end({ kind: 'reply', text: '', contextTokens: null, contextWindow: null, ended: 'stopped' })
      await settle()
      seen.push([during, await stamps()])
    }
    const at = new Date(RECORDED).toISOString()
    expect(seen).toEqual([[[at], [at]], [[], []]])
  })
  // The time under each message, as its element has it.
  async function stamps() {
    const { default: ConversationView } = await import('../../src/components/ConversationView.vue')
    const root = document.createElement('div')
    const app = createApp(ConversationView)
    app.mount(root)
    await nextTick()
    const found = [...root.querySelectorAll('[data-testid=stamp] time')].map((time) => time.getAttribute('datetime'))
    app.unmount()
    return found
  }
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
