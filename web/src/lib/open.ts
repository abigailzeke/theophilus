// How a file of the conversation opens.
//
// A picture opens in the App's own viewer (PictureViewer). Any other file
// is a link to its bytes that opens in a new tab, in the browser's own
// viewer, but where openingOf() says otherwise:
// - a PDF goes to the device's share sheet on a coarse pointer, a phone's
//   or a tablet's, where the browser can share a file, so that the device
//   shows it in its own viewer and the App stays where it was, as a
//   home-screen app would not, its one view replaced by the PDF with no
//   way back; on a fine pointer it opens in a new tab, as any other;
// - Markdown and text open in a new tab, until the reader, a later slice,
//   draws them in the App: this is where it will be called from.
//
// To share a PDF the App needs its bytes, and a share sheet opens only
// within the user's tap. warm() begins to read them as the tap begins,
// and share() hands them on once they are read, keeping the last file
// read, so that a tap the browser no longer counts as the user's by then
// shares it at the next.

import { filePath, isPicture, type AttachedFile } from './files'

export type Opening = 'viewer' | 'share' | 'tab'

// Whether this browser can share a file of a type, asked of a file with
// no bytes, since the answer depends on its type alone.
export function sharesType(name: string, type: string, nav: Navigator = navigator): boolean {
  if (typeof nav.canShare !== 'function' || typeof nav.share !== 'function') return false
  try {
    return nav.canShare({ files: [new File([], name, { type })] })
  } catch {
    return false
  }
}

// Whether the device's pointer is coarse, a finger's.
const coarse = () => typeof matchMedia === 'function' && matchMedia('(pointer: coarse)').matches

export function openingOf(file: AttachedFile, nav: Navigator = navigator, touch: boolean = coarse()): Opening {
  if (isPicture(file)) return 'viewer'
  if (file.media_type === 'application/pdf' && touch && sharesType(file.name, file.media_type, nav)) return 'share'
  return 'tab'
}

// The file being read for sharing, or read last: its ID and its bytes as
// a File, or the reading's failure.
let kept: { id: string; read: Promise<File | null> } | null = null

export function warm(file: AttachedFile, fetcher: typeof fetch = fetch): Promise<File | null> {
  if (kept?.id === file.id) return kept.read
  const read = fetcher(filePath(file.id), { credentials: 'same-origin' })
    .then(async (response) => (response.ok ? new File([await response.blob()], file.name, { type: file.media_type }) : null))
    .catch(() => null)
  kept = { id: file.id, read }
  return read
}

// Shares a file through the device's share sheet. Resolves to false when
// its bytes could not be read, and to true otherwise, whether or not the
// sheet was used or dismissed.
export async function share(file: AttachedFile, nav: Navigator = navigator, fetcher: typeof fetch = fetch): Promise<boolean> {
  const read = await warm(file, fetcher)
  if (!read) {
    if (kept?.id === file.id) kept = null
    return false
  }
  try {
    await nav.share({ files: [read] })
  } catch {
    // Dismissed, or the tap no longer counted: the bytes are kept for the
    // next.
  }
  return true
}
