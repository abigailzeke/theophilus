// The reader: a document of the conversation, Markdown or text, read whole
// from its bytes and drawn in the App (ReaderView), one at a time.
//
// A reading is one fetch of the file's bytes, which the reader draws and
// the share control shares, so that nothing is fetched twice for one
// opening. How it stands:
// - `reading`, while its bytes arrive;
// - `drawn`, its bytes and their text, which the reader draws;
// - `large`, a document past the most the reader draws (MOST_DRAWN), which
//   the reader does not draw. It is known as soon as
//   the answer's Content-Length says so; where the share control opens a
//   tab the body is then abandoned and no bytes are kept, and where it
//   shares the body is read on into the same reading, its bytes null until
//   they are in hand. An answer with no length is read whole, and measured;
// - `failed`, when no answer came or the server could not give one, which
//   a retry reads again;
// - `missing`, a 404: the server has no record of the file;
// - `gone`, a 410: the server has its record, and no longer its bytes.
// close() stops a reading and lets go of all of it, so that nothing of a
// document is kept once the reader closes.
//
// Whether the share control shares the file or opens a tab is asked once,
// as the reader opens it (`sharing`), and the reading, its share control
// and the top all take it from there, so that a pointer that changes
// meanwhile leaves no control waiting for bytes that never come. Where the
// share control stands is the reading's too (shareStands()): in the band of
// a document too large, as its one control; in the frame's top otherwise,
// at once where it opens a tab, and once the bytes are in hand where it
// shares them; and nowhere for a file the server lacks.

import { reactive, shallowRef } from 'vue'
import { filePath, type AttachedFile } from './files'
import { sharingOf, type Sharing } from './open'

// The most bytes the reader draws of a document, Markdown or text alike.
// Measured in headless Chrome at a phone's emulation, 390 by 844 points at
// a scale of 3, touch, with the processor slowed four times, as Lighthouse
// measures a phone, as the time from a tap on a document's card to the
// first frame painted with it drawn, against the 200 ms in which an answer
// to a tap counts as good:
// - Markdown: 188 ms at 64 KiB and 208 ms at 80 KiB, growing faster than
//   the document from there, to 1.7 s at 512 KiB;
// - text in Hebrew, Arabic and Latin mixed in each line, drawn as it is in
//   one pre: 111 ms at 64 KiB, 184 ms at 128 KiB, 423 ms at 256 KiB and
//   1.3 s at 512 KiB, growing faster than the text, as a text of mixed
//   directions does in one block. A text of Latin alone took 59 ms at
//   64 KiB, and stays under 200 ms past 768 KiB, but a text's script is not
//   known before it is drawn.
export const MOST_DRAWN = 64 * 1024

export type Reading =
  | { state: 'reading' }
  | { state: 'drawn'; bytes: Blob; text: string }
  | { state: 'large'; bytes: Blob | null }
  | { state: 'failed' }
  | { state: 'missing' }
  | { state: 'gone' }

// Whether a document is drawn as Markdown; any other text is drawn as its
// text.
export function isMarkdown(file: AttachedFile): boolean {
  return file.media_type === 'text/markdown'
}

// The bytes a reading has in hand, or null.
export function bytesOf(reading: Reading): Blob | null {
  return reading.state === 'drawn' || reading.state === 'large' ? reading.bytes : null
}

// Where the share control stands for a reading, on a device where it does
// as `sharing` says.
export function shareStands(reading: Reading, sharing: Sharing): 'top' | 'band' | null {
  if (reading.state === 'large') return 'band'
  if (reading.state === 'missing' || reading.state === 'gone') return null
  return sharing === 'tab' || reading.state === 'drawn' ? 'top' : null
}

// Reads a document's bytes once, and says how the reading stands at its
// end. It alone answers whether a document is past MOST_DRAWN, by its
// Content-Length where the answer has one, and otherwise by its bytes. One
// past it by its Content-Length is told to
// `heard` at once; its body is then read on where `keep` says its bytes are
// wanted, and abandoned where not. An aborted reading resolves to null.
export async function readDocument(
  file: AttachedFile,
  { fetcher = fetch, signal, keep = false, heard = () => {} }: { fetcher?: typeof fetch; signal?: AbortSignal; keep?: boolean; heard?: (reading: Reading) => void } = {},
): Promise<Exclude<Reading, { state: 'reading' }> | null> {
  try {
    const response = await fetcher(filePath(file.id), { credentials: 'same-origin', signal })
    if (response.status === 404) return { state: 'missing' }
    if (response.status === 410) return { state: 'gone' }
    if (!response.ok) return { state: 'failed' }
    const length = response.headers.get('Content-Length')
    if (length !== null && Number(length) > MOST_DRAWN) {
      if (!keep) {
        void response.body?.cancel().catch(() => {})
        return { state: 'large', bytes: null }
      }
      heard({ state: 'large', bytes: null })
      return { state: 'large', bytes: await response.blob() }
    }
    const bytes = await response.blob()
    if (bytes.size > MOST_DRAWN) return { state: 'large', bytes: keep ? bytes : null }
    return { state: 'drawn', bytes, text: await bytes.text() }
  } catch {
    return signal?.aborted ? null : { state: 'failed' }
  }
}

// The App's one reader: the file it has open, or none, whether its share
// control shares it or opens a tab, asked of `sharing` once as it opens,
// and how its reading stands. Its bytes are kept only where they are
// shared.
export function createReader(fetcher: typeof fetch = (input, init) => fetch(input, init), sharing: (file: AttachedFile) => Sharing = (file) => sharingOf(file)) {
  const state = reactive({ file: null as AttachedFile | null, sharing: 'tab' as Sharing })
  const reading = shallowRef<Reading>({ state: 'reading' })
  let flight: AbortController | null = null

  async function read(file: AttachedFile) {
    flight?.abort()
    const own = new AbortController()
    flight = own
    reading.value = { state: 'reading' }
    const heard = (said: Reading) => {
      if (flight === own) reading.value = said
    }
    const read = await readDocument(file, { fetcher, signal: own.signal, keep: state.sharing === 'share', heard })
    if (read) heard(read)
  }

  return {
    state,
    reading,
    // Opens a file, and reads it.
    open(file: AttachedFile) {
      state.file = file
      state.sharing = sharing(file)
      void read(file)
    },
    // Reads the open file again, after a failure.
    retry() {
      if (state.file && reading.value.state === 'failed') void read(state.file)
    },
    // Stops the reading, and lets go of the file and its bytes.
    close() {
      flight?.abort()
      flight = null
      state.file = null
      reading.value = { state: 'reading' }
    },
  }
}

export type Reader = ReturnType<typeof createReader>
