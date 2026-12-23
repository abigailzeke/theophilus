// The agent's first words in the App: read from GET /api/first-words as
// they stream, watched when the conversation says they are being written,
// drawn as any message of the agent's is, with Send held as during any
// reply, and gone when nothing was recorded, so that the user writes.

import { describe, expect, it } from 'vitest'
import { firstWords, type StreamHandlers } from '../../src/lib/api'
import { buildEntries } from '../../src/lib/conversation'
import { plain } from '../../src/lib/grants'
import { PARTS, sentenceOf, type LogEntry, type LogValue } from '../../src/lib/log'
import { DRAW_EVERY, STREAM_SILENCE, WORDS_AGAIN } from '../../src/lib/store'
import { W } from '../../src/lib/words'
import { fake, settle, type GivenMessages } from './fake'

const WORDS = 'Good evening, Ana. I am Lark. How would you like me to be?'
const SAID = { id: 'first_words', sender: 'agent' as const, text: WORDS, time: '2026-12-12T18:06:00.000+08:00' }

function streamOf(text: string): ReadableStream<Uint8Array> {
  const encoder = new TextEncoder()
  return new ReadableStream({
    start(controller) {
      controller.enqueue(encoder.encode(text))
      controller.close()
    },
  })
}

function served(text: string, status = 200, type = 'text/event-stream; charset=utf-8') {
  const asked: Array<{ path: string; init: RequestInit | undefined }> = []
  const fetcher = (async (path: string, init?: RequestInit) => {
    asked.push({ path, init })
    return new Response(status === 200 ? streamOf(text) : text, { status, headers: { 'Content-Type': type } })
  }) as typeof fetch
  return { fetcher, asked }
}

describe('the watch of the first words, as it is read', () => {
  it('asks GET /api/first-words and gives each piece, then the reply', async () => {
    const { fetcher, asked } = served(
      ': keep-alive\n\nevent: text\ndata: {"text": "Good evening, "}\n\nevent: text\ndata: {"text": "Ana."}\n\n' +
        'event: reply\ndata: {"text": "Good evening, Ana.", "context_tokens": 9000, "context_window": 200000}\n\n',
    )
    const pieces: string[] = []
    const outcome = await firstWords(fetcher, { text: (piece) => pieces.push(piece) })
    expect(asked[0].path).toBe('/api/first-words')
    expect(asked[0].init?.method).toBe('GET')
    expect(asked[0].init?.body).toBeUndefined()
    expect(pieces).toEqual(['Good evening, ', 'Ana.'])
    expect(outcome).toEqual({ kind: 'reply', text: 'Good evening, Ana.', contextTokens: 9000, contextWindow: 200000 })
  })

  it('ends with none, with an error, or broken, as the stream ends', async () => {
    expect(await firstWords(served('event: none\ndata: {}\n\n').fetcher, {})).toEqual({ kind: 'none' })
    expect(await firstWords(served('event: error\ndata: {"error": "call_failed", "message": "Failed."}\n\n').fetcher, {})).toEqual({
      kind: 'error',
      error: 'call_failed',
      message: 'Failed.',
    })
    expect(await firstWords(served('event: text\ndata: {"text": "Good"}\n\n').fetcher, {})).toEqual({ kind: 'broken' })
    expect(await firstWords(served('{"error": "not_found", "message": "No."}', 404, 'application/json').fetcher, {})).toEqual({
      kind: 'refused',
      status: 404,
      error: 'not_found',
      message: 'No.',
    })
  })
})

function writing(world: { messages: GivenMessages }) {
  world.messages = { session: null, messages: [], first_words: true }
}

function done(world: { messages: GivenMessages }) {
  world.messages = { session: 's1', messages: [SAID], context_tokens: 9000, context_window: 200000, first_words: false }
}

describe('the first words in the conversation', () => {
  it('are watched when the conversation says they are being written, with Send held, and drawn as they come', async () => {
    const { store, world, calls, advance, sent } = fake()
    writing(world)
    let stream: StreamHandlers = {}
    let end: (value: { kind: 'reply'; text: string; contextTokens: number; contextWindow: number }) => void = () => {}
    world.words.push((handlers) => {
      stream = handlers
      return new Promise((resolve) => (end = resolve))
    })
    await store.readMessages()
    await settle()
    expect(calls.firstWords).toBe(1)
    expect(store.state.streaming).toBe(true)
    expect(store.state.firstWords).toEqual({ text: '', done: false })
    stream.text?.('Good evening, ')
    advance(DRAW_EVERY)
    stream.text?.('Ana. ')
    advance(DRAW_EVERY)
    expect(store.state.firstWords?.text).toBe('Good evening, Ana. ')
    const entries = buildEntries(store.state.server, store.state.pending, store.state.notes, store.state.firstWords)
    expect(entries).toEqual([{ type: 'agent', key: 'first-words', text: 'Good evening, Ana. ', streaming: true, empty: false, about: null }])
    // Send is held, as during any reply.
    store.send('Calm, please.')
    expect(sent).toEqual([])
    // A second reading while they are written watches nothing more.
    await store.readMessages()
    await settle()
    expect(calls.firstWords).toBe(1)

    done(world)
    end({ kind: 'reply', text: WORDS, contextTokens: 9000, contextWindow: 200000 })
    await settle()
    expect(store.state.streaming).toBe(false)
    expect(store.state.firstWords).toBeNull()
    expect(store.state.server).toEqual([SAID])
    expect(store.state.context).toEqual({ tokens: 9000, window: 200000 })
    const after = buildEntries(store.state.server, store.state.pending, store.state.notes, store.state.firstWords)
    expect(after.map((entry) => entry.type)).toEqual(['agent'])
    store.send('Calm, please.')
    await settle()
    expect(sent.map((each) => each.text)).toEqual(['Calm, please.'])
  })

  it('are watched after the names are confirmed, as the conversation is read', async () => {
    const { store, world, calls } = fake()
    writing(world)
    world.words.push(() => {
      done(world)
      return { kind: 'reply', text: WORDS, contextTokens: 9000, contextWindow: 200000 }
    })
    await store.confirmNames('Ana', 'Lark')
    await settle()
    expect(calls.firstWords).toBe(1)
    expect(store.state.server).toEqual([SAID])
    expect(store.state.streaming).toBe(false)
  })

  it('when they fail, leave the empty conversation, and the user writes', async () => {
    const { store, world, sent } = fake()
    writing(world)
    world.words.push((handlers) => {
      handlers.text?.('Good eve')
      world.messages = { session: null, messages: [], first_words: false }
      return { kind: 'error', error: 'provider_unavailable', message: 'The provider could not be reached.' }
    })
    await store.readMessages()
    await settle()
    expect(store.state.firstWords).toBeNull()
    expect(store.state.streaming).toBe(false)
    expect(store.state.server).toEqual([])
    expect(buildEntries(store.state.server, store.state.pending, store.state.notes, store.state.firstWords)).toEqual([])
    store.send('Hello?')
    await settle()
    expect(sent.map((each) => each.text)).toEqual(['Hello?'])
  })

  it('when a name changed under them, drop the pieces as void and watch the words written again', async () => {
    const { store, world, calls, advance } = fake()
    writing(world)
    const renamed = 'Good evening, Ana. I am Quill. How would you like me to be?'
    let seen = ''
    world.words.push((handlers) => {
      handlers.text?.('Good evening, Ana. I am Lark.')
      advance(DRAW_EVERY)
      seen = store.state.firstWords?.text ?? ''
      // The server writes them again at once, and says so.
      return { kind: 'error', error: 'names_changed', message: 'A name changed while the agent’s first words were written, so they are written again.' }
    })
    world.words.push((handlers) => {
      // The first run's pieces are gone as the second's are written.
      expect(store.state.firstWords?.text).toBe('')
      handlers.text?.(renamed)
      world.messages = { session: 's1', messages: [{ ...SAID, text: renamed }], first_words: false }
      return { kind: 'reply', text: renamed, contextTokens: 9100, contextWindow: 200000 }
    })
    await store.readMessages()
    await settle()
    expect(seen).toBe('Good evening, Ana. I am Lark.')
    expect(calls.firstWords).toBe(2)
    expect(store.state.firstWords).toBeNull()
    expect(store.state.server.map((message) => message.text)).toEqual([renamed])
    const drawn = buildEntries(store.state.server, store.state.pending, store.state.notes, store.state.firstWords)
    expect(drawn.map((entry) => ('text' in entry ? entry.text : ''))).toEqual([renamed])
  })

  it('when none are being written as the watch comes, read the conversation again', async () => {
    const { store, world, calls } = fake()
    writing(world)
    world.words.push(() => {
      done(world)
      return { kind: 'none' }
    })
    await store.readMessages()
    await settle()
    expect(calls.messages).toBe(2)
    expect(store.state.server).toEqual([SAID])
    expect(store.state.firstWords).toBeNull()
  })

  it('when the watch breaks, wait, read again, and watch again while they are still written', async () => {
    const { store, world, calls, waits } = fake()
    writing(world)
    world.words.push(() => ({ kind: 'broken' }))
    world.words.push(() => {
      done(world)
      return { kind: 'reply', text: WORDS, contextTokens: 9000, contextWindow: 200000 }
    })
    await store.readMessages()
    await settle()
    expect(waits).toContain(WORDS_AGAIN)
    expect(calls.firstWords).toBe(2)
    expect(store.state.server).toEqual([SAID])
  })

  it('a watch silent for longer than a stream may be is stopped as broken', async () => {
    const { store, world, advance, calls } = fake()
    writing(world)
    world.words.push(() => new Promise(() => {}))
    world.words.push(() => {
      done(world)
      return { kind: 'none' }
    })
    await store.readMessages()
    await settle()
    advance(STREAM_SILENCE + 1)
    store.checkStream()
    await settle()
    expect(calls.firstWords).toBe(2)
    expect(store.state.streaming).toBe(false)
  })

  it('are not watched when the conversation says nothing of them', async () => {
    const { store, world, calls } = fake()
    world.messages = { session: null, messages: [] }
    await store.readMessages()
    await settle()
    expect(calls.firstWords).toBe(0)
    expect(store.state.firstWords).toBeNull()
  })
})

describe('the first words as they are drawn', () => {
  it('come first, as an agent’s message with no message of the user’s before it', () => {
    const entries = buildEntries([], [], [], { text: WORDS, done: false })
    expect(entries).toEqual([{ type: 'agent', key: 'first-words', text: WORDS, streaming: true, empty: false, about: null }])
  })

  it('once done, are drawn until the conversation read since holds them', () => {
    expect(buildEntries([], [], [], { text: WORDS, done: true })).toEqual([
      { type: 'agent', key: 'first-words', text: WORDS, streaming: false, empty: false, about: null },
    ])
    expect(buildEntries([SAID], [], [], { text: WORDS, done: true }).map((entry) => entry.key)).toEqual(['s0'])
  })

  it('recorded, are the server’s agent message, with no message of the user’s to belong to', () => {
    const [entry] = buildEntries([SAID], [], [])
    expect(entry).toEqual({ type: 'agent', key: 's0', text: WORDS, streaming: false, empty: false, about: null })
  })
})

describe('the log of the first words, in the App’s words', () => {
  function entry(component: string, name: string, fields: Record<string, LogValue> = {}, outcome: string | null = 'ok'): LogEntry {
    return {
      id: 1,
      time: '2026-12-12T18:05:00.000+08:00',
      level: 'info',
      component,
      name,
      message_id: 'first_words',
      session: 's1',
      task: null,
      duration_ms: 3,
      outcome,
      repeated: 1,
      last_time: null,
      fields: Object.entries(fields),
    }
  }
  const says = (component: string, name: string, fields: Record<string, LogValue> = {}, outcome: string | null = 'ok') =>
    plain(sentenceOf(entry(component, name, fields, outcome)))

  it('says what First words did, and never that the user sent a message', () => {
    expect(says('first_words', 'began')).toBe('Started the agent’s first message.')
    expect(says('first_words', 'ended', { created: true })).toBe('Wrote the agent’s first message.')
    expect(says('first_words', 'ended', { created: false })).toBe('Skipped the first message, as the conversation had started.')
    expect(says('first_words', 'ended', {}, 'Unavailable')).toBe('The agent’s first message failed: the agent is unavailable.')
    expect(says('first_words', 'provider.submit', { context_tokens: 9000, context_window: 200000 })).toBe(
      'Asked the agent for its first message, without tools. Context: 9,000 of 200,000 tokens.',
    )
    expect(says('first_words', 'memory.record_message', { sender: 'agent', created: true })).toBe('Recorded the agent’s first message.')
    expect(says('user_settings', 'user_settings.read', { caller: 'first_words' })).toBe('First words read the settings.')
    for (const name of ['began', 'ended', 'provider.submit', 'memory.record_message']) {
      expect(says('first_words', name, { created: true })).not.toMatch(/your message|reply/)
    }
  })

  it('puts its entries among the conversation’s, under a name of its own', () => {
    expect(PARTS.find((part) => part.key === 'conversation')?.components).toContain('first_words')
    expect(W.log.components.first_words).toBe('First words')
  })
})
