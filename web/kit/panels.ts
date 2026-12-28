// Panels of the dashboard for the kit's pages of the tile and of the
// dashboard, made up, each as the server would answer it and shaped as the App shapes it
// (lib/dashboard.ts), then held as the dashboard holds one. It is Thursday
// 15 April 2027, at 08:16. Nothing here is anyone's.
import { PANEL_SIZES, panelsOf, type HeldPanel, type PanelSize } from '@/lib/dashboard'

export const NOW = new Date(2027, 3, 15, 8, 16)
export const AGENT = 'Lark'
const at = (day: number, hour: number, minute = 0) => new Date(2027, 3, day, hour, minute).toISOString()

type Given = Record<string, unknown>
export function held(given: Given, more: Partial<HeldPanel> = {}): HeldPanel {
  const [panel] = panelsOf({ panels: [{ id: 'one', title: 'A tool', shown: true, blocks: [], ...given }] })!
  return { ...panel, at: NOW, asked: NOW, unanswered: false, refreshing: false, saving: false, ...more }
}
const text = (line: string) => ({ kind: 'text', text: line })
const list = (...items: Given[]) => ({ kind: 'list', items })

// The picture the stub serves to the page's drive, by its path under
// outputs/; and, in its place, one that cannot be loaded.
const PICTURE = 'block-picture.svg'
const NONE = 'data:image/png;base64,AAAA'

const EVENTS = [
  { title: 'Call with Nina', time: at(15, 18, 30) },
  { title: 'Flight to Florence', note: 'London Gatwick', time: at(19, 7, 10) },
  { title: 'Uffizi, timed entry', time: at(20, 8, 15) },
]
const calendar = { title: 'Google Calendar', mark: 'calendar', lead: 'time', tool: 'account:calendar', state: 'connected' }
const mail = { title: 'Gmail', mark: 'mail', lead: 'who', tool: 'account:mail', state: 'connected' }
const LETTERS = list(
  { title: 'Casa Lucerna', note: 'Your arrival on Monday', detail: 'Asks what time you arrive, to have the keys ready.', time: at(15, 7, 52) },
  { title: 'Nina Moreau', note: 'Which night for dinner?', detail: 'Can book Tuesday or Wednesday, and needs to know today.', time: at(15, 7, 20) },
  { title: 'Elena Conti', note: 'Walking tour, Thursday 22 April', detail: 'Holds two places until Friday if you confirm.', time: at(14, 16, 5) },
)
const drive = { title: 'Google Drive', mark: 'tool', tool: 'account:drive' }

export const time = held({ ...calendar, blocks: [list(...EVENTS)] })
export const who = held({ ...mail, blocks: [LETTERS] })
export const picture = held({
  title: 'Recent files', mark: 'files', lead: 'picture',
  blocks: [list({ title: 'oltrarno-map.png', time: at(15, 8, 10), picture: PICTURE }, { title: 'florence-itinerary.md', time: at(14, 19, 48) }, { title: 'trip-budget.csv', time: at(12, 20, 15) })],
})
// Files, whosever tool they are of, each as the server tells one: those that
// open, by their kinds, one a picture that is too large to be shown small and one
// with a note and a detail besides; and those that do not, each for its own
// reason, one of them in a word that the App does not know. More than an opened
// panel has room for, and one of the longest name.
const made = (name: string, type: string, bytes: number, more: Given = {}) => ({ title: name, file: name, media_type: type, bytes, changed: '2027-04-15T07:10:00.123456789+00:00', time: at(15, 8, 10), ...more })
const refused = (name: string, word: string) => ({ title: name, file: name, refused: word, time: at(14, 19, 48) })
export const files = held({
  title: 'Sailing papers', mark: 'files', tool: 'connection:harbour', kind: 'connection', state: 'connected',
  blocks: [list(
    made(PICTURE, 'image/png', 214_016, { title: 'harbour-plan.png', picture: PICTURE }),
    made('ferry-times.md', 'text/markdown', 6_100, { note: 'Checked against the board on the quay', detail: 'Winter only' }),
    refused('hull-scan.blend', 'unsupported_type'),
    made('sail-costs.csv', 'text/csv', 2_048),
    refused('old-chart.md', 'gone'),
    made('coast-at-dawn.png', 'image/png', 6_291_456),
    refused('night-crossing.tif', 'too_large'),
    refused('crew-list.md', 'a_word_of_a_later_version'),
    made(`${'every-mooring-between-the-two-lighthouses-and-what-each-of-them-costs-'.repeat(2)}.txt`, 'text/plain', 900),
    made('mooring-fees.pdf', 'application/pdf', 1_363_149),
  )],
})
export const title = held({
  title: 'Reading list', mark: 'tool', lead: 'title',
  blocks: [list({ title: 'The Stones of Florence', note: 'Mary McCarthy', time: at(14, 21) }, { title: 'A Room with a View' }, { title: 'Brunelleschi’s Dome' })],
})
export const share = held({ title: 'Weekly usage', mark: 'usage', blocks: [{ kind: 'meter', label: 'Week', share: 0.24, resets_at: at(18, 9) }] })
export const shareAlone = held({ title: 'Context', mark: 'context', blocks: [{ kind: 'meter', label: 'This session', share: 0.09 }, { kind: 'pairs', pairs: [{ name: 'Used', value: '18,000 of 200,000 tokens' }] }] })
export const status = held({ title: 'Memory', mark: 'memory', blocks: [{ kind: 'status', tone: 'good', text: 'Up to date', note: 'Next update', time: at(16, 4) }, { kind: 'pairs', pairs: [{ name: 'Last update', time: at(15, 4, 2) }] }] })
export const pair = held({ title: 'Trip budget', mark: 'tool', blocks: [{ kind: 'pairs', pairs: [{ name: 'Left to spend', value: '£366' }, { name: 'Spent', value: '£234' }] }] })
const ASKED: Given[] = [
  { number: 4, asks: 'answer', question: 'Which night suits dinner with Nina?', suggestion: 'Tuesday at 20:00', why: 'Wednesday is the night before your early train.', time: at(14, 21, 5) },
  { number: 5, asks: 'review', question: 'Is this map ready to print?', suggestion: 'Yes, print it', why: 'All four stops are on it.', file: PICTURE, file_name: 'oltrarno-map.png', picture: PICTURE, changed: at(15, 8, 10), time: at(15, 8, 11) },
  { number: 6, asks: 'comment', question: 'What is missing from the packing list?', why: 'The suitcase closes tonight.', file: 'packing-list.md', file_name: 'packing-list.md', time: at(15, 8, 12) },
]
const MORE_ASKED = ['Which morning train to Siena?', 'May the hotel keep the suitcases after noon on Thursday?', 'Is the budget right for four days?', 'Two places or three on the walking tour?', 'Window or aisle?', 'Does the reading list need one more book?', 'Which adaptor should be packed?'].map((question, index) => ({ number: 7 + index, asks: 'answer', question, time: at(15, 8, 13) }))
const asking = (items: Given[], answered: number[] = []) => ({
  title: 'Work queue', mark: 'queue', count: items.length - answered.length || null,
  blocks: [{ kind: 'questions', items: items.map((item) => (answered.includes(item.number as number) ? { ...item, answered: true } : item)) }],
})
export const questions = held(asking(ASKED))
export const line = held({ title: 'Weather', mark: 'tool', tool: 'connection:weather', state: 'connected', blocks: [text('Rain from 15:00, clearing by the evening.'), text('Wind from the west.')] })

export const KINDS = { time, who, picture, title, share, status, pair, questions, line }

// Each of those whose first block leads a small tile, under a head as high as
// any is: a title longer than its one line, over how old the panel is.
const LEADS_SMALL = { time, who, picture, title, share, status, pair }
export const UNDER = Object.fromEntries(Object.entries(LEADS_SMALL).map(([kind, panel]) => [kind, { ...panel, title: 'A name so long that it has two lines, and then an end', failure: 'failed', at: new Date(2027, 3, 15, 7, 56) }]))

// What is not as it should be, or not there yet.
export const loading = held({ ...calendar, state: null, tool: null }, { at: null })
export const kept = held({ ...mail, failure: 'failed', blocks: [LETTERS] }, { at: new Date(2027, 3, 15, 7, 56) })
// A status that was good when it was read, and could not be read again.
export const keptWell = held({ title: 'Memory', mark: 'memory', failure: 'memory_unavailable', blocks: [{ kind: 'status', tone: 'good', text: 'Up to date', note: 'Next update', time: at(16, 4) }] })
export const again = { ...kept, refreshing: true }
// Those of which nothing could be loaded: with no tool; with one that was
// there to be asked; and with one that no one has asked yet.
export const never = held({ title: 'Memory', mark: 'memory', failure: 'memory_unavailable' }, { at: null })
export const neverConnected = held({ ...drive, state: 'connected', failure: 'failed' }, { at: null })
export const neverSeen = held({ ...drive, state: 'not seen', failure: 'failed' }, { at: null })
// Never read either, since its tool is not there to be asked, which its
// state says by itself.
export const neverPending = held({ title: 'Trains', mark: 'tool', tool: 'connection:trains', state: 'pending', failure: 'failed' }, { at: null })
// Never read, which a read that is answered fills.
export const unread = held({ title: 'Weekly usage', mark: 'usage', failure: 'unreachable' }, { at: null })
export const empty = held({ title: 'Recent files', mark: 'files', lead: 'picture', blocks: [text('No files yet.')] })
export const nothing = held({ title: 'Reading list', mark: 'tool' })
export const wanting = held({ title: 'Trains', mark: 'tool', tool: 'connection:trains', state: 'needs sign-in', blocks: [text('4 tools')] })
export const wrong = held({ title: 'Trains', mark: 'tool', tool: 'connection:trains', state: 'failed', blocks: [text('4 tools')] })
// The same, whose panels could not be filled for it; and one whose state is
// as old as the rest, since the server was not reached.
export const wantingKept = held({ title: 'Trains', mark: 'tool', tool: 'connection:trains', state: 'needs sign-in', failure: 'failed' })
export const wrongKept = held({ title: 'Trains', mark: 'tool', tool: 'connection:trains', state: 'failed', failure: 'failed' })
export const wantingSilent = held({ title: 'Trains', mark: 'tool', tool: 'connection:trains', state: 'needs sign-in', failure: 'unreachable' }, { unanswered: true })
export const connected = held({ ...drive, state: 'connected', blocks: [text('7 tools')] })
export const off = held({ ...drive, title: 'Example Board', state: 'disabled', blocks: [text('3 tools')] })
export const unlit = held({ title: 'Backups', mark: 'tool', blocks: [{ kind: 'status', tone: 'wrong', text: 'Disk full', note: 'Last copy', time: at(12, 3) }] })
export const lost = structuredClone(picture)
if (lost.blocks[0].kind === 'list') lost.blocks[0].items[0].picture = NONE

// One whose age has no room beside its title, and one that is being asked
// for again.
export const keptBelow = held({ ...calendar, failure: 'failed', blocks: [list(...EVENTS)] }, { at: new Date(2027, 3, 15, 7, 56) })
export const keptAgain = { ...keptBelow, refreshing: true }
// A reading the server gives with the time it is of, read again or not.
export const aged = held({ title: 'Weekly usage', mark: 'usage', as_of: at(15, 6, 10), blocks: [{ kind: 'meter', label: 'Week', share: 0.12, resets_at: at(18, 9) }] })
export const counted = held({ ...mail, count: 4, blocks: [LETTERS] })
// One line of the server's own, with something in it waiting all the same.
export const countedLine = held({ title: 'Bills', mark: 'tool', count: 2, blocks: [text('Two are due by Friday.')] })
// A tool with no more to say, whose panel could not be read again; one being
// read for the first time; and one of which nothing could be loaded, being
// asked for again.
export const connectedKept = held({ ...drive, state: 'connected', failure: 'failed', blocks: [text('7 tools')] }, { at: new Date(2027, 3, 15, 7, 56) })
export const connectedFirst = held({ ...drive, state: 'connected' }, { at: null })
export const connectedAgain = held({ ...drive, state: 'connected', failure: 'failed' }, { at: null, refreshing: true })
// More of those with no more to say than a line, that could not be read again:
// one of the server's own, which is then as old as its read, and that one being
// asked for again; and a tool, asked for again, and one of a longer name.
export const emptyKept = held({ title: 'Recent files', mark: 'files', lead: 'picture', failure: 'failed', blocks: [text('No files yet.')] }, { at: new Date(2027, 3, 15, 7, 56) })
export const emptyAgain = { ...emptyKept, refreshing: true }
export const connectedKeptAgain = { ...connectedKept, refreshing: true }
export const connectedNamed = { ...connectedKept, title: 'Google Calendar for work' }
export const LINES = { emptyKept, emptyAgain, connectedKeptAgain, connectedNamed }
const TASKS = [['Compare hotels in Siena', 'Reading a page on opening dates', 'Working', 'waiting'], ['Check the museum’s hours', 'Searching for the hours in April', 'Working', 'waiting'], ['Find a table for two', 'The restaurant’s page did not load', 'Failed', 'wrong'], ['Price the train tickets', 'Three fares found', 'Finished', 'good']]
const DONE = list(...TASKS.map(([title, note, detail, tone], index) => ({ title, note, detail, tone, time: at(15, 8, 12 - index) })))
export const working = held({ title: 'Subagents', mark: 'subagents', blocks: [{ kind: 'status', tone: 'waiting', text: '2 working', note: '1 failed, 1 finished' }, DONE] })

export const STATES = { loading, kept, keptWell, keptBelow, keptAgain, again, never, neverConnected, neverSeen, neverPending, empty, nothing, wanting, wrong, wantingKept, wrongKept, wantingSilent, connected, connectedKept, connectedFirst, connectedAgain, off, unlit, lost, aged, counted, countedLine, working }

// A tool of each kind, and one of none this App knows.
export const TOOLS = Object.fromEntries([['module', 'Almanac'], ['account', 'Google Drive'], ['connection', 'trains'], ['built-in', 'Web search'], ['own', 'Theophilus'], ['new', 'Later']].map(([kind, title]) => [kind, held({ title, mark: 'tool', tool: `${kind}:${title}`, kind, state: 'connected' })]))

// Those that say that they could not be read, each with a cause that has words:
// a short one, a longer one, and the longest there is; under the state of a
// tool; under a title of two lines; and of one that was read before, and held
// nothing then.
const SHUT = { failure: 'conversation_unavailable', reason: 'key_missing' }
export const CAUSES = {
  short: never,
  longer: held({ title: 'Context', mark: 'context', ...SHUT }, { at: null }),
  longest: held({ title: 'Context', mark: 'context', ...SHUT, reason: 'key_or_file' }, { at: null }),
  state: held({ ...drive, state: 'not seen', failure: 'unreachable' }, { at: null, unanswered: true }),
  named: held({ title: 'A name so long that it has two lines, and then an end that neither holds', mark: 'memory', failure: 'memory_unavailable' }, { at: null }),
  empty: held({ title: 'Work queue', mark: 'queue', failure: 'queue_unread' }, { at: new Date(2027, 3, 15, 7, 56) }),
}

// Those that ask for their first rows on a wide tile: the questions, none of
// them, one, three, ten of which two are answered, as they stand, and all of them answered;
// those of another tool, two at a time; a list, and one whose items each
// have a state; one whose source counts more than its list holds; and one
// that could not be read again.
const inRows = { size: 'wide', rows: 3 }
export const noneAsked = held({ ...asking([]), ...inRows, blocks: [text('Nothing waiting.')] })
export const oneOfThree = held({ ...asking(ASKED.slice(0, 1)), ...inRows })
export const threeAsked = held({ ...asking(ASKED), ...inRows })
export const tenAsked = held({ ...asking([...ASKED, ...MORE_ASKED], [8, 11]), ...inRows })
export const standing = held({ ...asking(ASKED, [6]), ...inRows })
export const allAnswered = held({ ...asking(ASKED, [4, 5, 6]), ...inRows })
export const club = held({ ...asking([{ number: 1, asks: 'answer', question: 'Which chapter is next?', suggestion: 'Chapter four' }, { number: 2, asks: 'review', question: 'Are these notes right to send?', file: 'notes-on-chapter-three.md', file_name: 'notes-on-chapter-three.md' }, { number: 3, question: 'Thursday or Friday?' }, { number: 4, question: 'Who brings the wine?' }]), title: 'Reading group', mark: 'tool', size: 'wide', rows: 2 })
export const agenda = held({ ...calendar, ...inRows, blocks: [list(...EVENTS, ...['Boboli Gardens', 'Walking tour', 'Flight home'].map((name, index) => ({ title: name, time: at(21 + index, 9) })))] })
export const errands = held({ title: 'Errands', mark: 'tool', ...inRows, blocks: [DONE] })
export const letters = held({ ...mail, ...inRows, lead: 'who', count: 34, blocks: [list(...LETTERS.items, ...Array.from({ length: 7 }, (_, index) => ({ title: `Letter ${index + 4}`, time: at(13, 9) })))] })
export const askedKept = held({ ...asking(ASKED.slice(0, 1)), ...inRows, failure: 'queue_unread' }, { at: new Date(2027, 3, 15, 7, 56) })

// Those that ask for one row alone and hold more: under a title that has two
// lines anywhere else, a question, one of a panel that could not be read
// again, and an item with a picture.
const NAME = 'A name so long that it has two lines, however wide its tile is, and then an end that neither holds'
export const oneAsked = held({ ...asking([...ASKED, ...MORE_ASKED]), ...inRows, title: NAME, rows: 1 })
export const oneKept = held({ ...asking([...ASKED, ...MORE_ASKED]), ...inRows, title: NAME, rows: 1, failure: 'queue_unread' }, { at: new Date(2027, 3, 15, 7, 56) })
export const oneFile = held({ title: NAME, mark: 'files', lead: 'picture', ...inRows, rows: 1, blocks: [list({ title: 'oltrarno-map.png', time: at(15, 8, 10), picture: PICTURE }, { title: 'florence-itinerary.md', time: at(14, 19, 48) })] })

export const ROWS = { oneOfThree, threeAsked, tenAsked, standing, allAnswered, club, agenda, errands, letters, askedKept, oneAsked, oneKept, oneFile }

// Days of a service that is installed with the server, each with the icon it
// gave: with nothing in it, with two things, six and twelve, some of them done,
// one under way and one that began yesterday; all done; with none that has an
// hour; and as its words are at their longest. Then those that could not be read:
// again, the same day and the next; and never, for each of its reasons, and for
// the longest that a service may give of its own.
const ICON = 'data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgZmlsbD0ibm9uZSIgc3Ryb2tlPSIjMDAwIiBzdHJva2Utd2lkdGg9IjEuNzUiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCI+PGNpcmNsZSBjeD0iMTIiIGN5PSI1IiByPSIyLjUiLz48cGF0aCBkPSJNMTIgNy41VjIxIi8+PHBhdGggZD0iTTUgMTJIM2E5IDkgMCAwIDAgMTggMGgtMiIvPjwvc3ZnPg=='
export const sailing = { title: 'Sailing', mark: 'tool', tool: 'module:almanac', kind: 'module', state: null, service: 'Almanac', icon: ICON, empty: ['No sailing today.', 'Tell Lark when the boat goes out.'], rows: 3 }
let number = 0
const thing = (name: string, begins?: Date | string, ends?: Date, done = false): Given => ({ number: (number += 1), title: name, ...(begins ? { time: typeof begins === 'string' ? begins : begins.toISOString() } : {}), ...(ends ? { until: ends.toISOString() } : {}), ...(done ? { done } : {}) })
const on = (hour: number, minute = 0, day = 15) => new Date(2027, 3, day, hour, minute)
const HOURS = [
  thing('Read the forecast', on(6, 30), on(6, 45), true), thing('High tide', on(8), on(8, 50)), thing('Dry the sails', on(10, 0, 14), on(18, 0, 16)), thing('Fill the water tank', on(9, 40)),
  thing('Meet the pilot at the outer quay', on(11), on(11, 30)), thing('Cast off', on(12, 15)), thing('Low tide', on(14, 20)), thing('Moor for the night', on(19), on(19, 45)),
]
const UNTIMED = [thing('Paint the hull'), thing('Order rope for the mainsail', undefined, undefined, true), thing('Pay the harbour fee', '2027-04-15'), thing('Return the borrowed chart')]
const day = (hours: Given[], untimed: Given[] = [], more: Given = {}): Given => ({ blocks: [{ kind: 'schedule', day: '2027-04-15', total: hours.length + untimed.length, groups: [...(hours.length ? [{ items: hours }] : []), ...(untimed.length ? [{ title: 'No time set', items: untimed }] : [])], ...more }] })
const isDone = (given: Given): Given => ({ ...given, done: true })
const DOWN = { failure: 'service_unavailable', reason: 'no_answer' }
const EARLIER = { at: new Date(2027, 3, 15, 7, 56) }
export const DAYS = {
  none: held(sailing),
  two: held({ ...sailing, ...day([HOURS[3]!], [UNTIMED[0]!]) }),
  six: held({ ...sailing, ...day(HOURS.slice(0, 4), UNTIMED.slice(0, 2)) }),
  twelve: held({ ...sailing, ...day(HOURS, UNTIMED) }),
  done: held({ ...sailing, ...day(HOURS.slice(0, 4).map(isDone), UNTIMED.slice(0, 3).map(isDone)) }),
  untimed: held({ ...sailing, ...day([], UNTIMED) }),
  kept: held({ ...sailing, ...day(HOURS, UNTIMED), ...DOWN }, EARLIER),
  past: held({ ...sailing, ...day([thing('Scrub the deck', on(17, 0, 14)), thing('Lock the cabin', on(20, 0, 14), undefined, true)], [], { day: '2027-04-14' }), ...DOWN, reason: 'key_refused' }, { at: new Date(2027, 3, 14, 22, 5) }),
}
export const UNANSWERED = Object.fromEntries((['no_answer', 'key_missing', 'key_refused', 'not_understood', 'store_unavailable'] as const).map((reason) => [reason, held({ ...sailing, ...DOWN, reason, ...(reason === 'store_unavailable' ? { why: 'The file that holds the tides is locked by another program. Close that program.' } : {}) }, { at: null })]))

// Ten events, and words as long as the server lets any be.
export const many = held({ ...calendar, blocks: [list(...EVENTS, ...Array.from({ length: 7 }, (_, index) => ({ title: index % 3 ? `Walk ${index + 1}` : `Museum number ${index + 1}, with its garden and its two courts`, time: at(21 + index, 9 + index) })))] })
const LONG = 'A line of as many words as the server lets one hold, far more than anyone would write to be read at a glance, though a stranger may, and then one of no break: '.padEnd(200, 'long')
export const long = held({ title: LONG, mark: 'tool', lead: 'title', failure: 'unreachable', blocks: [list({ title: LONG, note: LONG, detail: LONG, time: at(14, 21) }, { title: LONG })] })
export const longWho = held({ title: LONG, mark: 'mail', lead: 'who', blocks: [list({ title: LONG, note: LONG, detail: LONG, time: at(14, 21) })] })
export const longStatus = held({ title: LONG, mark: 'tool', blocks: [{ kind: 'status', tone: 'wrong', text: LONG, note: LONG, time: at(14, 21) }] })
export const longWanting = held({ title: LONG, mark: 'tool', tool: 'connection:trains', state: 'needs sign-in' })
export const longWell = held({ title: LONG, mark: 'memory', blocks: [{ kind: 'status', tone: 'good', text: LONG }] })
export const longPicture = held({ title: LONG, mark: 'files', lead: 'picture', failure: 'unreachable', blocks: [list({ title: LONG, time: at(14, 21), picture: PICTURE })] })
export const longLine = held({ title: LONG, mark: 'tool', blocks: [text(LONG)] })
export const longPair = held({ title: LONG, mark: 'tool', blocks: [{ kind: 'pairs', pairs: [{ name: LONG, value: LONG }] }] })
// A pair whose name alone is longer than its line is wide.
export const longName = held({ title: 'Backups', mark: 'tool', blocks: [{ kind: 'pairs', pairs: [{ name: 'Time since the last copy that was checked against what it was made from, file by file, on both of the disks', value: '3 days' }] }] })
// The App's own longest single words at the largest sizes.
export const wide = held({ title: 'Backups', mark: 'tool', blocks: [{ kind: 'pairs', pairs: [{ name: 'Last copy', time: at(21, 4) }] }] })
export const full = held({ title: 'Weekly usage', mark: 'usage', blocks: [{ kind: 'meter', label: 'Week', share: 1, resets_at: at(21, 9) }] })

// A day of them, more than the server gives, that could not be read again, with
// what its service says of that as long. It is none of LONGS, which a wall of
// these pages stands by their numbers.
export const longDay = held({ ...sailing, title: LONG, service: LONG, ...day([{ ...HOURS[1]!, title: LONG }, { ...HOURS[2]!, title: LONG }], [{ ...UNTIMED[1]!, title: LONG }, ...UNTIMED], { total: 60 }), ...DOWN, reason: 'store_unavailable', why: LONG }, EARLIER)

// Questions as long, and rows of them.
export const longAsked = held({ ...asking([{ number: 1, asks: 'review', question: LONG, suggestion: LONG, why: LONG }, { number: 2, question: LONG, file: 'a.md', file_name: LONG }]), title: LONG, ...inRows, failure: 'unreachable' })
// The same, of which one row alone is asked for, read and not read again.
export const longOne = { ...longAsked, rows: 1, failure: null }
export const longOneKept = { ...longAsked, rows: 1 }
export const longRows = held({ title: LONG, mark: 'tool', lead: 'title', ...inRows, count: 34, failure: 'unreachable', blocks: [list(...Array.from({ length: 5 }, (_, index) => ({ title: LONG, note: index % 2 ? LONG : undefined, detail: LONG, time: at(14, 21), picture: index ? undefined : PICTURE })))] })
export const longOneItem = { ...longRows, rows: 1 }
// One question, in all of a tile that asks for one, with nothing under it until
// it is quoted.
export const quoting = held({ ...asking([{ number: 1, asks: 'answer', question: LONG }]), title: LONG, ...inRows, rows: 1 })
export const longBrief = held({ title: LONG, mark: 'tool', tool: 'connection:trains', kind: 'connection', state: 'connected', blocks: [text(LONG)] })

export const LONGS = { many, long, longWho, longStatus, longWanting, longWell, longPicture, longLine, longPair, longName, longAsked, longOne, longOneKept, longRows, longOneItem, longBrief, wide, full }

// Boards of them, each panel with an ID of its own, by its number there. All
// that one holds is of one answer of the server's, so that none was missed
// where the others were not.
const sized = (size: PanelSize, panel: HeldPanel): HeldPanel => ({ ...panel, size, unanswered: false })
const board = (panels: readonly HeldPanel[]): HeldPanel[] => panels.map((panel, at) => ({ ...panel, id: String(at + 1), shown: true }))
// A dozen of every size, and then one in each state there is, forty in all: two
// near the end larger than the rest, so that a step or a size there can cost the
// wall a row.
export const FORTY = board([
  sized('wide', threeAsked), sized('tall', time), sized('small', aged),
  sized('small', status), sized('wide', who), sized('small', shareAlone), sized('tall', working), sized('wide', picture),
  sized('small', wanting), sized('small', TOOLS.account), sized('small', off), sized('wide', agenda),
  ...Object.values(STATES).map((panel) => sized(panel === aged ? 'wide' : panel === countedLine ? 'tall' : panel.size, panel)),
])
// Those whose words are the longest there are, and those that say that they
// could not be read and why, in every size; the last of them size by size, the
// wide ones at the end, over which the wall closes a hole by making one higher.
const LONG_ONES = [...Object.values(LONGS), ...Object.values(LINES), ...Object.values(CAUSES)]
export const LONGEST = board([
  ...LONG_ONES.slice(0, -5).flatMap((panel) => PANEL_SIZES.map((size) => sized(size, panel))),
  ...(['small', 'tall', 'wide'] as const).flatMap((size) => LONG_ONES.slice(-5).map((panel) => sized(size, panel))),
])
// What is not shown: tools of each kind, and one of none this App knows; and
// more of one kind than are listed at once.
const away = (kind: string, ...titles: string[]) => titles.map((title) => held({ id: `${kind}:${title}`, title, mark: 'tool', tool: `${kind}:${title}`, kind, state: 'connected', shown: false }))
export const AWAY = [...away('new', 'Later'), ...away('built-in', 'Web search', 'Bash', 'Read'), ...away('connection', 'trains', 'budget', 'a-tool-whose-name-is-longer-than-any-line-of-a-phone-is-wide'), ...away('account', 'Slack', 'Asana', 'Notion'), held({ id: 'backups', title: 'Backups', shown: false })]
export const MANY_AWAY = [...AWAY, ...away('account', 'Airtable', 'Box', 'Canva', 'Figma', 'HubSpot', 'Jira', 'Linear', 'Miro', 'Spotify', 'Todoist')]
