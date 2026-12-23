// A message's files, as the App reads, limits and opens them.
//
// The server describes a file everywhere by one object, AttachedFile: in
// the answer to POST /api/files, and in `files` on every message of GET
// /api/messages and of its earlier pages. Those bodies are untrusted, so
// fileOf() and filesOf() shape them, and a file not of the object's shape
// is passed over. A file carries the address its bytes are read from, which
// is all the parts that open, draw and share one know of where it lies: a
// message's file is served by its ID, and a file of the Files view by its
// path (lib/outputs.ts).
//
// A picture is a file the server keeps as one, a JPEG, a PNG or a WebP;
// every other file is a document, drawn as a card. The limits are the
// server's: a file of at most MOST_BYTES, a picture of at most
// MOST_PICTURE_BYTES, and at most MOST_FILES to a message.

import { pathOf } from './paths'

// A file as the server describes it, with the address of its bytes. `width`
// and `height` are a picture's, and null for any other file. `direction` is
// `sent`, by the user, or `presented`, by the agent.
export interface AttachedFile {
  id: string
  name: string
  media_type: string
  bytes: number
  width: number | null
  height: number | null
  direction: 'sent' | 'presented'
  address: string
}

// A file a message carries, as this device sent it: the bytes it uploaded,
// the picture's prepared JPEG or the file as chosen, which "Send as new"
// and a file the server no longer has upload again; and the server's
// object for them.
export interface Attachment {
  source: Blob
  name: string
  file: AttachedFile
}

export const MOST_BYTES = 20 * 1024 * 1024
export const MOST_PICTURE_BYTES = 8 * 1024 * 1024
export const MOST_FILES = 10

// The media types the server keeps as pictures.
const PICTURES = new Set(['image/jpeg', 'image/png', 'image/webp'])

export function isPicture(file: AttachedFile): boolean {
  return PICTURES.has(file.media_type)
}

// The name a prepared picture is sent under: its own, its extension, where
// it has one, replaced by .jpg, since its bytes are a JPEG.
export function jpegNamed(name: string): string {
  const dot = name.lastIndexOf('.')
  return `${dot > 0 ? name.slice(0, dot) : name}.jpg`
}

// Whether a file chosen on this device is a picture, which the App
// prepares before it uploads it: any image the browser names, whatever it
// can decode.
export function choosesPicture(file: Blob): boolean {
  return file.type.startsWith('image/')
}

const whole = (value: unknown): value is number => typeof value === 'number' && Number.isSafeInteger(value) && value >= 0
const side = (value: unknown): value is number | null => value === null || (whole(value) && value > 0)

// Shapes one file object, a message's, or returns null when it is not of
// the object's shape.
export function fileOf(given: unknown): AttachedFile | null {
  if (given === null || typeof given !== 'object' || Array.isArray(given)) return null
  const { id, name, media_type: type, bytes, width, height, direction } = given as Record<string, unknown>
  if (typeof id !== 'string' || !id || typeof name !== 'string' || !name || typeof type !== 'string' || !type) return null
  if (!whole(bytes) || !side(width) || !side(height)) return null
  if (direction !== 'sent' && direction !== 'presented') return null
  const address = pathOf`/api/files/${id}`
  return address === null ? null : { id, name, media_type: type, bytes, width, height, direction, address }
}

// Shapes a message's `files`: each file of the object's shape, in order,
// once by its ID. Anything but a list gives none.
export function filesOf(given: unknown): AttachedFile[] {
  if (!Array.isArray(given)) return []
  const seen = new Set<string>()
  const files: AttachedFile[] = []
  for (const each of given) {
    const file = fileOf(each)
    if (!file || seen.has(file.id)) continue
    seen.add(file.id)
    files.push(file)
  }
  return files
}

// A message as the server gives it, with its `files` shaped, and no
// `files` at all when it carries none, so that a message with no file is
// the object it was.
export function withFiles<T extends object>(message: T & { files?: unknown }): Omit<T, 'files'> & { files?: AttachedFile[] } {
  const { files: given, ...rest } = message
  const files = filesOf(given)
  return files.length ? { ...rest, files } : rest
}
