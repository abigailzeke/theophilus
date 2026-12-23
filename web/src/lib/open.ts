// How a file of the conversation opens, and how it is shared.
//
// A picture opens in the App's own viewer (PictureViewer), and Markdown and
// text in its reader (ReaderView). Any other file, a PDF, is shared as
// sharingOf() says, as the share control shares any file:
// - to the device's share sheet on a coarse pointer, a phone's or a
//   tablet's, where the browser can share a file of its type, so that the
//   device shows it in its own viewer, or keeps it, and the App stays where
//   it was, as a home-screen app would not, its one view replaced by the
//   file with no way back;
// - in a new tab everywhere else, in the browser's own viewer.
//
// A card, a file of the Files view and the share control are each a link
// to the file's bytes that opens in a new tab. pressed() is the one
// function behind a press on a card or a listed file, which opens a
// picture in the viewer and Markdown or text in the reader, where its
// caller holds them, and sends any other file where shared() does; and
// shared() is the one behind a press on the share control: where the file
// is shared, it stops the link and hands the file to the share sheet. A
// share sheet opens only within the user's tap, and needs the file's
// bytes. The reader has them, and gives them. Elsewhere readied() and
// warm() begin to read them as the tap begins, and share() hands them on
// once they are read, keeping the last file read, so that a tap the
// browser no longer counts as the user's by then shares it at the next.
// What the reader gives is never kept here.

import { isPicture, type AttachedFile } from './files'

export type Sharing = 'share' | 'tab'
export type Opening = 'viewer' | 'reader' | Sharing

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

// Whether the reader draws a file: Markdown, and any text.
export function isReadable(file: AttachedFile): boolean {
  return file.media_type.startsWith('text/')
}

export function sharingOf(file: AttachedFile, nav: Navigator = navigator, touch: boolean = coarse()): Sharing {
  return touch && sharesType(file.name, file.media_type, nav) ? 'share' : 'tab'
}

export function openingOf(file: AttachedFile, nav: Navigator = navigator, touch: boolean = coarse()): Opening {
  if (isPicture(file)) return 'viewer'
  if (isReadable(file)) return 'reader'
  return sharingOf(file, nav, touch)
}

// The file being read for sharing, or read last: the address of its bytes,
// which for a listed file names its version, and those bytes as a File, or
// the reading's failure.
let kept: { address: string; read: Promise<File | null> } | null = null

export function warm(file: AttachedFile, fetcher: typeof fetch = fetch): Promise<File | null> {
  if (kept?.address === file.address) return kept.read
  const read = fetcher(file.address, { credentials: 'same-origin' })
    .then(async (response) => (response.ok ? new File([await response.blob()], file.name, { type: file.media_type }) : null))
    .catch(() => null)
  kept = { address: file.address, read }
  return read
}

// Shares a file through the device's share sheet, from `bytes` where they
// are given, and otherwise from what warm() reads. Resolves to false when
// its bytes could not be read, and to true otherwise, whether or not the
// sheet was used or dismissed.
export async function share(file: AttachedFile, nav: Navigator = navigator, fetcher: typeof fetch = fetch, bytes?: Blob): Promise<boolean> {
  const read = bytes ? new File([bytes], file.name, { type: file.media_type }) : await warm(file, fetcher)
  if (!read) {
    if (kept?.address === file.address) kept = null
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

// A press on a link to a file's bytes, a card's or the share control's:
// where the file is shared, the link is stopped and the file shared, from
// `bytes` where they are given; elsewhere the link opens its new tab.
// Resolves to false when the bytes to share could not be read, and to
// true otherwise.
// Whether it shares may be given, as asked once already; otherwise it is
// asked here.
export function shared(
  event: MouseEvent,
  file: AttachedFile,
  { bytes, nav = navigator, touch = coarse(), fetcher = fetch, sharing }: { bytes?: Blob; nav?: Navigator; touch?: boolean; fetcher?: typeof fetch; sharing?: Sharing } = {},
): Promise<boolean> {
  if ((sharing ?? sharingOf(file, nav, touch)) !== 'share') return Promise.resolve(true)
  event.preventDefault()
  return share(file, nav, fetcher, bytes)
}

// Where a press on a file's link opens it in the App: a picture in the
// viewer, where the link's caller has one, and Markdown or text in the
// reader.
export interface Openers {
  view?: (file: AttachedFile) => void
  read: (file: AttachedFile) => void
}

// A pointer coming down on a file's link: where a press shares the file,
// its bytes begin to be read, so that they are in hand within the tap the
// share sheet needs.
export function readied(file: AttachedFile, nav: Navigator = navigator, touch: boolean = coarse()): void {
  if (openingOf(file, nav, touch) === 'share') void warm(file)
}

// A press on a link to a file's bytes, a card's or a listed file's: by a
// plain press, a picture opens in the viewer and Markdown or text in the
// reader, as `to` says, the link stopped; a press with a key held, or by
// another button, and a picture with no viewer given, are the link's own,
// which opens a new tab; and any other file goes where shared() sends it.
// Resolves to false when the bytes to share could not be read, and to
// true otherwise.
export function pressed(event: MouseEvent, file: AttachedFile, to: Openers, { nav = navigator, touch = coarse() }: { nav?: Navigator; touch?: boolean } = {}): Promise<boolean> {
  const opening = openingOf(file, nav, touch)
  if (opening === 'viewer' || opening === 'reader') {
    const open = opening === 'viewer' ? to.view : to.read
    if (open && event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey) {
      event.preventDefault()
      open(file)
    }
    return Promise.resolve(true)
  }
  return shared(event, file, { nav, touch, sharing: opening })
}
