// A message's files as the App reads them: the file object shaped from the
// server's untrusted JSON, a message carrying `files` only where it has
// any, the address of a file's bytes, which files are pictures, a prepared
// picture's name, a file's type and size in the App's words, and every
// name isolated in every sentence and name a screen reader hears.

import { describe, expect, it } from 'vitest'
import { fileOf, filesOf, isPicture, jpegNamed, MOST_BYTES, MOST_FILES, MOST_PICTURE_BYTES, withFiles, type AttachedFile } from '../../src/lib/files'
import { isolated, W } from '../../src/lib/words'
import { attached } from './attached'

const PICTURE: AttachedFile = attached({ id: '0f1e2d3c4b5a6978', name: 'hill.jpg', media_type: 'image/jpeg', bytes: 182044, width: 2576, height: 1610, direction: 'sent' })
const DOCUMENT: AttachedFile = attached({ id: '8796a5b4c3d2e1f0', name: 'itinerary.pdf', media_type: 'application/pdf', bytes: 1258291, width: null, height: null, direction: 'presented' })

describe('the file object', () => {
  it('is taken as the server gives it, a picture with its sides and any other file with none', () => {
    expect(fileOf({ ...PICTURE })).toEqual(PICTURE)
    expect(fileOf({ ...DOCUMENT, extra: 'kept out' })).toEqual(DOCUMENT)
  })

  it('is refused when any of its fields is not of its shape', () => {
    for (const given of [
      null,
      'hill.jpg',
      [PICTURE],
      { ...PICTURE, id: '' },
      { ...PICTURE, id: 7 },
      { ...PICTURE, name: '' },
      { ...PICTURE, media_type: null },
      { ...PICTURE, bytes: -1 },
      { ...PICTURE, bytes: 1.5 },
      { ...PICTURE, width: 0 },
      { ...PICTURE, height: '1610' },
      { ...PICTURE, direction: 'received' },
      { ...PICTURE, direction: undefined },
    ]) {
      expect(fileOf(given)).toBeNull()
    }
  })

  it('of a message are those of its shape, in order, each once, and none for anything but a list', () => {
    expect(filesOf([PICTURE, { id: 'x' }, DOCUMENT, { ...PICTURE, name: 'again.jpg' }])).toEqual([PICTURE, DOCUMENT])
    expect(filesOf(undefined)).toEqual([])
    expect(filesOf({ 0: PICTURE })).toEqual([])
  })

  it('are carried by a message only where it has any, so that a message with none is the object it was', () => {
    const message = { id: 'm1', sender: 'user' as const, text: 'Hi', time: '2026-12-21T09:00:00+08:00' }
    expect(withFiles({ ...message, files: [] })).toEqual(message)
    expect(withFiles({ ...message, files: [{ id: 1 }] })).toEqual(message)
    expect(withFiles(message)).toEqual(message)
    expect(withFiles({ ...message, files: [DOCUMENT] })).toEqual({ ...message, files: [DOCUMENT] })
  })

  it('has its bytes at /api/files/ and its ID, encoded, never at an address the server gives, and is refused with an ID no address can carry', () => {
    expect(fileOf({ ...PICTURE, address: 'https://elsewhere.example/' })?.address).toBe('/api/files/0f1e2d3c4b5a6978')
    expect(fileOf({ ...PICTURE, id: 'a/b c' })?.address).toBe('/api/files/a%2Fb%20c')
    expect(fileOf({ ...PICTURE, id: '\uDC00' })).toBeNull()
  })

  it('is a picture when the server keeps it as one, a JPEG, a PNG or a WebP, and any other a document', () => {
    for (const type of ['image/jpeg', 'image/png', 'image/webp']) expect(isPicture({ ...PICTURE, media_type: type })).toBe(true)
    for (const type of ['image/gif', 'image/svg+xml', 'application/pdf', 'text/markdown', 'text/plain']) expect(isPicture({ ...PICTURE, media_type: type })).toBe(false)
  })
})

describe('the limits', () => {
  it('are the server’s: 20 MiB a file, 8 MiB a picture and ten files a message, said so in the App’s words', () => {
    expect([MOST_BYTES, MOST_PICTURE_BYTES]).toEqual([20 * 1024 * 1024, 8 * 1024 * 1024])
    expect(MOST_FILES).toBe(10)
    expect(W.files.tooLarge('scan.tiff')).toBe('\u2068scan.tiff\u2069 is over 20 MB, the limit for a file.')
    expect(W.files.tooMany).toBe('A message can have at most 10 files.')
  })
})

describe('a file’s card', () => {
  it('says its size in bytes, whole kilobytes and megabytes to a decimal place, as the photo’s limit is said', () => {
    expect([0, 1, 812, 1023, 1024, 1536, 349_000, 1_048_064, 1_048_576, 1_258_291, 20 * 1024 * 1024].map((bytes) => W.files.size(bytes))).toEqual([
      '0 bytes',
      '1 byte',
      '812 bytes',
      '1,023 bytes',
      '1 KB',
      '2 KB',
      '341 KB',
      '1 MB',
      '1 MB',
      '1.2 MB',
      '20 MB',
    ])
  })

  it('says its type in the words a file’s type is known by, and File for any other', () => {
    expect(['application/pdf', 'text/markdown', 'text/csv', 'text/plain', 'image/jpeg', 'image/png', 'image/webp', 'application/zip', ''].map((type) => W.files.type(type))).toEqual([
      'PDF',
      'Markdown',
      'CSV',
      'Text',
      'JPEG image',
      'PNG image',
      'WebP image',
      'File',
      'File',
    ])
    expect(W.files.facts(W.files.type(DOCUMENT.media_type), W.files.size(DOCUMENT.bytes))).toBe('PDF · 1.2 MB')
  })
})

describe('a prepared picture', () => {
  it('is named as a JPEG: its own name, its extension where it has one replaced by .jpg', () => {
    expect(['IMG_0001.HEIC', 'hill.png', 'dawn.jpeg', 'a.b.webp', 'photo', '.hidden'].map(jpegNamed)).toEqual(['IMG_0001.jpg', 'hill.jpg', 'dawn.jpg', 'a.b.jpg', 'photo.jpg', '.hidden.jpg'])
  })
})

describe('a file’s name in the App’s words', () => {
  // A name that turns what follows it right to left, as U+202E does.
  const TURNED = 'report\u202etxt.exe'

  it('stands between U+2068 and U+2069 in every sentence and every name a screen reader hears', () => {
    const said = [
      W.files.remove(TURNED),
      W.files.retry(TURNED),
      W.files.item(TURNED, W.files.uploading),
      W.files.tooLarge(TURNED),
      W.files.undecodable(TURNED),
      W.files.bad_name(TURNED),
      W.files.too_large(TURNED),
      W.files.unsupported_type(TURNED),
      W.files.unreadable(TURNED),
      W.files.too_many_pixels(TURNED),
      W.files.unreachable(TURNED),
      W.files.notUploaded(TURNED),
      W.files.view(TURNED),
      W.files.notOpened(TURNED),
    ]
    expect(isolated(TURNED)).toBe('\u2068report\u202etxt.exe\u2069')
    expect(said.filter((line) => !line.includes(isolated(TURNED)))).toEqual([])
    // Nothing of the words round it stands inside the isolate.
    expect(said.every((line) => line.split('\u2068').length === 2 && line.split('\u2069').length === 2)).toBe(true)
  })

  it('is said in the developer\'s words', () => {
    expect([
      W.files.tooLarge('a.bin'),
      W.files.too_large('a.bin'),
      W.files.unsupported_type('a.bin'),
      W.files.bad_name('a.bin'),
      W.files.expired,
      W.failure.filesNotUploaded,
      W.files.tooMany,
    ].map((line) => line.replace(/[\u2068\u2069]/g, ''))).toEqual([
      'a.bin is over 20 MB, the limit for a file.',
      'a.bin is too large to send.',
      'a.bin cannot be sent. Only images, PDFs and text files can.',
      'The server does not accept the name a.bin.',
      'The message was not sent because one of its files had expired. Its files are uploading again.',
      'The message was not sent. Its files could not be uploaded again.',
      'A message can have at most 10 files.',
    ])
  })
})
