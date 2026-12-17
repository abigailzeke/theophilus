// A device for the tests of the live notices: the fake API server's store,
// with a stream of notices the test drives, each opening, each notice and
// each end; and the reads it makes, each with the number the server holds
// as it is made.

import type { NoticeHandlers, NoticesOutcome } from '../../src/lib/api'
import { fake } from './fake'

export function device() {
  const made = fake()
  const server = { number: 0 }
  const streams: Array<{ handlers: NoticeHandlers; end: (outcome?: NoticesOutcome) => void; aborted: boolean }> = []
  made.api.notices = (handlers, signal) =>
    new Promise<NoticesOutcome>((resolve) => {
      const stream = { handlers, end: (outcome: NoticesOutcome = { kind: 'ended' }) => resolve(outcome), aborted: false }
      signal?.addEventListener('abort', () => {
        stream.aborted = true
        resolve({ kind: 'ended' })
      })
      streams.push(stream)
      handlers.heard?.()
    })
  // Every read the App makes again on a notice says the number it holds.
  const numbered = <T,>(read: () => Promise<T>) => async () => {
    const at = server.number
    const result = (await read()) as { ok: boolean }
    return (result.ok ? { ...result, notice: at } : result) as T
  }
  made.api.messages = numbered(made.api.messages)
  made.api.permissions = numbered(made.api.permissions)
  // The reads of the memory's updates, of the models and of the usage are
  // numbered as the server numbers them.
  made.api.memory = numbered(made.api.memory)
  made.api.models = numbered(made.api.models)
  made.api.usage = numbered(made.api.usage)
  made.api.unsavedSessions = numbered(made.api.unsavedSessions)
  made.api.names = numbered(made.api.names)
  const stream = () => streams[streams.length - 1]
  // The server announces a notice, and the stream carries it.
  const announce = (kind: string) => {
    server.number += 1
    stream().handlers.notice?.(server.number, kind)
  }
  const open = () => stream().handlers.open?.(server.number)
  return { ...made, server, streams, stream, announce, open }
}
