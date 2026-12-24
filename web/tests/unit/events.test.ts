import { describe, expect, it } from 'vitest'
import { send } from '../../src/lib/api'
import { EventStreamParser, readEventStream, type StreamEvent } from '../../src/lib/events'

function streamOf(chunks: Array<string | Uint8Array>): ReadableStream<Uint8Array> {
  const encoder = new TextEncoder()
  return new ReadableStream({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(typeof chunk === 'string' ? encoder.encode(chunk) : chunk)
      controller.close()
    },
  })
}

function every(text: string, size: number): string[] {
  const pieces: string[] = []
  for (let index = 0; index < text.length; index += size) pieces.push(text.slice(index, index + size))
  return pieces
}

const STREAM =
  ': keep-alive\n\n' +
  'event: text\ndata: {"text": "Hel"}\n\n' +
  'event: text\ndata: {"text": "lo"}\n\n' +
  'event: permission_settled\ndata: {"id": "a1", "answer": "allow", "by": "user", "withdrawn": null}\n\n' +
  'event: reply\ndata: {"text": "Hello", "context_tokens": 10, "context_window": 100}\n\n'

describe('the reader of the event stream', () => {
  it('gives each event whole, however the stream is split into chunks', () => {
    const whole = new EventStreamParser().push(STREAM)
    expect(whole.map((event) => event.event)).toEqual(['text', 'text', 'permission_settled', 'reply'])
    for (const size of [1, 2, 3, 7, 13]) {
      const parser = new EventStreamParser()
      const events: StreamEvent[] = []
      for (const piece of every(STREAM, size)) events.push(...parser.push(piece))
      expect(events).toEqual(whole)
    }
  })

  it('reads a carriage return and a line feed split across two chunks as one line ending', () => {
    const parser = new EventStreamParser()
    const events = [
      ...parser.push('event: text\r'),
      ...parser.push('\ndata: {"text": "a"}\r'),
      ...parser.push('\n\r'),
      ...parser.push('\n'),
    ]
    expect(events).toEqual([{ event: 'text', data: '{"text": "a"}' }])
  })

  it('skips a comment and joins the lines of one event’s data', () => {
    const parser = new EventStreamParser()
    expect(parser.push(': keep-alive\n\ndata: one\ndata: two\n\n')).toEqual([{ event: 'message', data: 'one\ntwo' }])
  })

  it('never gives an event whose blank line did not come before the stream ended', async () => {
    const events: StreamEvent[] = []
    expect(await readEventStream(streamOf(['event: reply\ndata: {"text": "cut']), (event) => void events.push(event))).toBe('ended')
    expect(events).toEqual([])
  })

  it('decodes a character whose bytes are split across two chunks', async () => {
    const bytes = new TextEncoder().encode('event: text\ndata: {"text": "ü€"}\n\n')
    const split = bytes.indexOf(0xe2) + 1
    const events: StreamEvent[] = []
    await readEventStream(streamOf([bytes.slice(0, split), bytes.slice(split)]), (event) => {
      events.push(event)
    })
    expect(JSON.parse(events[0].data).text).toBe('ü€')
  })
})

function response(chunks: string[], init: ResponseInit = {}): Response {
  return new Response(streamOf(chunks), {
    status: 200,
    headers: { 'Content-Type': 'text/event-stream; charset=utf-8' },
    ...init,
  })
}

describe('a sent message’s stream', () => {
  it('gives the pieces as they come, then the reply with the context bar’s two numbers', async () => {
    const pieces: string[] = []
    const settled: string[] = []
    const outcome = await send(async () => response(every(STREAM, 5)), 'm1', 'hi', [], {
      text: (piece) => pieces.push(piece),
      settled: (each) => settled.push(each.id),
    })
    expect(pieces).toEqual(['Hel', 'lo'])
    expect(settled).toEqual(['a1'])
    expect(outcome).toEqual({ kind: 'reply', text: 'Hello', contextTokens: 10, contextWindow: 100 })
  })

  // Whether the message has been said to be recorded, as each part of its
  // stream comes.
  async function toldBy(parts: string[]): Promise<boolean[]> {
    let recorded = 0
    const seen: boolean[] = []
    let next: (part: string | null) => void = () => {}
    const body = new ReadableStream<Uint8Array>({
      start: (controller) => (next = (part) => (part === null ? controller.close() : controller.enqueue(new TextEncoder().encode(part)))),
      // The App lets a stream go at its last event.
      cancel: () => {
        next = () => {}
      },
    })
    const outcome = send(async () => new Response(body, { headers: { 'Content-Type': 'text/event-stream' } }), 'm1', 'hi', [], { started: () => (recorded += 1) })
    for (const part of parts) {
      next(part)
      await new Promise((resolve) => setTimeout(resolve, 0))
      expect(recorded).toBeLessThan(2)
      seen.push(recorded === 1)
    }
    next(null)
    await outcome
    return seen
  }
  const PIECE = 'event: text\ndata: {"text": "Hel"}\n\n'

  it('says once that the message is recorded, at the server’s own word of it, and never for a keep-alive before that', async () => {
    expect(await toldBy([': keep-alive\n\n', 'event: recorded\ndata: {}\n\n', ': keep-alive\n\n', PIECE])).toEqual([false, true, true, true])
  })

  it('tells who sent each message recorded and its time, and nothing of a word that lacks either', async () => {
    const said = (data: unknown) => `event: recorded\ndata: ${JSON.stringify(data)}\n\n`
    const told: string[][] = []
    const parts = [said({ sender: 'user', time: '18:47' }), said({ sender: 'user' }), said({ sender: 'system', time: '18:47' }), PIECE, said({ sender: 'agent', time: '18:48' })]
    await send(async () => response(parts), 'm1', 'hi', [], { recorded: (...given) => told.push(given) })
    expect(told).toEqual([['user', '18:47'], ['agent', '18:48']])
  })

  it('of a server of a version before that word, says it at the first event of the reply, never at the stream’s opening', async () => {
    const REQUEST = 'event: permission\ndata: {"id": "a1"}\n\n'
    for (const first of [PIECE, REQUEST]) expect(await toldBy([': keep-alive\n\n', first, PIECE])).toEqual([false, true, true])
  })

  it('never says it of a message that ends in an error before it is recorded', async () => {
    expect(await toldBy([': keep-alive\n\n', 'event: error\ndata: {"error": "busy", "message": ""}\n\n'])).toEqual([false, false])
  })

  it('is broken when the stream ends before its reply or its error', async () => {
    const outcome = await send(async () => response(['event: text\ndata: {"text": "Hel"}\n\nevent: reply\ndata: {"te']), 'm1', 'hi', [], {})
    expect(outcome).toEqual({ kind: 'broken' })
  })

  it('gives an error event’s kind', async () => {
    const outcome = await send(
      async () => response(['event: error\ndata: {"error": "call_failed", "message": "The provider\'s call failed."}\n\n']),
      'm1',
      'hi',
      [],
      {},
    )
    expect(outcome).toEqual({ kind: 'error', error: 'call_failed', message: "The provider's call failed." })
  })

  it('gives a refusal before any stream as the server’s kind', async () => {
    const outcome = await send(
      async () =>
        new Response(JSON.stringify({ error: 'busy', message: 'A message is being answered.' }), {
          status: 409,
          headers: { 'Content-Type': 'application/json' },
        }),
      'm1',
      'hi',
      [],
      {},
    )
    expect(outcome).toEqual({ kind: 'refused', status: 409, error: 'busy', message: 'A message is being answered.' })
  })

  it('is unreachable when the server does not answer at all', async () => {
    const outcome = await send(
      async () => {
        throw new TypeError('Failed to fetch')
      },
      'm1',
      'hi',
      [],
      {},
    )
    expect(outcome).toEqual({ kind: 'unreachable' })
  })
})
