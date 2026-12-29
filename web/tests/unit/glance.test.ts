// A panel at a glance (lib/glance.ts): what leads it, what follows that, its
// rows, how many things in it wait, whether it could be read and how old it
// is, its ground, whether it is quiet, its times, and the sentence a screen reader hears of it,
// whole and without the panel's own words; a day in rows, by this device's clock, and
// what a panel of a service says while it holds nothing and where it could not be read; each by what the panel holds and never by
// which panel it is, which is held over panels made up as the test runs
// (made-up-panels.ts), of tools the App has never heard of. That the code names none of the panels
// the server ships is dashboard-names.test.ts's to hold.

import { describe, expect, it } from 'vitest'
import { drawnBlocks, panelsOf } from '../../src/lib/dashboard'
import { asOfWords, glanceOf, type Glance } from '../../src/lib/glance'
import { KINDS, MARKS } from '../../src/lib/panel-mark'
import { bannerFor } from '../../src/lib/store'
import { NOW, UNHEARD, cause, failed, madeUp, rowsOf, rule, strangeWords, tally, type Given } from './made-up-panels'

const at = (day: number, hour: number, minute = 0) => new Date(2027, 3, day, hour, minute).toISOString()

const panel = (given: Given) => panelsOf({ panels: [{ id: 'one', title: 'One', tool: null, state: null, shown: true, failure: null, blocks: [], ...given }] })![0]
// Read once before, unless the test says that it never was.
const glance = ({ at = NOW, now = NOW, unanswered = false, ...given }: Given): Glance => glanceOf({ ...panel(given), at: at as Date | null, asked: (at as Date | null) ?? NOW, unanswered: unanswered as boolean }, now as Date)
const list = (lead: string | null, ...items: Given[]) => glance({ lead, blocks: [{ kind: 'list', items }] })
const status = (more: Given = {}) => ({ kind: 'status', tone: 'good', text: 'Updated', ...more })
const text = (line: string) => ({ kind: 'text', text: line })
// A sentence as it reads, without the marks that isolate a panel's words.
const plain = (sentence: string) => sentence.replace(/[\u2068\u2069]/g, '')
const says = (given: Given) => plain(glance(given).sentence)

const CALENDAR = [{ title: 'Call with Nina', time: at(15, 18, 30) }, { title: 'Flight to Florence', time: at(19, 7, 10), note: 'London Gatwick' }, { title: 'Uffizi, timed entry', time: at(20, 8, 15) }]
const MAIL = [{ title: 'Casa Lucerna', note: 'Your arrival on Monday', detail: 'Asks what time you arrive.', time: at(15, 7, 52) }, { title: 'Nina Moreau', note: 'Which night for dinner?' }, { title: 'Elena Conti', note: 'Walking tour' }]
const ASKED = ['Which night suits dinner with Nina?', 'Is this map ready to print?']
const FILES = [{ title: 'map.png', time: at(15, 8, 10), picture: 'trips/map.png' }, ...['a.md', 'b.md', 'c.csv', 'd.md'].map((title) => ({ title, time: at(14, 19, 48) }))]

describe('what leads a panel at a glance', () => {
  it('is its tool’s state, in any state but connected, whatever the panel holds', () => {
    const states = [['needs sign-in', 'wanting', 'Needs sign-in'], ['failed', 'wrong', 'Failed'], ['pending', 'waiting', 'Still connecting'], ['disabled', 'waiting', 'Turned off'], ['not seen', 'waiting', 'Not checked yet']]
    for (const [state, tone, words] of states) for (const blocks of [[], [text('7 tools')], [{ kind: 'list', items: CALENDAR }]]) expect(glance({ tool: 'connection:trains', state, lead: 'time', blocks })).toMatchObject({ lead: { kind: 'status', tone, text: words, note: null, time: null }, after: [] })
  })

  it('is a connected tool’s state, by itself, where the panel holds nothing, and opened it shows that state', () => {
    const bare = { tool: 'account:drive', state: 'connected' }
    expect(glance(bare)).toMatchObject({ lead: { kind: 'status', tone: 'good', text: 'Connected', note: null, time: null }, ground: 'plain', quiet: false })
    expect(says(bare)).toBe('Connected.')
    expect(drawnBlocks(panel(bare))).toEqual([{ kind: 'status', tone: 'good', text: 'Connected', note: null, time: null }])
  })

  it('is a connected tool’s state over its line, where it holds a line of text and nothing else', () => {
    expect(glance({ tool: 'account:drive', state: 'connected', blocks: [text('7 tools')] }).lead).toEqual({ kind: 'status', tone: 'good', text: 'Connected', note: '7 tools', time: null })
    expect(glance({ tool: 'account:drive', state: 'connected', blocks: [text('7 tools'), text('Another line')] }).lead).toEqual({ kind: 'line', text: '7 tools' })
  })

  it('is the first item of a list by the field its panel names, with the rest of the item, and the items after it by their titles and times', () => {
    expect(list('time', ...CALENDAR)).toMatchObject({
      lead: { kind: 'item', by: 'time', title: 'Call with Nina', note: null, detail: null, time: { day: 'Today', hour: '18:30' }, picture: null },
      after: [{ title: 'Flight to Florence', time: { day: 'Monday', hour: '07:10' } }, { title: 'Uffizi, timed entry', time: { day: 'Tuesday', hour: '08:15' } }],
    })
    expect(list('who', ...MAIL)).toMatchObject({ lead: { kind: 'item', by: 'who', title: 'Casa Lucerna', note: 'Your arrival on Monday', detail: 'Asks what time you arrive.', time: { day: 'Today', hour: '07:52' } }, after: [{ title: 'Nina Moreau', time: null }, { title: 'Elena Conti', time: null }] })
    expect(list('picture', ...FILES).lead).toMatchObject({ kind: 'item', by: 'picture', title: 'map.png', picture: '/api/outputs/trips%2Fmap.png' })
    expect(list('title', ...FILES).lead).toMatchObject({ kind: 'item', by: 'title', title: 'map.png' })
  })

  it('is a list’s title where its first item has none of the field named', () => {
    expect([list('time', { title: 'One' }), list('picture', ...FILES.slice(1)), list(null, ...FILES), list('weather', ...FILES)].map(({ lead }) => lead.kind === 'item' && lead.by)).toEqual(['title', 'title', 'title', 'title'])
  })

  it('is a meter’s share, a status with its second line, the first pair’s value over its name, or a line', () => {
    expect(glance({ blocks: [{ kind: 'meter', label: 'Week', share: 0.244, resets_at: at(18, 9) }] }).lead).toEqual({ kind: 'share', label: 'Week', value: 24, filled: 24, says: '24%', note: 'Resets', time: 'Sunday at 09:00' })
    expect(glance({ blocks: [{ kind: 'meter', label: 'Context', share: 0.001 }] }).lead).toEqual({ kind: 'share', label: 'Context', value: 0, filled: 1, says: '<1%', note: null, time: null })
    expect(glance({ blocks: [status({ note: 'Next update', time: at(16, 4) }), { kind: 'pairs', pairs: [{ name: 'Last update', time: at(15, 4) }] }] }).lead).toEqual({ kind: 'status', tone: 'good', text: 'Updated', note: 'Next update', time: 'tomorrow at 04:00' })
    expect(glance({ blocks: [status({ time: at(16, 4) })] }).lead).toMatchObject({ note: null, time: 'Tomorrow at 04:00' })
    expect(glance({ blocks: [{ kind: 'pairs', pairs: [{ name: 'Tools', value: '7' }, { name: 'Servers', value: '2' }] }] }).lead).toEqual({ kind: 'pair', name: 'Tools', value: '7' })
    expect(glance({ blocks: [{ kind: 'pairs', pairs: [{ name: 'Last update', time: '2027-04-14' }] }] }).lead).toEqual({ kind: 'pair', name: 'Last update', value: { day: 'Yesterday', hour: null } })
    expect(glance({ blocks: [text('No files yet.')] }).lead).toEqual({ kind: 'line', text: 'No files yet.' })
  })

  it('is the first question that waits for the user, with those that wait after it, or, where none does, how many are answered', () => {
    const asked = (...answered: boolean[]) => ({ blocks: [{ kind: 'questions', items: answered.map((is, at) => ({ number: at + 7, asks: 'answer', question: `Question ${at + 7}?`, suggestion: 'Tuesday', time: NOW.toISOString(), answered: is })) }, { kind: 'list', items: CALENDAR }] })
    const item = (title: string) => ({ kind: 'item', by: 'title', title, note: null, detail: null, time: null, picture: null })
    expect(glance(asked(false, false, false))).toMatchObject({ lead: item('Question 7?'), after: [{ title: 'Question 8?', time: null }, { title: 'Question 9?', time: null }], ground: 'plain', quiet: false })
    expect(glance(asked(true, false, true, false))).toMatchObject({ lead: item('Question 8?'), after: [{ title: 'Question 10?' }] })
    expect(glance(asked(true, true))).toMatchObject({ lead: { kind: 'line', text: '2 answered' }, after: [], quiet: false })
  })

  it('is followed, where the first block is no list, by what the second holds: a list’s items, each by its detail or else its time, or pairs by their names', () => {
    const second = (block: Given) => glance({ blocks: [status(), block, { kind: 'list', items: MAIL }] }).after
    expect(second({ kind: 'list', items: [CALENDAR[1], { ...MAIL[0] }] })).toEqual([{ title: 'Flight to Florence', time: { day: 'Monday', hour: '07:10' }, name: null }, { title: 'Casa Lucerna', time: null, name: 'Asks what time you arrive.' }])
    expect(second({ kind: 'pairs', pairs: [{ name: 'Last update', time: at(15, 4, 2) }, { name: 'Tools', value: '7' }] })).toEqual([{ title: 'Today at 04:02', time: null, name: 'Last update' }, { title: '7', time: null, name: 'Tools' }])
    expect([second(text('A line')), second({ kind: 'meter', label: 'Week', share: 0.2 })]).toEqual([[], []])
    // A tool's state is all that is shown of its panel.
    expect(glance({ tool: 'connection:trains', state: 'needs sign-in', blocks: [status(), { kind: 'list', items: MAIL }] }).after).toEqual([])
  })

  it('is, of a panel that holds nothing, that there is nothing to show, or that it could not be loaded, in the same few words whatever the cause, which is under them where there are words for it, and heard in their place', () => {
    expect(glance({})).toMatchObject({ lead: { kind: 'nothing', text: 'Nothing to show.' }, cause: null, failure: null, sentence: 'Nothing to show.' })
    const found = (at: Date | null) => ['memory_unavailable', 'queue_unread', 'failed', 'constructor'].map((failure) => glance({ failure, at })).map(({ lead, cause, failure, sentence }) => [lead, cause, failure, sentence])
    for (const [at, says] of [[null, 'Could not load.'], [NOW, 'Could not refresh.']] as const) {
      expect(found(at)).toEqual(['The memory is unavailable.', 'The work queue cannot be read.', null, null].map((why) => [{ kind: 'nothing', text: says, invites: null }, why, why ?? says, why ?? says]))
    }
  })

  it('is, of a panel that could not be refreshed, what it showed before, with the failure beside it and at the end of its sentence', () => {
    expect(glance({ failure: 'failed', blocks: [text('A line')] })).toMatchObject({ lead: { kind: 'line', text: 'A line' }, failure: 'Could not refresh.', sentence: '\u2068A line\u2069. Could not refresh. As of just now.' })
    const since = { at: new Date(2027, 3, 15, 7, 56) }
    expect(says({ ...since, failure: 'memory_unavailable', blocks: [status({ note: 'Next update', time: at(16, 4) })] })).toBe('Updated. Next update tomorrow at 04:00. The memory is unavailable. As of 20 minutes ago.')
    expect(says({ ...since, failure: 'unreachable', blocks: [text('No files yet.')] })).toBe('No files yet. The server is not responding. As of 20 minutes ago.')
    // Read before, and holding nothing then.
    expect(says({ failure: 'failed' })).toBe('Could not refresh.')
  })

  it('says of a conversation that cannot be read what the banner over it says, whatever the reason, before a panel of it was ever read and after', () => {
    for (const reason of ['key_missing', 'key_refused', 'key_or_file', 'other_version', 'in_use', 'no_access', 'other_program', 'disk_full', 'failed', 'toString', undefined]) {
      const banner = bannerFor({ silent: false, shut: reason ?? '', behind: null, memoryDown: false })
      expect(banner).toMatch(/^The conversation cannot be opened\./)
      expect(glance({ failure: 'conversation_unavailable', reason, at: null })).toMatchObject({ lead: { kind: 'nothing', text: 'Could not load.' }, cause: banner, failure: banner, sentence: banner })
      // What it held stays, and nothing is said beside it but that it is old.
      expect(glance({ failure: 'conversation_unavailable', reason, blocks: [text('A line')] })).toMatchObject({ lead: { text: 'A line' }, cause: null, failure: banner })
    }
    // The reason of no other failure is one the App knows.
    expect(glance({ failure: 'memory_unavailable', reason: 'key_missing' }).failure).toBe('The memory is unavailable.')
  })
})

describe('whether a panel could be read', () => {
  const [READ, NEVER] = [new Date(2027, 3, 15, 7, 56), null]
  const stood = ({ failure, wasRead, old, age, sentence }: Glance) => ({ failure, wasRead, old, age, says: plain(sentence) })
  const drive = (state: string, given: Given = {}) => stood(glance({ tool: 'account:drive', state, failure: 'failed', at: READ, ...given }))

  it('is that it could not be read again, where it was before: what it held leads, with its age, and is of then', () => {
    const memory = { failure: 'memory_unavailable', at: READ, blocks: [status()] }
    expect(stood(glance(memory))).toEqual({ failure: 'The memory is unavailable.', wasRead: true, old: true, age: '20m ago', says: 'Updated. The memory is unavailable. As of 20 minutes ago.' })
    expect(stood(glance({ ...memory, failure: null }))).toEqual({ failure: null, wasRead: true, old: false, age: null, says: 'Updated.' })
  })

  it('is that nothing of it could be loaded, where it never was: that is what it says, by itself or under the state of a tool that was there to be asked', () => {
    expect(stood(glance({ failure: 'failed', at: NEVER }))).toEqual({ failure: 'Could not load.', wasRead: false, old: false, age: null, says: 'Could not load.' })
    for (const [state, words] of [['connected', 'Connected'], ['not seen', 'Not checked yet'], ['constructor', 'constructor']]) {
      expect(glance({ tool: 'account:drive', state, failure: 'failed', at: NEVER }).lead).toMatchObject({ kind: 'status', text: words, note: 'Could not load.' })
      expect(drive(state, { at: NEVER })).toEqual({ failure: 'Could not load.', wasRead: false, old: false, age: null, says: `${words}. Could not load.` })
    }
  })

  it('is no failure where none is known, read before or not', () => {
    for (const at of [NOW, NEVER]) expect(stood(glance({ tool: 'account:drive', state: 'connected', at }))).toEqual({ failure: null, wasRead: at !== null, old: false, age: null, says: 'Connected.' })
  })

  it('is none either where how its tool stands is why it was not filled, which the state says alone, whatever it held before', () => {
    const list = { kind: 'list', items: CALENDAR }
    for (const [state, words] of [['needs sign-in', 'Needs sign-in'], ['failed', 'Failed'], ['pending', 'Still connecting'], ['disabled', 'Turned off']]) {
      for (const given of [{ at: NEVER }, {}, { blocks: [text('7 tools')] }, { blocks: [list] }]) expect(drive(state, given)).toMatchObject({ failure: null, old: false, age: null, says: `${words}.` })
    }
  })

  it('is one all the same, under any state, where the whole dashboard could not be read: the state is then as old as the rest, and has under it that nothing could be loaded only where nothing else was ever read', () => {
    for (const [state, words] of [['needs sign-in', 'Needs sign-in'], ['pending', 'Still connecting'], ['connected', 'Connected'], ['not seen', 'Not checked yet']]) {
      const silent = { failure: 'unreachable', unanswered: true }
      expect(drive(state, silent)).toMatchObject({ failure: 'The server is not responding.', wasRead: true, old: true, age: null, says: `${words}. The server is not responding.` })
      expect(glance({ tool: 'account:drive', state, ...silent, at: READ }).cause).toBeNull()
      expect(glance({ tool: 'account:drive', state, ...silent, at: NEVER })).toMatchObject({ lead: { text: words, note: 'Could not load.' }, cause: 'The server is not responding.', failure: 'The server is not responding.', old: true })
    }
  })

  it('leaves a state that came with the failure of now, with no age of its own: that is the blocks’, which they keep under it', () => {
    const [line, list] = [text('7 tools'), { kind: 'list', items: CALENDAR }]
    expect(drive('connected', { blocks: [line] })).toEqual({ failure: 'Could not refresh.', wasRead: true, old: false, age: null, says: 'Connected. 7 tools. Could not refresh.' })
    for (const state of ['needs sign-in', 'not seen']) expect(glance({ tool: 'account:calendar', state, failure: 'failed', at: READ, blocks: [list] })).toMatchObject({ asOf: READ, age: null, old: false })
    expect(glance({ tool: 'account:calendar', state: 'needs sign-in', as_of: at(15, 6, 10), blocks: [list] })).toMatchObject({ asOf: new Date(at(15, 6, 10)), age: null, sentence: '\u2068Needs sign-in\u2069.' })
    // Where the blocks lead, it is theirs.
    expect(glance({ tool: 'account:calendar', state: 'connected', failure: 'failed', at: READ, lead: 'time', blocks: [list] })).toMatchObject({ asOf: READ, age: '20m ago' })
  })
})

describe('what a glance has of a panel’s rows, of what waits in it and of its age', () => {
  const LIST = { kind: 'list', items: CALENDAR }

  it('is how many rows its first block shows, where that has rows and leads: as many as are asked for, and no more than it has', () => {
    const rows = (given: Given) => glance({ rows: 3, ...given }).rows
    expect([rows({ blocks: [LIST] }), rows({ blocks: [{ kind: 'questions', items: [{ number: 1, question: ASKED[0] }] }] }), rows({ tool: 'account:calendar', state: 'connected', blocks: [LIST] }), rows({ blocks: [LIST], rows: 2 }), rows({ blocks: [LIST], rows: 9 })]).toEqual([3, 1, 3, 2, 3])
    expect([rows({ blocks: [LIST], rows: null }), rows({ blocks: [status(), LIST] }), rows({ blocks: [text('No files yet.')] }), rows({}), rows({ tool: 'account:calendar', state: 'needs sign-in', blocks: [LIST] })]).toEqual([null, null, null, null, null])
  })

  it('is the number its source gives, heard first, whatever the panel holds, and never a count of what it holds', () => {
    const asked = { blocks: [{ kind: 'questions', items: ASKED.map((question, at) => ({ number: at + 1, question })) }] }
    expect([glance(asked).count, says(asked)]).toEqual([null, `${ASKED[0]} 1 more.`])
    expect([glance({ ...asked, count: 34 }).count, says({ ...asked, count: 34 })]).toEqual([34, `34 for you. ${ASKED[0]} 33 more.`])
    expect(says({ count: 1, lead: 'who', blocks: [{ kind: 'list', items: MAIL }] })).toBe('1 for you. Casa Lucerna: Your arrival on Monday. 2 more.')
    expect(says({ count: 2, tool: 'account:mail', state: 'needs sign-in' })).toBe('2 for you. Needs sign-in.')
  })

  it('is how many more there are after the one that leads: of those it holds, or of those its source counts where they are more, and none after the last it holds', () => {
    const letters = (held: number, count: number | null) => glance({ count, blocks: [{ kind: 'list', items: Array.from({ length: held }, (_, at) => ({ title: `Letter ${at + 1}` })) }] })
    expect([[10, null], [10, 34], [10, 4], [2, 2], [1, 34], [1, null]].map(([held, count]) => letters(held!, count).more)).toEqual([9, 33, 9, 1, 0, 0])
    expect(says({ count: 34, blocks: [{ kind: 'list', items: MAIL }] })).toBe('34 for you. Casa Lucerna. 33 more.')
    const asked = (count: number) => glance({ count, blocks: [{ kind: 'questions', items: [true, false, false, false].map((answered, at) => ({ number: at + 1, question: 'Which?', answered })) }] }).more
    expect([asked(3), asked(20)]).toEqual([2, 19])
    expect(glance({ count: 34, blocks: [status()] }).more).toBe(0)
  })

  it('is the time its server gives, whether or not it could be read again, or else, once it could not, when it was read; and none of what holds nothing', () => {
    const week = { blocks: [{ kind: 'meter', label: 'Week', share: 0.12 }] }
    const [given, read] = [at(15, 6, 10), new Date(2027, 3, 15, 7, 56)]
    const asOf = (more: Given) => glance({ at: read, ...week, ...more }).asOf
    expect([asOf({}), asOf({ as_of: given }), asOf({ failure: 'failed' }), asOf({ as_of: given, failure: 'failed' })]).toEqual([null, new Date(given), read, new Date(given)])
    expect([asOf({ blocks: [], failure: 'failed' }), asOf({ blocks: [], failure: 'failed', at: null })]).toEqual([null, null])
    expect(says({ ...week, as_of: given })).toBe('Week: 12%. As of 2 hours ago.')
  })

  it('is said in full by the day and the hour, a day beside today by its name', () => {
    const said = (day: number, hour: number, minute = 0) => asOfWords(new Date(2027, 3, day, hour, minute), NOW)
    expect([said(15, 6, 10), said(14, 21, 5), said(11, 9), said(16, 4)]).toEqual(['As of today at 06:10', 'As of yesterday at 21:05', 'As of Sunday 11 April at 09:00', 'As of tomorrow at 04:00'])
    expect(asOfWords(new Date(2026, 11, 31, 23, 59), NOW)).toBe('As of Thursday 31 December 2026 at 23:59')
  })

  it('is heard by itself where the rows are, with why it is not newer, and is nothing where there is none of these', () => {
    const standing = (given: Given) => plain(glance({ rows: 3, blocks: [LIST], ...given }).standing)
    expect([standing({}), standing({ count: 3 })]).toEqual(['', '3 for you.'])
    expect(standing({ count: 3, failure: 'queue_unread', at: new Date(2027, 3, 15, 7, 56) })).toBe('3 for you. The work queue cannot be read. As of 20 minutes ago.')
    expect(standing({ blocks: [], failure: 'queue_unread', at: null })).toBe('The work queue cannot be read.')
  })
})

describe('a glance’s ground, and whether it is quiet', () => {
  const tool = (state: string, ...blocks: Given[]) => glance({ tool: 'connection:trains', state, blocks }).ground

  it('is well for the server’s own that is good, wanting for a sign-in, wrong for a status that is, a tool’s that failed among them, and plain for the rest', () => {
    expect([glance({ blocks: [status()] }).ground, glance({ blocks: [status({ tone: 'waiting' })] }).ground, glance({ blocks: [status({ tone: 'wrong' })] }).ground]).toEqual(['well', 'plain', 'wrong'])
    expect(['needs sign-in', 'failed', 'pending', 'disabled', 'not seen', 'connected'].map((state) => tool(state, text('7 tools')))).toEqual(['wanting', 'wrong', 'plain', 'plain', 'plain', 'plain'])
    // A connected tool's own good status is no news either.
    expect(tool('connected', status(), text('7 tools'))).toBe('plain')
    expect([glance({ blocks: [text('x')] }).ground, glance({}).ground]).toEqual(['plain', 'plain'])
  })

  it('is, of a panel that could not be filled, plain where it has nothing to show, read before or never, and else that of what it shows, which is never well', () => {
    const failed = (given: Given) => glance({ failure: 'failed', ...given }).ground
    expect([failed({}), failed({ at: null })]).toEqual(['plain', 'plain'])
    expect([status(), status({ tone: 'waiting' }), text('No files yet.'), { kind: 'list', items: CALENDAR }, { kind: 'meter', label: 'Week', share: 0.2 }, { kind: 'pairs', pairs: [{ name: 'Tools', value: '7' }] }].map((block) => failed({ blocks: [block] }))).toEqual(Array(6).fill('plain'))
    // What is itself wrong stays so, and what needs the user is said first.
    expect(failed({ blocks: [status({ tone: 'wrong' })] })).toBe('wrong')
    // A tool never read has a state to show.
    for (const at of [NOW, null]) expect(['needs sign-in', 'failed', 'pending', 'disabled', 'not seen', 'connected'].map((state) => failed({ tool: 'connection:trains', state, at }))).toEqual(['wanting', 'wrong', 'plain', 'plain', 'plain', 'plain'])
  })

  it('is quiet with no tool and a line of text alone', () => {
    const quiet = (given: Given) => glance(given).quiet
    expect(quiet({ blocks: [text('No files yet.')] })).toBe(true)
    expect([quiet({ blocks: [text('No files yet.'), text('x')] }), quiet({ blocks: [status()] }), quiet({}), quiet({ tool: 'a', state: 'connected', blocks: [text('7 tools')] }), quiet({ count: 2, blocks: [text('Two are due.')] })]).toEqual([false, false, false, false, false])
  })
})

describe('a glance’s sentence', () => {
  it.each([
    ['a time', { lead: 'time', blocks: [{ kind: 'list', items: CALENDAR }] }, 'Call with Nina, today at 18:30. Next: Flight to Florence, Monday at 07:10.'],
    ['a time, with nothing after it', { lead: 'time', blocks: [{ kind: 'list', items: CALENDAR.slice(1, 2) }] }, 'Flight to Florence, Monday at 07:10.'],
    ['a whole day, before one with no time', { lead: 'time', blocks: [{ kind: 'list', items: [{ title: 'Holiday', time: '2027-04-30' }, { title: 'Lunch' }] }] }, 'Holiday, 30 April. Lunch.'],
    ['a time, before an earlier one', { lead: 'time', blocks: [{ kind: 'list', items: CALENDAR.slice(0, 2).reverse() }] }, 'Flight to Florence, Monday at 07:10. Call with Nina, today at 18:30.'],
    ['a time, before the same one', { lead: 'time', blocks: [{ kind: 'list', items: [CALENDAR[0], { title: 'Dinner', time: at(15, 18, 30) }] }] }, 'Call with Nina, today at 18:30. Dinner, today at 18:30.'],
    ['a whole day, before an hour of it', { lead: 'time', blocks: [{ kind: 'list', items: [{ title: 'Holiday', time: '2027-04-15' }, CALENDAR[0]] }] }, 'Holiday, today. Next: Call with Nina, today at 18:30.'],
    ['whoever wrote', { lead: 'who', blocks: [{ kind: 'list', items: MAIL }] }, 'Casa Lucerna: Your arrival on Monday. 2 more.'],
    ['whoever wrote, about nothing', { lead: 'who', blocks: [{ kind: 'list', items: [{ title: 'Casa Lucerna' }] }] }, 'Casa Lucerna.'],
    ['a picture', { lead: 'picture', blocks: [{ kind: 'list', items: FILES }] }, 'map.png, today at 08:10. 4 more.'],
    ['a title, whose time a row alone shows', { lead: 'title', blocks: [{ kind: 'list', items: FILES.slice(0, 2) }] }, 'map.png. 1 more.'],
    // Its time is said as a picture's is: the panel names its lead, and the
    // item only lacks it.
    ['a title in a picture’s place', { lead: 'picture', blocks: [{ kind: 'list', items: [{ title: 'plan.md', time: at(15, 8, 10) }, ...FILES.slice(1)] }] }, 'plan.md, today at 08:10. 4 more.'],
    ['a title in a picture’s place, with no time', { lead: 'picture', blocks: [{ kind: 'list', items: [{ title: 'plan.md' }] }] }, 'plan.md.'],
    ['a title in a time’s place', { lead: 'time', blocks: [{ kind: 'list', items: [{ title: 'Lunch' }, ...CALENDAR.slice(0, 1)] }] }, 'Lunch. 1 more.'],
    ['a share', { blocks: [{ kind: 'meter', label: 'Week', share: 0.24, resets_at: at(18, 9) }] }, 'Week: 24%. Resets Sunday at 09:00.'],
    ['a share that never resets', { blocks: [{ kind: 'meter', label: 'Context', share: 0.09 }] }, 'Context: 9%.'],
    ['a status', { blocks: [status({ note: 'Next update', time: at(16, 4) })] }, 'Updated. Next update tomorrow at 04:00.'],
    ['a status with a note alone', { blocks: [status({ note: 'Open to see where' })] }, 'Updated. Open to see where.'],
    ['a status with a time alone', { blocks: [status({ time: at(16, 4) })] }, 'Updated. Tomorrow at 04:00.'],
    ['a tool’s state', { tool: 'connection:trains', state: 'needs sign-in', blocks: [text('7 tools')] }, 'Needs sign-in.'],
    ['a connected tool’s state', { tool: 'account:drive', state: 'connected', blocks: [text('7 tools')] }, 'Connected. 7 tools.'],
    ['a pair', { blocks: [{ kind: 'pairs', pairs: [{ name: 'Tools', value: '7' }] }] }, 'Tools: 7.'],
    ['a pair of a name and a time', { blocks: [{ kind: 'pairs', pairs: [{ name: 'Last update', time: at(14, 4) }] }] }, 'Last update: yesterday at 04:00.'],
    ['questions', { blocks: [{ kind: 'questions', items: ASKED.map((question, at) => ({ number: at + 1, question, suggestion: 'Tuesday', why: 'Wednesday is taken.' })) }] }, 'Which night suits dinner with Nina? 1 more.'],
    ['a question that is no question', { blocks: [{ kind: 'questions', items: [{ number: 1, question: 'Choose a night for dinner' }] }] }, 'Choose a night for dinner.'],
    ['questions, all of them answered', { blocks: [{ kind: 'questions', items: ASKED.map((question, at) => ({ number: at + 1, question, answered: true })) }] }, '2 answered.'],
    ['questions that could not be read again', { count: 1, failure: 'queue_unread', blocks: [{ kind: 'questions', items: [{ number: 1, question: ASKED[0] }] }] }, '1 for you. Which night suits dinner with Nina? The work queue cannot be read. As of just now.'],
    ['a line', { blocks: [text('No usage reported yet.')] }, 'No usage reported yet.'],
    ['a line of no stop', { blocks: [text('7 tools')] }, '7 tools.'],
  ])('of %s', (_, given, sentence) => {
    expect(says(given)).toBe(sentence)
  })

  it('gives words that end a sentence by themselves no stop, and begins another after them', () => {
    const DINNER = [{ title: 'Which night suits dinner with Nina?', time: at(15, 8) }, { title: 'Is this map ready?' }]
    expect(says({ blocks: [{ kind: 'list', items: DINNER }] })).toBe('Which night suits dinner with Nina? 1 more.')
    expect(says({ lead: 'time', blocks: [{ kind: 'list', items: DINNER }] })).toBe('Which night suits dinner with Nina? Today at 08:00. Is this map ready?')
    expect(says({ lead: 'who', blocks: [{ kind: 'list', items: [MAIL[1]] }] })).toBe('Nina Moreau: Which night for dinner?')
    expect(says({ blocks: [status({ text: 'Updated.' })] })).toBe('Updated.')
  })

  it('gives no stop to words that end in one of another script, or in one inside a quotation', () => {
    for (const words of ['明天出发。', '几点？', '太好了！', 'यह तैयार है।', 'هل هو جاهز؟', '“Is it ready?”', '「はい。」', 'More to come…']) expect(says({ blocks: [status({ text: words })] })).toBe(words)
    for (const words of ['map (1)', 'plan “B”', '明天']) expect(says({ blocks: [status({ text: words })] })).toBe(`${words}.`)
  })

  it('has each of the panel’s own strings isolated, so that a mark of direction in one turns nothing beside it', () => {
    const own = (words: string) => `\u2068${words}\u2069`
    expect(list('time', ...CALENDAR.slice(0, 2)).sentence).toBe(`${own('Call with Nina')}, today at 18:30. Next: ${own('Flight to Florence')}, Monday at 07:10.`)
    expect(list('who', ...MAIL).sentence).toBe(`${own('Casa Lucerna')}: ${own('Your arrival on Monday')}. 2 more.`)
    expect(glance({ blocks: [status({ note: 'Next update', time: at(16, 4) })] }).sentence).toBe(`${own('Updated')}. ${own('Next update')} tomorrow at 04:00.`)
    expect(glance({ blocks: [{ kind: 'pairs', pairs: [{ name: 'Tools', value: '7' }] }] }).sentence).toBe(`${own('Tools')}: ${own('7')}.`)
    expect(glance({ blocks: [{ kind: 'questions', items: [{ number: 1, question: ASKED[0] }] }] }).sentence).toBe(own(ASKED[0]))
  })
})

// Each goes over every panel there is to make, which a busy machine takes
// longer over than a test is given.
describe('a panel of a tool the App has never heard of', { timeout: 60_000 }, () => {
  it('leads with what the rule says, whatever kind of block it holds, whatever leads it, however its tool stands, and with each field left out in turn', () => {
    expect(UNHEARD.length).toBeGreaterThan(1500)
    for (const each of UNHEARD) {
      const given = madeUp(each)
      const found = glance(given)
      const told = JSON.stringify(given)
      expect(found.lead, told).toMatchObject(rule(given))
      expect([found.title, found.mark, found.kind], told).toEqual([given.title, MARKS.find((mark) => mark === given.mark) ?? 'tool', KINDS.find((kind) => kind === given.kind) ?? null])
      expect([found.rows, found.count], told).toEqual([rowsOf(given)?.most ?? null, given.count ?? null])
      expect([found.failure, found.cause, found.wasRead], told).toEqual([failed(given), cause(given), given.at !== null])
    }
  })

  it('is said in its own words and the joining words alone, and as whole sentences', () => {
    for (const each of UNHEARD) {
      const given = madeUp(each)
      const { count, age: isAged, sentence, standing } = glance(given)
      const told = `${JSON.stringify(given)}: ${sentence}`
      // How many wait is its beginning, and, after the panel's own words, why
      // it is not newer and then how old it is are its end.
      const failure = failed(given)
      const begins = count === null ? '' : `${count} for you.`
      const age = isAged ? sentence.slice(sentence.lastIndexOf('As of ')) : ''
      const ends = [failure, age].filter(Boolean).join(' ')
      expect([sentence.startsWith(begins), sentence.endsWith(ends), /^(?:As of [\w ]+\.)?$/.test(age)], told).toEqual([true, true, true])
      expect(standing, told).toBe([begins, tally(given), ends].filter(Boolean).join(' '))
      expect(strangeWords(given, sentence.replace(failed(given) ?? '\0', ' ')), told).toEqual([])
      expect(sentence.endsWith('.'), told).toBe(true)
    }
  })
})

// A day of a tool nobody has heard of, on Thursday 15 April.
const thing = (number: number, title: string, more: Given = {}): Given => ({ number, title, ...more })
const HIGH = thing(1, 'High tide', { time: at(15, 8), until: at(15, 8, 45) })
const LOW = thing(2, 'Low tide', { time: at(15, 9, 30) })
const SAILS = thing(3, 'Dry the sails', { time: at(14, 9), until: at(17, 12) })
const HULL = thing(4, 'Paint the hull')
const UNTIMED = 'No time set'
const day = (items: Given[], untimed: Given[] = [], more: Given = {}): Given => ({ blocks: [{ kind: 'schedule', day: '2027-04-15', total: items.length + untimed.length, groups: [...(items.length ? [{ items }] : []), ...(untimed.length ? [{ title: UNTIMED, items: untimed }] : [])], ...more }] })
const done = (item: Given): Given => ({ ...item, done: true })
const clock = (hour: number, minute = 0, on = 15) => ({ now: new Date(2027, 3, on, hour, minute) })

describe('a day in rows at a glance', () => {
  const led = (given: Given) => {
    const { lead, more, after } = glance(given)
    return [lead.kind === 'turn' ? [lead.when, lead.title, lead.note] : lead, more, after.map(({ title, name }) => [name, title])]
  }

  it('is led by what is under way, over until when, and what is left follows it, each by its hour, the day it began on or its group’s title', () => {
    expect(led({ ...day([HIGH, LOW, SAILS], [HULL], { total: 12 }) })).toEqual([['Now', 'High tide', 'Until 08:45'], 11, [['09:30', 'Low tide'], ['14 Apr', 'Dry the sails'], [UNTIMED, 'Paint the hull']]])
    expect(says(day([HIGH, LOW], [HULL], { total: 10 }))).toBe('High tide, now, until 08:45. 9 more.')
  })

  it('is led, from its end on, by what is next, by its hour, and by one with no end once that has begun, and never as if that were under way', () => {
    const given = day([HIGH, LOW], [HULL])
    expect([clock(8, 44), clock(8, 45), clock(9, 30), clock(23)].map((now) => led({ ...given, ...now })[0])).toEqual([['Now', 'High tide', 'Until 08:45'], ['09:30', 'Low tide', null], ['09:30', 'Low tide', null], ['09:30', 'Low tide', null]])
    // What is past and not done is left still.
    expect(says({ ...given, ...clock(9) })).toBe('Low tide, at 09:30. 2 more.')
  })

  it('is led, of those under way together, by the one that began last, and what is left follows it, the longer among it', () => {
    const KEY = thing(5, 'Collect the spare key', { time: at(15, 9, 30), until: at(15, 10) })
    const given = { ...day([SAILS, HIGH, KEY], [HULL]), ...clock(9, 40) }
    expect([led(given), says(given)]).toEqual([[['Now', 'Collect the spare key', 'Until 10:00'], 3, [['14 Apr', 'Dry the sails'], [UNTIMED, 'Paint the hull']]], 'Collect the spare key, now, until 10:00. 3 more.'])
    // It leads the same, by its hour, where the day could not be read again.
    expect(led({ ...given, failure: 'failed', at: new Date(2027, 3, 15, 9, 35) })[0]).toEqual(['09:30', 'Collect the spare key', null])
  })

  it('says of one that ends at midnight that it does by its hour, and not by the day that begins then', () => {
    const given = { ...day([thing(5, 'Night watch', { time: at(15, 22), until: at(16, 0) })]), ...clock(23) }
    expect([led(given)[0], says(given)]).toEqual([['Now', 'Night watch', 'Until 00:00'], 'Night watch, now, until 00:00.'])
  })

  it('has of a thing of several days that it is under way, until the day it ends on, or else the day it began on, whether it has an hour or a date alone', () => {
    expect([led(day([SAILS]))[0], says(day([SAILS, LOW]))]).toEqual([['Now', 'Dry the sails', 'Until 17 Apr'], 'Dry the sails, now, until 17 April. 1 more.'])
    const open = { ...SAILS, until: undefined }
    expect([led(day([open]))[0], says(day([open, LOW]))]).toEqual([['14 Apr', 'Dry the sails', null], 'Dry the sails, 14 April. 1 more.'])
    const dates = { ...SAILS, time: '2027-04-14', until: '2027-04-17' }
    expect([led(day([dates]))[0], says(day([dates]))]).toEqual([['14 Apr', 'Dry the sails', null], 'Dry the sails, 14 April.'])
    // On its first day a date alone is no more than that it has no hour.
    expect(led(day([], [{ ...dates, time: '2027-04-15' }]))[0]).toEqual([null, 'Dry the sails', UNTIMED])
  })

  it('is led by one with no hour by its title, over its group’s where that has one', () => {
    expect([led(day([], [HULL, thing(5, 'Order the rope')])), says(day([], [HULL]))]).toEqual([[[null, 'Paint the hull', UNTIMED], 1, [[UNTIMED, 'Order the rope']]], 'Paint the hull, No time set.'])
    expect([led(day([HULL]))[0], says(day([HULL]))]).toEqual([[null, 'Paint the hull', null], 'Paint the hull.'])
  })

  it('says that all of it is done where no more is left than is there, and else how many more there are', () => {
    expect([led(day([done(HIGH)], [done(HULL)])), says(day([done(HIGH)], [done(HULL)]))]).toEqual([[[null, 'All done', '2 items'], 0, []], 'All done, 2 items.'])
    expect([led(day([done(HIGH)], [done(HULL)], { total: 5 })), says(day([done(HIGH)], [done(HULL)], { total: 5 }))]).toEqual([[[null, '3 more items', '2 items done'], 0, []], '3 more items, 2 items done.'])
    expect(says(day([done(HIGH)]))).toBe('All done, 1 item.')
  })

  it('says of nothing that it is under way where it could not be read again, and leads by its hour, with its age', () => {
    const old = { failure: 'failed', at: new Date(2027, 3, 15, 7, 56) }
    expect([led({ ...day([HIGH, LOW]), ...old })[0], says({ ...day([HIGH, LOW]), ...old })]).toEqual([['08:00', 'High tide', null], 'High tide, at 08:00. 1 more. Could not refresh. As of 20 minutes ago.'])
    expect(led({ ...day([SAILS]), ...old })[0]).toEqual(['14 Apr', 'Dry the sails', null])
  })

  it('has the rows that its panel asks for however few it has, and none where it asks for none or its day could not be read again and has ended', () => {
    const rows = (given: Given) => glance({ rows: 3, ...given }).rows
    expect([rows(day([HIGH])), rows(day([HIGH, LOW, SAILS], [HULL])), rows({ ...day([HIGH]), rows: null }), rows({ ...day([HIGH]), failure: 'failed' }), rows({ ...day([HIGH]), failure: 'failed', ...clock(0, 0, 16) })]).toEqual([3, 3, null, 3, null])
    // Those of a list that comes first are the list's.
    expect(rows({ blocks: [{ kind: 'list', items: CALENDAR.slice(0, 2) }, ...(day([HIGH]).blocks as Given[])] })).toBe(2)
  })

  it('is heard, where its rows are, by how many are left and done, or that all are, and as it stands', () => {
    const standing = (given: Given) => plain(glance({ rows: 3, ...given }).standing)
    expect([standing(day([done(HIGH), LOW], [HULL])), standing(day([HIGH])), standing(day([done(HIGH)], [done(HULL)]))]).toEqual(['2 left, 1 done.', '1 left.', 'All done, 2 items.'])
    // Of those that are not here nobody knows that they are left, however many of
    // the others are done.
    const fifty = Array.from({ length: 50 }, (_, index) => thing(index + 1, `Thing ${index + 1}`))
    const beyond = (ended: number, total = 53) => standing(day(fifty.map((item, index) => (index < ended ? done(item) : item)), [], { total }))
    expect([beyond(0), beyond(1), beyond(49), beyond(50), beyond(50, 51)]).toEqual(['53 more items.', '52 more items, 1 item done.', '4 more items, 49 items done.', '3 more items, 50 items done.', '1 more item, 50 items done.'])
    expect(standing({ ...day([done(HIGH), LOW]), failure: 'failed', at: new Date(2027, 3, 15, 7, 56) })).toBe('1 left, 1 done. Could not refresh. As of 20 minutes ago.')
  })

  it('is, once its day has ended and it could not be read again, that it could not, and why, with its age and none of it; and stays as it was while that is only awaited, or where its day has yet to come', () => {
    const late = { ...day([HIGH, LOW]), at: new Date(2027, 3, 15, 22), service: 'Almanac', failure: 'service_unavailable', reason: 'no_answer', ...clock(8, 0, 16) }
    expect(glance(late)).toMatchObject({ lead: { kind: 'nothing', text: 'Could not refresh.' }, after: [], more: 0, cause: '\u2068Almanac\u2069 is not responding.', age: '10h ago' })
    expect(says(late)).toBe('Almanac is not responding. As of 10 hours ago.')
    expect(led({ ...late, failure: null, reason: null })[0]).toEqual(['09:30', 'Low tide', null])
    expect(led({ ...late, ...clock(23, 0, 14) })[0]).toEqual(['08:00', 'High tide', null])
  })

  it('has its things’ titles isolated, and its group’s, so that a mark of direction in one turns nothing beside it', () => {
    expect([glance(day([HIGH, LOW])).sentence, glance(day([], [HULL])).sentence]).toEqual(['\u2068High tide\u2069, now, until 08:45. 1 more.', '\u2068Paint the hull\u2069, \u2068No time set\u2069.'])
    expect(says(day([thing(1, 'Is it high tide?', { time: at(15, 9) })]))).toBe('Is it high tide? At 09:00.')
  })
})

describe('a panel of a service at a glance', () => {
  const EMPTY = ['No tides today.', 'Tell Lark where you sail.']
  const of = (reason: string | null, more: Given = {}) => glance({ service: 'Almanac', empty: EMPTY, failure: 'service_unavailable', reason, at: null, ...more })

  it('says while it holds nothing its own two lines, or the App’s where it has none, with its icon', () => {
    expect(glance({ empty: EMPTY, icon: 'data:image/svg+xml;base64,AAAA' })).toMatchObject({ lead: { kind: 'nothing', text: EMPTY[0], invites: EMPTY[1] }, icon: 'data:image/svg+xml;base64,AAAA', sentence: `\u2068${EMPTY[0]}\u2069 \u2068${EMPTY[1]}\u2069` })
    expect(glance({})).toMatchObject({ lead: { kind: 'nothing', text: 'Nothing to show.', invites: null }, icon: null, sentence: 'Nothing to show.' })
    expect(glance({ empty: ['No tides', 'Tell Lark'] }).sentence).toBe('\u2068No tides\u2069. \u2068Tell Lark\u2069.')
    expect(glance({ empty: EMPTY, ...day([HIGH]) }).lead.kind).toBe('turn')
  })

  it('says why it could not be read by each reason, with the service’s title in it, and what to do: at once where asking again gets the same', () => {
    const REINSTALL = 'If this continues, reinstall Theophilus. Your data is kept.'
    const said = (reason: string, more: Given = {}) => {
      const { lead, cause, failure, advice } = of(reason, more)
      return [lead.kind === 'nothing' && lead.text, plain(failure!), cause === failure, advice]
    }
    expect(['no_answer', 'key_missing', 'key_refused', 'not_understood'].map((reason) => said(reason))).toEqual([
      ['Could not load.', 'Almanac is not responding.', true, { says: REINSTALL, atOnce: false }],
      ['Could not load.', 'The key for Almanac is missing.', true, { says: REINSTALL, atOnce: true }],
      ['Could not load.', 'Almanac refused the key from Theophilus.', true, { says: REINSTALL, atOnce: true }],
      ['Could not load.', 'The response from Almanac could not be read.', true, { says: REINSTALL, atOnce: true }],
    ])
    // Of a store it is what the service itself says, or nothing.
    expect(said('store_unavailable', { why: 'Its file is locked.' })).toEqual(['Could not load.', 'Almanac cannot use its data.', true, { says: 'Its file is locked.', atOnce: true }])
    expect(said('store_unavailable')).toEqual(['Could not load.', 'Almanac cannot use its data.', true, null])
    expect(of('no_answer').failure).toBe('\u2068Almanac\u2069 is not responding.')
    // Read before, it says so, with what it held.
    expect(said('no_answer', { at: NOW })[0]).toBe('Could not refresh.')
    expect(plain(of('no_answer', { at: NOW, ...day([LOW]) }).sentence)).toBe('Low tide, at 09:30. Almanac is not responding. As of just now.')
  })

  it('says no more than that it could not be read of a reason it has no words for, of a fault that has none, and of one with no service, and of the App’s own that the server does not answer', () => {
    const said = ({ failure, advice, cause }: Glance) => [failure, advice, cause]
    for (const given of [of('of a later version'), of('constructor'), of(null), of('no_answer', { service: null }), of(null, { failure: 'failed' }), of('no_answer', { failure: 'failed' })]) expect(said(given)).toEqual(['Could not load.', null, null])
    expect(said(of(null, { failure: 'unreachable', unanswered: true }))).toEqual(['The server is not responding.', null, 'The server is not responding.'])
  })
})
