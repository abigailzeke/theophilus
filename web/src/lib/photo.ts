// The agent's photo, as the App prepares and sends it.
//
// preparePhoto() draws the chosen picture on a canvas, cropped about its
// centre to a square (the round frame's proportions). It scales it to at
// most LONGEST pixels a side and encodes it as a JPEG. What reaches the
// server is small and holds only pixels: no location, camera or date. The
// chosen file itself is never sent.
//
// The server checks the bytes, stores the photo with a version, which the
// names carry, and serves it by that version; every portrait requests it
// that way. A stored photo that is not square, such as one at 9:11, is
// shown unchanged, cropped to its middle by the round frame.

import type { Result } from './api'

// LONGEST: the most pixels on a side of the photo sent. QUALITY: the JPEG
// quality.
export const LONGEST = 768
export const QUALITY = 0.85

// The source rectangle the canvas takes from the picture (sx, sy, sw, sh),
// and the size it draws it at.
export interface Crop {
  sx: number
  sy: number
  sw: number
  sh: number
  width: number
  height: number
}

// The largest centred square of a width × height picture, which the round
// frame shows whole, and its drawn size: at most LONGEST pixels a side,
// never scaled up. Both sides are whole pixels, at least 1.
export function cropOf(width: number, height: number): Crop {
  const side = Math.min(width, height)
  const drawn = Math.min(side, LONGEST)
  return {
    sx: Math.floor((width - side) / 2),
    sy: Math.floor((height - side) / 2),
    sw: side,
    sh: side,
    width: drawn,
    height: drawn,
  }
}

// Thrown when the browser cannot read a picture or encode it as a JPEG.
export class PhotoUnreadable extends Error {
  constructor() {
    super('This picture could not be read.')
    this.name = 'PhotoUnreadable'
  }
}

// Returns a JPEG of the chosen file, cropped as cropOf() says and drawn
// over white, so a transparent picture gets a background. The file is
// decoded with createImageBitmap, which the page's policy allows, and
// turned upright by its own orientation.
export async function preparePhoto(file: Blob): Promise<Blob> {
  let bitmap: ImageBitmap
  try {
    bitmap = await createImageBitmap(file, { imageOrientation: 'from-image' })
  } catch {
    throw new PhotoUnreadable()
  }
  try {
    if (!bitmap.width || !bitmap.height) throw new PhotoUnreadable()
    const crop = cropOf(bitmap.width, bitmap.height)
    const canvas = document.createElement('canvas')
    canvas.width = crop.width
    canvas.height = crop.height
    const context = canvas.getContext('2d')
    if (!context) throw new PhotoUnreadable()
    context.fillStyle = '#ffffff'
    context.fillRect(0, 0, crop.width, crop.height)
    context.imageSmoothingEnabled = true
    context.imageSmoothingQuality = 'high'
    context.drawImage(bitmap, crop.sx, crop.sy, crop.sw, crop.sh, 0, 0, crop.width, crop.height)
    const made = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, 'image/jpeg', QUALITY))
    if (!made || made.type !== 'image/jpeg') throw new PhotoUnreadable()
    return made
  } finally {
    bitmap.close()
  }
}

// The URL of a photo version. Requesting by version means a changed photo
// shows at once and an unchanged one is not fetched again.
export function photoPath(version: string): string {
  return `/api/agent-photo?v=${encodeURIComponent(version)}`
}

type Fetch = typeof fetch

// Sends the prepared photo. Returns the version the server stored, the
// server's refusal, or unreachable.
export function sendPhoto(fetcher: Fetch, prepared: Blob): Promise<Result<{ photo: string }>> {
  return call(fetcher, 'PUT', prepared)
}

// Removes the photo. Returns whether there was one.
export function removePhoto(fetcher: Fetch): Promise<Result<{ photo: null; removed: boolean }>> {
  return call(fetcher, 'DELETE')
}

async function call<T>(fetcher: Fetch, method: string, body?: Blob): Promise<Result<T>> {
  let response: Response
  try {
    response = await fetcher('/api/agent-photo', {
      method,
      cache: 'no-store',
      credentials: 'same-origin',
      headers: body === undefined ? { Accept: 'application/json' } : { Accept: 'application/json', 'Content-Type': 'image/jpeg' },
      body,
    })
  } catch {
    return { ok: false, kind: 'unreachable' }
  }
  let read: unknown
  try {
    read = await response.json()
  } catch {
    return { ok: false, kind: 'refused', status: response.status, error: 'unreadable', message: '' }
  }
  const shaped = read !== null && typeof read === 'object' ? (read as Record<string, unknown>) : {}
  if (response.ok) {
    if (method === 'PUT' && typeof shaped.photo !== 'string') return { ok: false, kind: 'refused', status: response.status, error: 'unreadable', message: '' }
    return { ok: true, data: read as T }
  }
  return {
    ok: false,
    kind: 'refused',
    status: response.status,
    error: typeof shaped.error === 'string' ? shaped.error : 'unreadable',
    message: typeof shaped.message === 'string' ? shaped.message : '',
  }
}
