// The reader's reading of a document: one fetch of its bytes for one
// opening, and how it stands at its end, drawn, too large to draw by the
// most of its kind, failed, missing or gone; a document too large known at
// its headers, its body abandoned where its bytes are not wanted and read
// on where they are; a retry only after a failure; where the share control
// stands for each reading; and nothing of it kept once the reader closes,
// a late answer included.

import { describe, expect, it } from 'vitest'
import type { AttachedFile } from '../../src/lib/files'
import { bytesOf, createReader, isMarkdown, MOST_DRAWN, mostDrawn, readDocument, shareStands, type Reading } from '../../src/lib/reader'

const PLAN: AttachedFile = { id: 'a1b2c3d4e5f60718', name: 'plan.md', media_type: 'text/markdown', bytes: 40, width: null, height: null, direction: 'presented' }
const LOG: AttachedFile = { ...PLAN, id: '1122334455667788', name: 'run.log', media_type: 'text/plain' }

// A fetch that answers each read as `answer` says, and keeps every read.
function server(answer: (input: string) => Response | Promise<Response>) {
  const reads: string[] = []
  const fetcher = (async (input: string, init?: RequestInit) => {
    reads.push(input)
    if (init?.signal?.aborted) throw new DOMException('Aborted', 'AbortError')
    return answer(input)
  }) as unknown as typeof fetch
  return { reads, fetcher }
}

// An answer whose headers say it holds `length` bytes, its body given one
// first byte and the rest when the test lets it go; and whether its body
// was cancelled.
function heldAnswer(length: number) {
  const body = { cancelled: false, release: () => {} }
  const stream = new ReadableStream<Uint8Array>({
    start(controller) {
      controller.enqueue(new Uint8Array(1).fill(65))
      body.release = () => {
        controller.enqueue(new Uint8Array(length - 1).fill(65))
        controller.close()
      }
    },
    cancel() {
      body.cancelled = true
    },
  })
  return { body, response: new Response(stream, { headers: { 'Content-Length': String(length) } }) }
}

const settled = () => new Promise((resolve) => setTimeout(resolve, 0))
const sized = (bytes: number, length = true) => new Response(new Uint8Array(bytes).fill(65), length ? { headers: { 'Content-Length': String(bytes) } } : {})

describe('a document read', () => {
  it('is drawn from its text, read once', async () => {
    const { reads, fetcher } = server(() => new Response('# The week\n'))
    const read = await readDocument(PLAN, { fetcher })
    expect({ reads, state: read?.state, text: read?.state === 'drawn' ? read.text : null, bytes: read?.state === 'drawn' ? read.bytes.size : null }).toEqual({
      reads: ['/api/files/a1b2c3d4e5f60718'],
      state: 'drawn',
      text: '# The week\n',
      bytes: 11,
    })
  })

  it('is too large to draw past the most of its kind, Markdown’s and text’s each its own, with a length and with none, and drawn at that most', async () => {
    const stateAt = async (file: AttachedFile, bytes: number, length: boolean) => (await readDocument(file, { fetcher: server(() => sized(bytes, length)).fetcher }))?.state
    const found = []
    for (const length of [true, false]) {
      found.push([await stateAt(PLAN, MOST_DRAWN.markdown, length), await stateAt(PLAN, MOST_DRAWN.markdown + 1, length), await stateAt(LOG, MOST_DRAWN.text, length), await stateAt(LOG, MOST_DRAWN.text + 1, length)])
    }
    expect({ found, most: [mostDrawn(PLAN), mostDrawn(LOG), mostDrawn({ ...LOG, media_type: 'text/csv' })] }).toEqual({
      found: [
        ['drawn', 'large', 'drawn', 'large'],
        ['drawn', 'large', 'drawn', 'large'],
      ],
      most: [MOST_DRAWN.markdown, MOST_DRAWN.text, MOST_DRAWN.text],
    })
  })

  it('is too large as soon as its headers say so, its body abandoned where its bytes are not wanted', async () => {
    const held = heldAnswer(MOST_DRAWN.markdown + 1)
    const read = await readDocument(PLAN, { fetcher: server(() => held.response).fetcher, keep: false })
    expect({ read, cancelled: held.body.cancelled }).toEqual({ read: { state: 'large', bytes: null }, cancelled: true })
  })

  it('is too large as soon as its headers say so, and its body read on into the same reading where its bytes are wanted', async () => {
    const held = heldAnswer(MOST_DRAWN.markdown + 1)
    const heard: Reading[] = []
    const reading = readDocument(PLAN, { fetcher: server(() => held.response).fetcher, keep: true, heard: (said) => heard.push(said) })
    await settled()
    const atHeaders = [...heard]
    held.body.release()
    const read = await reading
    expect({ atHeaders, end: read?.state, bytes: read ? bytesOf(read)?.size : null, cancelled: held.body.cancelled }).toEqual({
      atHeaders: [{ state: 'large', bytes: null }],
      end: 'large',
      bytes: MOST_DRAWN.markdown + 1,
      cancelled: false,
    })
  })

  it('keeps no bytes of a document too large read whole for want of a length, where its bytes are not wanted', async () => {
    const read = await readDocument(PLAN, { fetcher: server(() => sized(MOST_DRAWN.markdown + 1, false)).fetcher, keep: false })
    expect(read).toEqual({ state: 'large', bytes: null })
  })

  it('is missing for a 404, gone for a 410, and failed for any other refusal or no answer', async () => {
    const answered = async (status: number) => (await readDocument(PLAN, { fetcher: server(() => new Response('{}', { status })).fetcher }))?.state
    const unanswered = (await readDocument(PLAN, { fetcher: server(() => Promise.reject(new TypeError('Failed to fetch'))).fetcher }))?.state
    expect([await answered(404), await answered(410), await answered(500), await answered(503), await answered(421), unanswered]).toEqual(['missing', 'gone', 'failed', 'failed', 'failed', 'failed'])
  })

  it('is Markdown only for text/markdown', () => {
    expect([isMarkdown(PLAN), isMarkdown({ ...PLAN, media_type: 'text/plain' }), isMarkdown({ ...PLAN, media_type: 'text/csv' })]).toEqual([true, false, false])
  })
})

describe('where the share control stands', () => {
  it('is the band of a document too large, the top at once where it opens a tab, the top once the bytes are in hand where it shares, and nowhere for a file the server lacks', () => {
    const bytes = new Blob(['A'])
    const readings: Reading[] = [
      { state: 'reading' },
      { state: 'drawn', bytes, text: 'A' },
      { state: 'large', bytes: null },
      { state: 'large', bytes },
      { state: 'failed' },
      { state: 'missing' },
      { state: 'gone' },
    ]
    expect({ tab: readings.map((reading) => shareStands(reading, 'tab')), share: readings.map((reading) => shareStands(reading, 'share')) }).toEqual({
      tab: ['top', 'top', 'band', 'band', 'top', null, null],
      share: [null, 'top', 'band', 'band', null, null, null],
    })
  })
})

describe('the reader', () => {
  it('reads a file once as it opens, and again only on a retry after a failure', async () => {
    let fail = true
    const { reads, fetcher } = server(() => (fail ? new Response('{}', { status: 500 }) : new Response('Words.')))
    const reader = createReader(fetcher, () => false)
    reader.open(PLAN)
    expect(reader.reading.value.state).toBe('reading')
    await settled()
    const failed = reader.reading.value.state
    fail = false
    reader.retry()
    await settled()
    reader.retry()
    await settled()
    expect({ failed, now: reader.reading.value.state, reads: reads.length }).toEqual({ failed: 'failed', now: 'drawn', reads: 2 })
  })

  it('says a document is too large at its headers, and where it shares, holds its bytes once they are in hand, read once', async () => {
    const held = heldAnswer(MOST_DRAWN.markdown + 1)
    const { reads, fetcher } = server(() => held.response)
    const reader = createReader(fetcher, () => true)
    reader.open(PLAN)
    await settled()
    const atHeaders = { ...reader.reading.value }
    held.body.release()
    await new Promise((resolve) => setTimeout(resolve, 20))
    expect({ atHeaders, now: reader.reading.value.state, bytes: bytesOf(reader.reading.value)?.size, reads: reads.length }).toEqual({
      atHeaders: { state: 'large', bytes: null },
      now: 'large',
      bytes: MOST_DRAWN.markdown + 1,
      reads: 1,
    })
  })

  it('lets go of the file and its bytes as it closes, and takes no answer that comes later', async () => {
    let release: (response: Response) => void = () => {}
    const { fetcher } = server(() => new Promise<Response>((resolve) => (release = resolve)))
    const reader = createReader(fetcher, () => true)
    reader.open(PLAN)
    await settled()
    reader.close()
    release(new Response('Late words.'))
    await settled()
    expect({ file: reader.state.file, state: reader.reading.value.state }).toEqual({ file: null, state: 'reading' })
  })

  it('reads afresh at each opening, keeping nothing of the one before', async () => {
    const { reads, fetcher } = server(() => new Response('Words.'))
    const reader = createReader(fetcher, () => false)
    reader.open(PLAN)
    await settled()
    reader.close()
    reader.open(PLAN)
    expect(reader.reading.value.state).toBe('reading')
    await settled()
    expect({ reads: reads.length, state: reader.reading.value.state }).toEqual({ reads: 2, state: 'drawn' })
  })
})
