// The values the App puts into a route's path or query: each
// percent-encoded, and a value that cannot be encoded refused before
// anything is sent.

import { describe, expect, it } from 'vitest'
import { createApi, createLogApi } from '../../src/lib/api'

function recorded() {
  const asked: string[] = []
  const fetcher = (async (input: RequestInfo | URL) => {
    asked.push(String(input))
    return new Response('{}', { status: 200, headers: { 'Content-Type': 'application/json' } })
  }) as typeof fetch
  return { asked, api: createApi(fetcher), log: createLogApi(fetcher) }
}

describe('a value in a path', () => {
  it('is percent-encoded in every route that takes one', async () => {
    const { asked, api, log } = recorded()
    const value = 'a/b c?d#ü'
    await api.earlier(value)
    await api.answer(value, 'allow')
    await api.removeGrant(value)
    await api.retryUnsaved(value)
    await api.removeConnection(value)
    await log.readMessage(value)
    await api.outputs(value)
    await api.deleteOutput(value)
    await api.stop(value)
    const encoded = encodeURIComponent(value)
    expect(asked).toEqual([
      `/api/messages?before=${encoded}`,
      `/api/permissions/${encoded}`,
      `/api/grants/${encoded}`,
      `/api/unsaved-sessions/${encoded}/retry`,
      `/api/connections/${encoded}`,
      `/api/log/messages/${encoded}`,
      `/api/outputs?before=${encoded}`,
      `/api/outputs/${encoded}`,
      `/api/messages/${encoded}/stop`,
    ])
  })

  it('is refused, as the server refuses a request it cannot read, when it holds half of a surrogate pair, and nothing is sent', async () => {
    const { asked, api, log } = recorded()
    const half = 'mail\uD800'
    const refused = { ok: false, kind: 'refused', status: 400, error: 'bad_request', message: '' }
    for (const result of [
      await api.earlier(half),
      await api.answer(half, 'deny'),
      await api.removeGrant(half),
      await api.retryUnsaved(`\uDC00${half}`),
      await api.removeConnection(half),
      await log.readMessage(half),
      await api.deleteOutput(half),
      await api.stop(half),
    ]) {
      expect(result).toEqual(refused)
    }
    expect(asked).toEqual([])
  })

  it('keeps a whole pair, which is one character', async () => {
    const { asked, api } = recorded()
    await api.removeConnection('mail😀')
    expect(asked).toEqual([`/api/connections/${encodeURIComponent('mail😀')}`])
  })
})
