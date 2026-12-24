// The agent's photo, as the App prepares and sends it, and the
// preparation a picture sent with a message shares with it.
//
// preparePhoto() draws the chosen picture on a canvas, by default as the
// photo's preparation says: cropped about its centre to a square (the
// round frame's proportions), scaled to at most LONGEST pixels a side and
// encoded as a JPEG at QUALITY. Given another preparation, it draws the
// picture whole, uncropped, its long edge at most that preparation's, at
// that quality, as a picture sent with a message is (PICTURE). What
// reaches the server is a JPEG that holds only pixels: no location, camera
// or date. The chosen file itself is never sent.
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

// How a picture is prepared: the most pixels on its long edge, the JPEG's
// quality, and whether it is cropped to the square about its centre.
export interface Preparation {
  longest: number
  quality: number
  square: boolean
}

// The agent's photo, and a picture sent with a message.
export const PHOTO: Preparation = { longest: LONGEST, quality: QUALITY, square: true }
export const PICTURE: Preparation = { longest: 2576, quality: 0.9, square: false }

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
// frame shows whole, and its drawn size: at most `longest` pixels a side,
// LONGEST unless given, never scaled up. Both sides are whole pixels, at
// least 1.
export function cropOf(width: number, height: number, longest = LONGEST): Crop {
  const side = Math.min(width, height)
  const drawn = Math.min(side, longest)
  return {
    sx: Math.floor((width - side) / 2),
    sy: Math.floor((height - side) / 2),
    sw: side,
    sh: side,
    width: drawn,
    height: drawn,
  }
}

// The whole of a width × height picture, and its drawn size: its long edge
// at most `longest` pixels, never scaled up, its proportions kept. Both
// sides are whole pixels, at least 1.
export function wholeOf(width: number, height: number, longest: number): Crop {
  const scale = Math.min(1, longest / Math.max(width, height))
  return {
    sx: 0,
    sy: 0,
    sw: width,
    sh: height,
    width: Math.max(1, Math.round(width * scale)),
    height: Math.max(1, Math.round(height * scale)),
  }
}

// Thrown when the browser cannot read a picture or encode it as a JPEG.
export class PhotoUnreadable extends Error {
  constructor() {
    super('This picture could not be read.')
    this.name = 'PhotoUnreadable'
  }
}

// Returns a JPEG of the chosen file, cropped as cropOf() says, or whole as
// wholeOf() says, by the preparation given, the photo's unless another is,
// and drawn over white, so a transparent picture gets a background. The
// file is decoded with createImageBitmap, which the page's policy allows,
// and turned upright by its own orientation. The canvas is emptied once
// its JPEG is made.
export async function preparePhoto(file: Blob, preparation: Preparation = PHOTO): Promise<Blob> {
  let bitmap: ImageBitmap
  try {
    bitmap = await createImageBitmap(file, { imageOrientation: 'from-image' })
  } catch {
    throw new PhotoUnreadable()
  }
  try {
    if (!bitmap.width || !bitmap.height) throw new PhotoUnreadable()
    const crop = preparation.square ? cropOf(bitmap.width, bitmap.height, preparation.longest) : wholeOf(bitmap.width, bitmap.height, preparation.longest)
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
    const made = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, 'image/jpeg', preparation.quality))
    // The canvas's pixels let go at once, rather than when it is collected.
    canvas.width = 0
    canvas.height = 0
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

// How long a photo's setting or removal waits for its answer, in
// milliseconds, before it is unreachable, so that what waits for the
// outcome always has one: as long as a file's upload may be silent
// (lib/api.ts, UPLOAD_SILENCE), and a prepared photo is far smaller.
export const PHOTO_WAIT = 45000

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
      signal: AbortSignal.timeout(PHOTO_WAIT),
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
