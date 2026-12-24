// A panel at a glance (lib/glance.ts): what leads it, what stands beside
// that, its ground, whether it is quiet, its times, and the sentence a
// screen reader hears of it; each by what the panel holds and never by
// which panel it is, which is held over panels made up as the test runs
// (made-up-panels.ts), of tools the App has never heard of. That the code names none of the panels
// the server ships is dashboard-names.test.ts's to hold.

import { describe, expect, it } from 'vitest'
import { drawnBlocks, panelsOf } from '../../src/lib/dashboard'
import { glanceOf, type Glance } from '../../src/lib/glance'
import { MARKS } from '../../src/lib/panel-mark'
import { bannerFor } from '../../src/lib/store'
import { NOW, UNHEARD, failed, madeUp, rule, strangeWords, type Given } from './made-up-panels'

const at = (day: number, hour: number, minute = 0) => new Date(2027, 3, day, hour, minute).toISOString()

const panel = (given: Given) => panelsOf({ panels: [{ id: 'one', title: 'One', tool: null, state: null, shown: true, failure: null, blocks: [], ...given }] })![0]
// Read once before, unless the test says that it never was.
const glance = ({ at = NOW, ...given }: Given): Glance => glanceOf({ ...panel(given), at: at as Date | null }, NOW)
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
    expect(list('picture', ...FILES).lead).toMatchObject({ kind: 'item', by: 'picture', title: 'map.png', picture: `/api/outputs/trips%2Fmap.png?version=${encodeURIComponent(at(15, 8, 10))}` })
    expect(list('title', ...FILES).lead).toMatchObject({ kind: 'item', by: 'title', title: 'map.png' })
  })

  it('is a list’s title where its first item has none of the field named', () => {
    expect([list('time', { title: 'One' }), list('picture', ...FILES.slice(1)), list(null, ...FILES), list('weather', ...FILES)].map(({ lead }) => lead.kind === 'item' && lead.by)).toEqual(['title', 'title', 'title', 'title'])
  })

  it('is a meter’s share, a status with its second line, the first pair’s value over its name, or a line', () => {
    expect(glance({ blocks: [{ kind: 'meter', label: 'Week', share: 0.244, resets_at: at(18, 9) }] }).lead).toEqual({ kind: 'share', label: 'Week', value: 24, filled: 24, says: '24%', note: 'Resets', time: { day: 'Sunday', hour: '09:00' } })
    expect(glance({ blocks: [{ kind: 'meter', label: 'Context', share: 0.001 }] }).lead).toEqual({ kind: 'share', label: 'Context', value: 0, filled: 1, says: '<1%', note: null, time: null })
    expect(glance({ blocks: [status({ note: 'Next update', time: at(16, 4) }), { kind: 'pairs', pairs: [{ name: 'Last update', time: at(15, 4) }] }] }).lead).toEqual({ kind: 'status', tone: 'good', text: 'Updated', note: 'Next update', time: { day: 'Tomorrow', hour: '04:00' } })
    expect(glance({ blocks: [{ kind: 'pairs', pairs: [{ name: 'Tools', value: '7' }, { name: 'Servers', value: '2' }] }] }).lead).toEqual({ kind: 'pair', name: 'Tools', value: '7' })
    expect(glance({ blocks: [{ kind: 'pairs', pairs: [{ name: 'Last update', time: '2027-04-14' }] }] }).lead).toEqual({ kind: 'pair', name: 'Last update', value: { day: 'Yesterday', hour: null } })
    expect(glance({ blocks: [text('No files yet.')] }).lead).toEqual({ kind: 'line', text: 'No files yet.' })
  })

  it('is how many questions wait for the user, with none of them beside it', () => {
    const asked = ASKED.map((question, at) => ({ number: at + 7, asks: 'answer', question, suggestion: 'Tuesday', time: at ? undefined : NOW.toISOString() }))
    expect(glance({ blocks: [{ kind: 'questions', items: asked }] })).toMatchObject({ lead: { kind: 'line', text: '2 for you' }, after: [], ground: 'plain', quiet: false })
    expect(glance({ blocks: [{ kind: 'questions', items: asked.slice(1) }] }).lead).toEqual({ kind: 'line', text: '1 for you' })
    // The first block alone is counted, and one passed over is not.
    expect(glance({ blocks: [{ kind: 'questions', items: [...asked, { question: 'Of no number?' }] }, text('x')] }).lead).toEqual({ kind: 'line', text: '2 for you' })
  })

  it('is, of a panel that holds nothing, that there is nothing to show, or why it could not be filled', () => {
    expect(glance({})).toMatchObject({ lead: { kind: 'nothing', text: 'Nothing to show.' }, failure: null, sentence: 'Nothing to show.' })
    expect(['memory_unavailable', 'queue_unread', 'failed', 'constructor'].map((failure) => glance({ failure, at: null })).map(({ lead, failure, sentence }) => [lead, failure, sentence])).toEqual(
      ['The memory is unavailable.', 'The work queue cannot be read.', 'Could not load this panel.', 'Could not load this panel.'].map((words) => [{ kind: 'nothing', text: words }, words, words]),
    )
  })

  it('is, of a panel that could not be refreshed, what it showed before, with the failure beside it and at the end of its sentence', () => {
    expect(glance({ failure: 'failed', blocks: [text('A line')] })).toMatchObject({ lead: { kind: 'line', text: 'A line' }, failure: 'Could not refresh.', sentence: '\u2068A line\u2069. Could not refresh.' })
    expect(says({ failure: 'memory_unavailable', blocks: [status({ note: 'Next update', time: at(16, 4) })] })).toBe('Updated. Next update tomorrow at 04:00. The memory is unavailable.')
    expect(says({ failure: 'unreachable', blocks: [text('No files yet.')] })).toBe('No files yet. The server is not responding.')
    expect(says({ failure: 'failed', tool: 'connection:trains', state: 'needs sign-in' })).toBe('Needs sign-in. Could not refresh.')
    // Read before, and holding nothing then.
    expect(says({ failure: 'failed' })).toBe('Could not refresh.')
  })

  it('says of a conversation that cannot be read what the banner over it says, whatever the reason, before a panel of it was ever read and after', () => {
    for (const reason of ['key_missing', 'key_refused', 'key_or_file', 'other_version', 'in_use', 'no_access', 'other_program', 'disk_full', 'failed', 'toString', undefined]) {
      const banner = bannerFor({ silent: false, shut: reason ?? '', behind: false, memoryDown: false })
      expect(banner).toMatch(/^The conversation cannot be opened\./)
      expect(glance({ failure: 'conversation_unavailable', reason, at: null })).toMatchObject({ lead: { kind: 'nothing', text: banner }, failure: banner })
      expect(glance({ failure: 'conversation_unavailable', reason, blocks: [text('A line')] }).failure).toBe(banner)
    }
    // The reason of no other failure is one the App knows.
    expect(glance({ failure: 'memory_unavailable', reason: 'key_missing' }).failure).toBe('The memory is unavailable.')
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

  it('is, of a panel that could not be filled, wrong where it has nothing to show, read before or never, and else that of what it shows, which is never well', () => {
    const failed = (given: Given) => glance({ failure: 'failed', ...given }).ground
    expect([failed({}), failed({ at: null })]).toEqual(['wrong', 'wrong'])
    expect([status(), status({ tone: 'waiting' }), text('No files yet.'), { kind: 'list', items: CALENDAR }, { kind: 'meter', label: 'Week', share: 0.2 }, { kind: 'pairs', pairs: [{ name: 'Tools', value: '7' }] }].map((block) => failed({ blocks: [block] }))).toEqual(Array(6).fill('plain'))
    // What is itself wrong stays so, and what needs the user is said first.
    expect(failed({ blocks: [status({ tone: 'wrong' })] })).toBe('wrong')
    // A tool never read has a state to show.
    for (const at of [NOW, null]) expect(['needs sign-in', 'failed', 'pending', 'disabled', 'not seen', 'connected'].map((state) => failed({ tool: 'connection:trains', state, at }))).toEqual(['wanting', 'wrong', 'plain', 'plain', 'plain', 'plain'])
  })

  it('is quiet with no tool and a line of text alone', () => {
    const quiet = (given: Given) => glance(given).quiet
    expect(quiet({ blocks: [text('No files yet.')] })).toBe(true)
    expect([quiet({ blocks: [text('No files yet.'), text('x')] }), quiet({ blocks: [status()] }), quiet({}), quiet({ tool: 'a', state: 'connected', blocks: [text('7 tools')] })]).toEqual([false, false, false, false])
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
    ['questions', { blocks: [{ kind: 'questions', items: ASKED.map((question, at) => ({ number: at + 1, question, suggestion: 'Tuesday', why: 'Wednesday is taken.' })) }] }, '2 for you. Which night suits dinner with Nina?'],
    ['a question that is no question', { blocks: [{ kind: 'questions', items: [{ number: 1, question: 'Choose a night for dinner' }] }] }, '1 for you. Choose a night for dinner.'],
    ['questions that could not be read again', { failure: 'queue_unread', blocks: [{ kind: 'questions', items: [{ number: 1, question: ASKED[0] }] }] }, '1 for you. Which night suits dinner with Nina? The work queue cannot be read.'],
    ['a line', { blocks: [text('No usage reported yet.')] }, 'No usage reported yet.'],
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
    expect(glance({ blocks: [{ kind: 'questions', items: [{ number: 1, question: ASKED[0] }] }] }).sentence).toBe(`1 for you. ${own(ASKED[0])}`)
  })
})

describe('a panel of a tool the App has never heard of', () => {
  it('leads with what the rule says, whatever kind of block it holds, whatever leads it, however its tool stands, and with each field left out in turn', () => {
    expect(UNHEARD.length).toBeGreaterThan(1500)
    for (const each of UNHEARD) {
      const given = madeUp(each)
      const found = glance(given)
      const told = JSON.stringify(given)
      expect(found.lead, told).toMatchObject(rule(given))
      expect([found.title, found.mark], told).toEqual([given.title, MARKS.find((mark) => mark === given.mark) ?? 'tool'])
    }
  })

  it('is said in its own words and the joining words alone, and as whole sentences', () => {
    for (const each of UNHEARD) {
      const given = madeUp(each)
      const { lead, sentence: whole } = glance(given)
      // A failure is the end of the sentence, whatever comes before it.
      const failure = failed(given)
      expect(whole.endsWith(failure ?? ''), `${JSON.stringify(given)}: ${whole}`).toBe(true)
      const sentence = failure ? whole.slice(0, -failure.length).trimEnd() : whole
      const told = `${JSON.stringify(given)}: ${sentence}`
      expect(strangeWords(given, sentence), told).toEqual([])
      // A line of the panel's is said as it is.
      expect(sentence === '' || sentence.endsWith('.') || (lead.kind === 'line' && plain(sentence) === lead.text), told).toBe(true)
    }
  })
})
