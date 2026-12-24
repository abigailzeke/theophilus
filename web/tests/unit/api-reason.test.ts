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
})
