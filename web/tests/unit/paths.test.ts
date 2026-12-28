// The values the App puts into a route's path or query: each
// percent-encoded, and a value that cannot be encoded refused before
// anything is sent; and the one address of a file under outputs/, with its
// version where all of that is told.

import { describe, expect, it } from 'vitest'
import { createApi, createLogApi } from '../../src/lib/api'
import { outputAddress } from '../../src/lib/paths'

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

describe('the address of a file under outputs/', () => {
  const at = '/api/outputs/trips%2Fa%20plan%20%26%20one%3F.md'
  const path = 'trips/a plan & one?.md'

  it('is its path, percent-encoded whole, and its version, by its size and the nanosecond it was last changed', () => {
    expect(outputAddress(path, 120, 1798054267123456789n)).toBe(`${at}?version=120-1798054267123456789`)
    expect([outputAddress(path, 0, 0n), outputAddress(path, 7, -1499999999n)]).toEqual([`${at}?version=0-0`, `${at}?version=7--1499999999`])
  })

  it('has no version where its size or that nanosecond is not told, since neither is one by itself', () => {
    expect([outputAddress(path, 120, null), outputAddress(path, null, 1798054267123456789n), outputAddress(path, null, null)]).toEqual([at, at, at])
  })

  it('is none for a path that no address can carry', () => {
    expect([outputAddress('caf\uDCE9.md', 120, 1n), outputAddress('caf\uDCE9.md', null, null)]).toEqual([null, null])
  })
})
