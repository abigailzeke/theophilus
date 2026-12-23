// The files the agent presents while it writes a reply: the stream's `file`
// event read as the conversation's files are, its direction `presented`
// alone; the reply being written drawn with them, once each by its ID, in
// the order they first came; a reply of files and no words drawn as no
// empty reply; the same files drawn from `files` once the conversation is
// read again, with no second copy; and none kept for a reply that was not
// recorded.

import { describe, expect, it } from 'vitest'
import { send, type StreamHandlers } from '../../src/lib/api'
import { buildEntries } from '../../src/lib/conversation'
import type { AttachedFile } from '../../src/lib/files'
import { attached } from './attached'
import { fake, settle } from './fake'

const PLAN: AttachedFile = attached({ id: 'a1b2c3d4e5f60718', name: 'plan.md', media_type: 'text/markdown', bytes: 41, width: null, height: null, direction: 'presented' })
const HILL: AttachedFile = attached({ id: '0718f6e5d4c3b2a1', name: 'hill.png', media_type: 'image/png', bytes: 2048, width: 640, height: 400, direction: 'presented' })

function streamOf(chunks: string[]): ReadableStream<Uint8Array> {
  const encoder = new TextEncoder()
  return new ReadableStream({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(encoder.encode(chunk))
      controller.close()
    },
  })
}

const event = (name: string, data: unknown) => `event: ${name}\ndata: ${JSON.stringify(data)}\n\n`
const stream = (chunks: string[]) => async () => new Response(streamOf(chunks), { status: 200, headers: { 'Content-Type': 'text/event-stream; charset=utf-8' } })

describe('a stream’s file event', () => {
  it('gives each file presented, shaped, as it comes, and the reply as before', async () => {
    const files: AttachedFile[] = []
    const pieces: string[] = []
    const outcome = await send(
      stream([event('text', { text: 'Here.' }), event('file', PLAN), event('file', HILL), event('reply', { text: 'Here.', context_tokens: 9, context_window: 99 })]),
      'm1',
      'Plan it.',
      [],
      { file: (file) => files.push(file), text: (piece) => pieces.push(piece) },
    )
    expect(files).toEqual([PLAN, HILL])
    expect(pieces).toEqual(['Here.'])
    expect(outcome).toEqual({ kind: 'reply', text: 'Here.', contextTokens: 9, contextWindow: 99 })
  })

  it('passes over a file not of the object’s shape, and one the user sent', async () => {
    const files: AttachedFile[] = []
    await send(
      stream([event('file', { ...PLAN, bytes: -1 }), event('file', { ...PLAN, direction: 'sent' }), event('file', { id: 'x' }), event('file', HILL), event('reply', { text: '' })]),
      'm1',
      '',
      [],
      { file: (file) => files.push(file) },
    )
    expect(files).toEqual([HILL])
  })
})

// A step of the fake server that presents files as the reply is written,
// and holds the reply until `go` is called.
function presenting(files: AttachedFile[], text: string) {
  let go: () => void = () => {}
  const gate = new Promise<void>((resolve) => (go = resolve))
  const step = async (_id: string, _text: string, handlers: StreamHandlers) => {
    handlers.started?.()
    if (text) handlers.text?.(text)
    for (const file of files) handlers.file?.(file)
    await gate
    return { kind: 'reply' as const, text, contextTokens: 10, contextWindow: 100 }
  }
  return { step, go: () => go() }
}

describe('the reply being written', () => {
  it('is drawn with each file as it comes, once by its ID, where it first came', async () => {
    const made = fake()
    const turn = presenting([PLAN, HILL, { ...PLAN, bytes: 99 }], 'Here is the week.')
    made.world.steps.push(turn.step)
    made.store.send('Plan the week.')
    await settle()
    const [, reply] = buildEntries(made.store.state.server, made.store.state.pending, [])
    expect(reply.type === 'agent' && reply.streaming && reply.files?.map((file) => [file.id, file.bytes])).toEqual([
      [PLAN.id, 99],
      [HILL.id, 2048],
    ])
    turn.go()
    await settle()
    const [, answered] = buildEntries(made.store.state.server, made.store.state.pending, [])
    expect(answered.type === 'agent' && !answered.streaming && answered.files?.length).toBe(2)
  })

  it('of files and no words is drawn with them and not as an empty reply', async () => {
    const made = fake()
    const turn = presenting([PLAN], '')
    made.world.steps.push(turn.step)
    made.store.send('Write the plan up.')
    await settle()
    const [, writing] = buildEntries([], made.store.state.pending, [])
    expect(writing.type === 'agent' && [writing.text, writing.files?.length, writing.empty]).toEqual(['', 1, false])
    turn.go()
    await settle()
    const [, reply] = buildEntries([], made.store.state.pending, [])
    expect(reply.type === 'agent' && [reply.streaming, reply.empty, reply.files?.[0].id]).toEqual([false, false, PLAN.id])
  })

  it('once the conversation is read again, is drawn from its files, with no second copy', async () => {
    const made = fake()
    const turn = presenting([PLAN, HILL], 'Here.')
    made.world.steps.push(turn.step)
    made.store.send('Plan it.')
    await settle()
    turn.go()
    await settle()
    const pending = made.store.state.pending[0]
    const time = new Date().toISOString()
    const server = [
      { id: pending.id, sender: 'user' as const, text: 'Plan it.', time },
      { id: null, sender: 'agent' as const, text: 'Here.', time, files: [PLAN, HILL] },
    ]
    const entries = buildEntries(server, made.store.state.pending, [])
    expect(entries.map((entry) => entry.type)).toEqual(['user', 'agent'])
    const [, reply] = entries
    expect(reply.type === 'agent' && reply.key).toBe('s1')
    expect(reply.type === 'agent' && reply.files?.map((file) => file.id)).toEqual([PLAN.id, HILL.id])
  })

  it('that was not recorded keeps none of its files, and a resend starts with none', async () => {
    const made = fake()
    made.world.steps.push(async (_id, _text, handlers) => {
      handlers.started?.()
      handlers.file?.(PLAN)
      return { kind: 'error', error: 'call_failed', message: '' }
    })
    made.store.send('Plan it.')
    await settle()
    const pending = made.store.state.pending[0]
    expect(pending.presented).toBeUndefined()
    let seen: AttachedFile[] | undefined = [PLAN]
    made.world.steps.push(async (_id, _text, handlers) => {
      handlers.started?.()
      seen = pending.presented
      return { kind: 'reply', text: 'Done.', contextTokens: 1, contextWindow: 2 }
    })
    made.store.sendAgain(pending)
    await settle()
    expect(seen).toBeUndefined()
  })

  it('takes no file once its stream has stopped', async () => {
    const made = fake()
    let late: StreamHandlers = {}
    made.world.steps.push(async (_id, _text, handlers) => {
      handlers.started?.()
      late = handlers
      return { kind: 'reply', text: 'Done.', contextTokens: 1, contextWindow: 2 }
    })
    made.store.send('Plan it.')
    await settle()
    late.file?.(PLAN)
    expect(made.store.state.pending[0].presented).toBeUndefined()
  })
})
