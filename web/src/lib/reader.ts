// The reader: a document of the conversation, Markdown or text, read whole
// from its bytes and drawn in the App (ReaderView), one at a time.
//
// A reading is one fetch of the file's bytes, which the reader draws and
// the share control shares, so that nothing is fetched twice for one
// opening. How it stands:
// - `reading`, while its bytes arrive;
// - `drawn`, its bytes and their text, which the reader draws;
// - `large`, its bytes, more than MOST_DRAWN, which the reader does not
//   draw and the share control shares;
// - `failed`, when no answer came or the server could not give one, which
//   a retry reads again;
// - `missing`, a 404: the server has no record of the file;
// - `gone`, a 410: the server has its record, and no longer its bytes.
// close() stops a reading and lets go of all of it, so that nothing of a
// document is kept once the reader closes.

import { reactive, shallowRef } from 'vue'
import { filePath, type AttachedFile } from './files'

// The most bytes of a document the reader draws. Measured in headless
// Chrome at a phone's emulation, 390 by 844 points at a scale of 3, touch,
// with the processor slowed four times, as Lighthouse measures a phone: a
// tap on a Markdown document's card to the first frame painted with the
// document drawn took 188 ms at 64 KiB and 208 ms at 80 KiB, past the
// 200 ms in which an answer to a tap counts as good, and grew faster than
// the document from there, to 1.7 s at 512 KiB.
export const MOST_DRAWN = 64 * 1024

export type Reading =
  | { state: 'reading' }
  | { state: 'drawn'; bytes: Blob; text: string }
  | { state: 'large'; bytes: Blob }
  | { state: 'failed' }
  | { state: 'missing' }
  | { state: 'gone' }

// Whether a document is drawn as Markdown; any other text is drawn as its
// text.
export function isMarkdown(file: AttachedFile): boolean {
  return file.media_type === 'text/markdown'
}

// Reads a document's bytes once, and says how the reading stands at its
// end. An aborted reading resolves to null.
export async function readDocument(file: AttachedFile, fetcher: typeof fetch = fetch, signal?: AbortSignal): Promise<Exclude<Reading, { state: 'reading' }> | null> {
  try {
    const response = await fetcher(filePath(file.id), { credentials: 'same-origin', signal })
    if (response.status === 404) return { state: 'missing' }
    if (response.status === 410) return { state: 'gone' }
    if (!response.ok) return { state: 'failed' }
    const bytes = await response.blob()
    if (bytes.size > MOST_DRAWN) return { state: 'large', bytes }
    return { state: 'drawn', bytes, text: await bytes.text() }
  } catch {
    return signal?.aborted ? null : { state: 'failed' }
  }
}

// The App's one reader: the file it has open, or none, and how its reading
// stands.
export function createReader(fetcher: typeof fetch = (input, init) => fetch(input, init)) {
  const state = reactive({ file: null as AttachedFile | null })
  const reading = shallowRef<Reading>({ state: 'reading' })
  let flight: AbortController | null = null

  async function read(file: AttachedFile) {
    flight?.abort()
    const own = new AbortController()
    flight = own
    reading.value = { state: 'reading' }
    const read = await readDocument(file, fetcher, own.signal)
    if (read && flight === own) reading.value = read
  }

  return {
    state,
    reading,
    // Opens a file, and reads it.
    open(file: AttachedFile) {
      state.file = file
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
