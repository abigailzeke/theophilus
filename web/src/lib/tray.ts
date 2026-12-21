// The tray: the files chosen for the next message, above the box to type
// in. createTray(deps) returns its reactive `state` and the actions that
// change it.
//
// Each file chosen becomes an item, uploaded at once, one request a file,
// by deps.upload: a picture once deps.prepare has made its JPEG
// (lib/photo.ts, PICTURE), and any other file as it is. An item is
// preparing, uploading with how much of it has gone, arrived with the
// server's object for it, or failed with its sentence. A failed item is
// uploaded again by retry(), unless the server refused its bytes, which it
// would refuse again: such an item says why, and can only be removed.
//
// A file the App refuses never becomes an item: one over MOST_BYTES, one
// past the MOST_FILES a message carries, and a picture the browser cannot
// decode. Each refusal is a sentence in `state.sentences`, which stand
// until the next choice, removal or message.
//
// take() hands every item to the message being sent, once all have
// arrived. giveBack() puts a message back: its words, for the box to type
// in to take by takeBack(), and its files, uploaded again as new items.

import { reactive } from 'vue'
import type { Result } from './api'
import { choosesPicture, isPicture, MOST_BYTES, MOST_FILES, type AttachedFile, type Attachment } from './files'
import { W } from './words'

export interface Item {
  key: string
  name: string
  // The file's media type: the server's once it has arrived, and the one
  // the browser gave the file chosen until then.
  type: string
  // The size of what is uploaded, or of the file chosen while a picture is
  // prepared.
  bytes: number
  picture: boolean
  // What is uploaded: a picture's prepared JPEG, or the file as chosen;
  // null while a picture is prepared.
  source: Blob | null
  status: 'preparing' | 'uploading' | 'arrived' | 'failed'
  // How much of the upload has gone, in whole percent.
  sent: number
  file: AttachedFile | null
  // Why it failed, and whether an upload again can mend it.
  failure: string | null
  retry: boolean
}

export interface TrayDeps {
  upload: (file: Blob, name: string, progress: (sent: number, total: number) => void, signal?: AbortSignal) => Promise<Result<AttachedFile>>
  // Makes a picture's JPEG, or throws when the browser cannot decode it.
  prepare: (file: Blob) => Promise<Blob>
}

// The server's refusals of a file's bytes, each final: the same bytes are
// refused again.
const FINAL = new Set(['bad_name', 'too_large', 'unsupported_type', 'unreadable', 'too_many_pixels'])

// The sentence of an upload that did not arrive, and whether to offer to
// upload it again.
export function uploadFailure(name: string, result: Exclude<Result<AttachedFile>, { ok: true }>): { sentence: string; retry: boolean } {
  if (result.kind === 'unreachable') return { sentence: W.files.unreachable(name), retry: true }
  const kind = result.error
  if (result.status >= 400 && result.status < 500 && FINAL.has(kind)) {
    return { sentence: W.files[kind as 'bad_name' | 'too_large' | 'unsupported_type' | 'unreadable' | 'too_many_pixels'](name), retry: false }
  }
  return { sentence: W.files.notUploaded(name), retry: true }
}

export function createTray(deps: TrayDeps) {
  let keys = 0
  const state = reactive({
    items: [] as Item[],
    sentences: [] as string[],
    // A message's words given back, until the box to type in takes them.
    back: null as string | null,
  })
  // The upload of each item in flight, by its key, to be stopped when the
  // item is removed.
  const flights = new Map<string, AbortController>()

  const held = (item: Item) => state.items.includes(item)

  function made(name: string, type: string, bytes: number, picture: boolean, source: Blob | null): Item {
    return reactive({ key: `f${++keys}`, name, type, bytes, picture, source, status: 'preparing', sent: 0, file: null, failure: null, retry: false }) as Item
  }

  async function send(item: Item): Promise<void> {
    if (!item.source) return
    flights.get(item.key)?.abort()
    const flight = new AbortController()
    flights.set(item.key, flight)
    item.status = 'uploading'
    item.sent = 0
    item.failure = null
    const result = await deps.upload(item.source, item.name, (sent, total) => {
      if (total > 0 && !flight.signal.aborted) item.sent = Math.min(100, Math.floor((sent / total) * 100))
    }, flight.signal)
    if (flights.get(item.key) !== flight) return
    flights.delete(item.key)
    if (!held(item)) return
    if (result.ok) {
      item.file = result.data
      item.type = result.data.media_type
      item.sent = 100
      item.status = 'arrived'
      return
    }
    const { sentence, retry } = uploadFailure(item.name, result)
    item.status = 'failed'
    item.failure = sentence
    item.retry = retry
  }

  // Prepares a picture, then uploads it; a picture the browser cannot
  // decode leaves the tray with its sentence.
  async function begin(item: Item, chosen: Blob): Promise<void> {
    if (item.picture && !item.source) {
      let prepared: Blob
      try {
        prepared = await deps.prepare(chosen)
      } catch {
        if (!held(item)) return
        state.items.splice(state.items.indexOf(item), 1)
        state.sentences.push(W.files.undecodable(item.name))
        return
      }
      if (!held(item)) return
      item.source = prepared
      item.bytes = prepared.size
    }
    await send(item)
  }

  // The files chosen, dropped or pasted, in their order: each taken while
  // there is room, or refused with its sentence.
  function add(chosen: readonly File[]): void {
    state.sentences = []
    let over = false
    for (const file of chosen) {
      if (file.size > MOST_BYTES) {
        state.sentences.push(W.files.tooLarge(file.name))
        continue
      }
      if (state.items.length >= MOST_FILES) {
        over = true
        continue
      }
      const picture = choosesPicture(file)
      const item = made(file.name, file.type, file.size, picture, picture ? null : file)
      state.items.push(item)
      void begin(item, file)
    }
    if (over) state.sentences.push(W.files.tooMany)
  }

  function remove(key: string): void {
    const at = state.items.findIndex((item) => item.key === key)
    if (at < 0) return
    flights.get(key)?.abort()
    flights.delete(key)
    state.items.splice(at, 1)
    state.sentences = []
  }

  function retry(key: string): void {
    const item = state.items.find((each) => each.key === key)
    if (item?.status === 'failed' && item.retry) void send(item)
  }

  // Whether every item has arrived, as sending asks.
  const arrived = () => state.items.every((item) => item.status === 'arrived' && item.file !== null)

  // Hands every item to the message being sent, as it was uploaded, and
  // empties the tray; or nothing, while an item has not arrived.
  function take(): Attachment[] | null {
    if (!arrived()) return null
    const taken = state.items.map((item) => ({ source: item.source as Blob, name: item.name, file: item.file as AttachedFile }))
    state.items = []
    state.sentences = []
    return taken
  }

  // A message given back, since the server no longer had one of its
  // files: its words for the box, and its files before any chosen since,
  // each uploaded again, as many as the tray has room for.
  function giveBack(text: string, files: readonly Attachment[]): void {
    state.back = text
    state.sentences = [W.files.expired]
    const again = files.map((each) => made(each.name, each.file.media_type, each.source.size, isPicture(each.file), each.source))
    const kept = [...again, ...state.items]
    for (const item of kept.slice(MOST_FILES)) flights.get(item.key)?.abort()
    if (kept.length > MOST_FILES) state.sentences.push(W.files.tooMany)
    state.items = kept.slice(0, MOST_FILES)
    for (const item of again) if (held(item)) void send(item)
  }

  // The words given back, once, for the box to type in.
  function takeBack(): string | null {
    const words = state.back
    state.back = null
    return words
  }

  return { state, add, remove, retry, arrived, take, giveBack, takeBack }
}

export type Tray = ReturnType<typeof createTray>
