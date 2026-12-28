// The files under outputs/, as the Files view's list holds them
// (lib/outputs.ts): each page shaped from untrusted JSON, a file that opens
// as a whole file object and one that does not by its refusal; the first
// page read as the view opens, said while it is read and when it could not
// be, and read again by Retry; older pages appended at the list's foot,
// each file once; the first page read again at a notice and merged in,
// the older pages read kept; only the newest read applying its answer;
// and a file deleted, or found gone, taken out of the list, and how a
// deletion that did not take ended.

import { describe, expect, it } from 'vitest'
import type { Result } from '../../src/lib/api'
import { createOutputs, fileFrom, outputDays, outputOf, outputPath, pageOf, type Output } from '../../src/lib/outputs'

// A file as GET /api/outputs gives one, its ID of its name alone, as the
// server's is of its path, and changed `at` seconds into the morning, and
// `nanos` nanoseconds, which its cursor alone tells.
const idOf = (name: string) => [...name].map((char) => char.charCodeAt(0).toString(16)).join('').padEnd(16, '0').slice(0, 16)
const cursorOf = (id: string, at: number, nanos = 0) => `${BigInt(Date.UTC(2026, 11, 22, 9, 0, at)) * 1000000n + BigInt(nanos)}.${id}`
function given(name: string, at: number, { folder = '', refused = null as string | null, id = idOf(name), nanos = 0 } = {}) {
  return {
    id,
    name,
    media_type: refused === null ? 'text/markdown' : null,
    bytes: 120,
    width: null,
    height: null,
    direction: 'presented',
    folder,
    changed: new Date(Date.UTC(2026, 11, 22, 9, 0, at)).toISOString().replace('.000Z', '+00:00'),
    cursor: cursorOf(id, at, nanos),
    refused,
  }
}
const ok = (data: unknown): Result<unknown> => ({ ok: true, data })

// A list over pages given by their cursor, the first by '', each answered
// when the test lets it.
function listOver(pages: Record<string, unknown>) {
  const asked: string[] = []
  const waiting: Array<() => void> = []
  let holding = false
  const deleted: string[] = []
  const deletions: Array<Result<unknown>> = []
  const list = createOutputs(
    (before) => {
      asked.push(before ?? '')
      const answer = (pages[before ?? ''] as Result<unknown> | undefined) ?? ok({ files: [], before: null })
      if (!holding) return Promise.resolve(answer)
      return new Promise((resolve) => waiting.push(() => resolve(answer)))
    },
    async (path) => {
      deleted.push(path)
      return deletions.shift() ?? ok({ deleted: path })
    },
  )
  return {
    list,
    asked,
    deleted,
    deletions,
    hold: () => (holding = true),
    // Lets the reads after this one answer at once, and gives what lets the
    // one held answer.
    first: () => {
      holding = false
      return waiting.splice(0)[0]
    },
    let: () => {
      holding = false
      for (const each of waiting.splice(0)) each()
    },
  }
}
const settle = () => new Promise((resolve) => setTimeout(resolve, 0))
const names = (outputs: readonly Output[]) => outputs.map((each) => each.name)

describe('a page of files', () => {
  it('shapes a file that opens as a file object of the agent’s, its bytes at its path under outputs/ with its version, and one that does not by its refusal', () => {
    const opens = outputOf(given('plan.md', 1, { folder: 'week' }))
    const not = outputOf(given('itinerary.docx', 2, { refused: 'unsupported_type' }))
    expect(opens).toEqual({
      id: given('plan.md', 1).id,
      name: 'plan.md',
      bytes: 120,
      folder: 'week',
      changed: new Date(Date.UTC(2026, 11, 22, 9, 0, 1)),
      cursor: cursorOf(idOf('plan.md'), 1),
      file: { id: given('plan.md', 1).id, name: 'plan.md', media_type: 'text/markdown', bytes: 120, width: null, height: null, direction: 'presented', address: `/api/outputs/week%2Fplan.md?version=120-${BigInt(Date.UTC(2026, 11, 22, 9, 0, 1)) * 1000000n}` },
      refused: null,
      deletable: true,
    })
    expect(not).toMatchObject({ name: 'itinerary.docx', file: null, refused: 'unsupported_type', deletable: true })
  })

  it.each([
    ['name', 'caf\uDCE9.md', ''],
    ['folder', 'plan.md', 'caf\uDCE9'],
  ])('keeps a file whose %s is not UTF-8 as one that is neither opened nor deleted', (_what, name, folder) => {
    expect(outputOf(given(name, 1, { folder, refused: 'bad_name' }))).toMatchObject({ name, folder, file: null, refused: 'bad_name', deletable: false })
  })

  it.each([
    ['no folder', { folder: undefined }],
    ['a time with no offset', { changed: '2026-12-22T09:00:00' }],
    ['the user’s file', { direction: 'sent' }],
    ['a path no address can carry', { folder: 'caf\uDCE9' }],
    ['a refusal with a type', { refused: 'unsupported_type' }],
    ['an empty refusal', { refused: '', media_type: null }],
    ['a size that is no whole number', { bytes: 1.5 }],
    ['no cursor', { cursor: undefined }],
    ['a cursor that tells no time', { cursor: 'soon.0123456789abcdef' }],
  ])('passes over a file of %s', (_what, changed) => {
    expect(outputOf({ ...given('plan.md', 1), ...changed })).toBeNull()
  })

  it('gives a file that is told of elsewhere the object it opens by, its bytes at its path under outputs/, with its version by its size and when it was changed, and with none where that is not told', () => {
    const facts = { path: 'trips/a plan & one?.md', name: 'a plan & one?.md', mediaType: 'text/markdown', bytes: 120, changed: null }
    const file = { id: facts.path, name: facts.name, media_type: 'text/markdown', bytes: 120, width: null, height: null, direction: 'presented' }
    const at = '/api/outputs/trips%2Fa%20plan%20%26%20one%3F.md'
    expect(fileFrom(facts)).toEqual({ ...file, address: at })
    expect(fileFrom({ ...facts, changed: '2026-12-23T01:12:44.123456789+00:00' })).toEqual({ ...file, address: `${at}?version=120-1797988364123456789` })
    expect(fileFrom({ ...facts, bytes: 0, changed: '2026-12-23T01:12:44+00:00' })!.address).toBe(`${at}?version=0-1797988364000000000`)
  })

  it('gives none for one that is gone or cannot be opened: with no path, no type or no size, or a path that no address can carry', () => {
    const facts = { path: 'plan.md', name: 'plan.md', mediaType: 'text/markdown', bytes: 120, changed: null }
    expect([{ path: null }, { mediaType: null }, { bytes: null }, { path: 'caf\uDCE9.md' }].map((less) => fileFrom({ ...facts, ...less }))).toEqual([null, null, null, null])
  })

  it('gives each file once, by its ID, in its order, with its cursor; and none for a body that is no page', () => {
    const page = pageOf({ files: [given('a.md', 3), given('b.md', 2), given('a.md', 3), { name: 'broken' }], before: '1.0123456789abcdef' })
    expect({ names: names(page!.outputs), before: page!.before }).toEqual({ names: ['a.md', 'b.md'], before: '1.0123456789abcdef' })
    for (const body of [null, [], { files: {} }, { files: [], before: '' }, { files: [], before: 3 }]) expect(pageOf(body)).toBeNull()
  })

  it('groups the files by the day each was last changed on, in order, and says a file’s path under outputs/', () => {
    const outputs = [given('a.md', 3), given('b.md', 2, { folder: 'week/days' }), given('c.md', 1)].map((each) => outputOf(each)!)
    const days = outputDays(outputs, (date) => (date.getUTCSeconds() > 1 ? 'late' : 'early'))
    expect(days.map((day) => [day.key, names(day.outputs)])).toEqual([
      ['late', ['a.md', 'b.md']],
      ['early', ['c.md']],
    ])
    expect(outputs.map(outputPath)).toEqual(['a.md', 'week/days/b.md', 'c.md'])
  })
})

describe('the list', () => {
  it('reads the first page as it opens, saying so until it is in hand', async () => {
    const made = listOver({ '': ok({ files: [given('a.md', 2), given('b.md', 1)], before: null }) })
    made.hold()
    made.list.open()
    const reading = made.list.state.phase
    made.let()
    await settle()
    expect({ reading, phase: made.list.state.phase, names: names(made.list.state.outputs), asked: made.asked }).toEqual({ reading: 'reading', phase: 'shown', names: ['a.md', 'b.md'], asked: [''] })
  })

  it.each([
    ['no answer', { ok: false, kind: 'unreachable' }],
    ['a refusal', { ok: false, kind: 'refused', status: 500, error: 'failed', message: '' }],
    ['a body that is no page', ok({ files: 'none' })],
  ])('says it could not read the first page on %s, and Retry reads it again', async (_what, answer) => {
    const made = listOver({ '': answer as Result<unknown> })
    made.list.open()
    await settle()
    const failed = made.list.state.phase
    made.list.retry()
    const again = made.list.state.phase
    await settle()
    expect({ failed, again, asked: made.asked }).toEqual({ failed: 'failed', again: 'reading', asked: ['', ''] })
  })

  it('appends the older page at its foot, each file once, and its cursor with it', async () => {
    const made = listOver({
      '': ok({ files: [given('a.md', 3), given('b.md', 2)], before: 'p2' }),
      p2: ok({ files: [given('b.md', 2), given('c.md', 1)], before: null }),
    })
    made.list.open()
    await settle()
    const busy = made.list.older()
    const held = made.list.state.olderBusy
    await busy
    expect({ held, names: names(made.list.state.outputs), before: made.list.state.before, busy: made.list.state.olderBusy, asked: made.asked }).toEqual({
      held: true,
      names: ['a.md', 'b.md', 'c.md'],
      before: null,
      busy: false,
      asked: ['', 'p2'],
    })
  })

  it('says where the older page could not be read, keeps what it holds, and reads it again at the next press', async () => {
    const made = listOver({ '': ok({ files: [given('a.md', 3)], before: 'p2' }), p2: { ok: false, kind: 'unreachable' } })
    made.list.open()
    await settle()
    await made.list.older()
    const failed = { said: made.list.state.olderFailed, names: names(made.list.state.outputs), before: made.list.state.before }
    await made.list.older()
    expect({ failed, asked: made.asked }).toEqual({ failed: { said: true, names: ['a.md'], before: 'p2' }, asked: ['', 'p2', 'p2'] })
  })

  it('reads the first page again at a notice, its files in place of those it reaches, and those held below it kept', async () => {
    const pages: Record<string, unknown> = {
      '': ok({ files: [given('b.md', 4), given('c.md', 3), given('d.md', 2)], before: 'p2' }),
      p2: ok({ files: [given('e.md', 1), given('f.md', 0)], before: null }),
    }
    const made = listOver(pages)
    made.list.open()
    await settle()
    await made.list.older()
    // A new file at the top, and c.md changed since, which leaves its place
    // for the page's; those held below the page stay, and every page is
    // still read.
    pages[''] = ok({ files: [given('a.md', 9), given('c.md', 8), given('b.md', 4)], before: 'p1' })
    made.list.refresh()
    await settle()
    expect({ names: names(made.list.state.outputs), before: made.list.state.before }).toEqual({ names: ['a.md', 'c.md', 'b.md', 'd.md', 'e.md', 'f.md'], before: null })
  })

  // Files changed within one second, newest first by their nanoseconds, an
  // ID of its own to each, so that an ID never says their order.
  const instants: Record<string, [string, number]> = { 'a.md': ['aaaaaaaaaaaaaaaa', 900], 'b.md': ['bbbbbbbbbbbbbbbb', 800], 'c.md': ['3333333333333333', 700], 'd.md': ['4444444444444444', 600] }
  const instant = (name: string) => given(name, 5, { id: instants[name][0], nanos: instants[name][1] })
  const cursor = (name: string) => cursorOf(instants[name][0], 5, instants[name][1])
  async function held(first: string[], older: string[]) {
    const pages: Record<string, unknown> = {
      '': ok({ files: first.map(instant), before: cursor(first.at(-1)!) }),
      [cursor(first.at(-1)!)]: ok({ files: older.map(instant), before: null }),
    }
    const made = listOver(pages)
    made.list.open()
    await settle()
    await made.list.older()
    return { ...made, pages }
  }

  it('keeps, at a notice, the files held below the page that were changed in the same second as its last', async () => {
    const made = await held(['a.md', 'b.md'], ['c.md', 'd.md'])
    made.list.refresh()
    await settle()
    expect(names(made.list.state.outputs)).toEqual(['a.md', 'b.md', 'c.md', 'd.md'])
  })

  it('takes out, at a notice, a file deleted on another device that was changed in the same second as the page’s last', async () => {
    const made = await held(['a.md', 'b.md'], ['c.md', 'd.md'])
    made.pages[''] = ok({ files: [instant('a.md'), instant('c.md')], before: cursor('c.md') })
    made.list.refresh()
    await settle()
    expect(names(made.list.state.outputs)).toEqual(['a.md', 'c.md', 'd.md'])
  })

  it('takes the page and its cursor in place of what it holds, at a notice, when no file of the page stands where one held did', async () => {
    const pages: Record<string, unknown> = {
      '': ok({ files: [given('c.md', 3), given('d.md', 2)], before: 'old' }),
      old: ok({ files: [given('e.md', 1)], before: null }),
    }
    const made = listOver(pages)
    made.list.open()
    await settle()
    await made.list.older()
    // More new files than the page holds, one of them c.md, changed since.
    pages[''] = ok({ files: [given('a.md', 9), given('c.md', 8)], before: 'new' })
    pages.new = ok({ files: [given('b.md', 7), given('d.md', 2), given('e.md', 1)], before: null })
    made.list.refresh()
    await settle()
    const fresh = { names: names(made.list.state.outputs), before: made.list.state.before }
    await made.list.older()
    expect({ fresh, whole: names(made.list.state.outputs) }).toEqual({ fresh: { names: ['a.md', 'c.md'], before: 'new' }, whole: ['a.md', 'c.md', 'b.md', 'd.md', 'e.md'] })
  })

  it('drops an older page read for a list that a notice’s page has replaced since', async () => {
    const pages: Record<string, unknown> = { '': ok({ files: [given('c.md', 3)], before: 'old' }), old: ok({ files: [given('d.md', 2)], before: null }) }
    const made = listOver(pages)
    made.list.open()
    await settle()
    made.hold()
    const older = made.list.older()
    pages[''] = ok({ files: [given('a.md', 9)], before: 'new' })
    const let_ = made.first()
    made.list.refresh()
    await settle()
    const fresh = names(made.list.state.outputs)
    let_()
    await older
    expect({ fresh, after: names(made.list.state.outputs), before: made.list.state.before, busy: made.list.state.olderBusy, failed: made.list.state.olderFailed }).toEqual({
      fresh: ['a.md'],
      after: ['a.md'],
      before: 'new',
      busy: false,
      failed: false,
    })
  })

  it('takes the first page whole at a notice when it holds every file', async () => {
    const pages: Record<string, unknown> = { '': ok({ files: [given('a.md', 3), given('b.md', 2)], before: null }) }
    const made = listOver(pages)
    made.list.open()
    await settle()
    pages[''] = ok({ files: [given('b.md', 2)], before: null })
    made.list.refresh()
    await settle()
    expect(names(made.list.state.outputs)).toEqual(['b.md'])
  })

  it('keeps the list as it is shown while a notice’s read is in flight, and where it fails', async () => {
    const pages: Record<string, unknown> = { '': ok({ files: [given('a.md', 3)], before: null }) }
    const made = listOver(pages)
    made.list.open()
    await settle()
    pages[''] = { ok: false, kind: 'unreachable' }
    made.hold()
    made.list.refresh()
    const meanwhile = { phase: made.list.state.phase, names: names(made.list.state.outputs) }
    made.let()
    await settle()
    expect({ meanwhile, after: { phase: made.list.state.phase, names: names(made.list.state.outputs) } }).toEqual({
      meanwhile: { phase: 'shown', names: ['a.md'] },
      after: { phase: 'shown', names: ['a.md'] },
    })
  })

  it('reads the first page once more after the read in flight, for however many notices came during it', async () => {
    const pages: Record<string, unknown> = { '': ok({ files: [given('a.md', 1)], before: null }) }
    const made = listOver(pages)
    made.hold()
    made.list.open()
    made.list.refresh()
    made.list.refresh()
    pages[''] = ok({ files: [given('b.md', 2), given('a.md', 1)], before: null })
    const during = made.asked.length
    made.let()
    await settle()
    const first = { names: names(made.list.state.outputs), asked: made.asked.length }
    // And during a read a notice asked for: one more again.
    made.hold()
    made.list.refresh()
    made.list.refresh()
    const again = made.asked.length
    made.let()
    await settle()
    expect({ during, first, again, after: made.asked.length, names: names(made.list.state.outputs) }).toEqual({ during: 1, first: { names: ['b.md', 'a.md'], asked: 2 }, again: 3, after: 4, names: ['b.md', 'a.md'] })
  })

  it('reads the list a notice came for while its first read failed, and says so only where that fails too', async () => {
    const pages: Record<string, unknown> = { '': { ok: false, kind: 'unreachable' } }
    const made = listOver(pages)
    made.hold()
    made.list.open()
    made.list.refresh()
    pages[''] = ok({ files: [given('a.md', 1)], before: null })
    made.let()
    await settle()
    expect({ phase: made.list.state.phase, names: names(made.list.state.outputs), asked: made.asked.length }).toEqual({ phase: 'shown', names: ['a.md'], asked: 2 })
  })

  it('reads nothing at a notice while no list is held, nor for a notice of a list let go of', async () => {
    const made = listOver({ '': ok({ files: [], before: null }) })
    made.list.refresh()
    made.hold()
    made.list.open()
    made.list.refresh()
    made.list.close()
    made.list.refresh()
    made.let()
    await settle()
    expect(made.asked.length).toBe(1)
  })

  it('applies only the newest read of the first page, and nothing read for a list it has let go of', async () => {
    const pages: Record<string, unknown> = { '': ok({ files: [given('old.md', 1)], before: 'p2' }), p2: ok({ files: [given('older.md', 0)], before: null }) }
    const made = listOver(pages)
    made.hold()
    made.list.open()
    pages[''] = ok({ files: [given('new.md', 2)], before: null })
    made.list.open()
    made.let()
    await settle()
    const newest = names(made.list.state.outputs)
    made.list.close()
    made.hold()
    made.list.open()
    made.list.close()
    made.let()
    await settle()
    expect({ newest, closed: { phase: made.list.state.phase, names: names(made.list.state.outputs) } }).toEqual({ newest: ['new.md'], closed: { phase: 'reading', names: [] } })
  })

  it('takes a file deleted, or found already gone, out of the list, and says how a deletion that did not take ended', async () => {
    const made = listOver({ '': ok({ files: [given('a.md', 4), given('b.md', 3, { folder: 'week' }), given('c.md', 2), given('d.md', 1)], before: null }) })
    made.list.open()
    await settle()
    const [a, b, c, d] = made.list.state.outputs
    made.deletions.push(ok({ deleted: 'a.md' }), { ok: false, kind: 'refused', status: 410, error: 'gone', message: '' }, { ok: false, kind: 'unreachable' }, { ok: false, kind: 'refused', status: 400, error: 'not_a_file', message: '' }, { ok: false, kind: 'refused', status: 500, error: 'not_removed', message: '' })
    const ended = [await made.list.remove(a), await made.list.remove(b), await made.list.remove(c), await made.list.remove(c), await made.list.remove(d)]
    expect({ ended, names: names(made.list.state.outputs), deleted: made.deleted }).toEqual({
      ended: ['deleted', 'deleted', 'unreachable', 'not_a_file', 'failed'],
      names: ['c.md', 'd.md'],
      deleted: ['a.md', 'week/b.md', 'c.md', 'c.md', 'd.md'],
    })
  })
})
