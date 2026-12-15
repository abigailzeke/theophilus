// "What happened": which message's entries each message and each reply
// opens, and the routes as the App calls them, the message's ID
// percent-encoded and the filters in the query.

import { describe, expect, it } from 'vitest'
import { createLogApi, logQuery } from '../../src/lib/api'
import { buildEntries } from '../../src/lib/conversation'
import type { Pending } from '../../src/lib/store'

const pending = (id: string, text: string, status: Pending['status'], reply = ''): Pending => ({
  key: `k-${id}`,
  id,
  text,
  status,
  reply,
  failure: null,
  afterWrapUp: false,
  waits: 0,
})

describe('which message’s entries a message and a reply open', () => {
  it('opens a user’s message by its own ID, and a reply by the ID of the user’s message before it', () => {
    const entries = buildEntries(
      [
        { id: 'a1', sender: 'user', text: 'First.\nSecond line.', time: '2026-12-11T14:13:00.000+08:00' },
        { id: null, sender: 'agent', text: 'Reply to the first.', time: '2026-12-11T14:13:09.000+08:00' },
        { id: 'b2', sender: 'user', text: 'Another.', time: '2026-12-11T14:20:00.000+08:00' },
        { id: null, sender: 'agent', text: 'Reply to another.', time: '2026-12-11T14:20:05.000+08:00' },
      ],
      [],
      [],
    )
    const opened = entries.map((entry) => (entry.type === 'note' ? null : entry.about))
    expect(opened).toEqual([
      { id: 'a1', time: '2026-12-11T14:13:00.000+08:00', text: 'First.\nSecond line.' },
      { id: 'a1', time: '2026-12-11T14:13:00.000+08:00', text: 'First.\nSecond line.' },
      { id: 'b2', time: '2026-12-11T14:20:00.000+08:00', text: 'Another.' },
      { id: 'b2', time: '2026-12-11T14:20:00.000+08:00', text: 'Another.' },
    ])
  })

  it('opens a message being sent, and its reply while it streams, by the App’s own ID', () => {
    const entries = buildEntries([], [pending('p1', 'Plan it.', 'streaming', 'Here is')], [])
    expect(entries.map((entry) => (entry.type === 'note' ? null : entry.about?.id))).toEqual(['p1', 'p1'])
  })

  it('gives a message being sent the time this device first drew it, the same each time it is drawn', async () => {
    const first = buildEntries([], [pending('p2', 'Plan it.', 'sending')], [])
    await new Promise((resolve) => setTimeout(resolve, 5))
    const again = buildEntries([], [pending('p2', 'Plan it.', 'answered', 'Done.')], [])
    const time = first[0].type === 'user' ? first[0].about?.time : null
    expect(time).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/)
    expect(again.map((entry) => (entry.type === 'note' ? null : entry.about?.time))).toEqual([time, time])
  })

  it('offers nothing for a user’s message with no ID, nor for its reply', () => {
    const entries = buildEntries(
      [
        { id: null, sender: 'user', text: 'Old.', time: '2026-12-11T14:13:00.000+08:00' },
        { id: null, sender: 'agent', text: 'Reply.', time: '2026-12-11T14:13:09.000+08:00' },
      ],
      [],
      [],
    )
    expect(entries.map((entry) => (entry.type === 'note' ? 'note' : entry.about))).toEqual([null, null])
  })
})

describe('the log’s routes as the App calls them', () => {
  it('puts the message’s ID into the path percent-encoded, and refuses one that cannot be encoded without asking', async () => {
    const asked: string[] = []
    const api = createLogApi(async (input) => {
      asked.push(String(input))
      return new Response(JSON.stringify({ id: 'x', entries: [], complete: true }), { status: 200, headers: { 'Content-Type': 'application/json' } })
    })
    await api.readMessage('m 1/?#%\u00e9&x=1')
    expect(asked).toEqual(['/api/log/messages/m%201%2F%3F%23%25%C3%A9%26x%3D1'])
    const refused = await api.readMessage('half \ud800')
    expect(refused).toMatchObject({ ok: false, kind: 'refused', error: 'bad_request' })
    expect(asked).toHaveLength(1)
  })

  it('asks with the level, each part, and before or after', () => {
    expect(logQuery({ level: 'info', components: [] })).toBe('/api/log?level=info')
    expect(logQuery({ level: 'warning', components: ['agent', 'provider'], before: 120 })).toBe('/api/log?level=warning&component=agent&component=provider&before=120')
    expect(logQuery({ level: 'debug', components: ['log'], after: 7 })).toBe('/api/log?level=debug&component=log&after=7')
  })

  it('reads 503 log_unavailable as a refusal of that kind, and the server not answering as unreachable', async () => {
    const down = createLogApi(async () => new Response(JSON.stringify({ error: 'log_unavailable', message: 'The log cannot be read now.' }), { status: 503 }))
    expect(await down.read({ level: 'info', components: [] })).toMatchObject({ ok: false, kind: 'refused', status: 503, error: 'log_unavailable' })
    const silent = createLogApi(async () => {
      throw new TypeError('Failed to fetch')
    })
    expect(await silent.read({ level: 'info', components: [] })).toEqual({ ok: false, kind: 'unreachable' })
  })
})
