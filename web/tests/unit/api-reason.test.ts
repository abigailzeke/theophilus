// The reason a refusal carries beside its kind and its message, as the
// server gives one for a conversation that cannot be opened: passed on as
// it is, and left out where there is none or it is no text.

import { describe, expect, it } from 'vitest'
import { createApi } from '../../src/lib/api'

const answering = (body: unknown) => createApi(async () => new Response(JSON.stringify(body), { status: 503, headers: { 'Content-Type': 'application/json' } }))

describe('a refusal', () => {
  it('carries the reason the server gives', async () => {
    const refused = { error: 'conversation_unavailable', message: 'The conversation cannot be opened.' }
    expect(await answering({ ...refused, reason: 'key_missing' }).messages()).toEqual({ ok: false, kind: 'refused', status: 503, ...refused, reason: 'key_missing' })
    for (const reason of [undefined, null, 7]) expect(await answering({ ...refused, reason }).messages()).toEqual({ ok: false, kind: 'refused', status: 503, ...refused })
  })

  it('of a message carries it too, as the answer or as the end of its stream', async () => {
    const refused = { error: 'conversation_unavailable', message: 'The conversation cannot be opened.' }
    const streaming = (data: unknown) => createApi(async () => new Response(`event: error\ndata: ${JSON.stringify(data)}\n\n`, { headers: { 'Content-Type': 'text/event-stream' } }))
    expect(await streaming({ ...refused, reason: 'disk_full' }).send('m-1', 'Hello.', [], {})).toEqual({ kind: 'error', ...refused, reason: 'disk_full' })
    expect(await answering({ ...refused, reason: 'disk_full' }).send('m-1', 'Hello.', [], {})).toEqual({ kind: 'refused', status: 503, ...refused, reason: 'disk_full' })
    expect(await streaming(refused).send('m-1', 'Hello.', [], {})).toStrictEqual({ kind: 'error', ...refused })
    expect(await answering(refused).send('m-1', 'Hello.', [], {})).toStrictEqual({ kind: 'refused', status: 503, ...refused })
  })
})
