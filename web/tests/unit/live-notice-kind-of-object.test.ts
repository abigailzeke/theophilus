// The stream of notices read by the App's own client, when a notice's kind
// is the name of a member every object has. live.ts looks the kind up in
// READS_FOR, a plain object, so "constructor" finds Object itself, which is
// not a list of reads.

import { describe, expect, it } from 'vitest'
import { notices } from '../../src/lib/api'
import { NOTICE_WAITS } from '../../src/lib/live'
import { fake, settle } from './fake'

const STREAM = 'event: open\ndata: {"notice": 0}\n\nevent: notice\ndata: {"notice": 1, "kind": "constructor"}\n\n'

describe('a notice whose kind is a member of every object', () => {
  it('ends that stream, and the stream is opened again after the wait', async () => {
    const made = fake()
    let opened = 0
    const fetcher = (async () => {
      opened += 1
      return new Response(STREAM, { status: 200, headers: { 'Content-Type': 'text/event-stream' } })
    }) as typeof fetch
    made.api.notices = (handlers, signal) => notices(fetcher, handlers, signal)
    // A read says the notice the server holds, which starts the stream.
    const messages = made.api.messages
    made.api.messages = async () => {
      const result = await messages()
      return result.ok ? { ...result, notice: 0 } : result
    }
    await made.store.start()
    await settle()
    expect(opened).toBe(1)
    made.advance(NOTICE_WAITS[0])
    await settle()
    expect(opened).toBe(2)
  })
})
