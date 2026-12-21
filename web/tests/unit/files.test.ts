// A message's files as the App reads them: the file object shaped from the
// server's untrusted JSON, a message carrying `files` only where it has
// any, the path of a file's bytes, which files are pictures, and a file's
// type and size in the App's words.

import { describe, expect, it } from 'vitest'
import { fileOf, filePath, filesOf, isPicture, MOST_BYTES, MOST_FILES, withFiles, type AttachedFile } from '../../src/lib/files'
import { W } from '../../src/lib/words'

const PICTURE: AttachedFile = { id: '0f1e2d3c4b5a6978', name: 'hill.jpg', media_type: 'image/jpeg', bytes: 182044, width: 2576, height: 1610, direction: 'sent' }
const DOCUMENT: AttachedFile = { id: '8796a5b4c3d2e1f0', name: 'itinerary.pdf', media_type: 'application/pdf', bytes: 1258291, width: null, height: null, direction: 'presented' }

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

  it('has its bytes at /api/files/ and its ID, encoded', () => {
    expect(filePath('0f1e2d3c4b5a6978')).toBe('/api/files/0f1e2d3c4b5a6978')
    expect(filePath('a/b c')).toBe('/api/files/a%2Fb%20c')
  })

  it('is a picture when the server keeps it as one, a JPEG, a PNG or a WebP, and any other a document', () => {
    for (const type of ['image/jpeg', 'image/png', 'image/webp']) expect(isPicture({ ...PICTURE, media_type: type })).toBe(true)
    for (const type of ['image/gif', 'image/svg+xml', 'application/pdf', 'text/markdown', 'text/plain']) expect(isPicture({ ...PICTURE, media_type: type })).toBe(false)
  })
})

describe('the limits', () => {
  it('are the server’s: 20 MiB a file and ten files a message, said so in the App’s words', () => {
    expect(MOST_BYTES).toBe(20 * 1024 * 1024)
    expect(MOST_FILES).toBe(10)
    expect(W.files.tooLarge('scan.tiff')).toBe('scan.tiff is larger than 20 MB, the most a file can hold.')
    expect(W.files.tooMany).toBe('A message can carry at most 10 files.')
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
