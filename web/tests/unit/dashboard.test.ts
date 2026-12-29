// The dashboard as the App holds it (lib/dashboard.ts): what its shaping
// takes and passes over of an untrusted answer, a day in rows and what a panel
// of a service brings among it; opening it, a failure and trying again; a panel refreshed at its own control and by a notice, what
// it showed kept, with its time, where it could not be, and every panel's
// where the dashboard could not be read at all; such a read made again by
// itself, how often, after how long and when that is said; a panel shown and
// hidden, one given another size, and the panels put in an order, each there as
// it is asked for, told to the server one at a time, and gone again where that
// did not keep it; such a change held as itself, said until it is asked for again
// or is there, and asked for again of what there is by then; the one dashboard
// held by two views, whichever opens and closes first; that a panel has gone,
// said of one that a view was brought back to; and nothing read or kept once
// neither holds it, but a change on its way, and one that nobody was told of.

import { describe, expect, it } from 'vitest'
import { createApi, type Result } from '../../src/lib/api'
import { PANEL_SIZES, createDashboard, drawnBlocks, inTurn, panelsOf, saidOf, type Panel, type PanelChange, type PanelSize } from '../../src/lib/dashboard'
import { glanceOf } from '../../src/lib/glance'
import { fileFrom, pageOf } from '../../src/lib/outputs'
import { quotedOf } from '../../src/lib/quoted'
import { WAITS } from '../../src/lib/waits'
import { W, sentenceFor } from '../../src/lib/words'
import { settle } from './fake'

const TIME = '2026-12-24T04:00:00+08:00'
const CHANGED = '2026-12-23T19:31:07.123456789+00:00'
const CHANGED_NS = '1798054267123456789'
const panel = (id: string, given: Record<string, unknown> = {}) => ({ id, title: `The ${id}`, tool: null, state: null, shown: true, blocks: [{ kind: 'text', text: `What ${id} holds.` }], failure: null, ...given })
const ok = (...panels: Record<string, unknown>[]): Result<unknown> => ({ ok: true, data: { panels } })
const refused = (error: string, status = 500): Result<unknown> => ({ ok: false, kind: 'refused', status, error, message: '' })
const UNREACHABLE: Result<unknown> = { ok: false, kind: 'unreachable' }

// A dashboard whose reads, and whose choices, sizes and orders, each wait for
// the answer the test gives them, in the order they were made, by a clock the
// test sets, and that moves only as the test has it `pass`. What each of them
// does is done by `rest`, which a test that makes thousands of them has shorter.
function made(rest = settle) {
  const timers: { at: number; call: () => void }[] = []
  let time = 0
  const reads: ((answer: Result<unknown>) => void)[] = []
  const choices: { id: string; shown?: boolean; size?: string; answer: (answer: Result<unknown>) => void }[] = []
  const clock = { now: new Date('2026-12-23T12:00:00Z') }
  const dashboard = createDashboard(
    () => new Promise((resolve) => reads.push(resolve)),
    (id, change) => new Promise((answer) => choices.push({ id, ...change, answer })),
    (order) => new Promise((answer) => choices.push({ id: order.join(' '), answer })),
    (milliseconds, call) => {
      const timer = { at: time + milliseconds, call }
      timers.push(timer)
      return () => void (timers.includes(timer) && timers.splice(timers.indexOf(timer), 1))
    },
    () => clock.now,
  )
  const read = async (answer: Result<unknown>) => {
    reads.shift()!(answer)
    await rest()
  }
  const pass = async (milliseconds: number) => {
    const until = time + milliseconds
    for (;;) {
      const next = timers.filter(({ at }) => at <= until).toSorted((one, other) => one.at - other.at)[0]
      if (!next) break
      timers.splice(timers.indexOf(next), 1)
      time = next.at
      next.call()
      await rest()
    }
    time = until
  }
  return {
    dashboard,
    state: dashboard.state,
    choices,
    clock,
    asked: () => reads.length,
    read,
    pass,
    // The same of a read, and of the one that is made of it by itself a second
    // later, where it fails and may heal: how it ended is said by then.
    async known(answer: Result<unknown>) {
      await read(answer)
      await pass(WAITS[0])
      if (reads.length) await read(answer)
    },
    async chose(answer: Result<unknown>) {
      choices.shift()!.answer(answer)
      await rest()
    },
  }
}
async function opened(...panels: Record<string, unknown>[]) {
  const one = made()
  const close = one.dashboard.open()
  await one.read(ok(...panels))
  return { ...one, close }
}
const ids = (panels: Panel[]) => panels.map(({ id }) => id)
const texts = (panels: Panel[]) => panels.map(({ blocks }) => blocks.map((block) => (block.kind === 'text' ? block.text : block.kind)))

describe('an answer', () => {
  it('is shaped: each kind of block with its fields, its times read', () => {
    const [shaped] = panelsOf({
      panels: [
        panel('all', {
          mark: 'mail',
          lead: 'who',
          size: 'wide',
          rows: 3,
          tool: 'account:claude.ai Example Mail',
          kind: 'account',
          state: 'connected',
          count: 34,
          as_of: TIME,
          blocks: [
            { kind: 'text', text: 'A line.' },
            { kind: 'list', items: [{ title: 'map.p…', time: TIME, file: 'trips/map.png', media_type: 'image/png', bytes: 2048, changed: CHANGED, picture: 'trips/map.png' }, { title: 'boat.zip', time: TIME, file: 'boat.zip', refused: 'unsupported_type' }, { title: 'Lunch', note: 'The market', detail: 'With Nina', time: '2026-12-24', until: '2026-12-25', tone: 'wrong' }] },
            { kind: 'questions', items: [{ number: 2, revision: 3, asks: 'review', question: 'Is this map ready?', suggestion: 'Yes, print it', why: 'All four stops are on it.', file: 'trips/map.png', file_name: 'map.png', media_type: 'image/png', bytes: 2048, picture: 'trips/map.png', changed: CHANGED, time: TIME }, { number: 14, asks: 'comment', question: 'What is missing?', file_name: 'a list whose path no block takes.md', time: TIME, answered: true }] },
            { kind: 'pairs', pairs: [{ name: 'Tools', value: '7' }, { name: 'Next', time: TIME }] },
            { kind: 'meter', label: 'Week', share: 0.37, resets_at: TIME },
            { kind: 'meter', label: 'Context', share: 0.09 },
            { kind: 'status', tone: 'good', text: 'Updated' },
            { kind: 'status', tone: 'good', text: 'Updated', note: 'Next update', time: TIME },
          ],
        }),
      ],
    })!
    const time = { date: new Date(TIME), whole: false }
    expect(shaped).toEqual({
      id: 'all', title: 'The all', mark: 'mail', lead: 'who', awaits: 'rows', size: 'wide', rows: 3, tool: 'account:claude.ai Example Mail', kind: 'account', state: 'connected', shown: true, count: 34, asOf: new Date(TIME), icon: null, empty: null, service: null, failure: null, reason: null, why: null,
      blocks: [
        { kind: 'text', text: 'A line.' },
        {
          kind: 'list',
          items: [
            { title: 'map.p…', note: null, detail: null, time, picture: `/api/outputs/trips%2Fmap.png?version=2048-${CHANGED_NS}`, tone: null, file: { path: 'trips/map.png', name: 'map.png', mediaType: 'image/png', bytes: 2048, changed: CHANGED }, refused: null },
            { title: 'boat.zip', note: null, detail: null, time, picture: null, tone: null, file: { path: 'boat.zip', name: 'boat.zip', mediaType: null, bytes: null, changed: null }, refused: 'unsupported_type' },
            { title: 'Lunch', note: 'The market', detail: 'With Nina', time: { date: new Date(2026, 11, 24), whole: true }, picture: null, tone: 'wrong', file: null, refused: null },
          ],
        },
        {
          kind: 'questions',
          items: [
            { number: 2, revision: 3, asks: 'review', question: 'Is this map ready?', suggestion: 'Yes, print it', why: 'All four stops are on it.', file: 'trips/map.png', fileName: 'map.png', mediaType: 'image/png', bytes: 2048, changed: CHANGED, picture: `/api/outputs/trips%2Fmap.png?version=2048-${CHANGED_NS}`, time, answered: false },
            { number: 14, revision: null, asks: 'comment', question: 'What is missing?', suggestion: null, why: null, file: null, fileName: 'a list whose path no block takes.md', mediaType: null, bytes: null, changed: null, picture: null, time, answered: true },
          ],
        },
        { kind: 'pairs', pairs: [{ name: 'Tools', value: '7' }, { name: 'Next', value: time }] },
        { kind: 'meter', label: 'Week', share: 0.37, resetsAt: time },
        { kind: 'meter', label: 'Context', share: 0.09, resetsAt: null },
        { kind: 'status', tone: 'good', text: 'Updated', note: null, time: null },
        { kind: 'status', tone: 'good', text: 'Updated', note: 'Next update', time },
      ],
    })
  })

  it('of a server that sends no mark and no lead, or one this App does not know, is of a tool, led by a list’s title', () => {
    const of = (given: Record<string, unknown>) => panelsOf({ panels: [panel('one', given)] })!.map(({ mark, lead }) => [mark, lead])[0]
    expect([of({}), of({ mark: null, lead: null }), of({ mark: 'weather', lead: 'detail' }), of({ mark: 'constructor', lead: 7 })]).toEqual(Array(4).fill(['tool', 'title']))
    expect(['queue', 'memory', 'usage', 'files', 'calendar', 'mail', 'tool'].map((mark) => of({ mark })[0])).toEqual(['queue', 'memory', 'usage', 'files', 'calendar', 'mail', 'tool'])
    expect(['title', 'time', 'who', 'picture'].map((lead) => of({ lead })[1])).toEqual(['title', 'time', 'who', 'picture'])
  })

  it('is to hold pictures where its lead is one, rows where it has another lead, one this App does not know too, or a number of rows, and a reading where it has neither', () => {
    const of = (given: Record<string, unknown>) => panelsOf({ panels: [panel('one', given)] })![0].awaits
    expect(['picture', 'title', 'time', 'who', 'detail'].map((lead) => of({ lead }))).toEqual(['pictures', 'rows', 'rows', 'rows', 'rows'])
    expect([of({ rows: 3 }), of({ lead: null, rows: 1 }), of({ lead: 'picture', rows: 3 }), of({ lead: 'time', rows: null })]).toEqual(['rows', 'rows', 'pictures', 'rows'])
    expect([{}, { lead: null, rows: null }, { lead: '', rows: 0 }, { lead: 7, rows: '3' }].map(of)).toEqual(Array(4).fill('reading'))
  })

  it('of a server that sends none of what a tile asks for, or what this App does not know, has a small tile with its lead, a tool of no kind, nothing waiting and no time of its own', () => {
    const of = (given: Record<string, unknown>) => panelsOf({ panels: [panel('one', { tool: 'account:mail', ...given })] })!.map(({ size, rows, kind, count, asOf }) => [size, rows, kind, count, asOf])[0]
    const NONE = ['small', null, null, null, null]
    expect([of({}), of({ size: null, rows: null, kind: null, count: null, as_of: null }), of({ size: 'constructor', rows: 0, kind: 'constructor', count: 0, as_of: '2026-12-24' }), of({ size: 2, rows: '3', kind: 7, count: 1.5, as_of: 'soon' }), of({ rows: -1, count: -4, as_of: TIME.slice(0, -6) })]).toEqual(Array(5).fill(NONE))
    expect(['small', 'wide', 'tall'].map((size) => of({ size })[0])).toEqual(['small', 'wide', 'tall'])
    expect(['built-in', 'own', 'module', 'connection', 'account'].map((kind) => of({ kind })[2])).toEqual(['built-in', 'own', 'module', 'connection', 'account'])
    expect(of({ rows: 1, count: 1 })).toEqual(['small', 1, null, 1, null])
  })

  it('has how an item stands in a tone a status may have, and a question answered only where the server says so', () => {
    const [items, asked] = panelsOf({
      panels: [panel('one', { blocks: [
        { kind: 'list', items: ['good', 'waiting', 'wrong', 'wanting', 'constructor', 7, null].map((tone) => ({ title: 'It', tone })) },
        { kind: 'questions', items: [true, false, 'true', 1, null].map((answered, at) => ({ number: at + 1, question: 'Which night?', answered })) },
      ] })],
    })![0].blocks
    expect(items.kind === 'list' && items.items.map(({ tone }) => tone)).toEqual(['good', 'waiting', 'wrong', null, null, null, null])
    expect(asked.kind === 'questions' && asked.items.map(({ answered }) => answered)).toEqual([true, false, false, false, false])
  })

  it('gives an item’s picture the address of the route that serves a file under outputs/, with its version by its size and when it was changed, and with none where either is not told, whatever its time; and one of no such path none', () => {
    const pictures = (...items: Record<string, unknown>[]) => {
      const [block] = panelsOf({ panels: [panel('one', { blocks: [{ kind: 'list', items: items.map((item) => ({ title: 'It', ...item })) }] })] })![0].blocks
      return block.kind === 'list' && block.items.map(({ picture }) => picture)
    }
    const [at, map] = ['/api/outputs/trips%2Fmap.png', { picture: 'trips/map.png', time: '2026-12-23T08:10:00+08:00' }]
    expect(pictures({ ...map, bytes: 2048, changed: CHANGED }, map, { ...map, bytes: 2048 }, { ...map, changed: CHANGED }, { ...map, bytes: 2048, changed: '2026-12-23' }, { picture: 'a plan & one?.png' })).toEqual([`${at}?version=2048-${CHANGED_NS}`, at, at, at, at, '/api/outputs/a%20plan%20%26%20one%3F.png'])
    const none = ['..', '../map.png', 'trips/../../map.png', '.hidden/map.png', 'trips/.map.png', '/etc/map.png', 'trips//map.png', 'trips/', 'https://example.com/map.png', '\ud800.png', '', 7, null]
    expect(pictures(...none.map((picture) => ({ picture })))).toEqual(none.map(() => null))
  })

  it('passes over a block, an item, a pair and a panel not of its shape, and takes one ID once', () => {
    const shaped = panelsOf({
      panels: [
        panel('one', {
          blocks: [
            null, 'text', { kind: 'picture', src: 'x' }, { kind: 'constructor' }, { kind: 'text' }, { kind: 'text', text: '' }, { kind: 'list', items: [] }, { kind: 'list', items: 'plan.md' },
            { kind: 'pairs', pairs: [{ name: 'Next', time: 'soon' }] }, { kind: 'meter', label: 'Week', share: 2, resets_at: TIME }, { kind: 'meter', share: 0.5 }, { kind: 'status', tone: 'wanting', text: 'x' }, { kind: 'status', tone: 'good', note: 'x' },
            { kind: 'list', items: [{ note: 'no title' }, { title: 'kept', note: 7, time: 'soon' }] }, { kind: 'text', text: 'kept' },
          ],
        }),
        panel('one', { title: 'Again' }), panel(''), panel('two', { title: null }), panel('three', { shown: 'yes' }), 'four', null, panel('five', { blocks: null, failure: 7 }),
      ],
    })!
    expect(shaped.map(({ id, title }) => [id, title])).toEqual([['one', 'The one'], ['five', 'The five']])
    expect(shaped[0].blocks).toEqual([{ kind: 'list', items: [{ title: 'kept', note: null, detail: null, time: null, picture: null, tone: null, file: null, refused: null }] }, { kind: 'text', text: 'kept' }])
    expect(shaped[1]).toMatchObject({ blocks: [], failure: null })
    const [refused] = panelsOf({ panels: [panel('six', { blocks: [], failure: 'conversation_unavailable', reason: 'key_missing' })] })!
    expect(refused).toMatchObject({ failure: 'conversation_unavailable', reason: 'key_missing' })
  })

  it('passes over a question with no number or no words, and takes one number once; one that asks for what this App does not know is to be answered', () => {
    const asked = (...items: unknown[]) => {
      const [block] = panelsOf({ panels: [panel('one', { blocks: [{ kind: 'questions', items }] })] })![0].blocks
      return block?.kind === 'questions' && block.items.map(({ number, asks, question }) => [number, asks, question])
    }
    const one = { number: 1, asks: 'review', question: 'Is it ready?' }
    for (const number of [undefined, null, 0, -1, 1.5, '1', NaN, 1e300]) expect(asked({ ...one, number })).toBe(false)
    for (const question of [undefined, null, '', 7]) expect(asked({ ...one, question })).toBe(false)
    expect(asked('one', null, { ...one, question: '' }, one, { ...one, question: 'Again?' }, { number: 3, question: 'Which night?' })).toEqual([[1, 'review', 'Is it ready?'], [3, 'answer', 'Which night?']])
    expect(['answer', 'review', 'comment', 'sign', 'constructor', 7, null].map((asks) => asked({ ...one, asks }))).toEqual(['answer', 'review', 'comment', 'answer', 'answer', 'answer', 'answer'].map((asks) => [[1, asks, 'Is it ready?']]))
  })

  it('has of a question’s other fields those of their shape, its file by a path under outputs/ and never by an address', () => {
    const [block] = panelsOf({ panels: [panel('one', { blocks: [{ kind: 'questions', items: [{ number: 1, question: 'Is it ready?', suggestion: '', why: 7, file: 'https://example.com/map.png', file_name: 7, picture: '../map.png', time: 'soon' }, { number: 2, question: 'And this?', file: 'trips/map.png', picture: 'trips/map.png' }] }] })] })![0].blocks
    expect(block).toEqual({
      kind: 'questions',
      items: [
        { number: 1, revision: null, asks: 'answer', question: 'Is it ready?', suggestion: null, why: null, file: null, fileName: null, mediaType: null, bytes: null, changed: null, picture: null, time: null, answered: false },
        { number: 2, revision: null, asks: 'answer', question: 'And this?', suggestion: null, why: null, file: 'trips/map.png', fileName: null, mediaType: null, bytes: null, changed: null, picture: '/api/outputs/trips%2Fmap.png', time: null, answered: false },
      ],
    })
  })

  // Each by the server's name for it, by the App's, and by what is of its form
  // and what is of none.
  it.each([
    ['revision', 'revision', [1, 7, 9007199254740991], [0, -1, 1.5, '1', true, NaN, 1e300, [1], {}]],
    ['media_type', 'mediaType', ['text/markdown', 'image/png', 'application/vnd.oasis.opendocument.text', 'text/x-c++'], ['', 'markdown', 'text/', '/plain', 'Text/plain', 'text/plain; charset=utf-8', 'text/plain\n', 'javascript:alert(1)', 7, true, ['text/plain']]],
    ['bytes', 'bytes', [0, 1, 20 * 1024 * 1024], [-1, 1.5, '12', true, NaN, Infinity, 1e300, [12]]],
    ['changed', 'changed', ['2026-12-23T01:12:44.123456789+00:00', '2026-12-23T01:12Z', '2026-12-23'], ['', 'soon', '2026-13-23', '2026-12-23T01:12:44', '2026-02-30T01:12Z', 7, true, [TIME]]],
  ] as const)('has of a question its %s where it is there and of its form, and null where it is left out or is of another', (sent, held, good, bad) => {
    const of = (given: object) => {
      const [block] = panelsOf({ panels: [panel('one', { blocks: [{ kind: 'questions', items: [{ number: 1, question: 'Is it ready?', ...given }] }] })] })![0].blocks
      return block.kind === 'questions' && block.items[0][held]
    }
    expect(good.map((each) => of({ [sent]: each }))).toEqual(good)
    expect([of({}), of({ [sent]: null }), ...bad.map((each) => of({ [sent]: each }))]).toEqual([null, null, ...bad.map(() => null)])
  })

  const listed = (given: object) => {
    const [block] = panelsOf({ panels: [panel('one', { blocks: [{ kind: 'list', items: [{ title: 'It', ...given }] }] })] })![0].blocks
    return block.kind === 'list' ? block.items[0] : null
  }
  const FILE = { file: 'trips/day-2.md', media_type: 'text/markdown', bytes: 120, changed: CHANGED }

  it('has of a list’s item that is a file what is told of it, its name by its path and not by a title that may be cut, by which it opens; and of one that is none, nothing', () => {
    const file = listed({ ...FILE, title: 'day…' })!.file!
    expect(file).toEqual({ path: 'trips/day-2.md', name: 'day-2.md', mediaType: 'text/markdown', bytes: 120, changed: CHANGED })
    expect(fileFrom(file)).toMatchObject({ id: 'trips/day-2.md', name: 'day-2.md', address: `/api/outputs/trips%2Fday-2.md?version=120-${CHANGED_NS}` })
    // A type and a size with no path are of no file that the App can name.
    expect([listed({})!.file, listed({ ...FILE, file: undefined })!.file]).toEqual([null, null])
  })

  it.each([
    ['its path', 'file', ['../plan.md', '/etc/plan.md', '.plan.md', 'https://example.com/plan.md', '', 7, null, ['plan.md']]],
    ['its type', 'media_type', ['markdown', 'text/plain; charset=utf-8', '', 7, null]],
    ['its size', 'bytes', [-1, 1.5, '120', NaN, null]],
  ])('has a file in a list that opens nothing where %s is left out or of another form, and that stays to be read', (_what, field, bad) => {
    const found = [undefined, ...bad].map((each) => listed({ ...FILE, [field]: each })!)
    expect(found.map(({ title, file, refused }) => [title, file && fileFrom(file), refused])).toEqual(found.map(() => ['It', null, null]))
  })

  it('has of a file in a list no version of it, which opens all the same, where when it was changed is left out or of another form', () => {
    for (const changed of [undefined, null, '', 'soon', '2026-12-23T01:12:44', '2026-12-23', 7]) expect(fileFrom(listed({ ...FILE, changed })!.file!)!.address).toBe('/api/outputs/trips%2Fday-2.md')
  })

  it('has the word that a file in a list is refused by, with its path or without, beside a type and a size too; and one that is no word refuses it all the same', () => {
    const refused = (...given: object[]) => given.map((each) => listed(each)!.refused)
    expect(refused({ file: 'boat.zip', refused: 'unsupported_type' }, { refused: 'gone' }, { ...FILE, refused: 'not_read' }, { ...FILE, refused: 'constructor' })).toEqual(['unsupported_type', 'gone', 'not_read', 'constructor'])
    expect(refused(FILE, { ...FILE, refused: null }, {})).toEqual([null, null, null])
    expect(refused(...['', 7, false, ['gone'], {}].map((word) => ({ ...FILE, refused: word })))).toEqual(Array(5).fill(''))
  })

  it('has of a question’s picture another address once its file is changed, within one second too, and never by when it was asked', () => {
    const address = (given: object) => {
      const [block] = panelsOf({ panels: [panel('one', { blocks: [{ kind: 'questions', items: [{ number: 1, question: 'Is it ready?', picture: 'map.png', bytes: 2048, time: TIME, ...given }] }] })] })![0].blocks
      return block.kind === 'questions' && block.items[0].picture
    }
    const [one, again] = ['2026-12-23T01:12:44.123456788+00:00', '2026-12-23T01:12:44.123456789+00:00'].map((changed) => address({ changed }))
    expect([one, again]).toEqual(['788', '789'].map((last) => `/api/outputs/map.png?version=2048-1797988364123456${last}`))
    expect(address({ changed: '2026-12-23T01:12:44.123456788+00:00', time: '2026-12-24' })).toBe(one)
    expect([address({}), address({ changed: 'soon' })]).toEqual(['/api/outputs/map.png', '/api/outputs/map.png'])
  })

  it('has one address for one picture, listed, asked about, quoted and on a page of the Files view', () => {
    const file = { file: 'trips/map.png', media_type: 'image/png', bytes: 2048, changed: CHANGED, picture: 'trips/map.png' }
    const one = panelsOf({ panels: [panel('one', { blocks: [{ kind: 'list', items: [{ title: 'map.png', time: TIME, ...file }] }, { kind: 'questions', items: [{ number: 1, question: 'Is it ready?', file_name: 'map.png', time: TIME, ...file }] }] })] })![0]
    const [list, questions] = one.blocks
    const quoted = quotedOf(one, 1)!.file!
    const { outputs } = pageOf({ files: [{ id: 'a1b2', name: 'map.png', folder: 'trips', media_type: 'image/png', bytes: 2048, width: 9, height: 11, direction: 'presented', changed: '2026-12-23T19:31:07+00:00', cursor: `${CHANGED_NS}.a1b2`, refused: null }], before: null })!
    const addresses = [list.kind === 'list' && list.items[0].picture, questions.kind === 'questions' && questions.items[0].picture, quoted.picture, fileFrom(quoted)!.address, outputs[0].file!.address]
    expect(addresses).toEqual(Array(5).fill(`/api/outputs/trips%2Fmap.png?version=2048-${CHANGED_NS}`))
  })

  it('is no dashboard without a list of panels', () => {
    for (const given of [null, [], 'panels', {}, { panels: {} }]) expect(panelsOf(given)).toBeNull()
  })
})

describe('a day in rows', () => {
  const HOURS = { items: [{ number: 32, title: 'High tide', time: '2027-04-15T08:00+02:00', until: '2027-04-15T08:45:30+02:00', done: true }, { number: 7, title: 'Low tide', time: '2027-04-15T14:10:00Z' }] }
  const UNTIMED = { title: 'No time set', items: [{ number: 41, title: 'Paint the hull', time: '2027-04-15' }, { number: 2, title: 'Dry the sails' }] }
  const shaped = (given: Record<string, unknown>) => panelsOf({ panels: [panel('one', { blocks: [{ kind: 'schedule', day: '2027-04-15', total: 4, groups: [HOURS, UNTIMED], ...given }] })] })![0].blocks[0]
  const day = (at: number) => ({ date: new Date(2027, 3, at), whole: true })
  const time = (iso: string) => ({ date: new Date(iso), whole: false })
  const thing = (number: number, title: string, more: Record<string, unknown> = {}) => ({ number, title, time: null, until: null, done: false, ...more })
  // What there is of it, by the numbers of its things, a group at a time, and
  // how many it says the day has.
  const held = (given: Record<string, unknown>) => {
    const block = shaped(given)
    return block?.kind === 'schedule' ? [block.groups.map(({ items }) => items.map(({ number }) => number)), block.total] : block
  }

  it('is shaped whole: its day, how many things that has, and each group with its title and its things', () => {
    expect(shaped({ total: 12 })).toEqual({
      kind: 'schedule', day: day(15), total: 12,
      groups: [
        { title: null, items: [thing(32, 'High tide', { time: time('2027-04-15T06:00Z'), until: time('2027-04-15T06:45:30Z'), done: true }), thing(7, 'Low tide', { time: time('2027-04-15T14:10Z') })] },
        { title: 'No time set', items: [thing(41, 'Paint the hull', { time: day(15) }), thing(2, 'Dry the sails')] },
      ],
    })
  })

  it('has of a thing’s times those of their form, and is done only where that is true', () => {
    const [{ items }] = (shaped({ groups: [{ items: [{ number: 1, title: 'One', time: '08:00', until: '2027-04-31', done: 'true' }, { number: 2, title: 'Two', time: 7, until: null, done: 1 }] }] }) as { groups: { items: unknown[] }[] }).groups
    expect(items).toEqual([thing(1, 'One'), thing(2, 'Two')])
  })

  it('is passed over without a day that is a date alone, or without a thing, and so is a group with none, a thing with no title or no number, and a second with the number of one before it, whichever group each is in', () => {
    expect([{ day: null }, { day: undefined }, { day: 'today' }, { day: '2027-04-15T00:00Z' }, { groups: null }, { groups: [] }, { groups: [{ title: 'None', items: [] }] }, { groups: {} }].map(shaped)).toEqual(Array(8).fill(undefined))
    expect(held({ groups: [{ title: 'None', items: [] }, 7, HOURS] })).toEqual([[[32, 7]], 4])
    expect(held({ total: 2, groups: [HOURS, { items: [{ number: 7, title: 'Again' }, { number: 9, title: '' }, { title: 'No number' }, { number: 0, title: 'Nought' }, { number: 1.5, title: 'A half' }, { number: '3', title: 'A word' }, { number: 8, title: 'Kept' }] }] })).toEqual([[[32, 7], [8]], 3])
  })

  it('has never fewer things than are there, whatever its source counts, and as many as are there where that is no number', () => {
    expect([1, 3, 4, 12, undefined, null, 0, -3, 4.5, '9'].map((total) => (held({ total }) as unknown[])[1])).toEqual([4, 4, 4, 12, 4, 4, 4, 4, 4, 4])
  })

  // JSON holds numbers that no number of JavaScript's tells apart.
  it('loses nothing by a number that is past what this App can tell from the next: its thing and its block are there, and one that is as another is there in the total alone', () => {
    const read = (json: string) => panelsOf(JSON.parse(`{"panels": [{"id": "one", "title": "One", "shown": true, "blocks": [{"kind": "schedule", "day": "2027-04-15", ${json}}]}]}`))![0].blocks[0] as { total: number; groups: { items: { title: string }[] }[] } | undefined
    const said = (json: string) => {
      const block = read(json)
      return block && [block.groups.flatMap(({ items }) => items.map(({ title }) => title)), block.total]
    }
    expect(said('"total": 2, "groups": [{"items": [{"number": 9007199254740993, "title": "High tide"}, {"number": 12345678901234567890, "title": "Low tide"}]}]')).toEqual([['High tide', 'Low tide'], 2])
    expect(said('"total": 9007199254740993, "groups": [{"items": [{"number": 1, "title": "High tide"}]}]')).toEqual([['High tide'], 2 ** 53])
    expect(said('"total": 2, "groups": [{"items": [{"number": 9007199254740992, "title": "High tide"}, {"number": 9007199254740993, "title": "Low tide"}]}]')).toEqual([['High tide'], 2])
  })

  it('is to be held as rows before it is read, by how many the panel asks for', () => {
    expect([{ rows: 3, lead: null }, { rows: null, lead: null }].map((given) => panelsOf({ panels: [panel('one', { ...given, kind: 'module' })] })![0].awaits)).toEqual(['rows', 'reading'])
  })
})

describe('a panel of a service', () => {
  const of = (given: Record<string, unknown>) => panelsOf({ panels: [panel('one', { kind: 'module', ...given })] })![0]
  const ICON = 'data:image/svg+xml;base64,PHN2Zz48L3N2Zz4='

  it('has an icon of its own, what it says while it holds nothing, the service’s title, and that one’s words for why it could not be read, and no other has any', () => {
    const { icon, empty, service, why, reason } = of({ icon: ICON, empty: ['No tides today.', 'Tell Lark where you sail.'], service: 'Almanac', failure: 'service_unavailable', reason: 'store_unavailable', why: 'Its file is locked.' })
    expect({ icon, empty, service, why, reason }).toEqual({ icon: ICON, empty: { says: 'No tides today.', invites: 'Tell Lark where you sail.' }, service: 'Almanac', why: 'Its file is locked.', reason: 'store_unavailable' })
    for (const given of [{}, { icon: null, empty: null, service: null, why: null }, { icon: 7, empty: 'No tides today.', service: '', why: ['Its file is locked.'] }]) expect(of(given)).toMatchObject({ icon: null, empty: null, service: null, why: null })
  })

  it('has both of its two lines, or neither', () => {
    expect([[], ['One.'], ['One.', ''], ['', 'Two.'], [1, 2], { 0: 'One.', 1: 'Two.' }].map((empty) => of({ empty }).empty)).toEqual(Array(6).fill(null))
    expect(of({ empty: ['One.', 'Two.', 'Three.'] }).empty).toEqual({ says: 'One.', invites: 'Two.' })
  })

  it('has as its icon an SVG that is whole in base64 in its own address, and nothing else, since that goes into a style', () => {
    const [head, body] = ICON.split(/(?<=,)/)
    const others = [
      'https://example.test/icon.svg', '/api/outputs/icon.svg', `//example.test/${body}`, 'icon.svg',
      `data:image/png;base64,${body}`, `data:text/html;base64,${body}`, `data:image/svg+xml,${body}`, `data:image/svg+xml;charset=utf-8;base64,${body}`, 'data:image/svg+xml;utf8,<svg/>',
      ...[')', '(', '"', "'", ' ', '\n', ';', '\\', '%', '<', '-', '_', ','].flatMap((mark) => [`${head}PHN2${mark}Zz4=`, `${ICON}${mark}`]),
      ` ${ICON}`, head, `${head}=`, `${head}PHN2Z===`, `${head}PH=N2`, `${ICON.replace('data', 'DATA')}`, `${ICON}); background: url(https://example.test/seen`,
    ]
    expect(others.filter((icon) => of({ icon }).icon !== null)).toEqual([])
    expect([`${head}PHN2`, `${head}PHN2+/8=`, `${head}PHN2Zw==`].map((icon) => of({ icon }).icon)).toEqual([`${head}PHN2`, `${head}PHN2+/8=`, `${head}PHN2Zw==`])
  })
})

describe('when a panel was last asked for', () => {
  const asked = (state: { panels: { asked: Date | null }[] }) => state.panels.map(({ asked }) => asked?.toISOString() ?? null)
  const minute = (at: number) => new Date(Date.UTC(2026, 11, 23, 12, at))

  it('is each time that the dashboard was, whatever came of it: filled, not filled, and, once that is said, no answer', async () => {
    const one = await opened(panel('a'), panel('b', { failure: 'failed', blocks: [] }))
    expect(asked(one.state)).toEqual([minute(0), minute(0)].map((at) => at.toISOString()))
    const seen = []
    for (const [at, answer] of [ok(panel('a', { failure: 'failed', blocks: [] }), panel('b')), UNREACHABLE, refused('settings_unreadable'), ok(panel('a'), panel('b'))].entries()) {
      one.clock.now = minute(at + 1)
      one.dashboard.refresh()
      await one.known(answer)
      seen.push([asked(one.state), one.state.panels[0].at?.getUTCMinutes()])
    }
    expect(seen).toEqual([[1, 0], [2, 0], [3, 0], [4, 4]].map(([at, read]) => [[minute(at), minute(at)].map((each) => each.toISOString()), read]))
  })

  it('is each time that a change is answered by the whole dashboard, of every panel in it, and not as that is asked for', async () => {
    const one = await opened(panel('a'), panel('b'))
    one.clock.now = minute(5)
    for (const change of [() => one.dashboard.resize('a', 'tall'), () => one.dashboard.choose('b', false), () => one.dashboard.arrange(['b', 'a'], 'b')]) {
      const before = asked(one.state)
      void change()
      await settle()
      expect(asked(one.state).sort()).toEqual(before.sort())
      await one.chose(ok(panel('a'), panel('b')))
      expect(new Set(asked(one.state))).toEqual(new Set([one.clock.now.toISOString()]))
      one.clock.now = minute(one.clock.now.getUTCMinutes() + 1)
    }
  })
})

describe('what a panel draws', () => {
  const shown = (state: string | null, blocks: unknown[] = []) => drawnBlocks(panelsOf({ panels: [panel('one', { tool: state && 'connection:fares', state, blocks })] })![0])

  const LINE = { kind: 'text', text: '7 tools' }
  const status = (tone: string, text: string) => ({ kind: 'status', tone, text, note: null, time: null })

  it('is its blocks, after its tool’s state where that is any but connected, in words and a tone', () => {
    expect(shown(null, [LINE])).toEqual([LINE])
    expect(['needs sign-in', 'failed', 'pending', 'disabled', 'not seen', 'constructor'].map((state) => shown(state, [LINE, LINE]))).toEqual(
      [status('wanting', 'Needs sign-in'), status('wrong', 'Failed'), status('waiting', 'Still connecting'), status('waiting', 'Turned off'), status('waiting', 'Not checked yet'), status('waiting', 'constructor')].map((said) => [said, LINE, LINE]),
    )
  })

  it('has a connected tool’s state first only where it holds no more than a line of text', () => {
    expect(shown('connected', [LINE])).toEqual([status('good', 'Connected'), LINE])
    expect(shown('connected', [LINE, LINE])).toEqual([LINE, LINE])
    expect(shown('connected', [status('good', 'Well')])).toEqual([status('good', 'Well')])
    expect(shown('connected')).toEqual([status('good', 'Connected')])
  })

  it('is of questions those that wait before those answered, each in the order it was asked', () => {
    const [block] = panelsOf({ panels: [panel('one', { blocks: [{ kind: 'questions', items: [[4, true], [5, false], [6, true], [7, false]].map(([number, answered]) => ({ number, answered, question: 'Which night?' })) }] })] })![0].blocks
    expect(block.kind === 'questions' && inTurn(block.items).map(({ number }) => number)).toEqual([5, 7, 4, 6])
  })

  it('says a failure by its kind, and one it does not know in the other words', () => {
    expect([sentenceFor('gone', { gone: 'It went.' }, 'No.'), sentenceFor('constructor', { gone: 'It went.' }, 'No.')]).toEqual(['It went.', 'No.'])
  })
})

describe('the dashboard', () => {
  it('is reading until its first answer, then holds its panels, each with when it was read', async () => {
    const one = made()
    one.dashboard.open()
    expect(one.state).toMatchObject({ phase: 'reading', failure: null, panels: [] })
    await one.read(ok(panel('memory'), panel('fares', { shown: false, blocks: [] })))
    expect(one.state.phase).toBe('shown')
    expect(one.state.panels.map(({ id, shown, at, refreshing, saving }) => [id, shown, at, refreshing, saving])).toEqual([['memory', true, one.clock.now, false, false], ['fares', false, one.clock.now, false, false]])
  })

  it.each([['no answer', UNREACHABLE, 'unreachable'], ['a refusal', refused('settings_unreadable'), 'settings_unreadable'], ['another body', { ok: true, data: [] } as Result<unknown>, 'failed']])('says why where its first read gets %s, and reads again when asked', async (_, answer, kind) => {
    const one = made()
    one.dashboard.open()
    await one.known(answer)
    expect(one.state).toMatchObject({ phase: 'failed', failure: kind })
    one.dashboard.retry()
    expect(one.state).toMatchObject({ phase: 'reading', failure: null })
    await one.read(ok(panel('memory')))
    expect(one.state).toMatchObject({ phase: 'shown', failure: null })
  })

  // What holds the page's Retry.
  it.each([['is answered', () => ok(panel('memory'))], ['gets no answer', () => UNREACHABLE], ['is refused', () => refused('settings_unreadable')]])('is refreshing from the moment that the whole of it is asked for again until that read %s, with its panels kept, and for no other read', async (_, answer) => {
    const one = await opened(panel('memory'), panel('usage'))
    const seen: unknown[] = []
    const see = () => seen.push([one.state.refreshing, one.state.phase, one.state.panels.length > 0, one.state.panels.some(({ refreshing }) => refreshing)])
    see()
    // One that a notice asks for, and one that an opened panel does.
    one.dashboard.refresh()
    see()
    await one.known(answer())
    one.dashboard.refresh('memory')
    see()
    await one.known(answer())
    one.dashboard.retry()
    see()
    await one.known(answer())
    see()
    expect(seen).toEqual([[false, 'shown', true, false], [false, 'shown', true, false], [false, 'shown', true, true], [true, 'shown', true, false], [false, 'shown', true, false]])
  })

  it('is refreshing until the read that was made for it, and not one that was out as it was asked for, nor the answer to a change', async () => {
    const one = await opened(panel('memory'))
    one.dashboard.refresh()
    void one.dashboard.choose('memory', false)
    one.dashboard.retry()
    await settle()
    const seen = [one.state.refreshing]
    await one.chose(ok(panel('memory', { shown: false })))
    seen.push(one.state.refreshing)
    await one.read(ok(panel('memory')))
    seen.push(one.state.refreshing)
    await one.read(ok(panel('memory', { shown: false })))
    expect([...seen, one.state.refreshing, one.asked()]).toEqual([true, true, true, false, 0])
  })

  it('is refreshing no more once it is let go of, and asks for nothing where nothing holds it', async () => {
    const one = await opened(panel('memory'))
    one.dashboard.retry()
    one.close()
    await settle()
    const gone = one.state.refreshing
    one.dashboard.retry()
    expect([gone, one.state.refreshing, one.asked()]).toEqual([false, false, 1])
  })

  it('has how many things wait in all of its panels together, by each one’s count: of those shown, one that could not be read again among them, and none of one that counts nothing, that is hidden or that never could be read', async () => {
    const asked = (count: number | null, given = {}) => ({ count, blocks: [{ kind: 'questions', items: [{ number: 1, question: 'Which night?', answered: count === null }] }], ...given })
    const one = await opened(panel('one', asked(3)), panel('two', asked(125)), panel('none'), panel('answered', asked(null)), panel('hidden', asked(4, { shown: false })), panel('never', { count: 7, blocks: [], failure: 'failed' }))
    const seen = [one.state.waiting]
    one.dashboard.refresh()
    await one.read(ok(panel('one', { count: null, blocks: [], failure: 'queue_unread' }), panel('two', asked(1))))
    seen.push(one.state.waiting)
    one.dashboard.refresh()
    await one.known(UNREACHABLE)
    seen.push(one.state.waiting)
    // One that is hidden counts no more as that is asked for.
    void one.dashboard.choose('two', false)
    seen.push(one.state.waiting)
    one.close()
    await settle()
    expect([...seen, one.state.waiting]).toEqual([128, 4, 4, 3, 0])
  })

  it('is read again by a notice with nothing said', async () => {
    const one = await opened(panel('memory'))
    one.clock.now = new Date('2026-12-23T12:10:00Z')
    one.dashboard.refresh()
    expect(one.state).toMatchObject({ phase: 'shown', panels: [{ refreshing: false }] })
    await one.read(ok(panel('memory', { blocks: [{ kind: 'text', text: 'Newer.' }] })))
    expect([texts(one.state.panels), one.state.panels[0].at]).toEqual([[['Newer.']], one.clock.now])
  })

  it.each([['no answer', UNREACHABLE, 'unreachable'], ['a refusal', refused('settings_unreadable'), 'settings_unreadable'], ['another body', { ok: true, data: [] } as Result<unknown>, 'failed']])('stays, where a later read of it gets %s, as it was read: each panel with what it held, how many waited, its time and its tool’s state, and why; and the next answer takes that away', async (_, answer, kind) => {
    const given = [panel('memory', { count: 3, as_of: TIME }), panel('fares', { tool: 'connection:fares', state: 'needs sign-in', blocks: [] })]
    const one = await opened(...given)
    const { at } = one.state.panels[0]
    expect(one.state.panels.map(({ failure, unanswered }) => [failure, unanswered])).toEqual([[null, false], [null, false]])
    one.clock.now = new Date('2026-12-23T12:10:00Z')
    one.dashboard.refresh()
    await one.known(answer)
    expect(one.state).toMatchObject({ phase: 'shown', failure: null, panels: [{ count: 3, asOf: new Date(TIME), at, state: null }, { count: null, asOf: null, at, state: 'needs sign-in' }] })
    expect(one.state.panels.map(({ failure, unanswered }) => [failure, unanswered])).toEqual([[kind, true], [kind, true]])
    expect(texts(one.state.panels)).toEqual([['What memory holds.'], []])
    one.dashboard.refresh()
    await one.read(ok(...given))
    expect(one.state.panels.map(({ failure, unanswered, at }) => [failure, unanswered, at])).toEqual([[null, false, one.clock.now], [null, false, one.clock.now]])
  })

  it('says of every panel that it could not be read again, the hidden ones too, so that it is known where none is shown', async () => {
    const one = await opened(...['away', 'gone'].map((id) => panel(id, { shown: false, blocks: [] })))
    one.dashboard.refresh()
    await one.known(UNREACHABLE)
    expect(one.state.panels.map(({ shown, failure, unanswered }) => [shown, failure, unanswered])).toEqual([[false, 'unreachable', true], [false, 'unreachable', true]])
  })

  it('gives each panel’s glance, once it could not be read again, that it failed and how old what it holds is, but no age to a tool’s state', async () => {
    const one = await opened(panel('usage'), panel('fares', { tool: 'connection:fares', state: 'needs sign-in', blocks: [] }))
    const { at } = one.state.panels[0]
    one.clock.now = new Date('2026-12-23T12:20:00Z')
    const glances = () => one.state.panels.map((each) => glanceOf(each, one.clock.now)).map(({ failure, asOf, age }) => [failure, asOf, age])
    expect(glances()).toEqual([[null, null, null], [null, null, null]])
    one.dashboard.refresh()
    await one.known(UNREACHABLE)
    expect(glances()).toEqual([['The server is not responding.', at, '20m ago'], ['The server is not responding.', null, null]])
  })

  it('reads once more after a read that was out as a notice came, once for however many came', async () => {
    const one = await opened(panel('memory'))
    one.dashboard.refresh()
    one.dashboard.refresh()
    one.dashboard.refresh()
    expect(one.asked()).toBe(1)
    await one.read(ok(panel('memory')))
    expect(one.asked()).toBe(1)
    await one.read(ok(panel('memory')))
    expect(one.asked()).toBe(0)
  })
})

// A read that fails, and the tries that are made of it by themselves.
describe('a read that fails', () => {
  const [ONE, TWO] = [panel('one', { count: 2 }), panel('two')]
  type Made = Awaited<ReturnType<typeof opened>>
  // All that is given of the dashboard, so that nothing of it can move unseen.
  const given = ({ state }: Pick<Made, 'state'>) => JSON.stringify(state)
  const says = ({ state }: Pick<Made, 'state'>) => [state.phase, state.failure, ...new Set(state.panels.map(({ failure }) => failure))]
  const FAILED = refused('failed')
  // What is read of it by itself within so many milliseconds, each time failing:
  // when each was, in seconds. Meanwhile a notice comes at each of the
  // milliseconds given, whose own read fails too.
  const triesOf = async (one: Pick<Made, 'dashboard' | 'pass' | 'asked' | 'read'>, milliseconds: number, answer = FAILED, notices: readonly number[] = []) => {
    const at: number[] = []
    let now = 0
    const goTo = async (time: number) => {
      await one.pass(time - now)
      now = time
      while (one.asked()) {
        at.push(now / 1000)
        await one.read(answer)
      }
    }
    for (let time = 100; time <= milliseconds; time += 100) {
      for (const notice of notices.filter((each) => each >= time - 100 && each < time)) {
        await goTo(notice)
        one.dashboard.refresh()
        await one.read(answer)
      }
      await goTo(time)
    }
    return at
  }
  // So many notices, spread over the first second.
  const within = (count: number) => Array.from({ length: count }, (_, at) => Math.round((950 * (at + 1)) / (count + 1)))

  it('is made again a second later with nothing asking for it, and where that one succeeds nothing that is given has moved meanwhile', async () => {
    const one = await opened(ONE, TWO)
    const before = given(one)
    one.dashboard.refresh()
    const seen = [given(one)]
    await one.read(FAILED)
    for (let tenth = 0; tenth < 10; tenth += 1) {
      seen.push(given(one))
      expect(one.asked()).toBe(0)
      await one.pass(100)
    }
    expect([one.asked(), new Set([...seen, given(one)])]).toEqual([1, new Set([before])])
    await one.read(ok(ONE, panel('two', { blocks: [{ kind: 'text', text: 'Newer.' }] })))
    expect([texts(one.state.panels)[1], says(one), await triesOf(one, 120_000)]).toEqual([['Newer.'], ['shown', null, null], []])
  })

  it('is said as the second try fails and not before, and no sooner where one that a notice asks for fails within the first wait', async () => {
    const [one, other] = [await opened(ONE, TWO), await opened(ONE, TWO)]
    const quiet = ['shown', null, null]
    one.dashboard.refresh()
    await one.read(FAILED)
    await one.pass(WAITS[0] - 1)
    const seen = [[one.asked(), says(one)]]
    await one.pass(1)
    seen.push([one.asked(), says(one)])
    await one.read(UNREACHABLE)
    seen.push([one.asked(), says(one)])
    expect(seen).toEqual([[0, quiet], [1, quiet], [0, ['shown', null, 'unreachable']]])

    other.dashboard.refresh()
    await other.read(FAILED)
    await other.pass(500)
    other.dashboard.refresh()
    await other.read(FAILED)
    await other.pass(499)
    const noticed = [[other.asked(), says(other)]]
    await other.pass(1)
    noticed.push([other.asked(), says(other)])
    await other.read(FAILED)
    noticed.push([other.asked(), says(other)])
    expect(noticed).toEqual([[0, quiet], [1, quiet], [0, ['shown', null, 'failed']]])
  })

  it.each([0, 1, 2, 5, 6, 20])('is made again at 1, 3, 7, 15, 31 and 61 seconds, and said at the first of them, with %i notices within the first second, whose reads fail too', async (count) => {
    const [early, soon, one] = [await opened(ONE), await opened(ONE), await opened(ONE)]
    for (const each of [early, soon, one]) {
      each.dashboard.refresh()
      await each.read(FAILED)
    }
    const quiet = [await triesOf(early, 900, FAILED, within(count)), says(early)]
    const said = [await triesOf(soon, 1000, FAILED, within(count)), says(soon)]
    expect([quiet, said, await triesOf(one, 61_000, FAILED, within(count))]).toEqual([[[], ['shown', null, null]], [[1], ['shown', null, 'failed']], [1, 3, 7, 15, 31, 61]])
  })

  it('is made again at those times though notices come through all of them', async () => {
    const one = await opened(ONE)
    one.dashboard.refresh()
    await one.read(FAILED)
    expect(await triesOf(one, 61_000, FAILED, Array.from({ length: 87 }, (_, at) => 350 + 700 * at))).toEqual([1, 3, 7, 15, 31, 61])
  })

  it('has a try whose time comes while a notice’s read is out made as soon as that one has failed, and not where it succeeds', async () => {
    for (const [answer, more] of [[FAILED, 1], [ok(ONE), 0]] as const) {
      const one = await opened(ONE)
      one.dashboard.refresh()
      await one.read(FAILED)
      await one.pass(950)
      one.dashboard.refresh()
      await one.pass(250)
      const out = one.asked()
      await one.read(answer)
      expect([out, one.asked()]).toEqual([1, more])
      // The next wait begins as that try fails.
      if (more) await one.read(FAILED)
      expect(await triesOf(one, 6000)).toEqual(more ? [2, 6] : [])
    }
  })

  it.each([
    ['a first load', async () => {
      const one = made()
      one.dashboard.open()
      return one
    }, ['reading', null], ['failed', 'failed']],
    ['panels that are shown', async () => {
      const one = await opened(ONE, TWO)
      one.dashboard.refresh()
      return one
    }, ['shown', null, null], ['shown', null, 'failed']],
  ])('that is six seconds in failing, and that is so each time, is said a second and a half after the first had failed, of %s, and so is one after which none answers', async (_what, begins, quiet, said) => {
    const one = await begins()
    await one.pass(6000)
    await one.read(FAILED)
    await one.pass(1499)
    const seen = [[says(one), one.asked()]]
    await one.pass(1)
    seen.push([says(one), one.asked()])
    // And said still for as long as that second one is out, and once it fails.
    await one.pass(4500)
    seen.push([says(one), one.asked()])
    await one.read(FAILED)
    seen.push([says(one), one.asked()])
    expect(seen).toEqual([[quiet, 1], [said, 1], [said, 1], [said, 0]])
  })

  it('is made again six times where no view of it is open, and then no more', async () => {
    const one = made()
    one.dashboard.hold()
    await one.read(ok(ONE))
    one.dashboard.refresh()
    await one.read(FAILED)
    expect([await triesOf(one, 61_000), await triesOf(one, 600_000), says(one)]).toEqual([[1, 3, 7, 15, 31, 61], [], ['shown', null, 'failed']])
  })

  it('is made again every minute after those six for as long as a view of it is open, whatever notices come, until one succeeds', async () => {
    const one = await opened(ONE)
    one.dashboard.refresh()
    await one.read(FAILED)
    expect([await triesOf(one, 300_000, FAILED, [70_050, 130_050, 200_050, 299_950]), says(one)]).toEqual([[1, 3, 7, 15, 31, 61, 121, 181, 241], ['shown', null, 'failed']])
    // The server is well from then on.
    let healed = 0
    while (!one.asked()) {
      await one.pass(1000)
      healed += 1
    }
    await one.read(ok(ONE))
    expect([healed, says(one), await triesOf(one, 600_000)]).toEqual([1, ['shown', null, null], []])
    // And none as the view has closed, though the App holds the dashboard still.
    one.dashboard.hold()
    await one.read(FAILED)
    await triesOf(one, 90_000)
    one.close()
    await settle()
    expect(await triesOf(one, 600_000)).toEqual([])
  })

  // As the API client gives each, from what a browser gives it.
  const html = (status: number) => async () => new Response('<h1>Bad gateway</h1>', { status })
  const json = (status: number, body: unknown) => async () => Response.json(body, { status })
  const broken = async () => new Response(new ReadableStream({ start: (stream) => (stream.enqueue(new TextEncoder().encode('{"panels": [')), stream.error(new TypeError('network error'))) }))
  it.each([
    ['no answer', async () => Promise.reject(new TypeError('Failed to fetch')), 'unreachable', true],
    ['an answer that breaks off', broken, 'unreadable', true],
    ['a 500', json(500, { error: 'failed' }), 'failed', true],
    ['a 502 whose body is no JSON', html(502), 'unreadable', true],
    ['a 503', json(503, { error: 'memory_unavailable' }), 'memory_unavailable', true],
    ['a 408', json(408, { error: 'timed_out' }), 'timed_out', true],
    ['a 429', json(429, { error: 'too_many' }), 'too_many', true],
    ['a 400', json(400, { error: 'bad_request' }), 'bad_request', false],
    ['a 404', json(404, { error: 'not_found' }), 'not_found', false],
    ['a 421', json(421, { error: 'host_refused' }), 'host_refused', false],
    ['a 200 that is no dashboard', json(200, { files: [] }), 'failed', false],
  ])('of %s is made again where that can heal by itself, and is said at once and never made again where it cannot', async (_what, answer, kind, heals) => {
    const failure = await createApi(answer as typeof fetch).dashboard()
    const one = await opened(ONE)
    one.dashboard.refresh()
    await one.read(failure)
    const atOnce = says(one)
    const tries = await triesOf(one, 120_000, failure)
    expect([atOnce, tries, says(one)]).toEqual([['shown', null, heals ? null : kind], heals ? [1, 3, 7, 15, 31, 61] : [], ['shown', null, kind]])
  })

  it('is made again once for each try, with forty panels and two views; and one that a notice, a view, Retry or a panel’s own control asks for meanwhile, and that succeeds, leaves no try waiting', async () => {
    const many = Array.from({ length: 40 }, (_, at) => panel(`many-${at}`))
    const one = await opened(...many)
    one.dashboard.open()
    await one.read(FAILED)
    expect(await triesOf(one, 10_000)).toEqual([1, 3, 7])
    for (const asks of [() => one.dashboard.refresh(), () => void one.dashboard.open(), () => one.dashboard.retry(), () => one.dashboard.refresh('many-7')]) {
      one.dashboard.refresh()
      await one.read(FAILED)
      asks()
      const out = one.asked()
      await one.pass(120_000)
      expect([out, one.asked()]).toEqual([1, 1])
      await one.read(ok(...many))
      expect([await triesOf(one, 120_000), says(one)]).toEqual([[], ['shown', null, null]])
    }
  })

  it('begins at one second again, with nothing said, after one that succeeded; and what was said stays so, whatever begins anew, until one does', async () => {
    const one = await opened(ONE, TWO)
    one.dashboard.refresh()
    await one.read(FAILED)
    await triesOf(one, 20_000)
    const seen = [says(one)]
    for (const asks of [() => one.dashboard.retry(), () => one.dashboard.refresh('one'), () => one.dashboard.reached()]) {
      asks()
      seen.push(says(one))
      await one.read(UNREACHABLE)
      seen.push(says(one))
      // The kind is the newest once that is said.
      expect(await triesOf(one, 5000)).toEqual([1, 3])
    }
    expect(seen).toEqual(Array(7).fill(['shown', null, 'failed']))
    one.dashboard.refresh()
    await one.read(ok(ONE, TWO))
    const well = says(one)
    one.dashboard.refresh()
    await one.read(FAILED)
    expect([well, says(one), await triesOf(one, 1000)]).toEqual([['shown', null, null], ['shown', null, null], [1]])
  })

  it('is made at once as the server is reached again, after the last try too and whatever the failure was, and is then a failed read like any other; and where none failed, nothing is read', async () => {
    const one = await opened(ONE)
    one.dashboard.reached()
    expect(one.asked()).toBe(0)
    for (const answer of [FAILED, refused('not_found', 404)]) {
      one.dashboard.refresh()
      await one.read(answer)
      await triesOf(one, 120_000, answer)
      one.dashboard.reached()
      expect(one.asked()).toBe(1)
      await one.read(FAILED)
      expect(await triesOf(one, 120_000)).toEqual([1, 3, 7, 15, 31, 61])
    }
    one.dashboard.reached()
    await one.read(ok(ONE))
    one.dashboard.reached()
    expect([one.asked(), says(one)]).toEqual([0, ['shown', null, null]])
  })

  it('that was out as the server is reached again is made again at once where it fails, and no more where it succeeds', async () => {
    const one = await opened(ONE)
    one.dashboard.refresh()
    await one.read(FAILED)
    for (const [answer, more] of [[FAILED, 1], [ok(ONE), 0]] as const) {
      if (!one.asked()) one.dashboard.refresh()
      one.dashboard.reached()
      expect(one.asked()).toBe(1)
      await one.read(answer)
      expect([one.asked(), says(one)]).toEqual([more, ['shown', null, null]])
    }
  })

  it('is no panel’s own failure, in an answer that came, which is said at once and not tried again', async () => {
    const one = await opened(ONE, TWO)
    one.dashboard.refresh()
    await one.read(ok(ONE, panel('two', { blocks: [], failure: 'memory_unavailable' })))
    expect([one.state.panels.map(({ failure, unanswered }) => [failure, unanswered]), await triesOf(one, 120_000)]).toEqual([[[null, false], ['memory_unavailable', false]], []])
  })

  it('of a dashboard that was never read leaves it its loading shape until the second failure, and it has then failed through every try, and is never loading again but as the user asks', async () => {
    const one = made()
    one.dashboard.open()
    await one.read(FAILED)
    const seen = [says(one)]
    await one.pass(WAITS[0])
    await one.read(UNREACHABLE)
    for (let tenth = 0; tenth < 600; tenth += 1) {
      seen.push(says(one))
      await triesOf(one, 100, UNREACHABLE)
    }
    one.dashboard.reached()
    seen.push(says(one))
    await one.read(FAILED)
    seen.push(says(one))
    expect([seen[0], [...new Set(seen.slice(1).map(String))]]).toEqual([['reading', null], [String(['failed', 'unreachable'])]])
    one.dashboard.retry()
    const asked = says(one)
    await one.read(FAILED)
    const once = says(one)
    await one.pass(WAITS[0])
    await one.read(FAILED)
    expect([asked, once, says(one)]).toEqual([['reading', null], ['reading', null], ['failed', 'failed']])
    await one.pass(WAITS[1])
    await one.read(ok(ONE))
    expect(says(one)).toEqual(['shown', null, null])
  })

  it.each([
    ['the whole', (one: Made) => one.dashboard.retry(), ({ state }: Made) => state.refreshing],
    ['a panel', (one: Made) => one.dashboard.refresh('one'), ({ state }: Made) => state.panels[0].refreshing],
  ])('that was asked for of %s is refreshing until it is known how it ended, and by no try after that', async (_what, asks, isHeld) => {
    const one = await opened(ONE, TWO)
    one.dashboard.refresh()
    await one.known(FAILED)
    asks(one)
    const seen = [isHeld(one)]
    await one.read(FAILED)
    seen.push(isHeld(one))
    await one.pass(WAITS[0])
    seen.push(isHeld(one))
    await one.read(FAILED)
    seen.push(isHeld(one))
    await one.pass(WAITS[1])
    seen.push(isHeld(one))
    expect([seen, one.asked()]).toEqual([[true, true, true, false, false], 1])
    // And one that heals within the first wait is held until it has.
    await one.read(ok(ONE, TWO))
    asks(one)
    await one.read(FAILED)
    await one.pass(WAITS[0])
    const before = isHeld(one)
    await one.read(ok(ONE, TWO))
    expect([before, isHeld(one)]).toEqual([true, false])
  })

  it.each([
    ['the whole', (one: Made) => one.dashboard.retry(), ({ state }: Made) => state.refreshing],
    ['a panel', (one: Made) => one.dashboard.refresh('one'), ({ state }: Made) => state.panels[0].refreshing],
  ])('that was asked for of %s is held no longer than its own second read, however many notices come and however slow that is', async (_what, asks, isHeld) => {
    for (const count of [0, 1, 6, 20]) {
      const [one, slow] = [await opened(ONE, TWO), await opened(ONE, TWO)]
      for (const each of [one, slow]) {
        asks(each)
        await each.read(FAILED)
      }
      await triesOf(one, 900, FAILED, within(count))
      const seen = [isHeld(one)]
      expect(await triesOf(one, 100)).toEqual([0.1])
      seen.push(isHeld(one))
      await triesOf(slow, 900, FAILED, within(count))
      await slow.pass(599)
      seen.push(isHeld(slow))
      await slow.pass(1)
      expect([[...seen, isHeld(slow)], slow.asked()]).toEqual([[true, false, true, false], 1])
    }
  })

  it('that the user asks for right after one was said is refreshing until its own end, whatever was waited for before', async () => {
    const one = await opened(ONE, TWO)
    one.dashboard.refresh()
    await one.known(FAILED)
    await one.pass(300)
    one.dashboard.retry()
    await one.pass(1000)
    expect([one.state.refreshing, one.asked()]).toEqual([true, 1])
  })

  it('is not said where the server has given the whole dashboard since, as its answer to a change, however slow the first try is', async () => {
    const one = await opened(ONE, TWO)
    one.dashboard.retry()
    await one.read(FAILED)
    void one.dashboard.choose('two', false)
    await settle()
    await one.chose(ok(ONE, panel('two', { shown: false, blocks: [] })))
    await one.pass(5000)
    const slow = [one.asked(), says(one), one.state.refreshing]
    await one.read(FAILED)
    expect([slow, says(one)]).toEqual([[1, ['shown', null, null], false], ['shown', null, 'failed']])
  })

  it('that was out as a change was answered says nothing, since the server has given the whole since, and is made again at once', async () => {
    const one = await opened(ONE, TWO)
    one.dashboard.refresh()
    await one.known(FAILED)
    await one.pass(WAITS[1])
    void one.dashboard.resize('two', 'wide')
    await settle()
    await one.chose(ok(ONE, panel('two', { size: 'wide' })))
    await one.read(FAILED)
    const older = [one.asked(), says(one)]
    await one.read(FAILED)
    expect([older, says(one)]).toEqual([[1, ['shown', null, null]], ['shown', null, 'failed']])
  })

  // Many schedules of notices, one at a time and in bursts, over a server that is
  // quick or slow to answer, and that is well or fails for a while at a time.
  it('is said within a second and a half of the first that failed, unless one has succeeded by then, however notices come, and is made one at a time; and is said for as long as the server fails, and healed within a minute of its being well', async () => {
    let seed = 11
    const next = (below: number) => (seed = (seed * 48271) % 2147483647) % below
    const atOnce = async () => {
      for (let turn = 0; turn < 10; turn += 1) await Promise.resolve()
    }
    let [longest, unsaid, untrue] = [0, 0, 0]
    for (let schedule = 0; schedule < 200; schedule += 1) {
      const one = made(atOnce)
      one.dashboard.open()
      await one.read(ok(ONE))
      const isSaid = () => one.state.panels[0].failure !== null
      const slowest = [40, 400, 3000][next(3)]!
      let [isWell, turns, burst, due, failedAt] = [true, 0, 0, -1, -1]
      for (let time = 0; time < 30_000; time += 50) {
        if (time >= turns) [isWell, turns] = [!isWell, time + 500 + next(12_000)]
        if (!burst && !next(40)) burst = 1 + next(12)
        if (burst && next(2)) {
          burst -= 1
          one.dashboard.refresh()
        }
        await one.pass(50)
        if (due < 0 && one.asked()) due = time + next(slowest)
        if (due >= 0 && time >= due) {
          due = -1
          failedAt = isWell ? -1 : failedAt < 0 ? time : failedAt
          await one.read(isWell ? ok(ONE) : FAILED)
        }
        longest = Math.max(longest, one.asked())
        if (failedAt < 0) untrue += Number(isSaid())
        else if (time - failedAt > 1500) unsaid += Number(!isSaid())
      }
      // It fails until the end, and is then well with nothing that says so.
      one.dashboard.refresh()
      for (const answer of [FAILED, ok(ONE)]) {
        for (let time = 0; time < 62_000; time += 500) {
          await one.pass(500)
          while (one.asked()) await one.read(answer)
        }
        if (isSaid() !== (answer === FAILED)) answer === FAILED ? (unsaid += 1) : (untrue += 1)
      }
    }
    expect({ longest, unsaid, untrue }).toEqual({ longest: 1, unsaid: 0, untrue: 0 })
  }, 30_000)

  it('asks for no change again that the server did not keep', async () => {
    const one = await opened(ONE, TWO)
    void one.dashboard.choose('one', false)
    await settle()
    await one.chose(UNREACHABLE)
    // Which every panel says at once.
    const atOnce = says(one)
    await one.read(UNREACHABLE)
    await triesOf(one, 120_000, UNREACHABLE)
    one.dashboard.reached()
    await one.read(ok(ONE, TWO))
    expect([atOnce, one.choices.length, one.state.notKept?.id, one.state.panels[0].shown]).toEqual([['shown', null, 'unreachable'], 0, 'one', true])
  })

  it('is made again by nothing once the dashboard is let go of', async () => {
    const one = await opened(ONE)
    one.dashboard.refresh()
    await one.read(FAILED)
    one.close()
    // In the tick before it is let go of, and after it.
    const seen = [await triesOf(one, 120_000)]
    await settle()
    one.dashboard.reached()
    seen.push(await triesOf(one, 120_000))
    expect(seen).toEqual([[], []])
  })

  it('leaves none of its tries to the dashboard that is held next', async () => {
    const one = await opened(ONE)
    one.dashboard.refresh()
    await one.read(FAILED)
    await one.pass(500)
    one.close()
    await settle()
    one.dashboard.open()
    await one.read(FAILED)
    expect([says(one), await triesOf(one, 1500), says(one)]).toEqual([['reading', null], [1], ['failed', 'failed']])
  })
})

describe('a panel refreshed at its own control', () => {
  it('is refreshing, what it shows kept, and it alone, until the answer, which is every panel’s', async () => {
    const one = await opened(panel('memory'), panel('usage'))
    one.clock.now = new Date('2026-12-23T12:10:00Z')
    one.dashboard.refresh('usage')
    expect([one.state.panels.map(({ refreshing }) => refreshing), texts(one.state.panels)]).toEqual([[false, true], [['What memory holds.'], ['What usage holds.']]])
    await one.read(ok(panel('memory'), panel('usage')))
    expect(one.state.panels.map(({ refreshing, at }) => [refreshing, at])).toEqual([[false, one.clock.now], [false, one.clock.now]])
  })

  it('says why where the read fails, and keeps what it showed with its time, as every other does, since none was read', async () => {
    const one = await opened(panel('memory'), panel('usage'))
    const { at } = one.state.panels[1]
    one.clock.now = new Date('2026-12-23T12:10:00Z')
    one.dashboard.refresh('usage')
    await one.known(UNREACHABLE)
    expect(one.state.panels.map(({ failure, refreshing, at }) => ({ failure, refreshing, at }))).toEqual([{ failure: 'unreachable', refreshing: false, at }, { failure: 'unreachable', refreshing: false, at }])
    expect(texts(one.state.panels)[1]).toEqual(['What usage holds.'])
    // The next answer, by a notice, takes the failure away.
    one.dashboard.refresh()
    await one.read(ok(panel('memory'), panel('usage')))
    expect(one.state.panels.map(({ failure, at }) => [failure, at])).toEqual([[null, one.clock.now], [null, one.clock.now]])
  })

  it('waits for a read made after it was asked for, not for one that was out', async () => {
    const one = await opened(panel('usage'))
    one.dashboard.refresh()
    one.dashboard.refresh('usage')
    await one.read(ok(panel('usage', { blocks: [{ kind: 'text', text: 'Older.' }] })))
    expect([one.state.panels[0].refreshing, one.asked()]).toEqual([true, 1])
    await one.read(ok(panel('usage', { blocks: [{ kind: 'text', text: 'Newer.' }] })))
    expect([one.state.panels[0].refreshing, texts(one.state.panels)]).toEqual([false, [['Newer.']]])
  })
})

describe('a panel the server could not fill', () => {
  it('says why until the answer to its refresh comes, and then what that answer says', async () => {
    const one = await opened(panel('memory', { blocks: [], failure: 'conversation_unavailable', reason: 'key_missing' }), panel('usage'))
    one.dashboard.refresh('memory')
    expect(one.state.panels[0]).toMatchObject({ refreshing: true, failure: 'conversation_unavailable', reason: 'key_missing' })
    await one.known(UNREACHABLE)
    expect(one.state.panels[0]).toMatchObject({ refreshing: false, failure: 'unreachable', reason: null, unanswered: true })
    one.dashboard.refresh('memory')
    expect(one.state.panels[0].failure).toBe('unreachable')
    // One the server answered is its own again, and not the whole read's.
    await one.read(ok(panel('memory', { blocks: [], failure: 'memory_unavailable' }), panel('usage')))
    expect(one.state.panels.map(({ failure, unanswered }) => [failure, unanswered])).toEqual([['memory_unavailable', false], [null, false]])
    one.dashboard.refresh('memory')
    await one.read(ok(panel('memory'), panel('usage')))
    expect(one.state.panels[0]).toMatchObject({ refreshing: false, failure: null })
  })

  // What tells one never loaded from one that could not be refreshed.
  it('has a time only where it was read before, though it held nothing then, and none where it was only hidden', async () => {
    const one = await opened(panel('bare', { blocks: [] }), panel('away', { shown: false, blocks: [] }), panel('new', { blocks: [], failure: 'failed' }))
    const { at } = one.state.panels[0]
    one.clock.now = new Date('2026-12-23T12:10:00Z')
    one.dashboard.refresh()
    await one.read(ok(...['bare', 'away', 'new'].map((id) => panel(id, { blocks: [], failure: 'failed' }))))
    expect(one.state.panels.map((each) => each.at)).toEqual([at, null, null])
  })

  it('holds nothing where it never did, and what it showed before, with its time, where it did', async () => {
    const one = await opened(panel('memory', { blocks: [], failure: 'memory_unavailable' }), panel('usage'))
    expect(one.state.panels[0]).toMatchObject({ blocks: [], failure: 'memory_unavailable', at: null })
    const { at } = one.state.panels[1]
    one.clock.now = new Date('2026-12-23T12:10:00Z')
    one.dashboard.refresh()
    await one.read(ok(panel('memory'), panel('usage', { blocks: [], failure: 'failed' })))
    expect(one.state.panels[0]).toMatchObject({ failure: null, at: one.clock.now })
    expect(one.state.panels[1]).toMatchObject({ failure: 'failed', at })
    expect(texts(one.state.panels)).toEqual([['What memory holds.'], ['What usage holds.']])
  })

  it('keeps with what it showed how many things in it waited and the time it is of, and has neither where it holds nothing', async () => {
    const read = { count: 3, as_of: TIME }
    const [stood, gone] = [panel('stood', read), panel('gone', { ...read, shown: false, blocks: [] })]
    const one = await opened(stood, gone)
    one.dashboard.refresh()
    await one.read(ok(...['stood', 'gone'].map((id) => panel(id, { blocks: [], failure: 'failed' }))))
    expect(one.state.panels.map(({ count, asOf }) => [count, asOf])).toEqual([[3, new Date(TIME)], [null, null]])
    // What the next answer says is what stands.
    one.dashboard.refresh()
    await one.read(ok(panel('stood'), panel('gone', { count: 1 })))
    expect(one.state.panels.map(({ count, asOf }) => [count, asOf])).toEqual([[null, null], [1, null]])
  })
})

describe('a choice', () => {
  it('is there as it is asked for, saving until the server answers, and is then as the server has it', async () => {
    const one = await opened(panel('memory'), panel('fares', { shown: false, blocks: [] }))
    void one.dashboard.choose('fares', true)
    // It holds nothing yet, and is as one that was never read.
    expect(one.state.panels[1]).toMatchObject({ shown: true, saving: true, blocks: [], at: null, failure: null })
    await settle()
    expect([one.choices[0].id, one.choices[0].shown]).toEqual(['fares', true])
    // A second press while it is saving is none, then or in its turn.
    void one.dashboard.choose('fares', true)
    await one.chose(ok(panel('memory'), panel('fares')))
    expect(one.choices.length).toBe(0)
    expect([one.state.panels[1], one.state.notKept]).toMatchObject([{ shown: true, saving: false }, null])
    expect(texts(one.state.panels)[1]).toEqual(['What fares holds.'])
  })

  it('goes to the server once the one before it has been answered', async () => {
    const one = await opened(panel('memory'), panel('usage'))
    void one.dashboard.choose('memory', false)
    void one.dashboard.choose('usage', false)
    await settle()
    expect([one.choices.map(({ id }) => id), one.state.panels.map(({ saving }) => saving)]).toEqual([['memory'], [true, true]])
    await one.chose(ok(panel('memory', { shown: false, blocks: [] }), panel('usage')))
    expect([one.choices.map(({ id }) => id), one.state.panels.map(({ saving, shown }) => [saving, shown])]).toEqual([['usage'], [[false, false], [true, false]]])
  })

  it('may be undone before the server has answered it, and both are told, in turn', async () => {
    const one = await opened(panel('memory'))
    const seen = () => [one.state.panels[0].shown, one.state.panels[0].saving, one.choices.map(({ shown }) => shown)]
    void one.dashboard.choose('memory', false)
    void one.dashboard.choose('memory', true)
    await settle()
    const asked = seen()
    // The answer to the first comes late, and undoes nothing.
    await one.chose(ok(panel('memory', { shown: false, blocks: [] })))
    const late = seen()
    await one.chose(ok(panel('memory')))
    expect([asked, late, seen()]).toEqual([[true, true, [false]], [true, true, [true]], [true, false, []]])
  })

  it('of a panel that a read gives as it was asked for leaves it what it holds', async () => {
    const one = await opened(panel('fares', { shown: false, blocks: [] }))
    void one.dashboard.choose('fares', true)
    one.dashboard.refresh()
    await one.read(ok(panel('fares')))
    expect([texts(one.state.panels), one.state.panels[0].saving]).toEqual([[['What fares holds.']], true])
  })

  it('of a panel whose server was not reached is of one that is being read, until that is known again', async () => {
    const one = await opened(panel('memory'), panel('fares', { shown: false, blocks: [] }))
    one.dashboard.refresh()
    await one.known(UNREACHABLE)
    void one.dashboard.choose('fares', true)
    const asked = one.state.panels.map(({ failure, unanswered }) => [failure, unanswered])
    await settle()
    await one.chose(UNREACHABLE)
    expect([asked, one.state.panels.map(({ shown, failure, unanswered }) => [shown, failure, unanswered]), one.state.notKept]).toEqual([[['unreachable', true], [null, false]], [[true, 'unreachable', true], [false, 'unreachable', true]], { of: 'panel', id: 'fares', title: 'The fares', failure: 'unreachable' }])
  })

  it('that was not kept is gone, says why, and leaves every other; and the dashboard is read again for what the server holds', async () => {
    const one = await opened(panel('memory'), panel('usage'), panel('files'))
    for (const id of ['memory', 'usage']) void one.dashboard.choose(id, false)
    void one.dashboard.arrange(['files', 'usage', 'memory'], 'files')
    const seen = () => [one.state.panels.map(({ id, shown }) => [id, shown]), one.state.notKept]
    const asked = seen()
    await settle()
    await one.chose(refused('newer_version', 409))
    expect([asked, seen()]).toEqual([[[['files', true], ['usage', false], ['memory', false]], null], [[['files', true], ['usage', false], ['memory', true]], { of: 'panel', id: 'memory', title: 'The memory', failure: 'newer_version' }]])
    expect([one.asked(), ids(one.choices as never)]).toEqual([1, ['usage']])
  })

  it('that was not kept says so until it is asked for again', async () => {
    const one = await opened(panel('memory'))
    void one.dashboard.choose('memory', false)
    await settle()
    await one.chose(refused('newer_version', 409))
    const NOT_KEPT = { of: 'panel', id: 'memory', title: 'The memory', failure: 'newer_version' }
    expect([one.state.panels[0], one.state.notKept]).toMatchObject([{ shown: true, saving: false }, NOT_KEPT])
    await one.read(ok(panel('memory')))
    expect(one.state.notKept).toEqual(NOT_KEPT)
    void one.dashboard.choose('memory', false)
    await settle()
    expect(one.state.notKept).toBeNull()
  })

  it('is not undone by a read that was out as it was made', async () => {
    const one = await opened(panel('memory'))
    one.dashboard.refresh()
    void one.dashboard.choose('memory', false)
    await settle()
    await one.chose(ok(panel('memory', { shown: false, blocks: [] })))
    await one.read(ok(panel('memory')))
    expect([one.state.panels[0].shown, one.asked()]).toEqual([false, 1])
    await one.read(ok(panel('memory', { shown: false, blocks: [] })))
    expect([one.state.panels[0].shown, one.asked()]).toEqual([false, 0])
  })
})

describe('a share whose window has started again', () => {
  it('has lapsed once its time has come, until it is read again', async () => {
    const meter = (resets: string) => panel('usage', { blocks: [{ kind: 'meter', label: 'Week', share: 0.9, resets_at: resets }] })
    const one = await opened(panel('memory'), meter('2026-12-23T12:05:00Z'))
    expect(one.dashboard.lapsed(new Date('2026-12-23T12:04:59Z'))).toBe(false)
    one.clock.now = new Date('2026-12-23T12:05:00Z')
    expect(one.dashboard.lapsed(one.clock.now)).toBe(true)
    // A server whose clock is behind may give the same share again, which
    // is not read for ever.
    one.dashboard.refresh()
    await one.read(ok(meter('2026-12-23T12:05:00Z')))
    expect(one.dashboard.lapsed(new Date('2026-12-23T12:06:00Z'))).toBe(false)
  })
})

// A new day, by this device's clock, which no notice tells: whether the
// dashboard is to be asked for it, as a view that is open asks at each turn of
// the clock.
describe('a day that has ended', () => {
  const at = (day: number, hour: number, minute = 0) => new Date(2027, 3, day, hour, minute)
  const day = (on: string) => ({ blocks: [{ kind: 'schedule', day: on, total: 1, groups: [{ items: [{ number: 1, title: 'High tide' }] }] }] })
  const FILLED = panel('one', day('2027-04-15'))
  const EMPTY = panel('one', { service: 'Almanac', blocks: [] })
  const FAILED = { service: 'Almanac', blocks: [], failure: 'service_unavailable', reason: 'no_answer' }
  async function openedAt(moment: Date, ...panels: Record<string, unknown>[]) {
    const one = made()
    one.clock.now = moment
    one.dashboard.open()
    await one.read(ok(...panels))
    const { dashboard, clock, asked } = one
    // As the view that is open has it: read once as it comes to be so.
    let had = dashboard.lapsed(clock.now)
    return {
      ...one,
      had,
      async read(answer: Result<unknown>) {
        await one.read(answer)
        had = dashboard.lapsed(clock.now)
      },
      async known(answer: Result<unknown>) {
        await one.known(answer)
        had = dashboard.lapsed(clock.now)
      },
      turn(to: Date) {
        clock.now = to
        const has = dashboard.lapsed(to)
        if (has && !had) dashboard.refresh()
        had = has
        return [has, asked()]
      },
    }
  }

  it.each([['with a day in it', FILLED], ['of a service, with nothing in it', EMPTY]])('is asked for once at midnight, of a panel %s, and has lapsed no more once the new day is read', async (_, before) => {
    const one = await openedAt(at(15, 22), before)
    expect([one.had, one.turn(at(15, 23, 59)), one.turn(at(16, 0))]).toEqual([false, [false, 0], [true, 1]])
    await one.read(ok(panel('one', day('2027-04-16'))))
    expect([one.turn(at(16, 0, 1)), one.turn(at(16, 23, 59)), one.turn(at(17, 0))]).toEqual([[false, 0], [false, 0], [true, 1]])
  })

  it.each([['with a day in it', FILLED], ['of a service, with nothing in it', EMPTY]])('is asked for once, of a panel %s, where that fails too, whether the panel could not be read or nothing answered, and again at the next midnight', async (_, before) => {
    for (const answer of [ok({ ...before, ...FAILED }), UNREACHABLE]) {
      const one = await openedAt(at(15, 22), before)
      one.turn(at(16, 0))
      await one.known(answer)
      expect([one.turn(at(16, 0, 1)), one.turn(at(16, 8)), one.turn(at(16, 23, 59)), one.turn(at(17, 0))]).toEqual([[false, 0], [false, 0], [false, 0], [true, 1]])
      expect(one.state.panels[0].at).toEqual(at(15, 22))
    }
  })

  it.each([['with a day in it', FILLED], ['of a service, with nothing in it, whichever day that is of', EMPTY]])('is asked for again where it is what comes back, as from a server whose clock is a little behind, of a panel %s, at each turn of the clock for two minutes from midnight, and no more once the new day is there', async (_, before) => {
    const turned = async (...answers: Result<unknown>[]) => {
      const one = await openedAt(at(15, 22), before)
      const turns = []
      for (const second of [0, 30, 60, 90, 120, 150, 3600]) {
        turns.push(one.turn(new Date(2027, 3, 16, 0, 0, second)))
        if (one.asked()) await one.known(answers.length > 1 ? answers.shift()! : answers[0]!)
      }
      return turns
    }
    const [asks, rests] = [[true, 1], [false, 0]]
    expect(await turned(ok(before))).toEqual([asks, asks, asks, asks, rests, rests, rests])
    expect(await turned(ok(before), ok(panel('one', day('2027-04-16'))))).toEqual([asks, asks, rests, rests, rests, rests, rests])
    // One that fails is the last, as it is where it is the first.
    expect(await turned(ok(before), UNREACHABLE)).toEqual([asks, asks, rests, rests, rests, rests, rests])
  })

  it('is of when it was asked for before for as long as nothing is said of a read of it that failed, so that no row of it moves for one that heals', async () => {
    const one = await openedAt(at(15, 22), FILLED)
    one.turn(at(16, 0))
    await one.read(UNREACHABLE)
    expect([one.state.panels[0].asked, one.turn(at(16, 0, 1))]).toEqual([at(15, 22), [true, 0]])
    await one.pass(WAITS[0])
    await one.read(UNREACHABLE)
    expect([one.state.panels[0].asked, one.state.panels[0].failure]).toEqual([at(16, 0, 1), 'unreachable'])
  })

  it('is asked for of no panel but one that is shown with a day in it, or that is of a service and holds nothing, and not by a clock that is put back', async () => {
    const lapses = async (given: Record<string, unknown>) => (await openedAt(at(15, 22), panel('one', given))).turn(at(16, 0))[0]
    expect([await lapses({}), await lapses({ blocks: [] }), await lapses({ ...EMPTY, shown: false }), await lapses({ service: 'Almanac' })]).toEqual([false, false, false, false])
    expect([await lapses(FAILED), await lapses({ blocks: [{ kind: 'text', text: 'A line.' }, ...day('2027-04-15').blocks] })]).toEqual([true, true])
    expect((await openedAt(at(15, 1), FILLED)).turn(at(14, 23))[0]).toBe(false)
  })

  it('is one that was asked for since by any change that the whole dashboard answered', async () => {
    const one = await openedAt(at(15, 23), FILLED)
    one.clock.now = at(16, 0)
    void one.dashboard.resize('one', 'tall')
    await settle()
    expect(one.dashboard.lapsed(one.clock.now)).toBe(true)
    await one.chose(ok(panel('one', { ...day('2027-04-16'), size: 'tall' })))
    expect(one.dashboard.lapsed(one.clock.now)).toBe(false)
  })
})

describe('an order of the panels', () => {
  const [ONE, TWO] = [panel('one'), panel('two')]

  it('is there as it is asked for, being saved until the server answers, and is then as the server has it', async () => {
    const one = await opened(ONE, TWO)
    void one.dashboard.arrange(['two', 'one'], 'two')
    expect([one.state.saving, ids(one.state.panels)]).toEqual([true, ['two', 'one']])
    await settle()
    expect(one.choices[0].id).toBe('two one')
    await one.chose(ok(TWO, ONE))
    expect(one.choices.length).toBe(0)
    expect(one.state).toMatchObject({ saving: false, notKept: null, panels: [{ id: 'two' }, { id: 'one' }] })
  })

  // Each order is made from the one that is given, as the page makes it.
  it('is made of the one before it, answered or not: every step of a few counts, one back undoes one, and a second panel moved leaves the first where it was put', async () => {
    const PANELS = ['one', 'two', 'three', 'four', 'five', 'six', 'seven'].map((id) => panel(id))
    const one = await opened(...PANELS)
    const step = (id: string, by: number) => {
      const order = ids(one.state.panels)
      const at = order.indexOf(id)
      order.splice(at + by, 0, ...order.splice(at, 1))
      void one.dashboard.arrange(order, id)
    }
    for (let time = 0; time < 6; time += 1) {
      step('one', 1)
      if (time === 0) await settle()
    }
    const last = ids(one.state.panels)
    step('one', 1)
    step('one', -1)
    const back = ids(one.state.panels)
    step('two', 2)
    const other = ids(one.state.panels)
    expect([last, back, other]).toEqual([['two', 'three', 'four', 'five', 'six', 'seven', 'one'], ['two', 'three', 'four', 'five', 'six', 'one', 'seven'], ['three', 'four', 'two', 'five', 'six', 'one', 'seven']])
    // The answer to the first, which comes late, moves nothing.
    const given = (order: readonly string[]) => ok(...order.map((id) => panel(id)))
    await one.chose(given(['two', 'one', 'three', 'four', 'five', 'six', 'seven']))
    const late = ids(one.state.panels)
    const sent = ids(one.choices as never)
    await one.chose(given(other))
    expect([late, sent, ids(one.state.panels), one.state.saving]).toEqual([other, [other.join(' ')], other, false])
  })

  it('stands over a read of the dashboard as it was before, and puts a panel that has come since after those it names, and one that has gone nowhere', async () => {
    const one = await opened(ONE, TWO, panel('three'))
    void one.dashboard.arrange(['three', 'two', 'one'], 'three')
    one.dashboard.refresh()
    await one.read(ok(ONE, panel('new'), TWO, panel('newer')))
    expect(ids(one.state.panels)).toEqual(['two', 'one', 'new', 'newer'])
  })

  it('asked for while one is being saved is kept, the last of them alone, and sent once that one has been answered', async () => {
    const THREE = panel('three')
    const one = await opened(ONE, TWO, THREE)
    void one.dashboard.arrange(['two', 'one', 'three'], 'two')
    await settle()
    void one.dashboard.arrange(['one', 'three', 'two'], 'two')
    void one.dashboard.arrange(['three', 'two', 'one'], 'one')
    await settle()
    expect(ids(one.choices as never)).toEqual(['two one three'])
    await one.chose(ok(TWO, ONE, THREE))
    expect([ids(one.choices as never), one.state.saving, ids(one.state.panels)]).toEqual([['three two one'], true, ['three', 'two', 'one']])
    await one.chose(ok(THREE, TWO, ONE))
    expect([one.choices.length, one.state.saving, ids(one.state.panels)]).toEqual([0, false, ['three', 'two', 'one']])
  })

  it('that waits behind a choice is sent as it was last asked for, once', async () => {
    const one = await opened(ONE, TWO)
    void one.dashboard.choose('one', false)
    void one.dashboard.arrange(['two', 'one'], 'two')
    void one.dashboard.arrange(['one', 'two'], 'one')
    await settle()
    await one.chose(ok(panel('one', { shown: false }), TWO))
    expect(ids(one.choices as never)).toEqual(['one two'])
    await one.chose(ok(panel('one', { shown: false }), TWO))
    expect([one.choices.length, one.state.saving]).toEqual([0, false])
  })

  it('that was refused with a later one waiting says nothing, and the later one says how it ended', async () => {
    const one = await opened(ONE, TWO)
    void one.dashboard.arrange(['two', 'one'], 'two')
    await settle()
    void one.dashboard.arrange(['one', 'two'], 'one')
    await one.chose(UNREACHABLE)
    expect(one.state).toMatchObject({ saving: true, notKept: null })
    await one.chose(refused('failed'))
    expect(one.state).toMatchObject({ saving: false, notKept: { of: 'order', id: 'one', title: 'The one', failure: 'failed' } })
  })

  it('refused because a panel has gone has a sentence of its own, where a choice has none, since that says that the panel has', async () => {
    const one = await opened(ONE, TWO)
    void one.dashboard.arrange(['two', 'one'], 'two')
    await settle()
    await one.chose(refused('unknown_panel', 404))
    expect(sentenceFor(one.state.notKept!.failure, W.dashboard.notArrangedFor, W.dashboard.notSaved)).toBe('The panels have changed. Try again.')
    // Every other reason is said of an order as of a choice.
    expect(W.dashboard.notArrangedFor).toEqual({ ...W.dashboard.notSavedFor, unknown_panel: 'The panels have changed. Try again.' })
  })

  it('goes to the server in its turn among the choices, and one asked for after a choice does not pass it', async () => {
    const one = await opened(ONE, TWO)
    void one.dashboard.choose('one', false)
    void one.dashboard.arrange(['two', 'one'], 'two')
    void one.dashboard.choose('two', false)
    void one.dashboard.arrange(['one', 'two'], 'one')
    void one.dashboard.arrange(['two', 'one'], 'two')
    await settle()
    const sent = [ids(one.choices as never)]
    await one.chose(ok(panel('one', { shown: false }), TWO))
    sent.push(ids(one.choices as never))
    await one.chose(ok(TWO, panel('one', { shown: false })))
    sent.push(ids(one.choices as never))
    await one.chose(ok(panel('two', { shown: false }), panel('one', { shown: false })))
    sent.push(ids(one.choices as never))
    await one.chose(ok(panel('two', { shown: false }), panel('one', { shown: false })))
    expect(sent).toEqual([['one'], ['two one'], ['two'], ['two one']])
    expect([ids(one.state.panels), one.state.saving, one.state.panels.map(({ shown, saving }) => [shown, saving])]).toEqual([['two', 'one'], false, [[false, false], [false, false]]])
  })

  it('that was not kept is gone and says why, and the dashboard is read again for what the server holds', async () => {
    const one = await opened(ONE, TWO)
    void one.dashboard.arrange(['two', 'one'], 'two')
    void one.dashboard.choose('one', false)
    await settle()
    await one.chose(refused('newer_version', 409))
    const NOT_KEPT = { of: 'order', id: 'two', title: 'The two', failure: 'newer_version' }
    expect(one.state).toMatchObject({ saving: true, notKept: NOT_KEPT, phase: 'shown', panels: [{ id: 'one', shown: false }, { id: 'two' }] })
    await one.chose(ok(panel('one', { shown: false }), TWO))
    await one.read(ok(ONE, TWO))
    expect([ids(one.state.panels), one.state.notKept]).toEqual([['one', 'two'], NOT_KEPT])
    void one.dashboard.arrange(['two', 'one'], 'two')
    expect(one.state.notKept).toBeNull()
  })

  it('is not undone by a read that was out as it was made', async () => {
    const one = await opened(ONE, TWO)
    one.dashboard.refresh()
    void one.dashboard.arrange(['two', 'one'], 'two')
    await settle()
    await one.chose(ok(TWO, ONE))
    await one.read(ok(ONE, TWO))
    expect([ids(one.state.panels), one.asked()]).toEqual([['two', 'one'], 1])
  })

  it('is asked of the server as the whole order, by one request, as a choice is and a size, each by one of its own', async () => {
    const asked: unknown[] = []
    const api = createApi(async (input, init) => {
      asked.push([init?.method, input, init?.body && JSON.parse(String(init.body))])
      return new Response('{"panels": []}', { status: 200, headers: { 'content-type': 'application/json' } })
    })
    await api.dashboard()
    await api.changePanel('account:claude.ai Example/Mail', { shown: true })
    await api.changePanel('account:claude.ai Example/Mail', { size: 'wide' })
    await api.arrangePanels(['two', 'one'])
    expect(asked.map((each) => (each as unknown[]).map((part) => part ?? null))).toEqual([
      ['GET', '/api/dashboard', null],
      ['PUT', '/api/dashboard/account%3Aclaude.ai%20Example%2FMail', { shown: true }],
      ['PUT', '/api/dashboard/account%3Aclaude.ai%20Example%2FMail', { size: 'wide' }],
      ['PUT', '/api/dashboard', { order: ['two', 'one'] }],
    ])
  })
})

describe('a size', () => {
  const [ONE, TWO] = [panel('one', { size: 'small' }), panel('two', { size: 'wide' })]
  const sizes = ({ state }: Awaited<ReturnType<typeof opened>>) => state.panels.map(({ id, size, shown, saving }) => [shown ? id : `(${id})`, size, saving])
  const told = ({ choices }: Awaited<ReturnType<typeof opened>>) => choices.map(({ id, shown, size }) => [id, shown ?? size ?? null].filter((each) => each !== null).join(' '))
  const LARGE = panel('one', { size: 'tall' })
  const HIDDEN = { shown: false, blocks: [] }

  it('is there as it is asked for, over what its panel holds, and is then as the server has it: whether any change has no answer is said of them all, and nothing of its panel, which can be hidden meanwhile', async () => {
    const one = await opened(ONE, TWO)
    const before = one.state.panels[0]
    void one.dashboard.resize('one', 'tall')
    expect([one.state.panels[0], one.state.saving]).toEqual([{ ...before, size: 'tall' }, true])
    await settle()
    expect(one.choices.map(({ answer: _, ...asked }) => asked)).toEqual([{ id: 'one', size: 'tall' }])
    await one.chose(ok(LARGE, TWO))
    expect([sizes(one), one.choices.length, one.state.saving, one.state.notKept]).toEqual([[['one', 'tall', false], ['two', 'wide', false]], 0, false, null])
  })

  it('that a panel has already is none, and neither is one of a panel that is not there', async () => {
    const one = await opened(ONE, TWO)
    void one.dashboard.resize('two', 'wide')
    void one.dashboard.resize('three', 'wide')
    void one.dashboard.resize('one', 'tall')
    void one.dashboard.resize('one', 'tall')
    await settle()
    await one.chose(ok(LARGE, TWO))
    expect([one.choices.length, one.state.saving]).toEqual([0, false])
  })

  it('goes to the server in its turn: behind an order and not passed by one, nor by a choice, each size by itself, and a late answer undoes none', async () => {
    const one = await opened(ONE, TWO)
    void one.dashboard.arrange(['two', 'one'], 'two')
    void one.dashboard.resize('one', 'wide')
    void one.dashboard.resize('one', 'tall')
    void one.dashboard.arrange(['one', 'two'], 'one')
    void one.dashboard.choose('one', false)
    void one.dashboard.resize('two', 'small')
    const [seen, asked] = [[] as string[][], sizes(one)]
    await settle()
    const NOW = [panel('one', { size: 'tall', ...HIDDEN }), panel('two', { size: 'small' })]
    for (const answer of [[TWO, ONE], [TWO, panel('one', { size: 'wide' })], [TWO, LARGE], [LARGE, TWO], [NOW[0]!, TWO], NOW]) {
      seen.push(told(one))
      expect(sizes(one).map(([id, size]) => [id, size])).toEqual([['(one)', 'tall'], ['two', 'small']])
      await one.chose(ok(...answer))
    }
    expect([asked, seen, sizes(one), one.choices.length, one.state.saving]).toEqual([
      [['(one)', 'tall', true], ['two', 'small', false]],
      [['two one'], ['one wide'], ['one tall'], ['one two'], ['one false'], ['two small']],
      [['(one)', 'tall', false], ['two', 'small', false]], 0, false,
    ])
  })

  it('is not undone by a read that was out as it was made, nor lost as the last view lets go', async () => {
    const one = await opened(ONE, TWO)
    one.dashboard.refresh()
    void one.dashboard.resize('one', 'tall')
    await settle()
    await one.chose(ok(LARGE, TWO))
    await one.read(ok(ONE, TWO))
    const read = sizes(one)[0]
    await one.read(ok(LARGE, TWO))
    void one.dashboard.resize('one', 'wide')
    one.close()
    await settle()
    one.dashboard.open()
    await one.read(ok(LARGE, TWO))
    expect([read, sizes(one)[0], told(one)]).toEqual([['one', 'tall', false], ['one', 'wide', false], ['one wide']])
  })

  it('that was not kept is gone, says why of that panel’s size, leaves every other change, and is said until it is asked for again or anew', async () => {
    const seen = []
    for (const again of [({ dashboard }: Awaited<ReturnType<typeof opened>>) => dashboard.again(), ({ dashboard }: Awaited<ReturnType<typeof opened>>) => dashboard.resize('one', 'wide')]) {
      const one = await opened(ONE, TWO)
      void one.dashboard.resize('one', 'tall')
      void one.dashboard.resize('two', 'small')
      await settle()
      await one.chose(refused('newer_version', 409))
      seen.push([sizes(one), one.state.notKept, one.state.saving])
      await one.chose(ok(ONE, panel('two', { size: 'small' })))
      void one.dashboard.choose('two', false)
      seen.push(one.state.notKept?.of)
      void again(one)
      seen.push([sizes(one)[0], one.state.notKept])
    }
    const NOT_KEPT = { of: 'size', id: 'one', title: 'The one', failure: 'newer_version' }
    const REFUSED = [[['one', 'small', false], ['two', 'small', false]], NOT_KEPT, true]
    expect(seen).toEqual([REFUSED, 'size', [['one', 'tall', false], null], REFUSED, 'size', [['one', 'wide', false], null]])
  })

  it('that was refused with a later one of its panel waiting says nothing, and the later one says how it ended', async () => {
    const one = await opened(ONE, TWO)
    void one.dashboard.resize('one', 'tall')
    void one.dashboard.resize('one', 'wide')
    await settle()
    await one.chose(UNREACHABLE)
    const waiting = one.state.notKept
    await one.chose(refused('failed'))
    expect([waiting, one.state.notKept, sizes(one)[0]]).toEqual([null, { of: 'size', id: 'one', title: 'The one', failure: 'failed' }, ['one', 'small', false]])
  })

  // Neither says how the other ended, and neither takes the other's place.
  it.each([
    ['the size', ['size', 'panel'], [panel('one', { size: 'small', ...HIDDEN }), TWO], ['(one)', 'small', false], ['one tall']],
    ['the hide', ['panel', 'size'], [LARGE, TWO], ['one', 'tall', false], ['one false']],
  ] as const)('and a hide of one panel are two changes, whichever was asked for first: both are sent, and of %s, where it alone is refused, it is said, and it is asked for again by itself', async (_what, [of], kept, stands, asked) => {
    for (const isFirst of [true, false]) {
      const one = await opened(ONE, TWO)
      const [size, hide] = [() => void one.dashboard.resize('one', 'tall'), () => void one.dashboard.choose('one', false)]
      const refusedOne = of === 'size' ? size : hide
      const other = of === 'size' ? hide : size
      for (const ask of isFirst ? [refusedOne, other] : [other, refusedOne]) ask()
      await settle()
      const sent = []
      for (const isRefused of isFirst ? [true, false] : [false, true]) {
        sent.push(...told(one))
        await one.chose(isRefused ? refused('failed') : ok(...kept))
      }
      while (one.asked()) await one.read(ok(...kept))
      const NOT_KEPT = { of, id: 'one', title: 'The one', failure: 'failed' }
      expect([sent.toSorted(), one.state.notKept, sizes(one)[0]]).toEqual([['one false', 'one tall'], NOT_KEPT, stands])
      // One asked for anew leaves the other said still.
      if (of === 'size') void one.dashboard.choose('one', true)
      else void one.dashboard.resize('one', 'wide')
      expect(one.state.notKept).toEqual(NOT_KEPT)
      await settle()
      await one.chose(ok(...kept))
      void one.dashboard.again()
      await settle()
      expect([told(one), one.state.notKept]).toEqual([asked, null])
    }
  })

  it('and a hide of one panel that are both refused are both asked for again, and the last of them is said', async () => {
    const one = await opened(ONE, TWO)
    void one.dashboard.choose('one', false)
    void one.dashboard.resize('one', 'tall')
    await settle()
    for (let time = 0; time < 2; time += 1) await one.chose(refused('failed'))
    const said = one.state.notKept?.of
    void one.dashboard.again()
    expect([said, sizes(one)[0], one.state.notKept]).toEqual(['size', ['(one)', 'tall', true], null])
  })
})

describe('a change that was not kept', () => {
  const [ONE, TWO, THREE, FOUR] = ['one', 'two', 'three', 'four'].map((id) => panel(id))
  const HIDDEN = panel('one', { shown: false, blocks: [] })
  const now = ({ state }: Awaited<ReturnType<typeof opened>>) => state.panels.map(({ id, shown }) => (shown ? id : `(${id})`)).join(' ')

  it('is said however many others are asked for after it, and are kept, a choice as an order', async () => {
    const one = await opened(ONE, TWO, THREE, FOUR)
    void one.dashboard.arrange(['two', 'one', 'three', 'four'], 'one')
    await settle()
    await one.chose(UNREACHABLE)
    const seen = [one.state.notKept]
    void one.dashboard.arrange(['one', 'two', 'four', 'three'], 'four')
    seen.push(one.state.notKept)
    await settle()
    await one.chose(ok(ONE, TWO, FOUR, THREE))
    seen.push(one.state.notKept)
    void one.dashboard.choose('two', false)
    await settle()
    await one.chose(refused('failed'))
    void one.dashboard.choose('four', false)
    void one.dashboard.arrange(['one', 'two', 'three', 'four'], 'three')
    seen.push(one.state.notKept)
    const [ORDER, CHOICE] = [{ of: 'order', id: 'one', title: 'The one', failure: 'unreachable' }, { of: 'panel', id: 'two', title: 'The two', failure: 'failed' }]
    expect(seen).toEqual([ORDER, ORDER, ORDER, CHOICE])
  })

  it('is asked for again, every one of them, of what the server has confirmed by then, so that nothing kept since is undone', async () => {
    const one = await opened(ONE, TWO, THREE, FOUR)
    void one.dashboard.arrange(['two', 'three', 'one', 'four'], 'one')
    void one.dashboard.choose('two', false)
    await settle()
    await one.chose(refused('failed'))
    await one.chose(refused('failed'))
    // Kept since: the last one first, and another hidden.
    void one.dashboard.arrange(['four', 'one', 'two', 'three'], 'four')
    void one.dashboard.choose('three', false)
    await settle()
    const kept = [FOUR, ONE, TWO, panel('three', { shown: false, blocks: [] })]
    await one.chose(ok(FOUR, ONE, TWO, THREE))
    await one.chose(ok(...kept))
    const before = [now(one), one.state.notKept?.id]
    void one.dashboard.again()
    const asked = [now(one), one.state.notKept, one.state.saving]
    await settle()
    const told = [one.choices.map(({ id }) => id)]
    await one.chose(ok(FOUR, TWO, kept[3]!, ONE))
    told.push(one.choices.map(({ id, shown }) => `${id} ${shown}`))
    expect([before, asked, told]).toEqual([['four one two (three)', 'two'], ['four (two) (three) one', null, true], [['four two three one'], ['two false']]])
    // With none left, there is nothing to ask for again.
    await one.chose(ok(FOUR, panel('two', { shown: false }), kept[3]!, ONE))
    void one.dashboard.again()
    await settle()
    expect([one.choices.length, one.state.notKept]).toEqual([0, null])
  })

  // Which is said of every panel, and of the change no more once it is over.
  it('for which the server was not reached says so of every panel at once, and any answer after it that it is reached again, a refusal too', async () => {
    const one = await opened(ONE, TWO)
    const silent = () => one.state.panels.map(({ failure, unanswered }) => [failure, unanswered])
    void one.dashboard.choose('one', false)
    void one.dashboard.arrange(['two', 'one'], 'two')
    await settle()
    await one.chose(UNREACHABLE)
    const seen = [silent()]
    await one.chose(refused('failed'))
    seen.push(silent())
    // As with a read that failed otherwise, which a refusal says nothing of.
    for (const wait of [0, 0, WAITS[1]]) {
      await one.pass(wait)
      await one.read(refused('settings_unreadable'))
    }
    void one.dashboard.again()
    await settle()
    await one.chose(refused('failed'))
    seen.push(silent())
    expect(seen.map(([first, second]) => [first, second?.join() === first?.join()])).toEqual([[['unreachable', true], true], [[null, false], true], [['settings_unreadable', true], true]])
    expect(sentenceFor('unreachable', W.dashboard.notSavedFor, W.dashboard.notSaved)).toBe('Could not save the change.')
  })

  it('is said again where it is not kept again, and asked for again whole, though it was several moves', async () => {
    const one = await opened(ONE, TWO, THREE)
    void one.dashboard.arrange(['two', 'one', 'three'], 'one')
    void one.dashboard.arrange(['three', 'two', 'one'], 'three')
    await settle()
    const seen = []
    for (const answer of [UNREACHABLE, refused('failed')]) {
      await one.chose(answer)
      seen.push(now(one), one.state.notKept?.failure)
      void one.dashboard.again()
      seen.push(now(one), one.state.notKept)
      await settle()
    }
    expect(seen).toEqual(['one two three', 'unreachable', 'three two one', null, 'one two three', 'failed', 'three two one', null])
  })

  // The server kept it, and its answer was lost.
  it.each([
    ['a choice', (one: Awaited<ReturnType<typeof opened>>) => one.dashboard.choose('one', false), [HIDDEN, TWO], '(one) two'],
    ['a size', (one: Awaited<ReturnType<typeof opened>>) => one.dashboard.resize('one', 'tall'), [panel('one', { size: 'tall' }), TWO], 'one two'],
    ['an order', (one: Awaited<ReturnType<typeof opened>>) => one.dashboard.arrange(['two', 'one'], 'one'), [TWO, ONE], 'two one'],
  ] as const)('is said no more once the server says that it has it, %s, and still where it says that it has not', async (_what, ask, kept, has) => {
    const seen = []
    for (const answer of [[ONE, TWO], kept]) {
      const one = await opened(ONE, TWO)
      void ask(one)
      await settle()
      await one.chose(UNREACHABLE)
      const lost = one.state.notKept
      await one.read(ok(...answer))
      seen.push([lost !== null, one.state.notKept !== null, now(one)])
    }
    expect(seen).toEqual([[true, true, 'one two'], [true, false, has]])
  })

  it('is, of the same panel put somewhere else since, asked for no more, and of another that was moved with it, still', async () => {
    const one = await opened(ONE, TWO, THREE, FOUR)
    void one.dashboard.arrange(['two', 'one', 'three', 'four'], 'one')
    void one.dashboard.arrange(['four', 'two', 'one', 'three'], 'four')
    await settle()
    // Both in one, since the first had not been sent.
    const told = one.choices.map(({ id }) => id)
    await one.chose(UNREACHABLE)
    void one.dashboard.arrange(['two', 'three', 'four', 'one'], 'one')
    await settle()
    await one.chose(ok(TWO, THREE, FOUR, ONE))
    const said = one.state.notKept
    void one.dashboard.again()
    expect([told, said, now(one)]).toEqual([['four two one three'], { of: 'order', id: 'four', title: 'The four', failure: 'unreachable' }, 'four two three one'])
    void one.dashboard.arrange(['two', 'four', 'three', 'one'], 'four')
    expect(one.state.notKept).toBeNull()
  })

  it('of an order that a later one was made of is in that one, and is asked for again with it where neither was kept', async () => {
    const one = await opened(ONE, TWO, THREE, FOUR)
    void one.dashboard.arrange(['two', 'one', 'three', 'four'], 'one')
    await settle()
    void one.dashboard.choose('two', false)
    void one.dashboard.arrange(['two', 'one', 'four', 'three'], 'four')
    await one.chose(UNREACHABLE)
    const waiting = [now(one), one.state.notKept]
    await one.chose(ok(ONE, panel('two', { shown: false }), THREE, FOUR))
    await one.chose(refused('failed'))
    const gone = [now(one), one.state.notKept]
    void one.dashboard.again()
    expect([waiting, gone, now(one)]).toEqual([['(two) one four three', null], ['one (two) three four', { of: 'order', id: 'four', title: 'The four', failure: 'failed' }], '(two) one four three'])
  })

  // The server's word for a panel it no longer has, which is no use asking for.
  const GONE = refused('unknown_panel', 404)
  const goneOf = (id: string) => ({ of: 'panel', id, title: `The ${id}`, failure: 'unknown_panel' })

  it('is, of a panel that has gone, said until that is noted, and asked for no more; the panel goes with that answer, and an order is asked for again of the panels there are', async () => {
    const one = await opened(ONE, TWO, THREE)
    void one.dashboard.arrange(['two', 'one', 'three'], 'one')
    void one.dashboard.choose('three', false)
    await settle()
    await one.chose(GONE)
    await one.chose(GONE)
    const seen = [[now(one), one.state.notKept]]
    // The read that was out as the second was answered, and the one after it.
    for (let time = 0; time < 2; time += 1) await one.read(ok(ONE, TWO))
    seen.push([now(one), one.state.notKept])
    // What can be asked for again is there still, however often one is noted.
    for (let time = 0; time < 2; time += 1) one.dashboard.noted()
    seen.push([now(one), one.state.notKept])
    void one.dashboard.again()
    await settle()
    const told = one.choices.map(({ id }) => id)
    await one.chose(ok(TWO, ONE))
    const ORDER = { of: 'order', id: 'one', title: 'The one', failure: 'unknown_panel' }
    expect([seen, told, one.choices.length, now(one), one.state.notKept]).toEqual([[['one two', goneOf('three')], ['one two', goneOf('three')], ['one two', ORDER]], ['two one'], 0, 'two one', null])
  })

  it.each([
    ['a choice that was refused for it', (one: Awaited<ReturnType<typeof opened>>) => one.dashboard.choose('one', false), GONE, 'panel', 'failed'],
    ['a choice, for another reason', (one: Awaited<ReturnType<typeof opened>>) => one.dashboard.choose('one', false), UNREACHABLE, 'panel', 'unreachable'],
    ['a size that was refused for it', (one: Awaited<ReturnType<typeof opened>>) => one.dashboard.resize('one', 'tall'), GONE, 'size', 'failed'],
    ['a size, for another reason', (one: Awaited<ReturnType<typeof opened>>) => one.dashboard.resize('one', 'tall'), UNREACHABLE, 'size', 'unreachable'],
    ['an order', (one: Awaited<ReturnType<typeof opened>>) => one.dashboard.arrange(['two', 'one'], 'one'), UNREACHABLE, 'order', 'unreachable'],
  ] as const)('says that its panel has gone for as long as the server says so, whatever was asked of it, and can be asked for again once it is back: %s', async (_what, ask, answer, of, failure) => {
    const one = await opened(ONE, TWO)
    void ask(one)
    await settle()
    await one.chose(answer)
    const seen = []
    for (const panels of [[TWO], [ONE, TWO]]) {
      await one.read(ok(...panels))
      seen.push(one.state.notKept)
      void one.dashboard.again()
      await settle()
      seen.push(one.choices.length)
      one.dashboard.refresh()
    }
    expect(seen).toEqual([goneOf('one'), 0, { of, id: 'one', title: 'The one', failure }, 1])
  })

  it('is, of an order that moved several, of the last of them that is there still', async () => {
    const one = await opened(ONE, TWO, THREE, FOUR)
    void one.dashboard.arrange(['two', 'one', 'three', 'four'], 'one')
    void one.dashboard.arrange(['four', 'two', 'one', 'three'], 'four')
    await settle()
    await one.chose(UNREACHABLE)
    const seen = [one.state.notKept?.id]
    for (const panels of [[ONE, TWO, THREE], [TWO, THREE]]) {
      await one.read(ok(...panels))
      seen.push(one.state.notKept?.id, one.state.notKept?.of)
      one.dashboard.refresh()
    }
    expect(seen).toEqual(['four', 'one', 'order', 'four', 'panel'])
  })

  it('has the title that its panel had, though that went before the change was answered, or had another since', async () => {
    const one = await opened(ONE, TWO)
    one.dashboard.refresh()
    await one.read(ok({ ...ONE, title: 'Trains' }, TWO))
    void one.dashboard.choose('one', false)
    await settle()
    one.dashboard.refresh()
    await one.read(ok(TWO))
    await one.chose(GONE)
    expect(one.state.notKept).toEqual({ ...goneOf('one'), title: 'Trains' })
  })

  // The user has read none of it: the server alone is said.
  it('is, of a panel that has gone, said to nobody while the server is not reached: neither noted then, nor let go of as a view closes, and there to be said once it is reached', async () => {
    const one = await opened(ONE, TWO)
    void one.dashboard.choose('one', false)
    await settle()
    await one.chose(GONE)
    await one.known(UNREACHABLE)
    const said = () => [one.state.notKept, saidOf(one.state.notKept, one.state.panels)]
    const seen = [said()]
    one.dashboard.noted()
    seen.push(said())
    const next = one.dashboard.open()
    await one.read(UNREACHABLE)
    one.close()
    next()
    await settle()
    const close = one.dashboard.open()
    await one.read(ok(TWO))
    seen.push(said())
    close()
    await settle()
    one.dashboard.open()
    await one.read(ok(TWO))
    seen.push(said())
    expect(seen).toEqual([[goneOf('one'), null], [goneOf('one'), null], [goneOf('one'), goneOf('one')], [null, null]])
  })

  it('is, of any other change, said beside a server that is not reached', async () => {
    const one = await opened(ONE, TWO)
    void one.dashboard.choose('one', false)
    await settle()
    await one.chose(UNREACHABLE)
    expect(saidOf(one.state.notKept, one.state.panels)).toEqual({ of: 'panel', id: 'one', title: 'The one', failure: 'unreachable' })
  })

  // Two of them, in the order they were refused while no view held the
  // dashboard: one that can be asked for again, and one whose panel has gone.
  const [HERE, AWAY] = [['two', false], ['three', false]] as const
  const refusedAway = async (asks: readonly (readonly [string, boolean])[]) => {
    const one = await opened(ONE, TWO, THREE)
    for (const [id, shown] of asks) void one.dashboard.choose(id, shown)
    one.close()
    await settle()
    for (let time = 0; time < asks.length; time += 1) await one.chose(refused('failed'))
    const view = async () => {
      const close = one.dashboard.open()
      await one.read(ok(ONE, TWO))
      return close
    }
    return { ...one, view }
  }

  it.each([
    ['whose panel has gone', [HERE, AWAY], ['three', 'two', undefined]],
    ['that can be asked for again', [AWAY, HERE], ['two', 'three', undefined]],
    ['of two whose panels have gone', [AWAY, ['one', false]], ['one', undefined, undefined]],
  ] as const)('is said by one view after another, each in its turn, and is let go of only with a view that has said it: the last one %s', async (_what, asks, says) => {
    const one = await refusedAway(asks)
    const seen = []
    for (let time = 0; time < 3; time += 1) {
      const close = one.dashboard.open()
      await one.read(ok(...(asks[1][0] === 'one' ? [TWO] : [ONE, TWO])))
      seen.push(one.state.notKept?.id)
      close()
      await settle()
    }
    expect(seen).toEqual(says)
  })

  it('is said, of a panel that has gone, once the others were asked for again, whatever is asked for then, until it is noted', async () => {
    const one = await refusedAway([AWAY, HERE])
    await one.view()
    void one.dashboard.again()
    const seen = [one.state.notKept]
    await settle()
    const told = one.choices.map(({ id }) => id)
    void one.dashboard.choose('one', false)
    seen.push(one.state.notKept)
    one.dashboard.noted()
    seen.push(one.state.notKept)
    expect([told, seen]).toEqual([['two'], [goneOf('three'), goneOf('three'), null]])
  })

  it('while no view held the dashboard is said to the next one, whatever that asks for first, unless the server has it, and is let go of with that view', async () => {
    const one = await opened(ONE, TWO)
    void one.dashboard.choose('one', false)
    void one.dashboard.arrange(['two', 'one'], 'two')
    await settle()
    one.close()
    await settle()
    await one.chose(refused('failed'))
    await one.chose(UNREACHABLE)
    const close = one.dashboard.open()
    // Nothing is known yet that it could be made of.
    void one.dashboard.again()
    await one.read(ok(TWO, ONE))
    const said = [one.state.notKept, one.choices.length]
    void one.dashboard.choose('two', false)
    said.push(one.state.notKept)
    void one.dashboard.again()
    const asked = now(one)
    close()
    await settle()
    await one.chose(ok(TWO, ONE))
    await one.chose(ok(TWO, HIDDEN))
    one.dashboard.open()
    await one.read(ok(TWO, ONE))
    const CHOICE = { of: 'panel', id: 'one', title: 'The one', failure: 'failed' }
    expect([said, asked, one.state.notKept]).toEqual([[CHOICE, 0, CHOICE], '(two) (one)', null])
  })
})

describe('a panel that a view was brought back to', () => {
  const [ONE, TWO] = ['one', 'two'].map((id) => panel(id))
  const HIDDEN = panel('two', { shown: false, blocks: [] })
  const TOLD = { of: 'panel', id: 'two', title: 'The two', failure: 'unknown_panel' }
  const said = ({ state }: Awaited<ReturnType<typeof opened>>) => saidOf(state.notKept, state.panels)

  it.each([
    ['is no longer on the dashboard', ok(ONE)],
    ['is no longer shown on it', ok(ONE, HIDDEN)],
  ])('is said to have gone where it %s, as one that something was asked of is, by its title and until that is noted', async (_how, without) => {
    const one = await opened(ONE, TWO)
    one.dashboard.refresh()
    await one.read(without)
    expect(one.state.notKept).toBeNull()
    one.dashboard.tellGone('two')
    const seen = [said(one)]
    // A later read without it says nothing else.
    one.dashboard.refresh()
    await one.read(without)
    seen.push(said(one))
    one.dashboard.noted()
    expect([...seen, said(one), one.choices.length]).toEqual([TOLD, TOLD, null, 0])
  })

  it('is not said to have gone while it is shown, nor once it is shown again, by the server or by the user, however it is hidden after', async () => {
    const one = await opened(ONE, TWO)
    one.dashboard.tellGone('two')
    const seen = [said(one)]
    for (const back of [() => one.dashboard.refresh(), () => void one.dashboard.choose('two', true)]) {
      one.dashboard.refresh()
      await one.read(ok(ONE, HIDDEN))
      one.dashboard.tellGone('two')
      seen.push(said(one))
      back()
      await settle()
      if (one.choices.length) seen.push(said(one))
      if (one.choices.length) await one.chose(ok(ONE, TWO))
      else await one.read(ok(ONE, TWO))
      seen.push(said(one))
      one.dashboard.refresh()
      await one.read(ok(ONE, HIDDEN))
      seen.push(said(one))
    }
    expect(seen).toEqual([null, TOLD, null, null, TOLD, null, null, null])
  })

  it('is said to have gone after a change that was not kept, and is not noted with it nor lets go of it', async () => {
    const one = await opened(ONE, TWO)
    void one.dashboard.choose('one', false)
    await settle()
    await one.chose(refused('failed'))
    await one.read(ok(ONE))
    one.dashboard.tellGone('two')
    const CHANGE = { of: 'panel', id: 'one', title: 'The one', failure: 'failed' }
    const seen = [said(one)]
    one.dashboard.noted()
    seen.push(said(one))
    void one.dashboard.again()
    seen.push(said(one))
    one.dashboard.noted()
    expect([...seen, said(one)]).toEqual([CHANGE, CHANGE, TOLD, null])
  })

  it('is said to have gone once, where something was asked of it too', async () => {
    const one = await opened(ONE, TWO)
    void one.dashboard.choose('two', false)
    await settle()
    await one.chose(refused('unknown_panel', 404))
    one.dashboard.tellGone('two')
    const before = said(one)
    one.dashboard.noted()
    expect([before, said(one)]).toEqual([TOLD, null])
  })

  it('is said to nobody to have gone while the server is not reached, nor noted then, and is let go of with the last view that said it', async () => {
    const one = await opened(ONE, TWO)
    one.dashboard.refresh()
    await one.read(ok(ONE))
    one.dashboard.tellGone('two')
    one.dashboard.refresh()
    await one.known(UNREACHABLE)
    const seen = [said(one)]
    one.dashboard.noted()
    one.close()
    await settle()
    for (let time = 0; time < 2; time += 1) {
      const close = one.dashboard.open()
      await one.read(ok(ONE))
      seen.push(said(one))
      close()
      await settle()
    }
    expect(seen).toEqual([null, TOLD, null])
  })
})

// Any two views hold one dashboard. Each case passes from one to the other:
// the second opened before the first lets go, as a view that opens over
// another is, whichever of the two then closes first; or the first closed
// just before the second opens, as one view in another's place is.
describe('one dashboard held by two views', () => {
  it('keeps everything where the one view closes as the next opens: its panels, a read in flight, and a choice and an order on their way', async () => {
    const one = await opened(panel('one'), panel('two'))
    one.dashboard.refresh('two')
    void one.dashboard.choose('one', false)
    void one.dashboard.arrange(['two', 'one'], 'two')
    await settle()
    one.close()
    // What is asked by a promise already kept comes in the same tick.
    await Promise.resolve()
    const next = one.dashboard.open()
    await settle()
    expect(one.state).toMatchObject({ phase: 'shown', saving: true, panels: [{ id: 'two', refreshing: true }, { id: 'one', saving: true }] })
    await one.chose(ok(panel('one', { shown: false }), panel('two')))
    await one.chose(ok(panel('two'), panel('one', { shown: false })))
    expect([one.state.panels.map(({ id, shown, saving }) => [id, shown, saving]), one.state.saving]).toEqual([[['two', true, false], ['one', false, false]], false])
    // Closed, opened and closed again within a tick, it is let go of once.
    next()
    one.dashboard.open()()
    await settle()
    expect([one.state.phase, one.state.panels]).toEqual(['reading', []])
  })

  it('asks for nothing between the last view’s closing and the letting go', async () => {
    const one = await opened(panel('one'))
    one.close()
    one.dashboard.refresh()
    expect([one.asked(), ids(one.state.panels)]).toEqual([0, ['one']])
    await settle()
    expect(one.state.panels).toEqual([])
  })

  it('keeps the panels it has as a second opens it, and reads again behind them', async () => {
    const one = await opened(panel('one'))
    const close = one.dashboard.open()
    expect([one.state.phase, texts(one.state.panels), one.asked()]).toEqual(['shown', [['What one holds.']], 1])
    await one.read(ok(panel('one', { blocks: [{ kind: 'text', text: 'Newer.' }] })))
    expect(texts(one.state.panels)).toEqual([['Newer.']])
    close()
    expect(texts(one.state.panels)).toEqual([['Newer.']])
  })

  it.each([['the first to open', 0], ['the last to open', 1]])('is held still when %s lets go, however often, and let go of when the other does', async (_, first) => {
    const one = await opened(panel('one'))
    const closes = [one.close, one.dashboard.open()]
    await one.read(ok(panel('one')))
    closes[first]()
    closes[first]()
    expect(ids(one.state.panels)).toEqual(['one'])
    one.dashboard.refresh()
    expect(one.asked()).toBe(1)
    await one.read(ok(panel('one'), panel('two')))
    expect(ids(one.state.panels)).toEqual(['one', 'two'])
    closes[1 - first]()
    await settle()
    one.dashboard.refresh()
    expect([one.state.phase, one.state.panels, one.asked()]).toEqual(['reading', [], 0])
  })

  it.each([['the first to open', 0], ['the last to open', 1]])('loses no read in flight as %s lets go', async (_, first) => {
    const one = made()
    // The first read of all is out as the second opens it.
    const closes = [one.dashboard.open(), one.dashboard.open()]
    closes[first]()
    await one.read(ok(panel('one')))
    expect([one.state.phase, ids(one.state.panels), one.asked()]).toEqual(['shown', ['one'], 1])
    await one.read(ok(panel('one'), panel('two')))
    expect([ids(one.state.panels), one.asked()]).toEqual([['one', 'two'], 0])
    // And one behind the panels it has, asked for by a panel's own control.
    one.dashboard.refresh('two')
    const again = one.dashboard.open()
    closes[1 - first]()
    expect(one.state.panels.map(({ refreshing }) => refreshing)).toEqual([false, true])
    await one.read(ok(panel('one'), panel('two')))
    await one.read(ok(panel('one'), panel('two', { blocks: [{ kind: 'text', text: 'Newer.' }] })))
    expect([texts(one.state.panels)[1], one.state.panels[1].refreshing]).toEqual([['Newer.'], false])
    again()
    await settle()
    expect(one.state.panels).toEqual([])
  })

  it.each([['the first to open', 0], ['the last to open', 1]])('loses no choice and no order on its way as %s lets go', async (_, first) => {
    const one = await opened(panel('one'), panel('two'))
    void one.dashboard.choose('one', false)
    void one.dashboard.arrange(['two', 'one'], 'two')
    await settle()
    const closes = [one.close, one.dashboard.open()]
    closes[first]()
    expect([one.state.panels[1].saving, one.state.saving]).toEqual([true, true])
    await one.chose(ok(panel('one', { shown: false }), panel('two')))
    await one.chose(ok(panel('two'), panel('one', { shown: false })))
    // The read made as the second opened was answered before either.
    await one.read(ok(panel('one'), panel('two')))
    expect([one.state.panels.map(({ id, shown, saving }) => [id, shown, saving]), one.state.saving]).toEqual([[['two', true, false], ['one', false, false]], false])
  })

  it('is read again, as at its first opening, by a second view opened where the first could not load it', async () => {
    const one = made()
    one.dashboard.open()
    await one.known(UNREACHABLE)
    one.dashboard.open()
    expect(one.state).toMatchObject({ phase: 'reading', failure: null })
    await one.read(ok(panel('one')))
    expect([one.state.phase, one.asked()]).toEqual(['shown', 0])
  })
})

// By what shows nothing of it, and says nothing.
describe('a dashboard that is only kept', () => {
  const [ONE, TWO] = [panel('one'), panel('two')]
  const kept = async (...panels: Record<string, unknown>[]) => {
    const one = made()
    const letGo = one.dashboard.hold()
    await one.read(ok(...panels))
    return { ...one, letGo }
  }
  const NOT_KEPT = { of: 'panel', id: 'one', title: 'The one', failure: 'failed' }
  const refuseOne = async (one: Awaited<ReturnType<typeof kept>>) => {
    void one.dashboard.choose('one', false)
    await settle()
    await one.chose(refused('failed'))
    await one.read(ok(ONE, TWO))
  }

  it('is read as it is first held, again as it is asked to be and as a view opens it, and let go of once neither holds it, whichever is the last', async () => {
    const seen = []
    for (const isHolderLast of [true, false]) {
      const one = await kept(ONE)
      one.dashboard.refresh()
      seen.push([one.state.phase, one.asked()])
      await one.read(ok(ONE))
      const closes = [one.letGo, one.dashboard.open()]
      seen.push([one.state.phase, one.asked()])
      await one.read(ok(ONE, TWO))
      if (isHolderLast) closes.reverse()
      for (const close of closes) {
        close()
        close()
        await settle()
        seen.push([one.state.phase, ids(one.state.panels)])
      }
      one.dashboard.refresh()
      seen.push(one.asked())
    }
    const EACH = [['shown', 1], ['shown', 1], ['shown', ['one', 'two']], ['reading', []], 0]
    expect(seen).toEqual([...EACH, ...EACH])
  })

  it('lets go of what a view has said as that one closes, and of nothing that none has', async () => {
    const one = await kept(ONE, TWO)
    await refuseOne(one)
    const seen = [one.state.notKept]
    for (let time = 0; time < 2; time += 1) {
      const close = one.dashboard.open()
      await one.read(ok(ONE, TWO))
      seen.push(one.state.notKept)
      close()
      await settle()
      seen.push(one.state.notKept)
    }
    expect([seen, one.state.phase]).toEqual([[NOT_KEPT, NOT_KEPT, null, null, null], 'shown'])
  })

  it('lets go of it only with the last of two views, and not where one opens as the other closes', async () => {
    const one = await kept(ONE, TWO)
    const views = [one.dashboard.open(), one.dashboard.open()]
    await one.read(ok(ONE, TWO))
    await one.read(ok(ONE, TWO))
    await refuseOne(one)
    const seen = [one.state.notKept]
    views[0]!()
    await settle()
    seen.push(one.state.notKept)
    views[1]!()
    const next = one.dashboard.open()
    await settle()
    seen.push(one.state.notKept)
    next()
    await settle()
    expect([...seen, one.state.notKept]).toEqual([NOT_KEPT, NOT_KEPT, NOT_KEPT, null])
  })

  it('lets go of nothing as it is itself let go of, which the next view then says', async () => {
    const one = await kept(ONE, TWO)
    await refuseOne(one)
    one.letGo()
    await settle()
    const letGo = one.dashboard.hold()
    await one.read(ok(ONE, TWO))
    const seen = [one.state.notKept]
    one.dashboard.open()
    letGo()
    await settle()
    expect([...seen, one.state.notKept]).toEqual([NOT_KEPT, NOT_KEPT])
  })

  it('says to the next view of one that comes as the last view closes', async () => {
    const one = await kept(ONE, TWO)
    const close = one.dashboard.open()
    await one.read(ok(ONE, TWO))
    void one.dashboard.choose('one', false)
    await settle()
    close()
    // In the tick before what was said is let go of.
    await one.chose(refused('failed'))
    await settle()
    expect(one.state.notKept).toEqual(NOT_KEPT)
  })

  it('lets go of a panel that has gone with the view that said so, and not while the server is not reached', async () => {
    const one = await kept(ONE, TWO)
    const seen = []
    for (const answer of [UNREACHABLE, ok(TWO), ok(TWO)]) {
      const close = one.dashboard.open()
      await one.read(answer)
      if (answer === UNREACHABLE) {
        one.dashboard.refresh()
        await one.read(ok(TWO))
        one.dashboard.tellGone('one')
        one.dashboard.refresh()
        await one.known(UNREACHABLE)
      }
      seen.push(saidOf(one.state.notKept, one.state.panels)?.title ?? null)
      close()
      await settle()
    }
    expect(seen).toEqual([null, 'The one', null])
  })
})

describe('a dashboard held by no view', () => {
  it('holds nothing, reads nothing and passes over what was asked before', async () => {
    const one = await opened(panel('memory'))
    one.dashboard.refresh()
    void one.dashboard.choose('memory', false)
    void one.dashboard.arrange(['memory'], 'memory')
    await settle()
    one.close()
    await settle()
    expect(one.state.panels).toEqual([])
    await one.read(ok(panel('memory')))
    await one.chose(ok(panel('memory')))
    await one.chose(ok(panel('memory')))
    expect([one.state.panels, one.state.saving]).toEqual([[], false])
    one.dashboard.refresh()
    void one.dashboard.arrange(['memory'], 'memory')
    await settle()
    expect([one.state.panels, one.asked(), one.choices.length]).toEqual([[], 0, 0])
    one.dashboard.open()
    expect([one.state.phase, one.asked()]).toEqual(['reading', 1])
  })

  it('still sends every change that waited, which the next dashboard has from its first read, so that one asked for there is made of it', async () => {
    const one = await opened(panel('one'), panel('two'), panel('three'))
    void one.dashboard.choose('one', false)
    void one.dashboard.arrange(['two', 'one', 'three'], 'two')
    one.close()
    await settle()
    one.dashboard.open()
    await one.read(ok(panel('one'), panel('two'), panel('three')))
    const seen = () => one.state.panels.map(({ id, shown }) => [id, shown])
    const given = seen()
    void one.dashboard.arrange(['two', 'three', 'one'], 'three')
    await one.chose(ok(panel('one', { shown: false }), panel('two'), panel('three')))
    expect(ids(one.choices as never)).toEqual(['two three one'])
    await one.chose(ok(panel('two'), panel('three'), panel('one', { shown: false })))
    expect([given, seen(), one.choices.length, one.state.saving]).toEqual([[['two', true], ['one', false], ['three', true]], [['two', true], ['three', true], ['one', false]], 0, false])
  })

  it('says of a change asked for before, where it was not kept, that it was not, once it is held again, and no more once it was let go of', async () => {
    const one = await opened(panel('one'), panel('two'))
    void one.dashboard.choose('one', false)
    one.close()
    await settle()
    const close = one.dashboard.open()
    await one.chose(refused('newer_version', 409))
    await one.read(ok(panel('one'), panel('two')))
    await one.read(ok(panel('one'), panel('two')))
    const seen = () => [one.state.panels.map(({ shown }) => shown), one.state.notKept]
    const said = seen()
    close()
    await settle()
    one.dashboard.open()
    await one.read(ok(panel('one'), panel('two')))
    expect([said, seen()]).toEqual([[[true, true], { of: 'panel', id: 'one', title: 'The one', failure: 'newer_version' }], [[true, true], null]])
  })

  // Only a view that has the dashboard to show says what was not kept of it.
  it.each([
    ['could not load it', (one: Awaited<ReturnType<typeof opened>>) => one.known(UNREACHABLE)],
    ['closed before it was read', () => settle()],
  ])('says of such a change that it was not kept to the view that shows it, though one before that %s, and no more once that one is closed', async (_how, ends) => {
    const one = await opened(panel('one'), panel('two'))
    void one.dashboard.choose('one', false)
    one.close()
    await settle()
    await one.chose(UNREACHABLE)
    const seen = []
    for (const comes of [ends, () => one.read(ok(panel('one'), panel('two'))), () => one.read(ok(panel('one'), panel('two')))]) {
      const close = one.dashboard.open()
      // Of a view that is closed, its answer comes to nobody.
      while (one.asked() > 1) await one.read(UNREACHABLE)
      await comes(one)
      seen.push(one.state.phase === 'shown' && one.state.notKept)
      close()
      await settle()
    }
    expect(seen).toEqual([false, { of: 'panel', id: 'one', title: 'The one', failure: 'unreachable' }, null])
  })

  it('says to the next view that a change was not kept where that comes as the last one closes, which had said others', async () => {
    const one = await opened(panel('one'), panel('two'))
    void one.dashboard.choose('one', false)
    void one.dashboard.choose('two', false)
    await settle()
    await one.chose(refused('failed'))
    one.close()
    // In the tick before it is let go of.
    await one.chose(refused('newer_version', 409))
    const isLetGoOf = one.state.panels.length === 0
    one.dashboard.open()
    while (one.asked()) await one.read(ok(panel('one'), panel('two')))
    const said = one.state.notKept
    void one.dashboard.again()
    expect([isLetGoOf, said, one.state.panels.map(({ shown }) => shown)]).toEqual([true, { of: 'panel', id: 'two', title: 'The two', failure: 'newer_version' }, [true, false]])
  })
})

// Over many changes at once, by a server that answers late, refuses some, and
// is not reached for others, whose change it may have kept all the same. What
// is given is at every moment what was last confirmed with the changes that
// have no answer yet; and at rest it is what the server holds.
it('is, however slowly the server answers and whatever it refuses, what was confirmed with every unanswered change made on it, and at rest what the server holds; and whatever of it was not kept is said, and is there once it is asked for again', async () => {
  let seed = 7
  const next = (below: number) => (seed = (seed * 48271) % 2147483647) % below
  const NAMES = ['a', 'b', 'c', 'd', 'e', 'f']
  let kept: { id: string; shown: boolean; size: PanelSize }[] = NAMES.map((id) => ({ id, shown: true, size: 'small' }))
  const dashboardOf = (panels: typeof kept) => ok(...panels.map(({ id, shown, size }) => panel(id, { shown, size, blocks: [] })))
  const told: string[] = []
  let isWell = false
  const waiting: (() => void)[] = []
  const later = (give: () => Result<unknown>) => new Promise<Result<unknown>>((resolve) => waiting.push(() => resolve(give())))
  const change = (said: string, keep: () => void) => {
    told.push(said)
    return later(() => {
      const fate = isWell ? 2 : next(6)
      if (fate !== 0) keep()
      return fate === 0 ? refused('failed') : fate === 1 ? UNREACHABLE : dashboardOf(kept)
    })
  }
  const dashboard = createDashboard(
    () => later(() => dashboardOf(kept)),
    (id, sets) => change(`${id} ${Object.values(sets)[0]}`, () => (kept = kept.map((each) => (each.id === id ? { ...each, ...sets } : each)))),
    (order) => change(order.join(''), () => (kept = order.map((id) => kept.find((each) => each.id === id)!))),
    // No read of it fails, so none is tried again.
    () => () => {},
  )
  dashboard.open()
  waiting.shift()!()
  await settle()
  const now = () => dashboard.state.panels.map(({ id, shown, size }) => ({ id, shown, size }))
  const asked: string[] = []
  for (let time = 0; time < 400; time += 1) {
    const [before, id] = [now(), NAMES[next(NAMES.length)]!]
    const kind = next(4)
    if (kind < 2) {
      const { shown, size } = before.find((each) => each.id === id)!
      const others = PANEL_SIZES.filter((each) => each !== size)
      const sets: PanelChange = kind === 0 ? { shown: !shown } : { size: others[next(others.length)]! }
      if ('shown' in sets) void dashboard.choose(id, sets.shown)
      else void dashboard.resize(id, sets.size)
      asked.push(`${id} ${Object.values(sets)[0]}`)
      expect(now()).toEqual(before.map((each) => (each.id === id ? { ...each, ...sets } : each)))
    } else {
      const order = before.map((each) => each.id).filter((each) => each !== id)
      order.splice(next(NAMES.length), 0, id)
      void dashboard.arrange(order, id)
      asked.push(order.join(''))
      expect(ids(dashboard.state.panels)).toEqual(order)
    }
    while (next(2)) waiting.splice(next(waiting.length), 1)[0]?.()
    await settle()
  }
  // Once every request has its answer; and of how many panels it is not then as
  // was last asked for, whether they are shown or how large they are.
  const rest = async () => {
    await settle()
    while (waiting.length) {
      waiting.shift()!()
      await settle()
    }
    expect([now(), dashboard.state.saving]).toEqual([kept, false])
    const lastOf = (id: string, among: readonly unknown[]) => asked.findLast((each) => among.some((to) => each === `${id} ${to}`))
    return now().filter(({ id, shown, size }) => lastOf(id, [true, false]) !== `${id} ${shown}` || lastOf(id, PANEL_SIZES) !== `${id} ${size}`).length
  }
  const [lost, isSaid] = [await rest(), dashboard.state.notKept !== null]
  const once = [...told]
  isWell = true
  void dashboard.again()
  expect([lost > 0, isSaid, await rest(), dashboard.state.notKept]).toEqual([true, true, 0, null])
  // In the order asked, each once, but for an order that another took the
  // place of before it was sent.
  let at = -1
  expect(once.every((each) => (at = asked.indexOf(each, at + 1)) >= 0)).toBe(true)
  expect(asked.filter((each) => each.includes(' '))).toEqual(once.filter((each) => each.includes(' ')))
})
