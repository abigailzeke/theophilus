// A file's upload, and a message's files in its body, as the App sends
// them: POST /api/files by XMLHttpRequest, its bytes as the body, its name
// percent-encoded in X-File-Name and no type of its own, its progress told
// as it goes, its answer shaped, one that is not the server's given the
// App's own kind, and the upload stopped once it has heard nothing for
// UPLOAD_SILENCE; and POST /api/messages carrying `files` only where the
// message has any.

import { afterEach, describe, expect, it, vi } from 'vitest'
import { BAD_RESPONSE, createApi, UPLOAD_SILENCE } from '../../src/lib/api'
import { attached } from './attached'

// An XMLHttpRequest that keeps what it was given and answers as the test
// says, once sent.
class Request {
  static made: Request[] = []
  opened: [string, string] | null = null
  headers: Record<string, string> = {}
  body: unknown = undefined
  status = 0
  responseText = ''
  aborted = false
  upload: { onprogress: ((event: { lengthComputable: boolean; loaded: number; total: number }) => void) | null } = { onprogress: null }
  onprogress: (() => void) | null = null
  onload: (() => void) | null = null
  onerror: (() => void) | null = null
  ontimeout: (() => void) | null = null
  onabort: (() => void) | null = null
  constructor() {
    Request.made.push(this)
  }
  open(method: string, url: string) {
    this.opened = [method, url]
  }
  setRequestHeader(name: string, value: string) {
    this.headers[name] = value
  }
  send(body: unknown) {
    this.body = body
  }
  abort() {
    this.aborted = true
    this.onabort?.()
  }
  answer(status: number, body: unknown) {
    this.status = status
    this.responseText = typeof body === 'string' ? body : JSON.stringify(body)
    this.onload?.()
  }
}

const api = () => createApi(async () => new Response('{}'), () => new Request() as unknown as XMLHttpRequest)
const FILE = attached({ id: '0f1e2d3c4b5a6978', name: 'Café menu.pdf', media_type: 'application/pdf', bytes: 5, width: null, height: null, direction: 'sent' })

describe('an upload', () => {
  it('sends the bytes to POST /api/files, its name percent-encoded as UTF-8, its type the server’s to find, and tells its progress', async () => {
    Request.made = []
    const bytes = new Blob(['%PDF-'], { type: 'application/pdf' })
    const told: Array<[number, number]> = []
    const answer = api().upload(bytes, 'Café menu.pdf', (sent, total) => told.push([sent, total]))
    const request = Request.made[0]
    request.upload.onprogress?.({ lengthComputable: true, loaded: 2, total: 5 })
    request.upload.onprogress?.({ lengthComputable: false, loaded: 3, total: 0 })
    request.upload.onprogress?.({ lengthComputable: true, loaded: 5, total: 5 })
    request.answer(201, FILE)
    expect(await answer).toEqual({ ok: true, data: FILE })
    expect(request.opened).toEqual(['POST', '/api/files'])
    expect(request.headers).toEqual({ Accept: 'application/json', 'Content-Type': 'application/octet-stream', 'X-File-Name': 'Caf%C3%A9%20menu.pdf' })
    expect(request.body).toBe(bytes)
    expect(told).toEqual([
      [2, 5],
      [5, 5],
    ])
  })

  it('gives the server’s refusal of the file by its kind', async () => {
    for (const [status, kind] of [
      [400, 'bad_name'],
      [413, 'too_large'],
      [415, 'unsupported_type'],
      [422, 'unreadable'],
      [422, 'too_many_pixels'],
    ] as const) {
      Request.made = []
      const answer = api().upload(new Blob(['x']), 'x.bin', () => {})
      Request.made[0].answer(status, { error: kind, message: 'Refused.' })
      expect(await answer).toEqual({ ok: false, kind: 'refused', status, error: kind, message: 'Refused.' })
    }
  })

  it('gives an answer that is not the server\'s, no JSON, a 2xx with no file object or a refusal with no kind, the App\'s own kind, which the server never sends', async () => {
    for (const [status, body] of [
      [201, { id: 'f1' }],
      [201, '<html>'],
      [413, '<html><body>Request Entity Too Large</body></html>'],
      [400, { detail: 'from a proxy' }],
    ] as const) {
      Request.made = []
      const answer = api().upload(new Blob(['x']), 'x.txt', () => {})
      Request.made[0].answer(status, body)
      expect(await answer).toEqual({ ok: false, kind: 'refused', status, error: BAD_RESPONSE, message: '' })
    }
    expect(['bad_name', 'too_large', 'unsupported_type', 'unreadable', 'too_many_pixels']).not.toContain(BAD_RESPONSE)
  })

  it('is unreachable when the request fails, times out or is stopped, and a stop aborts it', async () => {
    for (const how of ['onerror', 'ontimeout'] as const) {
      Request.made = []
      const answer = api().upload(new Blob(['x']), 'x.txt', () => {})
      Request.made[0][how]?.()
      expect(await answer).toEqual({ ok: false, kind: 'unreachable' })
    }
    Request.made = []
    const stop = new AbortController()
    const answer = api().upload(new Blob(['x']), 'x.txt', () => {}, stop.signal)
    stop.abort()
    expect(await answer).toEqual({ ok: false, kind: 'unreachable' })
    expect(Request.made[0].aborted).toBe(true)
  })

  it('is refused unsent, as the server refuses a name it cannot read, when its name holds half of a surrogate pair', async () => {
    Request.made = []
    expect(await api().upload(new Blob(['x']), 'half \ud800.txt', () => {})).toEqual({ ok: false, kind: 'refused', status: 400, error: 'bad_name', message: '' })
    expect(Request.made).toEqual([])
  })
})

describe('an upload that hears nothing', () => {
  afterEach(() => {
    vi.useRealTimers()
  })

  it('is stopped as unreachable once UPLOAD_SILENCE passes with no more of its body gone and no answer begun, and each progress begins the wait again', async () => {
    vi.useFakeTimers()
    Request.made = []
    const answer = api().upload(new Blob(['x']), 'x.txt', () => {})
    const request = Request.made[0]
    vi.advanceTimersByTime(UPLOAD_SILENCE - 1)
    request.upload.onprogress?.({ lengthComputable: true, loaded: 1, total: 2 })
    vi.advanceTimersByTime(UPLOAD_SILENCE - 1)
    request.onprogress?.()
    vi.advanceTimersByTime(UPLOAD_SILENCE - 1)
    const before = request.aborted
    vi.advanceTimersByTime(1)
    expect([before, request.aborted, await answer]).toEqual([false, true, { ok: false, kind: 'unreachable' }])
    expect(UPLOAD_SILENCE).toBe(45000)
  })
})

describe('a message’s body', () => {
  async function body(files: string[]) {
    let sent: unknown = null
    const send = createApi(async (_input, init) => {
      sent = JSON.parse(String(init?.body))
      return new Response('{"error":"busy","message":""}', { status: 409, headers: { 'Content-Type': 'application/json' } })
    }).send
    await send('m1', '', files, {})
    return sent
  }

  it('carries the IDs of its files, in order, only where it has any', async () => {
    expect(await body([])).toEqual({ id: 'm1', text: '' })
    expect(await body(['f2', 'f1'])).toEqual({ id: 'm1', text: '', files: ['f2', 'f1'] })
  })
})
