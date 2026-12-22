// The reader's reading of a document: one fetch of its bytes for one
// opening, and how it stands at its end, drawn, too large to draw, failed,
// missing or gone; a retry only after a failure; and nothing of it kept
// once the reader closes, a late answer included.

import { describe, expect, it } from 'vitest'
import type { AttachedFile } from '../../src/lib/files'
import { createReader, isMarkdown, MOST_DRAWN, readDocument } from '../../src/lib/reader'

const PLAN: AttachedFile = { id: 'a1b2c3d4e5f60718', name: 'plan.md', media_type: 'text/markdown', bytes: 40, width: null, height: null, direction: 'presented' }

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

const settled = () => new Promise((resolve) => setTimeout(resolve, 0))

describe('a document read', () => {
  it('is drawn from its text, read once', async () => {
    const { reads, fetcher } = server(() => new Response('# The week\n'))
    const read = await readDocument(PLAN, fetcher)
    expect({ reads, state: read?.state, text: read?.state === 'drawn' ? read.text : null, bytes: read?.state === 'drawn' ? read.bytes.size : null }).toEqual({
      reads: ['/api/files/a1b2c3d4e5f60718'],
      state: 'drawn',
      text: '# The week\n',
      bytes: 11,
    })
  })

  it('is too large to draw past MOST_DRAWN bytes, its bytes kept to be shared, and drawn at MOST_DRAWN', async () => {
    const over = await readDocument(PLAN, server(() => new Response(new Uint8Array(MOST_DRAWN + 1).fill(65))).fetcher)
    const at = await readDocument(PLAN, server(() => new Response(new Uint8Array(MOST_DRAWN).fill(65))).fetcher)
    expect([over?.state, over?.state === 'large' ? over.bytes.size : null, at?.state]).toEqual(['large', MOST_DRAWN + 1, 'drawn'])
  })

  it('is missing for a 404, gone for a 410, and failed for any other refusal or no answer', async () => {
    const answered = async (status: number) => (await readDocument(PLAN, server(() => new Response('{}', { status })).fetcher))?.state
    const unanswered = (await readDocument(PLAN, server(() => Promise.reject(new TypeError('Failed to fetch'))).fetcher))?.state
    expect([await answered(404), await answered(410), await answered(500), await answered(503), await answered(421), unanswered]).toEqual(['missing', 'gone', 'failed', 'failed', 'failed', 'failed'])
  })

  it('is Markdown only for text/markdown', () => {
    expect([isMarkdown(PLAN), isMarkdown({ ...PLAN, media_type: 'text/plain' }), isMarkdown({ ...PLAN, media_type: 'text/csv' })]).toEqual([true, false, false])
  })
})

describe('the reader', () => {
  it('reads a file once as it opens, and again only on a retry after a failure', async () => {
    let fail = true
    const { reads, fetcher } = server(() => (fail ? new Response('{}', { status: 500 }) : new Response('Words.')))
    const reader = createReader(fetcher)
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

  it('lets go of the file and its bytes as it closes, and takes no answer that comes later', async () => {
    let release: (response: Response) => void = () => {}
    const { fetcher } = server(() => new Promise<Response>((resolve) => (release = resolve)))
    const reader = createReader(fetcher)
    reader.open(PLAN)
    await settled()
    reader.close()
    release(new Response('Late words.'))
    await settled()
    expect({ file: reader.state.file, state: reader.reading.value.state }).toEqual({ file: null, state: 'reading' })
  })

  it('reads afresh at each opening, keeping nothing of the one before', async () => {
    const { reads, fetcher } = server(() => new Response('Words.'))
    const reader = createReader(fetcher)
    reader.open(PLAN)
    await settled()
    reader.close()
    reader.open(PLAN)
    expect(reader.reading.value.state).toBe('reading')
    await settled()
    expect({ reads: reads.length, state: reader.reading.value.state }).toEqual({ reads: 2, state: 'drawn' })
  })
})
