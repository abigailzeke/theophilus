// The tray of files for the next message (lib/tray.ts), on an upload and
// a preparation of the test's: each file uploaded at once, a picture once
// prepared, under its name as a JPEG's, the pictures prepared one at a
// time; its progress; a file over 20 MiB, an eleventh, a picture the
// browser cannot decode and a file the server refused for its bytes each
// leaving the tray with a sentence; a failed upload marked and retried; a
// removal that stops its upload; the items handed to a message once all
// have arrived; and a message given back, its words once and its files
// uploaded again.

import { describe, expect, it } from 'vitest'
import type { Result } from '../../src/lib/api'
import type { AttachedFile } from '../../src/lib/files'
import { createTray, uploadFailure } from '../../src/lib/tray'
import { W } from '../../src/lib/words'
import { attached } from './attached'

const settle = async () => {
  for (let round = 0; round < 5; round += 1) await new Promise((resolve) => setTimeout(resolve, 0))
}

// An upload the test answers by hand, each kept with its name, its bytes,
// its progress and its stop.
function uploads() {
  const made: Array<{ name: string; file: Blob; progress: (sent: number, total: number) => void; signal?: AbortSignal; answer: (result: Result<AttachedFile>) => void }> = []
  let ids = 0
  const upload = (file: Blob, name: string, progress: (sent: number, total: number) => void, signal?: AbortSignal) =>
    new Promise<Result<AttachedFile>>((answer) => made.push({ name, file, progress, signal, answer }))
  const arrive = (index: number, type = 'application/pdf') =>
    made[index].answer({ ok: true, data: attached({ id: `f${++ids}`, name: made[index].name, media_type: type, bytes: made[index].file.size, width: null, height: null, direction: 'sent' }) })
  return { made, upload, arrive }
}

const file = (name: string, type: string, bytes = 5) => new File([new Uint8Array(bytes)], name, { type })
const JPEG = new Blob(['prepared'], { type: 'image/jpeg' })

describe('a file chosen', () => {
  it('is uploaded at once, as it is, its progress told, and arrives with the server’s object', async () => {
    const { made, upload, arrive } = uploads()
    const tray = createTray({ upload, prepare: async () => JPEG })
    tray.add([file('itinerary.pdf', 'application/pdf')])
    await settle()
    const [item] = tray.state.items
    expect([item.status, item.picture, made.length, made[0].name, made[0].file]).toEqual(['uploading', false, 1, 'itinerary.pdf', made[0].file])
    made[0].progress(2, 5)
    expect(item.sent).toBe(40)
    expect(tray.arrived()).toBe(false)
    arrive(0)
    await settle()
    expect([item.status, item.sent, item.file?.id, item.type]).toEqual(['arrived', 100, 'f1', 'application/pdf'])
    expect(tray.arrived()).toBe(true)
  })

  it('that is a picture is prepared first, and its prepared JPEG uploaded under its name with .jpg for its extension', async () => {
    const { made, upload } = uploads()
    let prepared: (blob: Blob) => void = () => {}
    const tray = createTray({ upload, prepare: () => new Promise((resolve) => (prepared = resolve)) })
    tray.add([file('IMG_0001.HEIC', 'image/heic', 4000)])
    await settle()
    expect([tray.state.items[0].status, tray.state.items[0].name, made.length]).toEqual(['preparing', 'IMG_0001.HEIC', 0])
    prepared(JPEG)
    await settle()
    expect([tray.state.items[0].status, tray.state.items[0].bytes, tray.state.items[0].name, made[0].name, made[0].file]).toEqual(['uploading', JPEG.size, 'IMG_0001.jpg', 'IMG_0001.jpg', JPEG])
  })

  it('that are pictures are prepared one at a time, in their order, each uploaded once prepared, side by side', async () => {
    const { made, upload } = uploads()
    const asked: string[] = []
    const finish: Array<() => void> = []
    const prepare = (chosen: Blob) =>
      new Promise<Blob>((resolve) => {
        asked.push((chosen as File).name)
        finish.push(() => resolve(JPEG))
      })
    const tray = createTray({ upload, prepare })
    tray.add([file('one.png', 'image/png'), file('two.png', 'image/png'), file('three.png', 'image/png')])
    await settle()
    expect([asked, made.length]).toEqual([['one.png'], 0])
    finish[0]()
    await settle()
    expect([asked, made.map((each) => each.name)]).toEqual([['one.png', 'two.png'], ['one.jpg']])
    finish[1]()
    await settle()
    expect([asked, made.map((each) => each.name), tray.state.items.map((item) => item.status)]).toEqual([['one.png', 'two.png', 'three.png'], ['one.jpg', 'two.jpg'], ['uploading', 'uploading', 'preparing']])
  })

  it('that the browser cannot decode as a picture is refused with its sentence', async () => {
    const { made, upload } = uploads()
    const tray = createTray({ upload, prepare: async () => Promise.reject(new Error('undecodable')) })
    tray.add([file('broken.png', 'image/png')])
    await settle()
    expect([tray.state.items.length, made.length, tray.state.sentences]).toEqual([0, 0, [W.files.undecodable('broken.png')]])
  })

  it('over 20 MiB, or past the tenth, is refused with its sentence, and the rest are taken', async () => {
    const { made, upload } = uploads()
    const tray = createTray({ upload, prepare: async () => JPEG })
    const large = file('scan.tiff', 'image/tiff')
    Object.defineProperty(large, 'size', { value: 20 * 1024 * 1024 + 1 })
    const exactly = file('limit.bin', 'application/octet-stream')
    Object.defineProperty(exactly, 'size', { value: 20 * 1024 * 1024 })
    tray.add([large, exactly, ...Array.from({ length: 10 }, (_, index) => file(`note-${index + 1}.txt`, 'text/plain'))])
    await settle()
    expect(tray.state.items.map((item) => item.name)).toEqual(['limit.bin', ...Array.from({ length: 9 }, (_, index) => `note-${index + 1}.txt`)])
    expect(tray.state.sentences).toEqual([W.files.tooLarge('scan.tiff'), W.files.tooMany])
    expect(made.length).toBe(10)
    tray.add([file('one-more.txt', 'text/plain')])
    expect([tray.state.items.length, tray.state.sentences]).toEqual([10, [W.files.tooMany]])
  })
})

describe('an upload that fails', () => {
  it('is marked with its sentence, and retried by a tap when the server may take it then', async () => {
    const { made, upload, arrive } = uploads()
    const tray = createTray({ upload, prepare: async () => JPEG })
    tray.add([file('itinerary.pdf', 'application/pdf')])
    await settle()
    made[0].answer({ ok: false, kind: 'unreachable' })
    await settle()
    const [item] = tray.state.items
    expect([item.status, item.failure, tray.arrived()]).toEqual(['failed', W.files.unreachable('itinerary.pdf'), false])
    tray.retry(item.key)
    await settle()
    expect([item.status, item.failure, made.length]).toEqual(['uploading', null, 2])
    arrive(1)
    await settle()
    expect(item.status).toBe('arrived')
  })

  it('refused by the server for its bytes is final, said why, where a failure another upload could pass is not', () => {
    const refused = (status: number, error: string) => uploadFailure('hill.jpg', { ok: false, kind: 'refused', status, error, message: '' })
    expect(refused(400, 'bad_name')).toEqual({ sentence: W.files.bad_name('hill.jpg'), final: true })
    expect(refused(413, 'too_large')).toEqual({ sentence: W.files.too_large('hill.jpg'), final: true })
    expect(refused(415, 'unsupported_type')).toEqual({ sentence: W.files.unsupported_type('hill.jpg'), final: true })
    expect(refused(422, 'unreadable')).toEqual({ sentence: W.files.unreadable('hill.jpg'), final: true })
    expect(refused(422, 'too_many_pixels')).toEqual({ sentence: W.files.too_many_pixels('hill.jpg'), final: true })
    // A failure of the server's, or an answer that is not the server's,
    // may pass.
    expect(refused(500, 'failed')).toEqual({ sentence: W.files.notUploaded('hill.jpg'), final: false })
    expect(refused(413, 'bad_response')).toEqual({ sentence: W.files.notUploaded('hill.jpg'), final: false })
    expect(refused(503, 'memory_unavailable')).toEqual({ sentence: W.files.notUploaded('hill.jpg'), final: false })
  })

  it('refused for its bytes leaves the tray, its sentence under it, and holds nothing back', async () => {
    const { made, upload, arrive } = uploads()
    const tray = createTray({ upload, prepare: async () => JPEG })
    tray.add([file('archive.zip', 'application/zip'), file('notes.md', 'text/markdown')])
    await settle()
    made[0].answer({ ok: false, kind: 'refused', status: 415, error: 'unsupported_type', message: '' })
    arrive(1, 'text/markdown')
    await settle()
    expect([tray.state.items.map((item) => item.name), tray.state.sentences, tray.arrived()]).toEqual([['notes.md'], [W.files.unsupported_type('archive.zip')], true])
  })
})

describe('an item removed', () => {
  it('leaves the tray, its upload stopped and its answer passed over, and the tray’s sentences go', async () => {
    const { made, upload, arrive } = uploads()
    const tray = createTray({ upload, prepare: async () => JPEG })
    tray.add([file('a.txt', 'text/plain'), file('b.txt', 'text/plain')])
    tray.add([file('c.png', 'image/png')])
    await settle()
    tray.state.sentences = ['A sentence.']
    tray.remove(tray.state.items[0].key)
    expect([made[0].signal?.aborted, tray.state.items.map((item) => item.name), tray.state.sentences]).toEqual([true, ['b.txt', 'c.jpg'], []])
    arrive(0)
    await settle()
    expect(tray.state.items.map((item) => item.status)).toEqual(['uploading', 'uploading'])
  })
})

describe('the items', () => {
  it('are handed to the message being sent only once all have arrived, as uploaded, and the tray is emptied', async () => {
    const { made, upload, arrive } = uploads()
    const tray = createTray({ upload, prepare: async () => JPEG })
    tray.add([file('hill.png', 'image/png'), file('notes.md', 'text/markdown')])
    await settle()
    // The picture is uploaded once prepared, after the document, as a JPEG.
    expect(made.map((each) => each.name)).toEqual(['notes.md', 'hill.jpg'])
    arrive(1, 'image/jpeg')
    await settle()
    expect(tray.take()).toBeNull()
    arrive(0, 'text/markdown')
    await settle()
    const taken = tray.take()
    expect(taken?.map((each) => [each.name, each.source === JPEG, each.file.id])).toEqual([
      ['hill.jpg', true, 'f1'],
      ['notes.md', false, 'f2'],
    ])
    expect([tray.state.items, tray.state.sentences]).toEqual([[], []])
  })

  it('of a message given back come before any chosen since, uploaded again, and its words are taken once', async () => {
    const { made, upload } = uploads()
    const tray = createTray({ upload, prepare: async () => JPEG })
    tray.add([file('later.txt', 'text/plain')])
    const kept = { source: JPEG, name: 'hill.png', file: attached({ id: 'gone', name: 'hill.png', media_type: 'image/jpeg', bytes: JPEG.size, width: 10, height: 10, direction: 'sent' }) }
    tray.giveBack('The hill.', [kept])
    await settle()
    expect(tray.state.items.map((item) => [item.name, item.picture, item.status])).toEqual([
      ['hill.png', true, 'uploading'],
      ['later.txt', false, 'uploading'],
    ])
    expect(made.map((each) => [each.name, each.file === JPEG])).toEqual([
      ['later.txt', false],
      ['hill.png', true],
    ])
    expect(tray.state.sentences).toEqual([W.files.expired])
    expect([tray.takeBack(), tray.takeBack()]).toEqual(['The hill.', null])
  })
})
