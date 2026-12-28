// The end-to-end test of the dashboard, v0.3.0: the built App, against each
// server of servers.mjs, the stub and then the real server, whose dashboard is
// the server's own, in headless Chrome, at a phone's size, 390 by 844 points at
// a scale of 3, by touch, and at a desktop's, 1280 by 800, each in light and in
// dark. Every name, every question and every file is made up for the purpose.
// Each journey runs against every server that can make it happen, and JOURNEYS
// says why where one cannot.
//
// 1. The way in by the button in the message box, and back by the circle and by
//    Escape, each with its focus, and the conversation, scrolled up, where it
//    stood; the rules of under-the-top.mjs over the view, whose light is the
//    ground of the top there; and nothing on it to press but the tiles, a
//    question, Retry and the way back.
// 2. The server's own panels, each by what it holds, with nothing yet and with
//    something, and a tool's; a press on every tile opens its own panel, and
//    closing it gives the focus back to that tile.
// 3. The message box's row on one line at the widths of phones, with the longest
//    name of a model, and the number on the button: none, three and past 99, on
//    the stub alone.
// 4. On the real server alone, which announces what changes: the number with
//    the dashboard closed, three that become two as the agent settles one and
//    three again as it asks another; what arrives in the conversation while the
//    dashboard is open leaves it where it stood; a server under a random name,
//    added on another device, on the page with no reload, opened, and taken out
//    of the list while it is open; and, with the dashboard closed and nothing
//    noticed, no read of it over three turns of the App's clock, 90 seconds.
// 5. On the stub alone: read for the first time, not loaded, refused, the server
//    not reached, two panels that could not be read, and nothing shown; with
//    Retry held until the answer, and heard. And a read refused while the page is
//    open, which is made again by itself: one alone, of which nothing is said and
//    by which no tile moves in any frame; and two, which are said until the next.
// 6. How old a reading is: the age on the context's tile and on the usage's, and
//    "As of" in each of them opened, on a second device alike, and after a
//    restart of the server; and none where the server gives no time.
// 7. An opened panel asked for again by a key; and a permission request over an
//    opened panel, answered there.
// 8. The time from the press on the button to the first number on the page, at
//    40 panels, on the real server: said, and not held.
// 9. The stub's dashboard held to the real server's, over the same
//    conversation, files, three of which do not open, queue, run and subagents, but
//    for the times that are no file's; and what each refuses of what a message
//    quotes, body by body.
// 10. The subagents, in each way they can stand together: none, one at work,
//    several at work beside some of each other kind, several of which one failed,
//    one that was stopped, all of them finished, and more than are listed. Each
//    is held on its tile and opened: what leads and what is under it, every
//    count of it drawn whole on the tile, every row with its step, its time, its
//    word and its mark, the words and the marks from pixels, and the sides at
//    320 and 390.
// 11. On the real server alone: a subagent that starts, takes three steps and
//    ends while a reply of the user's own is being written, followed on the
//    page with no reload and with that reply left as it stands; and how many
//    times the dashboard is read while three of them each take a step every
//    200 ms for ten seconds, with the conversation shown and with the panel
//    open: said, and held to eleven.
// 12. On the real server alone: one that ends 300 ms before the connection is
//    lost, so that its end is not read by then, and is shown to have ended once
//    the connection is back, three seconds later, though nothing changed since.
//    And the dashboard opened while the connection is lost, which says that the
//    server is not responding, and no longer once it is back, by one read of it.
// 13. A question answered: pressed on its tile and in its panel, quoted in the
//    message box with the caret in its answer; what is suggested taken, changed
//    and sent, and one answered in the user's own words; two in one message, and
//    then two with a third left empty, which stays; each message's text and
//    quotes as the server has them; and how the question stands once it is sent.
// 14. The box with what is quoted in it: the cross, over an answer of the user's
//    and over what was suggested; a second press on a question that is there; an
//    eleventh; a long question, cut and whole; a panel of a random name, whose
//    question has the number of another's; one asked while a reply is written;
//    and one, three and ten quoted at the widths of phones, over a keyboard and
//    without it, and in text twice as large, by themselves, and under a file and
//    over five lines of the user's own, with the caret in an answer and in those,
//    where the box with nothing quoted is seen to stand whole too; and an answer
//    of one line, four and eight, as it grows in the lowest windows.
// 15. The file of a quoted question, a picture and a text, opened from the box
//    and closed again; a PDF, in a new tab or by the share sheet, and one that
//    cannot be read to be shared; one that is gone; and a message that the
//    server refuses for a file it no longer has, whose quotes come back as
//    quotes.
// 16. A question that the agent rewrites while it stands in the box: what is
//    sent, and how the page then marks it.
// 17. On the real server alone, with a second page of the App open: a question
//    answered on one is answered on the other, and the number on its button
//    falls, with no reload, and in a panel that is open there the focus goes from
//    the question to the title; and it waits again on both once the message that
//    answered it has failed.
// 18. A double tap on the dashboard's button, on the circle, on that of the
//    reader, on the real server alone, and on a question: the view comes, and
//    nothing in it is pressed; and one on a question's cross, which takes out that
//    one alone, with one on Send 200 ms after a cross, which sends what is left.
// 19. An update of the memory that ends while the user writes under the first of
//    two questions, and once the user has pressed outside the box in the middle of
//    a sentence: the rest of what is written goes where the caret was.
// 20. A file of each kind, pressed in an opened panel: a picture in the viewer,
//    over the panel, closed by its control and by Escape; Markdown and text in the
//    reader, and back by the circle and by Escape; a PDF, to the share sheet or in
//    a new tab, and one that cannot be read to be shared; and one that does not
//    open, and one that the server cannot read, each with why and no link, with
//    one that is gone, on the stub alone. The words and the marks of a row from
//    pixels, at rest, pressed and with the keyboard's focus.
// 21. The way back from the reader to an opened panel: the page, the panel and
//    the row where they stood, from a long page and the panel's end, and the
//    conversation where it was left; a file that has gone meanwhile; and, on the
//    real server alone, a panel hidden on another device meanwhile, and the way
//    back from the viewer, where the picture's row has moved, has gone or opens no
//    more meanwhile.
// 22. A picture that is listed and asked about, wherever it is drawn and opened:
//    one address for all of them, and one new one once it is written again.
// 23. Files in a panel of a random name, on the stub alone, opened the same way.
// 24. Arranged by presses: Edit, the last tile made first in two presses, then
//    later and earlier, each size, one hidden and one shown, and Done; and the
//    same after a reload, on a second device, on the real server with no reload
//    there, and after a restart of it. And two quick taps on Edit, which leave the
//    page arranged.
// 25. The same by keys alone, on a desktop, with the focus told at each step.
// 26. Arranged by a drag: a finger that rests on a question as the page is read,
//    or a mouse in Edit, carries its tile over two others, and nothing is quoted;
//    and Escape, which puts a tile back, then ends arranging, then leaves.
// 27. At 40 panels, on the real server: the last made first in two presses, and by
//    a finger that carries it up the whole page; with the time from a press to the
//    server's answer, said and not held.
// 28. Changes on their way: an order asked for while another has no answer, and a
//    size and a hide behind both, drawn at once and then as the server has them.
// 29. An order, a size and a hide that are not kept: refused, and refused as of a
//    newer version, on the stub alone, and the server not reached. Each goes back,
//    says why and is made by Retry. On the stub alone too: one that the server kept
//    though its answer was lost, of which nothing is said; an order that names a
//    panel gone meanwhile, whose Retry keeps the rest; one that was said, and is
//    not at the next opening; and one lost while the dashboard was closed, which is
//    said once.
// 30. On the real server alone, a server taken out of the list on another device
//    while its tile is in the hand.
// 31. A permission request that opens while a tile is in the hand, and one while
//    the page is arranged, answered there.
// 32. The number on the button, as the panel that counts is hidden and shown again,
//    with what is said there of hiding one.
// 33. A server under a random name, shown, sized and moved, and its place kept.
//
// Each new state is measured by audit(): the contrast of every word against
// what is behind it, 4.5 to 1 at the least, every control 44 by 44 points at
// the least, and nothing past the window's side. Nothing may be written to the
// console or break the page's policy but what a step declares. The pictures of
// each state, named by what they show, the size and the theme, go to E2E_SHOTS,
// or to e2e/shots, the real server's to its folder `real` there.
//
// Chrome is the one on this machine (CHROME_PATH), started headless with a
// profile of its own in a temporary folder; it opens no window. The real server
// is started with PYTHON, as servers.mjs says. Run after `npm run build`:
//
//   node e2e/dashboard.mjs [journey ...]
//
// runs the journeys that are named, or all of them.

import { randomUUID } from 'node:crypto'
import { copyFile, mkdir, mkdtemp, readFile, rm, stat, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { launchChrome } from './chrome.mjs'
import { FREE, QUIET, TAKES, goBack, listen, measure, openRefusals, pressSend, quiet, refuse, tapTwice } from './drive.mjs'
import { handOf } from './kit/wall-look.mjs'
import { inksBack, inksOff, leastUnder } from './pixels.mjs'
import { NAMES, SERVERS, runJourneys, whereOf } from './servers.mjs'
import { SHOTS } from './shots.mjs'
import { atStart, furthestFromEven, groundDrawn, heldOver, tabBack, underTheTop } from './top-look.mjs'

const PHONE = { width: 390, height: 844, deviceScaleFactor: 3, isMobile: true, hasTouch: true }
const DESKTOP = { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false, hasTouch: false }
const MODES = [
  { size: 'phone', viewport: PHONE, theme: 'light' },
  { size: 'phone', viewport: PHONE, theme: 'dark' },
  { size: 'desktop', viewport: DESKTOP, theme: 'light' },
  { size: 'desktop', viewport: DESKTOP, theme: 'dark' },
]
const CONVERSATION = 'main[data-testid=conversation-view]'
const SAID = `${CONVERSATION} [data-testid=message-text]`
const DASHBOARD = 'main[data-testid=dashboard-view]'
const BUTTON = '#open-dashboard'
const BACK = '[data-testid=dashboard-back]'
const TITLE = '[data-testid=dashboard-title]'
const DIALOG = '[data-testid=panel-dialog]'
const tileOf = (id) => `${DASHBOARD} [data-panel="${id}"]`
// Past the kit's transitions, the longest of which is the theme's base.
const SETTLED = 350
// Three turns of the App's clock (lib/clock.ts).
const TURNS = 90000

// The App's words this drive reads, as lib/words.ts writes them, a title in its
// isolates taken out of them; and the server's own.
const WORDS = {
  open: (waiting) => `Dashboard, ${waiting} for you`,
  title: 'Dashboard',
  loading: 'Loading…',
  failed: 'Could not load the dashboard.',
  unreadable: 'Could not load the dashboard. The settings file cannot be read.',
  unreached: 'Could not load the dashboard. The server is not responding.',
  silent: 'The server is not responding.',
  notRefreshed: 'Could not refresh.',
  two: '2 panels could not be refreshed.',
  refreshing: 'Refreshing…',
  empty: 'No panels are shown.',
  gone: (title) => `${title} is no longer on the dashboard.`,
  refresh: (title) => `Refresh ${title}`,
  memoryDown: 'The memory is unavailable.',
  quoted: 'In your message',
  answered: `Answered · Waiting for ${NAMES.agent}`,
  suggests: (words) => `${NAMES.agent} suggests: ${words}`,
  tooMany: 'A message can quote at most 10 items.',
  hiding: `While a panel with questions for you is hidden, ${NAMES.agent} asks new ones in the conversation.`,
  notSaved: 'Could not save the change.',
  notArranged: 'The panels have changed. Try again.',
  newer: 'The dashboard was saved by a newer version of Theophilus, and this version cannot change it.',
}

const scratch = await mkdtemp(path.join(tmpdir(), 'theophilus-dashboard-e2e-'))
for (const { pictures } of SERVERS) await mkdir(path.join(SHOTS, pictures), { recursive: true })
const chrome = await launchChrome('theophilus-dashboard')

const results = []
function record(name, ok, detail) {
  results.push({ name, ok })
  console.log(`${ok ? 'pass' : 'FAIL'}: ${name}${detail && !ok ? ` (${detail})` : ''}`)
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

// Six files the agent made, the newest first, one more than a panel holds, each
// by its path under outputs/, how many hours ago it was made, and its bytes.
const HOUR = 3600000
const NOW = Date.now()
const DOT = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64')
await writeFile(path.join(scratch, 'words'), 'Made for the purpose.\n')
await writeFile(path.join(scratch, 'notes.md'), '# Notes\n')
await writeFile(path.join(scratch, 'pdf'), '%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 72 72]>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n')
await writeFile(path.join(scratch, 'picture'), DOT)
const FILES = [['oltrarno-map.png', 1, 'picture'], ['florence-itinerary.md', 2, 'words'], ['Florence/trip-budget.csv', 27, 'words'], ['packing-list.md', 28, 'words'], ['ideas.txt', 50, 'words'], ['old-ideas.txt', 60, 'words']]
const made = () => FILES.map(([where, hours, bytes]) => ({ path: where, at: path.join(scratch, bytes), changed: NOW - hours * HOUR }))

// The open session's messages, and one of the session before it, which the
// memory has taken in.
const said = () => ({
  messages: [{ id: 'm1', sender: 'user', text: 'Put the whole plan in one file, please.', time: new Date(NOW - 80 * 60000).toISOString() }],
  earlier: [{ session: 's0', id: 'e1', sender: 'user', text: 'We land on Monday.', time: new Date(NOW - 26 * HOUR).toISOString() }],
})

// What a run of the agent tells the server: a share of the week spent, read
// two hours ago, and the servers it had, one of the user's own among them.
const TRAINS = 'trains'
const secondsOf = (time) => new Date(time).toISOString().replace(/\.\d+Z$/, '+00:00')
const run = () => ({
  usage: { window: 604800, used: 0.24, resets_at: secondsOf(NOW + 72 * HOUR), read_at: new Date(NOW - 2 * HOUR).toISOString() },
  servers: [
    { name: 'theophilus', status: 'connected', source: 'dynamic', from: 'tool_server', tools: ['search_memory', 'present_file'] },
    { name: TRAINS, status: 'failed', source: 'dynamic', from: 'server_list', tools: [] },
    { name: 'claude.ai Example Mail', status: 'connected', source: 'claudeai', from: 'account', tools: ['search_threads', 'get_thread'] },
    { name: 'claude.ai Example Board', status: 'needs-auth', source: 'claudeai', from: 'account', tools: [] },
  ],
})

// What the agent asks: one of each kind.
const ASKED = [
  { kind: 'answer', question: 'Which night suits dinner?', recommendation: 'Tuesday at 20:00', why: 'Wednesday is the night before your early train.' },
  { kind: 'review', question: 'Is this map ready to print?', recommendation: 'Yes, print it', why: 'All four stops are on it.', file: 'oltrarno-map.png' },
  { kind: 'comment', question: 'What is missing from the packing list?', why: 'The suitcase closes tonight.', file: 'packing-list.md' },
]

// What the agent has others do: the first of these, each in one of the states
// given, in the order they started, a minute apart; those that are over ended in
// the reverse of that, a minute apart too.
const PARTS = [
  ['List the ferries that run on a Sunday', 'Reading the winter timetable'],
  ['Count the steps up to the lighthouse', 'Opening the third photograph'],
  ['Sort the receipts by month', 'Adding up what February came to'],
  ['Look up the tides for the whole week', 'Reading the harbour’s table'],
  ['Name the birds in the garden', 'Listening to the second recording'],
  ['Weigh the two suitcases', 'Writing down the first weight'],
  ['Match the keys to the doors', 'Trying the third key'],
  ['Find the oldest tree in the park', 'Reading the park’s own list'],
  ['Write out the recipe for the soup', 'Turning cups into grams'],
  ['Check the bicycle’s lights', 'Looking up the size of the bulb'],
  ['Put the letters in order', 'Reading the date of each'],
]
const MINUTE = 60000
const partsIn = (...states) => states.map((state, at) => {
  const [title, step] = PARTS[at % PARTS.length]
  return { title, step, state, started_at: new Date(NOW - (40 - at) * MINUTE).toISOString(), ended_at: state === 'working' ? null : new Date(NOW - (2 + at) * MINUTE).toISOString() }
})

const sent = (url, body) => fetch(`${url}/api/messages`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
const answered = async (url, id, text, quotes) => (await sent(url, { id, text, ...(quotes && { quotes }) })).text()

// Files of the next journey's own, among the five newest: one refused for its
// kind, one that the server cannot read, and one whose path no block takes, with a
// line break in its name; and what is asked about the first and the last.
await writeFile(path.join(scratch, 'archive'), Buffer.from('504b0304ff', 'hex'))
const SHUT = [
  { path: 'harbour-photos.zip', at: path.join(scratch, 'archive'), changed: NOW - 3 * HOUR },
  { path: 'locked-notes.md', at: path.join(scratch, 'words'), changed: NOW - 4 * HOUR, unreadable: true },
  { path: 'Harbour/tide\ntimes.md', at: path.join(scratch, 'words'), changed: NOW - 5 * HOUR },
]
const OF_SHUT = [{ kind: 'review', question: 'Are these the photos to print?', file: SHUT[0].path }, { kind: 'review', question: 'Are these the tides?', file: SHUT[2].path }]

// The stub's answers held to the real server's, with files that open and files
// that do not: just started; once a run has reported and a reply is there; as the
// queue's items are asked, answered and settled; with subagents in each of their
// states; once the window of the usage that a run reported has passed; as panels
// are shown and hidden; as the memory is lost and back; as panels are given a
// size and put in an order, by this device and by another, of all of them, of
// some alone and of none, a server among them that is taken out of the list and
// comes back; and as each of those is refused. A file's times are the drive's,
// the same on both; any other is of each server's own, and is taken out.
const ANSWERS = []
const TIME = /^\d{4}-\d\d-\d\dT[\d:.]+(?:Z|[+-]\d\d:\d\d)$/
const untimed = (panel) => JSON.parse(JSON.stringify(panel, (key, value) => (key !== 'changed' && typeof value === 'string' && TIME.test(value) ? 'a time' : value)))
async function alike(server) {
  const served = await server.begin({ ...said(), outputs: [...made(), ...SHUT], updates: true })
  const answers = {}
  const told = ({ panels, ...refused }) => panels?.map((panel) => (panel.id === 'files' ? panel : untimed(panel))) ?? refused
  const read = async () => told(await (await fetch(`${served.url}/api/dashboard`)).json())
  // A change as the App asks for one: what it was answered.
  const changed = async (route, body) => {
    const answer = await fetch(`${served.url}/api/dashboard${route}`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
    answers[`${route} ${JSON.stringify(body)} ${Object.keys(answers).length}`] = [answer.status, told(await answer.json())]
  }
  try {
    answers.started = await read()
    await served.connected(TRAINS)
    await served.ran(run())
    await served.presenting({ words: 'Noted.' })
    await answered(served.url, 'm2', 'Thank you.')
    // The numbers that the real server's stand-in gives with its first reply.
    if (server.scripted) served.stub.state.context = { tokens: 183000, window: 1000000 }
    answers.ran = await read()
    for (const change of [{ asked: [...ASKED, ...OF_SHUT] }, { answered: [2] }, { settled: [1] }, { answered: [3] }, { settled: [2, 3, 4, 5] }]) answers[JSON.stringify(change)] = [await served.queue(change), await read()]
    const untitled = partsIn('working').map((part) => ({ ...part, title: '', step: null }))
    for (const parts of [untitled, partsIn('working', 'working'), partsIn('done', 'working', 'stopped', 'failed', 'working'), partsIn('failed', 'done', 'stopped'), partsIn('stopped', 'stopped', 'done'), partsIn('done', 'done'), partsIn(...Array(9).fill('working'), 'done', 'failed'), partsIn(...Array(16).fill('stopped')), []]) {
      await served.subagents(parts)
      answers[`subagents: ${parts.map(({ state }) => state)}`] = await read()
    }
    await served.ran({ ...run(), usage: { ...run().usage, resets_at: secondsOf(NOW - HOUR) } })
    answers.passed = await read()
    await served.shows(`connection:${TRAINS}`, true)
    await served.shows('account:claude.ai Example Mail', true)
    await served.shows('usage', false)
    answers.shown = await read()
    await served.memoryLost(true)
    answers.lost = await read()
    await served.memoryLost(false)
    answers.back = await read()
    const trains = `/${encodeURIComponent(`connection:${TRAINS}`)}`
    for (const size of ['small', 'wide', 'tall']) for (const route of ['/usage', '/files', trains]) await changed(route, { size })
    await changed('/usage', { shown: true })
    const ids = answers.back.map(({ id }) => id)
    await changed('', { order: ids.toReversed() })
    await changed('', { order: ['files', `connection:${TRAINS}`, 'usage'] })
    await served.resizes('files', 'small')
    await served.arranges(['usage', `connection:${TRAINS}`, 'files', 'queue'])
    answers.elsewhere = await read()
    for (const body of [null, true, [], {}, { shown: 1 }, { size: 'Wide' }, { size: null }, { shown: true, size: 'wide' }, { on: true }]) await changed('/usage', body)
    for (const route of ['/Usage', '/', '/%FF', '/usage%00']) for (const body of [{ shown: true }, { size: 'wide' }]) await changed(route, body)
    for (const body of [null, {}, { order: 'usage' }, { order: ['usage', 1] }, { order: ['usage', 'files', 'usage'] }, { order: ['usage'], size: 'wide' }, { order: ['usage', 'Usage'] }]) await changed('', body)
    answers.refused = await read()
    await served.disconnected(TRAINS)
    answers.gone = await read()
    // It has its place again after the one it followed, and its size.
    await changed('', { order: ['files', 'memory', 'usage'] })
    await served.connected(TRAINS)
    answers.again = await read()
    await changed('', { order: [] })
    // An order of none, put while it has gone, keeps it no place to come back to.
    await changed('', { order: [`connection:${TRAINS}`, 'files'] })
    await served.disconnected(TRAINS)
    await changed('', { order: [] })
    await served.connected(TRAINS)
    answers.anew = await read()
    await served.disconnected(TRAINS)
    // The next after the five, in a folder, is listed in its place.
    await served.outputGone('florence-itinerary.md')
    answers.fewer = await read()
  } finally {
    await served.end()
  }
  ANSWERS.push(JSON.stringify(answers, null, 1).split('\n'))
  if (ANSWERS.length < 2) return
  const [stub, real] = ANSWERS
  const at = real.findIndex((line, index) => line !== stub[index])
  const isEachListed = ['"refused": "unsupported_type"', '"refused": "not_read"', '"title": "tide times.md"'].every((words) => real.some((line) => line.includes(words)))
  record('the stub\'s dashboard is the real server\'s, but for the times that are no file\'s, with a file listed that is refused for its kind, one that cannot be read and one whose path no block takes: just started, after a run and a reply, as items of the queue are asked, answered and settled, with subagents in each of their states and more than a list holds, once the usage\'s window has passed, as panels are shown and hidden, with the memory lost and back, as panels are given a size and put in an order, here and on another device, and each of those is refused, and once a server is taken out of the user\'s list and a file is gone', at < 0 && real.length === stub.length && real.length > 1000 && isEachListed, `from line ${at}: ${stub.slice(at - 6, at + 6).join('')} | ${real.slice(at - 6, at + 6).join('')}`)
}

// A conversation longer than any screen, whose last reply the user has had.
const long = () => ({
  messages: Array.from({ length: 40 }, (_, at) => ({ id: `l${at}`, sender: at % 2 ? 'agent' : 'user', text: `Line ${at + 1} of the plan, with enough said in it to take two lines of a phone's screen.`, time: new Date(NOW - (200 - at) * 60000).toISOString() })),
})
// What a journey's dashboard holds with something in every panel: a run, a reply
// that gives the context's numbers, three questions, and three subagents, of
// which two are at work.
const FILLED = { ...said(), outputs: made(), updates: true }
async function filled(served, server) {
  await served.connected(TRAINS)
  await served.ran(run())
  await served.presenting({ words: 'Noted.' })
  await answered(served.url, 'm2', 'Thank you.')
  if (server.scripted) served.stub.state.context = { tokens: 183000, window: 1000000 }
  await served.queue({ asked: ASKED })
  await served.subagents(partsIn('working', 'working', 'failed'))
  await served.shows(`connection:${TRAINS}`, true)
}

const PATH = '/api/dashboard'
// Every read of the dashboard and every change of it out of the App's reach, until
// the function that it gives is called: a server that does not answer.
async function outOfReach(page) {
  const refusals = openRefusals(page, 'net::ERR_FAILED', PATH)
  const drop = (request) => (new URL(request.url()).pathname.startsWith(PATH) ? request.abort() : request.continue())
  await page.setRequestInterception(true)
  page.on('request', drop)
  return async () => {
    page.off('request', drop)
    await page.setRequestInterception(false)
    refusals.close()
  }
}

// What the page shows in each frame from now on, until the function that it gives
// is called: each tile by where it stands, whether it is marked as one that could
// not be read and what is heard of it, and what a notice says. That gives how many
// frames there were, and each thing that was shown, in turn.
async function framesOf(page) {
  await page.evaluate((dashboard) => {
    const shown = []
    let frames = 0
    let next = 0
    const look = () => {
      const tiles = [...document.querySelectorAll(`${dashboard} [data-testid=dashboard-tile]`)].map((tile) => {
        const { x, y, width, height } = tile.getBoundingClientRect()
        return [tile.dataset.panel, x, y, width, height, tile.querySelector('[data-testid=tile-failed]') !== null, tile.querySelector('[data-testid=tile-status]').textContent]
      })
      const now = JSON.stringify([tiles, document.querySelector(`${dashboard} [data-testid=dashboard-notice]`)?.textContent ?? null])
      if (now !== shown.at(-1)) shown.push(now)
      frames += 1
      next = requestAnimationFrame(look)
    }
    look()
    window.__framesEnd = () => (cancelAnimationFrame(next), { frames, shown })
  }, DASHBOARD)
  return () => page.evaluate(() => window.__framesEnd())
}

// The real server stopped and begun again under the App's `pages`, each of which
// asks for the permission requests by its clock, every three seconds. One that
// asks as the server stops has its connection reset, and one that asks before it
// is there again is refused, or is never connected: which of these, and whether
// any, is a matter of timing. Each is expected at that one address, until the page
// has an answer from the server that was begun.
const POLLED = '/api/permissions'
const CUT = ['net::ERR_CONNECTION_RESET', 'net::ERR_CONNECTION_REFUSED', 'net::ERR_SOCKET_NOT_CONNECTED']
async function restarted(served, ...pages) {
  const spans = pages.flatMap((page) => CUT.map((what) => openRefusals(page, what, POLLED, { mayBeNone: true })))
  await served.restart()
  for (const page of pages) await page.evaluate((polled) => fetch(polled).then((answer) => answer.text()), POLLED)
  for (const span of spans) span.close()
}

// The App over a server begun as `begun` says, once `before` has been done to
// it; and what each journey does in it. Where anything after the server's
// beginning throws, the server is ended.
async function open(server, mode, begun = {}, before = async () => {}) {
  const served = await server.begin(begun)
  try {
    await before(served, server)
    const context = await chrome.browser.createBrowserContext()
    const app = await openedIn(context, served, server, mode)
    return { ...app, served, end: async () => (await context.close(), await served.end()) }
  } catch (error) {
    await served.end().catch(() => {})
    throw error
  }
}

async function openedIn(context, served, server, { size, viewport, theme }) {
  const page = await context.newPage()
  const where = whereOf(server, { size, theme })
  await listen(page, { label: where })
  await measure(page)
  await page.emulate({ viewport, userAgent: await chrome.browser.userAgent() })
  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
  await page.emulateTimezone('Europe/London')
  // Every scroll position that the page's scripts set is counted, for tabBack().
  await page.evaluateOnNewDocument(() => {
    window.__scrolled = 0
    const native = Object.getOwnPropertyDescriptor(Element.prototype, 'scrollTop')
    Object.defineProperty(Element.prototype, 'scrollTop', { configurable: true, get() { return native.get.call(this) }, set(value) { window.__scrolled += 1; native.set.call(this, value) } })
  })
  let reads = 0
  page.on('request', (request) => (reads += request.method() === 'GET' && new URL(request.url()).pathname === '/api/dashboard' ? 1 : 0))
  await page.goto(served.url, { waitUntil: 'load' })
  await page.waitForSelector(BUTTON, { visible: true })
  await sleep(SETTLED)

  // A press as the mode presses: a tap, or a click and the pointer away; on what
  // the selector finds, brought into the middle of the view where it is out of it.
  const press = async (what) => {
    const element = typeof what === 'string' ? await page.waitForSelector(what) : what
    await element.evaluate((each) => {
      const box = each.getBoundingClientRect()
      if (!each.closest('[data-testid=top], [data-testid=foot]') && (box.top < window.e2e.topEdge() || box.bottom > window.e2e.footEdge())) each.scrollIntoView({ block: 'center' })
    })
    const box = await element.boundingBox()
    const at = [box.x + box.width / 2, box.y + box.height / 2]
    if (viewport.hasTouch) return page.touchscreen.tap(...at)
    await page.mouse.click(...at)
    await page.mouse.move(0, 0)
  }
  const says = (selector) => page.$eval(selector, (element) => element.textContent.replace(/[\u2068\u2069]/g, '').replace(/\s+/g, ' ').trim()).catch(() => null)
  const holds = async (what, found, meant) => record(`${where}: ${what}`, JSON.stringify(found) === JSON.stringify(meant), `${JSON.stringify(found)}, where ${JSON.stringify(meant)} is meant`)
  // Waits until `read` gives what is meant, for 5 seconds, and holds it.
  const comes = async (what, read, meant, within = 5000) => {
    let found
    for (const until = Date.now() + within; Date.now() < until; await sleep(40)) if (JSON.stringify((found = await read())) === JSON.stringify(meant)) break
    return holds(what, found, meant)
  }
  const focused = () => page.evaluate(() => { const { id, dataset } = document.activeElement; const panel = document.activeElement.closest('[data-panel]')?.dataset.panel; return panel ?? (id || dataset.testid || document.activeElement.localName) })
  const app = {
    page, where, press, says, holds, comes, focused,
    reads: () => reads,
    button: () => page.$eval(BUTTON, (button) => [button.getAttribute('aria-label'), button.querySelector('[data-slot=count-badge]')?.textContent.trim() ?? null]),
    // The state measured, and its picture. What is inert, as all that a tile holds
    // while the page is arranged, takes no press, and is no control.
    looks: async (what) => {
      await sleep(SETTLED)
      const problems = await page.evaluate(() => {
        const inert = [...document.querySelectorAll('[inert]')].flatMap((each) => window.e2e.controls(each).problems)
        return window.e2e.audit().problems.filter((problem) => !inert.includes(problem))
      })
      record(`${where}: ${what}: every word at 4.5 to 1, every control 44 by 44, nothing past the side`, problems.length === 0, problems.join(' | '))
      await page.screenshot({ path: path.join(SHOTS, server.pictures, `dashboard, ${what}, ${size}, ${theme}.png`) })
    },
    // Either view, once it takes a press.
    dashboard: async () => {
      await press(BUTTON)
      await page.waitForSelector(DASHBOARD)
      await page.waitForFunction((title) => document.activeElement === document.querySelector(title), {}, TITLE)
      await sleep(TAKES)
    },
    back: async () => {
      await press(BACK)
      await page.waitForFunction((button) => document.activeElement?.matches(button), {}, BUTTON)
      await sleep(TAKES)
    },
    // From the conversation to a question of a panel, pressed on its tile, or,
    // `opened`, in that panel, and back with it in the box.
    quote: async (id, words, opened = false) => {
      await app.dashboard()
      await page.waitForSelector(tileOf(id))
      if (opened) await app.opened(id)
      await press(await app.asked(words, opened ? DIALOG : tileOf(id)))
      await page.waitForFunction((dashboard) => !document.querySelector(dashboard), {}, DASHBOARD)
      await sleep(TAKES)
    },
    // A question on the dashboard, by its words; and how each of a panel stands
    // there, by its words and what is said of it.
    asked: (words, within) => page.evaluateHandle((where, said) => [...document.querySelectorAll(`${where} [data-slot=block-question] button`)].find((each) => each.getAttribute('aria-label').includes(said)), within, words),
    stand: (within) => page.$$eval(`${within} [data-slot=block-question]`, (rows) => rows.map((row) => [row.querySelector('bdi').textContent, row.dataset.state, row.querySelector('[data-slot=block-stands]')?.textContent.replace(/[\u2068\u2069]/g, '').trim() ?? null])),
    // What is in the box: each thing quoted, with its answer; the message's own
    // field, or null where it has given way; whether Send can be pressed; and
    // where the caret is, in the message's own field or in an answer, by its
    // place, and how far.
    box: () => page.evaluate(() => {
      const answers = [...document.querySelectorAll('[data-testid=quoted-answer]')]
      const at = document.activeElement
      return {
        quoted: [...document.querySelectorAll('[data-testid=quoted]')].map((each) => [each.getAttribute('aria-label'), each.querySelector('textarea')?.value ?? null]),
        own: document.querySelector('#composer-text')?.value ?? null,
        sends: document.querySelector('[data-testid=composer-send][data-state=send]:not([aria-disabled=true])') !== null,
        caret: at instanceof HTMLTextAreaElement ? [at.id ? 'own' : answers.indexOf(at), at.selectionStart] : at.dataset.testid ?? at.localName,
      }
    }),
    // The message in the box sent, and answered.
    send: async () => {
      const before = await page.$$eval(SAID, (all) => all.length)
      if (viewport.hasTouch) await pressSend(page, press)
      else await page.keyboard.press('Enter')
      await page.waitForFunction((said, count) => document.querySelectorAll(said).length >= count, {}, SAID, before + 2)
      await page.waitForFunction(() => !document.querySelector('[data-slot=typing-dots]'))
      await sleep(SETTLED)
    },
    // The panel of a tile opened by a press on its title, since a question of
    // it takes its own, once the panel takes a press; and closed by its control.
    opened: async (id) => {
      await press(`${tileOf(id)} [data-testid=tile-title]`)
      await page.waitForSelector(DIALOG)
      await sleep(TAKES)
    },
    closed: async () => {
      await press(`${DIALOG} [data-testid=panel-close]`)
      await page.waitForFunction((dialog) => !document.querySelector(dialog), {}, DIALOG)
    },
    // The tiles there are, in their order, and what the tile of an ID says first.
    tiles: () => page.$$eval(`${DASHBOARD} [data-testid=dashboard-tile]`, (tiles) => tiles.map((tile) => tile.dataset.panel)),
    first: (id) => page.$eval(`${tileOf(id)} :is([data-testid=tile-lead], [data-testid=tile-rows])`, (lead) => lead.innerText.trim().split('\n')[0].trim()).catch(() => null),
    age: (id) => page.$eval(`${tileOf(id)} [data-testid=tile-age]`, (age) => age.textContent.trim()).catch(() => null),
  }
  return app
}
// One journey's App, its server ended whatever comes of it.
const journey = async (given, walk) => {
  const app = await open(...given)
  try {
    await walk(app)
  } finally {
    await app.end()
  }
}

// Tools of Claude Code's own shown besides, so that a phone's page scrolls.
const MORE = ['Read', 'Write', 'Edit', 'Glob', 'Grep', 'Bash']
const filledFurther = async (served, server) => {
  await filled(served, server)
  for (const name of MORE) await served.shows(`built-in:${name}`, true)
}

// 1. The way in and back, and the view under the top.
async function wayThere(server, mode) {
  await journey([server, mode, { ...FILLED, ...long() }, filledFurther], async (app) => {
    const { page, where } = app
    await page.$eval(CONVERSATION, (view) => (view.scrollTop = view.scrollHeight / 2))
    await sleep(SETTLED)
    const stood = () => page.$eval(CONVERSATION, (view) => [view.checkVisibility(), Math.round(view.scrollTop), Math.round(view.querySelectorAll('[data-testid=message-text]')[20]?.getBoundingClientRect().top)])
    const before = await stood()
    await app.looks('the conversation, with its button')
    for (const [how, leave] of [['the circle', app.back], ['Escape', () => page.keyboard.press('Escape')]]) {
      await app.dashboard()
      const there = await page.evaluate((conversation) => [document.querySelector(conversation).getClientRects().length, document.querySelector('[data-testid=foot]').getBoundingClientRect().height], CONVERSATION)
      await app.holds('opened by its button, with the focus on its title, the conversation not drawn and the foot with no room', [await app.focused(), ...there], ['dashboard-title', 0, 0])
      await leave()
      await sleep(TAKES)
      await app.comes(`left by ${how} for the conversation, where it stood, with the focus on the button`, async () => [await app.focused(), ...await stood()], ['open-dashboard', ...before])
    }

    await app.dashboard()
    await page.waitForSelector(tileOf('queue'))
    await sleep(SETTLED)
    await app.looks('as it first opens')
    const controls = await page.evaluate(() => [...document.querySelectorAll('[data-testid=app] :is(button, a, input, textarea, [tabindex="0"])')].filter((each) => each.checkVisibility()).map((each) => each.dataset.testid ?? (each.matches('[data-slot=block-question] button') ? null : each.outerHTML)))
    await app.holds('nothing on it can be pressed but a tile, a question of one, the way back and Edit', [...new Set(controls)], ['dashboard-back', 'dashboard-edit', 'tile-title', null])
    const start = await page.evaluate(atStart, DASHBOARD)
    record(`${where}: the view reaches up beneath the top, and its first content stands below it`, start.reach === 0 && start.gap >= -0.5, JSON.stringify(start))
    if (mode.size === 'phone') {
      const crossing = await page.evaluate(underTheTop, DASHBOARD, '[data-testid=dashboard-tile]')
      record(`${where}: scrolled, a tile crosses the top's lower edge and is stacked beneath it there`, crossing.crosses && crossing.stacked, JSON.stringify(crossing))
      await sleep(SETTLED)
      await app.holds('scrolled, the title gives way to what passes', await page.$eval(TITLE, (title) => getComputedStyle(title).opacity), '0')
      await app.looks('scrolled under the top')
    }
    // The ground there is the view's own light, and the title, which stands on no
    // glass, is gone by the time that anything passes beneath it.
    const { alpha, edge, ground: lit } = await groundDrawn(page, DASHBOARD, undefined, 'lit')
    const furthest = furthestFromEven(alpha)
    record(`${where}: the top's ground is the light the view stands in, whole at its upper edge, and falls evenly to nothing at its foot`,
      alpha[0] >= 0.98 && furthest.off <= 0.02 && edge.every((value, index) => Math.abs(value - lit[index]) <= 3), `${JSON.stringify(furthest)}, ${alpha[0]} at the edge, which is ${edge}, where the light is ${lit}`)
    if (mode.size === 'phone') {
      const inks = [...await heldOver(page, DASHBOARD, 'black'), ...await heldOver(page, DASHBOARD, 'white')].filter(({ ratio, held }) => !(ratio >= held))
      await app.holds('what the top still says once the view is scrolled holds its contrast over a view all black and all white', inks, [])
    }
    // Each tile, and each question that is on one.
    const count = await page.$$eval(`${DASHBOARD} button`, (all) => all.length)
    await page.$eval(DASHBOARD, (view) => (view.scrollTop = view.scrollHeight))
    const walked = await tabBack(page, DASHBOARD, `${tileOf((await app.tiles()).at(-1))} button`)
    record(`${where}: Tab backwards from the last tile leaves every one of ${count} tiles and questions wholly below the top, with no view moved by the App, and goes on to Edit`, walked.stops === count - 1 && walked.hidden.length === 0 && walked.moved === 0 && walked.left === 'dashboard-edit', JSON.stringify(walked))
  })
}

// 2. What each of the server's own panels holds, on its tile and opened; each
// by its ID, with its title, what its tile says first, and words of it opened.
const HELD = {
  nothing: { queue: ['Work queue', 'Nothing waiting.', 'Nothing waiting.'], memory: ['Memory', 'Not updated yet', 'Not updated yet'], context: ['Context', 'No reading yet.', 'No reading yet.'], usage: ['Usage', 'No reading yet.', 'No reading yet.'], subagents: ['Subagents', 'No recent subagents.', 'No recent subagents.'], files: ['Recent files', 'No files yet.', 'No files yet.'] },
  something: { queue: ['Work queue', ASKED[0].question, ASKED[2].question], memory: ['Memory', 'Updated', 'Last update'], context: ['Context', '18%', '183,000 of 1,000,000 tokens'], usage: ['Usage', '24%', 'Resets'], subagents: ['Subagents', '2 working', PARTS[1][1]], files: ['Recent files', 'oltrarno-map.png', 'ideas.txt'] },
}
async function everyPanel(what, server, mode) {
  const isFull = what === 'something'
  await journey([server, mode, isFull ? FILLED : { messages: said().messages }, isFull ? filled : undefined], async (app) => {
    const { page } = app
    await app.holds(`with ${what} in it, the button's name and its badge`, await app.button(), isFull ? [WORDS.open(3), '3'] : [WORDS.title, null])
    await app.dashboard()
    await page.waitForSelector(tileOf('queue'))
    await app.looks(`with ${what} in every panel`)
    for (const [id, [, first]] of Object.entries(HELD[what])) await app.comes(`with ${what} in it, what the tile of "${id}" says first`, () => app.first(id), first)
    const ids = await app.tiles()
    const wrong = []
    for (const id of ids) {
      const title = await app.says(`${tileOf(id)} [data-testid=tile-title]`)
      await app.opened(id)
      const seen = { title: await app.says(`${DIALOG} h2`), words: await app.says(DIALOG) }
      const [meant, , holds] = HELD[what][id] ?? [title, null, '']
      if (seen.title !== title || title !== meant || !seen.words.includes(holds)) wrong.push(`the tile of "${id}", ${title}, opened ${seen.title}: ${seen.words}`)
      if (['queue', 'context'].includes(id)) await app.looks(`the panel of ${id} opened, with ${what}`)
      await app.closed()
      await page.waitForFunction((at) => document.activeElement?.closest('[data-panel]')?.dataset.panel === at, { timeout: 2000 }, id).catch(async () => wrong.push(`closed, the panel of "${id}" left the focus on ${await app.focused()}`))
    }
    await app.holds(`with ${what} in it, a press on each of the ${ids.length} tiles opens its own panel, and closed gives the focus back to it`, wrong, [])
  })
}
async function withNothing(...given) {
  await everyPanel('nothing', ...given)
}
async function withSomething(...given) {
  await everyPanel('something', ...given)
}

// 3. The row, at the widths of phones, and the number on its button.
const LONGEST = 'claude-sonnet-5-5-20261201-experimental1'
async function theRow(server, mode) {
  await journey([server, mode, {}, async (served) => (served.stub.state.models.chosen = { conversation: LONGEST })], async (app) => {
    const { page, served } = app
    for (const waiting of [0, 3, 128]) {
      await served.queue({ asked: Array.from({ length: waiting - served.stub.state.queue.length }, (_, at) => ({ kind: 'answer', question: `Question ${at + 1}?` })) })
      await page.reload({ waitUntil: 'load' })
      await app.comes(`${waiting} waiting: the button's name says it whole, and its badge to 99`, app.button, [[WORDS.title, null], [WORDS.open(3), '3'], [WORDS.open(128), '99+']][[0, 3, 128].indexOf(waiting)])
      for (const width of [320, 360, 390, 430]) {
        await page.setViewport({ ...mode.viewport, width })
        await sleep(100)
        const row = await page.evaluate(() => {
          const card = document.querySelector('[data-testid=composer-card]').getBoundingClientRect()
          const controls = [...document.querySelectorAll('[data-testid=composer-row] button')].map((control) => [control.dataset.testid, control.getBoundingClientRect()])
          const badge = document.querySelector('#open-dashboard [data-slot=count-badge]')?.getBoundingClientRect()
          const [mark, model] = ['#open-dashboard svg', '[data-testid=model-menu-trigger] bdi'].map((part) => document.querySelector(part).getBoundingClientRect())
          return [
            ...controls.filter(([, box]) => box.width < 43.5 || box.height < 43.5).map(([name, box]) => `${name} is ${box.width} by ${box.height}`),
            ...controls.filter(([, box]) => box.left < card.left || box.right > card.right).map(([name]) => `${name} is past the card`),
            ...controls.slice(1).filter(([, box], at) => box.left < controls[at][1].right - 0.5).map(([name]) => `${name} lies over the one before it`),
            ...(new Set(controls.map(([, box]) => Math.round(box.top + box.height / 2))).size === 1 ? [] : ['the row is on more than one line']),
            ...(badge && (badge.right > model.left || badge.bottom > mark.top + 0.5 || badge.top < card.top) ? ['the badge is over the dashboard\'s mark or the name of the model, or past the card'] : []),
          ]
        })
        await app.holds(`${waiting} waiting, at ${width}: the row on one line with the longest name of a model, every control 44 by 44, each apart, and nothing past the side`, row, [])
        await app.looks(`the message box with ${waiting} waiting, at ${width}`)
      }
      await page.setViewport(mode.viewport)
    }
  })
}

// 4. What the server announces, with the dashboard closed and open.
async function theNumber(server, mode) {
  await journey([server, mode, FILLED], async (app) => {
    const { served } = app
    await app.comes('nothing waits', app.button, [WORDS.title, null])
    await served.queue({ asked: ASKED })
    await app.comes('with the dashboard closed, three are asked', app.button, [WORDS.open(3), '3'])
    await served.queue({ settled: [2] })
    await app.comes('with it closed, one of the three is settled', app.button, [WORDS.open(2), '2'])
    await served.queue({ asked: [ASKED[0]] })
    await app.comes('with it closed, another is asked', app.button, [WORDS.open(3), '3'])
    // As many as the queue takes, so that past 99 is the stub's to show.
    await served.queue({ asked: Array.from({ length: 7 }, (_, at) => ({ kind: 'answer', question: `Question ${at + 1}?` })) })
    await app.comes('with it closed, ten wait', app.button, [WORDS.open(10), '10'])
  })
}
async function arrivesMeanwhile(server, mode) {
  await journey([server, mode, long()], async (app) => {
    const { page, served } = app
    await page.$eval(CONVERSATION, (view) => (view.scrollTop = view.scrollHeight / 2))
    await sleep(SETTLED)
    const stood = () => page.$$eval(`${CONVERSATION} [data-testid=message-text]`, (all) => [all.length, Math.round(all[20].getBoundingClientRect().top)])
    const [count, top] = await stood()
    await app.dashboard()
    await served.presenting({ words: 'Noted.' })
    await answered(served.url, 'm9', 'One thing more, from the other device.')
    await page.waitForFunction((least) => document.querySelectorAll('[data-testid=message-text]').length >= least, {}, count + 2)
    await app.back()
    await app.holds('a message and its reply that arrived while the dashboard was open leave the conversation where it stood', await stood(), [count + 2, top])
  })
}
async function randomServer(server, mode) {
  const name = `x${randomUUID().slice(0, 8)}`
  await journey([server, mode, FILLED, filled], async (app) => {
    const { page, served } = app
    await page.evaluate(() => (window.__same = true))
    await app.dashboard()
    await page.waitForSelector(tileOf('queue'))
    await served.connected(name)
    await served.shows(`connection:${name}`, true)
    await app.comes('a server of a random name, added and shown on another device, is on the page with no reload', async () => [await app.says(`${tileOf(`connection:${name}`)} [data-testid=tile-title]`), await page.evaluate(() => window.__same)], [name, true])
    await app.opened(`connection:${name}`)
    await app.holds('and opens as any other', await app.says(`${DIALOG} h2`), name)
    await served.disconnected(name)
    await app.comes('taken out of the list while it is open, it stays, says so by its title, and has no control to refresh', async () => [await app.says(`${DIALOG} [data-testid=panel-why] > span`), Boolean(await page.$(`${DIALOG} [data-testid=panel-refresh]`)), await app.says(`${DIALOG} h2`), Boolean(await page.$(tileOf(`connection:${name}`)))], [WORDS.gone(name), false, name, false])
    await app.looks('a panel opened whose tool has gone')
    await app.closed()
    await app.comes('closed, the focus is on the title, since its tile is gone', app.focused, 'dashboard-title')
  })
}
async function unread(server) {
  await journey([server, MODES[0], FILLED, filled], async (app) => {
    await sleep(1000)
    const before = app.reads()
    await sleep(TURNS)
    await app.holds('with the dashboard closed and nothing noticed, no read of it over three turns of the clock, 90 seconds', app.reads() - before, 0)
  })
}

// 5. The page's states.
async function states(server, mode) {
  await journey([server, mode, FILLED, filled], async (app) => {
    const { page, served } = app
    const { stub } = served
    const notice = '[data-testid=dashboard-failed], [data-testid=dashboard-notice]'
    const retry = () => page.$eval(`:is(${notice}) button`, (button) => [button.textContent.trim(), button.getAttribute('aria-disabled') ?? 'false']).catch(() => null)
    const reopened = async () => {
      await page.reload({ waitUntil: 'load' })
      await page.waitForSelector(BUTTON, { visible: true })
    }
    let go
    stub.readDashboard(async (read) => (await new Promise((resolve) => (go = resolve)), await read.answer()))
    await reopened()
    await app.dashboard()
    await app.holds('read for the first time, its shape is drawn, and heard as loading', [Boolean(await page.$('[data-testid=dashboard-loading]')), await app.says(`${DASHBOARD} [role=status]`)], [true, WORDS.loading])
    await app.looks('read for the first time')
    go()
    await page.waitForSelector(tileOf('queue'))

    // Each for as long as it takes to be seen, since a read that fails is made
    // again: how often it is refused meanwhile is a matter of timing.
    const refusals = openRefusals(page, 500, PATH)
    let reached
    for (const [what, kind, sentence] of [
      ['not loaded', 'server_error', WORDS.failed],
      ['refused', 'settings_unreadable', WORDS.unreadable],
      ['the server not reached', null, WORDS.unreached],
    ]) {
      stub.state.dashboardFailure = kind
      if (kind === null) reached = await outOfReach(page)
      await reopened()
      await app.dashboard()
      await app.comes(`${what}: it says so, with Retry`, async () => [await app.says('[data-testid=dashboard-failed] [role=alert]'), await retry()], [sentence, ['Retry', 'false']])
      await app.looks(what)
    }
    refusals.close()
    // Retry by a key, held until the answer: that of the press, or of the read
    // that is made again by itself just before it, which shows nothing meanwhile.
    stub.readDashboard(async (read) => (await new Promise((resolve) => (go = resolve)), await read.answer()))
    await reached()
    await page.focus('[data-testid=dashboard-failed] button')
    await page.keyboard.press('Enter')
    await app.comes('Retry pressed by a key is on its way', async () => [Boolean(await page.$('[data-testid=dashboard-loading]')) || (await retry())?.[1] === 'true'], [true])
    go()
    await page.waitForSelector(tileOf('queue'))
    await app.holds('Retry, answered, draws the page, the focus kept in it', (await page.evaluate((view) => document.activeElement !== document.body && document.querySelector('[data-testid=app]').contains(document.activeElement) && Boolean(document.querySelector(view)), DASHBOARD)), true)

    // Two that could not be read, and a Retry of them held, and heard.
    await app.back()
    Object.assign(stub.state.panelFailures, { memory: 'memory_unavailable', files: 'files_unreadable' })
    await app.dashboard()
    await app.comes('two panels that could not be read: the page says how many, with Retry', async () => [await app.says('[data-testid=dashboard-notice] [role=alert]'), await retry()], [WORDS.two, ['Retry', 'false']])
    await app.looks('two panels that could not be read')
    stub.readDashboard(async (read) => (await new Promise((resolve) => (go = resolve)), await read.answer()))
    await app.press('[data-testid=dashboard-notice] button')
    await app.comes('Retry is held until the answer, and heard as an opened panel is', async () => [(await retry())?.[1], await app.says('[data-testid=dashboard-notice] [role=status]')], ['true', WORDS.refreshing])
    await app.looks('Retry held')
    stub.state.panelFailures = {}
    go()
    await app.comes('answered, the notice goes, and is heard no more', async () => Boolean(await page.$('[data-testid=dashboard-notice]')), false)

    // The server not reached over what is shown.
    await app.back()
    reached = await outOfReach(page)
    await app.dashboard()
    await app.comes('the server not reached over what was read: it alone is said, as an alert, with Retry, over every tile', async () => [(await app.says('[data-testid=dashboard-notice] [role=alert]'))?.startsWith(WORDS.silent), (await retry())?.[0], (await app.tiles()).length > 4], [true, 'Retry', true])
    await app.looks('the server not reached over what was read')
    await reached()
    await app.comes('and reached again, it goes with nothing pressed', () => app.says('[data-testid=dashboard-notice]'), null, 20000)

    // Refused as the page is open, once and then twice, with nothing pressed.
    for (const times of [1, 2]) {
      await app.back()
      for (let each = 0; each < times; each += 1) {
        refuse(500, PATH)
        stub.readDashboard(async (read) => (each === 0 && (await new Promise((resolve) => (go = resolve))), read.refuse(500, 'failed')))
      }
      const before = app.reads()
      await app.dashboard()
      const framed = await framesOf(page)
      go()
      if (times === 2) await app.comes('two reads refused, a second apart: it is said, with Retry', async () => [(await app.says('[data-testid=dashboard-notice] [role=alert]'))?.startsWith(WORDS.notRefreshed), await retry()], [true, ['Retry', 'false']])
      await app.comes(`${times === 1 ? 'one read' : 'and each'} refused is made again by itself, and no notice stands once that is answered`, async () => [app.reads() - before, await app.says('[data-testid=dashboard-notice]')], [times + 1, null])
      await sleep(SETTLED)
      const { frames, shown } = await framed()
      if (times === 1) record(`${app.where}: and of one alone nothing is said, and no tile moves, in any frame`, frames > 20 && shown.length === 1, `${frames} frames: ${shown.join(' | ')}`)
      else record(`${app.where}: and the page is then itself again, each tile where it stood`, frames > 20 && shown.length > 1 && shown.at(-1) === shown[0], `${frames} frames: ${shown.join(' | ')}`)
    }

    // Nothing shown.
    await app.back()
    for (const id of ['queue', 'memory', 'context', 'usage', 'subagents', 'files', `connection:${TRAINS}`]) await served.shows(id, false)
    await app.dashboard()
    await app.comes('with nothing shown, it says so', () => app.says('[data-testid=dashboard-empty]'), WORDS.empty)
    await app.looks('nothing shown')
  })
}

// 6. How old a reading is.
async function ages(server, mode) {
  await journey([server, mode, FILLED, filled], async (app) => {
    const { page, served } = app
    const read = async (on) => {
      await on.dashboard()
      await on.page.waitForSelector(tileOf('usage'))
      const found = { none: [], opened: [] }
      for (const id of ['queue', 'memory', 'subagents', 'files']) if ((await on.age(id)) !== null) found.none.push(id)
      found.tiles = [await on.age('context'), await on.age('usage')]
      for (const id of ['context', 'usage']) {
        await on.opened(id)
        found.opened.push((await on.says(`${DIALOG} [data-testid=panel-age]`))?.replace(/(just now|\d+ minutes? ago|\d+ hours ago|(?:today |yesterday )?(?:at )?\d\d:\d\d)$/i, 'a time') ?? null)
        if (id === 'usage') await on.looks('the usage opened, with how old it is')
        await on.closed()
      }
      await on.back()
      return found
    }
    const isOld = ({ none, tiles: [context, usage], opened }) => none.length === 0 && /now|m/.test(context ?? '') && /2h/.test(usage ?? '') && opened.every((age) => age === 'As of a time')
    const first = await read(app)
    record(`${app.where}: the context's tile and the usage's say how old they are, and "As of" with a time in each opened, and no other panel an age`, isOld(first), JSON.stringify(first))
    const context = await chrome.browser.createBrowserContext()
    const other = await openedIn(context, served, server, mode)
    const second = await read(other)
    record(`${app.where}: a second device says the same`, isOld(second), JSON.stringify(second))
    await context.close()
    if (!served.restart) return
    await restarted(served, page)
    await page.reload({ waitUntil: 'load' })
    await page.waitForSelector(BUTTON, { visible: true })
    const after = await read(app)
    record(`${app.where}: and after a restart of the server alike`, isOld(after), JSON.stringify(after))
  })
}

// 7. An opened panel asked for again, and a permission request over one.
async function askedAgain(server, mode) {
  await journey([server, mode, FILLED, filled], async (app) => {
    const { page, served } = app
    await app.dashboard()
    await page.waitForSelector(tileOf('memory'))
    await served.memoryLost(true)
    await app.opened('memory')
    const control = `${DIALOG} [data-testid=panel-refresh]`
    if (!(await page.$(control)) && server.scripted) {
      await app.closed()
      await app.back()
      await app.dashboard()
      await app.comes('the memory cannot be read', async () => Boolean(await page.$(`${tileOf('memory')} [data-testid=tile-failed]`)), true)
      await app.opened('memory')
    }
    await app.comes('a panel opened that could not be read says why, and has a control named for it', async () => [(await app.says(`${DIALOG} [data-testid=panel-why] > span`)), (await page.$eval(control, (button) => button.getAttribute('aria-label')).catch(() => null))?.replace(/[\u2068\u2069]/g, '')], [WORDS.memoryDown, WORDS.refresh('Memory')])
    await app.looks('a panel opened that could not be read')
    const before = app.reads()
    await page.focus(control)
    await page.keyboard.press('Enter')
    await app.comes('asked for again by a key, it is read once more, and still says why', async () => [app.reads() - before, await app.says(`${DIALOG} [data-testid=panel-why] > span`)], [1, WORDS.memoryDown])
    await served.memoryLost(false)
    // The stub announces nothing, and is asked once more.
    if (server.scripted) {
      await page.waitForSelector(`${control}${FREE}`)
      await page.keyboard.press('Enter')
    }
    await app.comes('read, it is itself again, and the control gone with its focus on the title', async () => [await app.says(`${DIALOG} [data-testid=panel-why]`), Boolean(await page.$(control)), await page.evaluate((dialog) => document.activeElement === document.querySelector(`${dialog} h2`), DIALOG)], [null, false, true])

    const answeredThere = await served.asking()
    await page.waitForSelector(`[data-testid=answer-allow]${FREE}`, { timeout: 8000 })
    await app.looks('a permission request over an opened panel')
    await sleep(TAKES)
    await app.press('[data-testid=answer-allow]')
    await answeredThere()
    await page.waitForFunction(() => !document.querySelector('[data-testid=permission-request]'))
    await app.holds('a permission request over an opened panel is answered there, and leaves the panel open', [await app.says(`${DIALOG} h2`), Boolean(await page.$(DASHBOARD))], ['Memory', true])
    await app.closed()
  })
}

// 8. At 40 panels, on the real server.
async function forty(server) {
  await journey([server, MODES[0], FILLED, filledForty], async (app) => {
    const { page } = app
    const times = []
    for (let round = 0; round < 5; round += 1) {
      await page.evaluate(() => {
        window.__took = null
        addEventListener('click', () => {
          const from = performance.now()
          const look = () => (/\d/.test(document.querySelector('[data-testid=dashboard]')?.innerText ?? '') ? (window.__took = performance.now() - from) : requestAnimationFrame(look))
          look()
        }, { capture: true, once: true })
      })
      await app.press(BUTTON)
      times.push(await (await page.waitForFunction(() => window.__took)).jsonValue())
      if (round === 0) await app.comes('40 panels and more are on the page', async () => (await app.tiles()).length >= 40, true)
      await sleep(TAKES)
      await app.back()
    }
    console.log(`at 40 panels, on ${server.name}, from the press to the first number on the page: ${times.map(Math.round).join(', ')} ms, the median ${Math.round(times.toSorted((a, b) => a - b)[2])} ms`)
  })
}

// 9b. The bodies of messages that quote, each told as the server tells it:
// refused for its form before the message is recorded, or taken.
async function quotesOfAnyForm(server) {
  const served = await server.begin()
  try {
    const [number] = await served.queue({ asked: [ASKED[0]] })
    const quote = { panel: 'queue', number, revision: 1 }
    const forms = {
      'no list': [quote.panel, 400], 'none at all': [[], 400], 'null': [null, 400], 'eleven': [Array.from({ length: 11 }, (_, at) => ({ ...quote, number: at + 1 })), 400],
      'one thing twice': [[quote, quote], 400], 'one thing at two revisions': [[quote, { ...quote, revision: 2 }], 400], 'no object': [['queue'], 400],
      'no panel': [[{ number, revision: 1 }], 400], 'a panel that is no string': [[{ ...quote, panel: 7 }], 400], 'no number': [[{ panel: 'queue', revision: 1 }], 400], 'a number of 0': [[{ ...quote, number: 0 }], 400], 'a number that is a string': [[{ ...quote, number: '1' }], 400],
      'no revision of a question': [[{ panel: 'queue', number }], 400], 'a revision of 1.5': [[{ ...quote, revision: 1.5 }], 400], 'a revision of null': [[{ ...quote, revision: null }], 400], 'another member': [[{ ...quote, words: 'Which night?' }], 400],
      'of a panel that asks nothing': [[{ panel: 'memory', number: 1 }], 200], 'of no panel there is': [[{ panel: 'xnone', number: 1, revision: 3 }], 200], 'of a question that is gone': [[{ ...quote, number: 99 }], 200], 'of one that has changed': [[{ ...quote, revision: 7 }], 200], 'as it is': [[quote], 200],
    }
    const found = {}
    for (const [form, [quotes]] of Object.entries(forms)) {
      const answer = await sent(served.url, { id: `form ${form}`, text: 'Which night?', quotes })
      const said = await answer.text()
      found[form] = answer.ok ? [200, /^event: reply$/m.test(said)] : [answer.status, JSON.parse(said).error]
    }
    const meant = Object.fromEntries(Object.entries(forms).map(([form, [, status]]) => [form, status === 200 ? [200, true] : [400, 'bad_request']]))
    record(`${server.name}: quotes that are not of the form are refused with their message, and no other quote costs it, form by form`, JSON.stringify(found) === JSON.stringify(meant), JSON.stringify(Object.entries(found).filter(([form, each]) => JSON.stringify(each) !== JSON.stringify(meant[form]))))
    const { messages } = await served.read()
    const refused = messages.filter(({ id }) => forms[id?.replace(/^form /, '')]?.[1] === 400)
    record(`${server.name}: no message that was refused was recorded, and what was read of the last is what was sent`, refused.length === 0 && JSON.stringify(await served.quoted()) === JSON.stringify([quote]), JSON.stringify([refused, await served.quoted()]))
  } finally {
    await served.end()
  }
}

// 10. The subagents, in each way they can stand together.
const STANDS = { working: ['Working', 'muted-foreground'], done: ['Finished', 'primary-text'], failed: ['Failed', 'destructive'], stopped: ['Stopped', null] }
const LISTED = 10
// A time as the App says it, by the clock of the page's own zone.
const inLondon = (at, given) => new Date(at).toLocaleString('en-GB', { timeZone: 'Europe/London', ...given })
const whenOf = (at) => `${inLondon(at, { dateStyle: 'short' }) === inLondon(Date.now(), { dateStyle: 'short' }) ? 'Today' : 'Yesterday'} at ${inLondon(at, { timeStyle: 'short' })}`
// Each by its parts: what leads, what is under it, the tile's ground, and the
// line under the rows, where there is one; and whether what is under it is a
// title, which the tile may cut short, as it may no count. A time in it is said
// as it is read, since the day may have changed since the run began.
const TOGETHER = {
  'none': { parts: [], says: ['No recent subagents.'], ground: 'plain' },
  'one at work': { parts: partsIn('working'), says: ['1 working', PARTS[0][0]], ground: 'plain', hasTitle: true },
  'several at work, and some of each other': { parts: partsIn('working', 'working', 'failed', 'stopped', 'done'), says: ['2 working', '1 failed, 1 stopped'], ground: 'plain', more: '1 finished.' },
  'several, of which one failed': { parts: partsIn('done', 'failed', 'stopped', 'done'), says: ['1 failed', '1 stopped, 2 finished'], ground: 'wrong' },
  'one stopped': { parts: partsIn('stopped'), says: ['1 stopped'], ground: 'plain' },
  'all finished': { parts: partsIn('done', 'done', 'done'), get says() { return ['3 finished', whenOf(this.parts[0].ended_at)] }, ground: 'well' },
  'eleven': { parts: partsIn(...Array(8).fill('working'), 'done', 'failed', 'done'), says: ['8 working', '1 failed, 2 finished'], ground: 'plain', more: '1 more is not listed.' },
}
// The rows as they are to be drawn: those at work and then the last to end,
// each its title, its step while it works, its time and its word, and its mark.
const rowsOf = (parts) => {
  const isWorking = ({ state }) => state === 'working'
  return [...parts.filter(isWorking), ...parts.filter((part) => !isWorking(part))].slice(0, LISTED).map((part) => {
    const [word, mark] = STANDS[part.state]
    return [part.title, isWorking(part) ? part.step : null, `${whenOf(isWorking(part) ? part.started_at : part.ended_at)} · ${word}`, mark]
  })
}
// Runs in the page: the words of a tile's lead that are drawn cut short, each
// wider than the box it is in.
const cutShort = (tile) => [...tile.querySelectorAll('[data-testid=tile-lead] :is(bdi, span)')].filter((words) => {
  const drawn = document.createRange()
  drawn.selectNodeContents(words)
  return drawn.getBoundingClientRect().width > words.getBoundingClientRect().width + 0.01
}).map((words) => words.textContent)
// Runs in the page: what the opened panel holds, its isolates taken out.
const panelHeld = (dialog, marks) => {
  const root = document.querySelector(dialog)
  const said = (element) => element?.textContent.replace(/[\u2068\u2069]/g, '').trim() ?? null
  return {
    says: [...root.querySelectorAll('[data-testid=panel-says] p')].map(said),
    rows: [...root.querySelectorAll('[data-slot=block-list] [data-slot=item]')].map((row) => {
      const mark = row.querySelector('[data-slot=block-tone]')
      return [...['item-title', 'item-text', 'item-description'].map((slot) => said(row.querySelector(`[data-slot=${slot}]`))), mark && (marks.find((name) => getComputedStyle(mark).color === window.e2e.colour(name)) ?? 'another')]
    }),
    more: said(root.querySelector('[data-slot=block-text]')),
  }
}
async function theSubagents(server, mode) {
  await journey([server, mode, FILLED], async (app) => {
    const { page, served } = app
    const id = 'subagents'
    const [tile, list] = [tileOf(id), `${DIALOG} [data-slot=block-list] [data-slot=item]`]
    // What of the parts found is too faint on what is drawn behind it, each part
    // brought into the middle first, clear of the panel's fades.
    const faint = async (...parts) => {
      const found = []
      let read = 0
      for (const part of parts) {
        await page.$eval(part, (element) => element.scrollIntoView({ block: 'center' }))
        await sleep(60)
        const inks = await leastUnder(page, await inksOff(page, part))
        await inksBack(page, part)
        read += inks.length
        found.push(...inks.filter(({ ratio, held }) => !(ratio >= held)).map(({ name, ratio }) => `${name} at ${ratio.toFixed(2)}`))
      }
      return read ? found : ['nothing was read']
    }
    // What passes the sides of the window or of its own part, at the widths of
    // phones.
    const pastSides = async (...parts) => {
      const found = []
      for (const width of mode.size === 'phone' ? [320, 390] : [mode.viewport.width]) {
        await page.setViewport({ ...mode.viewport, width })
        await sleep(SETTLED)
        found.push(...await page.evaluate((parts, width) => [
          ...window.e2e.audit().problems,
          ...parts.flatMap((part) => [...document.querySelectorAll(part)]).flatMap((part) => {
            const { left, right } = part.getBoundingClientRect()
            return [...window.e2e.texts(part, { anywhere: true })].filter((each) => each.getBoundingClientRect().left < left - 0.5 || each.getBoundingClientRect().right > right + 0.5).map((each) => `“${each.textContent}”`)
          }),
        ].map((what) => `at ${width}: ${what}`), parts, width))
      }
      await page.setViewport(mode.viewport)
      await sleep(SETTLED)
      return found
    }
    for (const [what, { parts, says, ground, more = null, hasTitle = false }] of Object.entries(TOGETHER)) {
      await served.subagents(parts)
      await app.dashboard()
      await app.comes(`the subagents, ${what}: what the tile says, and its ground`, () => page.$eval(tile, (each) => [each.querySelector('[data-testid=tile-lead]').innerText.split('\n').map((line) => line.trim()).filter(Boolean), (each.matches('[data-ground]') ? each : each.querySelector('[data-ground]')).dataset.ground]).catch(() => null), [says, ground])
      if (!hasTitle) await app.holds(`the subagents, ${what}: what the tile says is drawn whole`, await page.$eval(tile, cutShort), [])
      await app.holds(`the subagents, ${what}: the tile's words and marks, from pixels, and its sides`, [...await faint(`${tile} [data-testid=tile-head]`, `${tile} [data-testid=tile-lead]`), ...await pastSides(tile)], [])
      await app.looks(`the subagents, ${what}, on the page`)
      await app.opened(id)
      const rows = rowsOf(parts)
      const meant = { says, rows, more }
      await app.holds(`the subagents, ${what}, opened: what leads, every row with its step, its time, its word and its mark, and the line under them`, await page.evaluate(panelHeld, DIALOG, Object.values(STANDS).map(([, mark]) => mark).filter(Boolean)), meant)
      await app.looks(`the subagents, ${what}, opened`)
      const seen = [`${DIALOG} [data-testid=panel-says]`, ...rows.map((_, at) => `${list}:nth-child(${at + 1})`), ...(more ? [`${DIALOG} [data-slot=block-text]`] : [])]
      await app.holds(`the subagents, ${what}, opened: its words and marks, from pixels, and its sides`, [...await faint(...seen), ...await pastSides(DIALOG)], [])
      await app.holds(`the subagents, ${what}, opened: nothing in it to press but its cross`, await page.$$eval(`${DIALOG} :is(button, a, input, [tabindex="0"])`, (all) => all.map((each) => each.dataset.testid)), ['panel-close'])
      await app.closed()
      await app.back()
    }
  })
}

// 11. While they work.
async function workMeanwhile(server, mode) {
  await journey([server, mode, FILLED], async (app) => {
    const { page, served } = app
    const WORDS_SAID = 'Someone is counting them, and the rest of this waits for that.'
    const reply = await served.presenting({ words: WORDS_SAID, held: true })
    await page.type('#composer-text', 'How many steps are there?')
    await pressSend(page, app.press)
    const written = () => page.$$eval('[data-testid=agent-message]', (all) => all.at(-1)?.textContent.replace(/[\u2068\u2069]/g, '').trim() ?? '')
    await page.waitForFunction((words) => [...document.querySelectorAll('[data-testid=agent-message]')].at(-1)?.textContent.includes(words), {}, WORDS_SAID)
    await page.evaluate(() => (window.__reply = [...document.querySelectorAll('[data-testid=agent-message]')].at(-1)))
    let readings = 0
    page.on('request', (request) => (readings += request.method() === 'GET' && new URL(request.url()).pathname === '/api/messages' ? 1 : 0))
    const isWritten = () => page.$eval('[data-testid=agent-message] [aria-busy=true]', () => true).catch(() => false)
    const before = await written()

    const [part] = partsIn('working')
    const step = () => page.$eval(`${DIALOG} [data-slot=item-text]`, (line) => line.textContent.replace(/[\u2068\u2069]/g, '').trim()).catch(() => null)
    await app.dashboard()
    await served.subagents([{ ...part, step: null }])
    await app.comes('while a reply is being written, a subagent starts, and the tile says so', () => app.first('subagents'), '1 working')
    await app.opened('subagents')
    await app.holds('it has told no step yet', await step(), null)
    for (const now of ['Finding the photographs', 'Counting the lower steps', 'Counting the upper steps']) {
      await served.subagents([{ ...part, step: now }])
      await app.comes(`it takes a step, “${now}”, and the opened panel follows`, step, now, 2500)
    }
    await app.looks('a subagent at work while a reply is written')
    await served.subagents([{ ...part, step: 'Counting the upper steps', state: 'done', ended_at: new Date().toISOString() }])
    await app.comes('it ends, and the panel says so and no step', async () => [await app.says(`${DIALOG} [data-testid=panel-says] p`), await step()], ['1 finished', null], 2500)
    await app.closed()
    await app.back()
    const same = () => page.evaluate(() => window.__reply?.isConnected && window.__reply === [...document.querySelectorAll('[data-testid=agent-message]')].at(-1))
    await app.holds('the reply stands as it was, still being written, on the same page, with the conversation never read again', [await written() === before, await isWritten(), await same(), readings], [true, true, true, 0])
    await reply.land()
    await app.comes('and it ends as any other, its words whole', async () => [await isWritten(), (await written()).includes(WORDS_SAID)], [false, true])
  })
}
async function readsCounted(server) {
  await journey([server, MODES[0], FILLED], async (app) => {
    const { page, served } = app
    const parts = partsIn('working', 'working', 'working')
    const STEP = 200
    for (const [view, isOpen] of [['the conversation shown', false], ['the panel of them open', true]]) {
      await served.subagents(parts)
      if (isOpen) {
        await app.dashboard()
        await app.comes('three are at work', () => app.first('subagents'), '3 working')
        await app.opened('subagents')
      }
      await sleep(1500)
      const before = app.reads()
      const began = Date.now()
      let told = 0
      for (let turn = 1; turn * STEP <= 10000; turn += 1) {
        for (const [at, part] of parts.entries()) {
          parts[at] = { ...part, step: `Reading page ${turn}` }
          await served.subagents(parts)
          told += 1
        }
        await sleep(Math.max(0, began + turn * STEP - Date.now()))
      }
      const took = Date.now() - began
      await sleep(1500)
      const reads = app.reads() - before
      console.log(`with ${view}, on ${server.name}: ${told} steps told in ${(took / 1000).toFixed(1)} s, and the dashboard read ${reads} times`)
      record(`${app.where}: with ${view}, three subagents that each take a step every ${STEP} ms for ten seconds have the dashboard read at least nine times and eleven at the most`, reads >= 9 && reads <= 11 && took < 10400, `${reads} reads of ${told} steps in ${took} ms`)
      if (isOpen) await app.holds('and the last step of each is the one that is shown', await page.$$eval(`${DIALOG} [data-slot=item-text]`, (lines) => lines.map((line) => line.textContent.replace(/[\u2068\u2069]/g, '').trim())), parts.map(({ step }) => step))
    }
  })
}

// 12. A connection lost before the last change was read. Chrome keeps open the
// stream of notices of a page that it takes offline, so the server ends that, as
// it ends the oldest once more are opened than it keeps.
async function lostMeanwhile(server) {
  await journey([server, MODES[0], FILLED], async (app) => {
    const { page, served } = app
    const [part] = partsIn('working')
    await served.subagents([part])
    await app.dashboard()
    await app.comes('one is at work', () => app.first('subagents'), '1 working')
    await sleep(1500)
    let isOpen = true
    page.on('requestfinished', (request) => (isOpen &&= new URL(request.url()).pathname !== '/api/notices'))
    const refusals = openRefusals(page, 'net::ERR_INTERNET_DISCONNECTED', '/api/')
    const lose = async () => {
      isOpen = true
      await page.setOfflineMode(true)
      const others = new AbortController()
      for (let each = 0; isOpen && each < 40; each += 1) await (await fetch(`${served.url}/api/notices`, { signal: others.signal })).body.getReader().read()
      others.abort()
    }
    await served.subagents([{ ...part, state: 'done', ended_at: new Date().toISOString() }])
    await sleep(300)
    await lose()
    await sleep(3000)
    await app.holds('one ends just before the connection is lost, and the tile stands as it stood until it is back', [isOpen, await app.first('subagents')], [false, '1 working'])
    await page.setOfflineMode(false)
    await app.comes('and then says that it has ended', () => app.first('subagents'), '1 finished')

    // Opened while it is lost, with nothing changed since.
    await app.back()
    await sleep(1500)
    await lose()
    await app.dashboard()
    await app.comes('opened while the connection is lost, it says that the server is not responding', async () => [isOpen, (await app.says('[data-testid=dashboard-notice] [role=alert]'))?.startsWith(WORDS.silent) ?? null], [false, true])
    const before = app.reads()
    await page.setOfflineMode(false)
    await app.comes('and no longer once it is back, though nothing changed since', () => app.says('[data-testid=dashboard-notice]'), null)
    await sleep(3000)
    await app.holds('and it is read once for that', app.reads() - before, 1)
    refusals.close()
  })
}

// What the server has of the last message of the user's: its text, and what it
// read of its quotes.
const asSent = async (served) => [(await served.read()).messages.find(({ sender }) => sender === 'user').text, await served.quoted()]
const quoteOf = (number, revision = 1, panel = 'queue') => ({ panel, number, revision })
const [NIGHT, MAP, LIST] = ASKED.map(({ question }) => question)
const asking = { ...said(), outputs: made(), updates: true }
const withAsked = (asked = ASKED) => async (served) => void (await served.queue({ asked }))

// 13. A question answered, in each way.
async function answering(server, mode) {
  await journey([server, mode, asking, withAsked()], async (app) => {
    const { page, served } = app
    await app.comes('three wait', app.button, [WORDS.open(3), '3'])
    await app.quote('queue', NIGHT)
    await app.holds('a question pressed on its tile brings the conversation back, quoted, with the caret in its answer and the message\'s own field given way, and nothing to send yet', await app.box(), { quoted: [[NIGHT, '']], own: null, sends: false, caret: [0, 0] })
    await app.looks('one quoted, the agent\'s answer offered')
    await app.press('[data-testid=quoted-suggestion]')
    const suggested = ASKED[0].recommendation
    await app.comes('what is suggested is one press away, with the caret at its end', app.box, { quoted: [[NIGHT, suggested]], own: null, sends: true, caret: [0, suggested.length] })
    await app.looks('one answered by the suggestion')
    await page.keyboard.type(', if it is dry')
    await served.presenting({ words: 'It is arranged.' })
    await app.send()
    const answer = `${suggested}, if it is dry`
    await app.holds('changed and sent, its text and its quotes are the server\'s', await asSent(served), [`> ${NIGHT}\n${answer}`, [quoteOf(1)]])
    await app.holds('sent, the box is empty, with the message\'s own field back', { ...await app.box(), caret: null }, { quoted: [], own: '', sends: false, caret: null })
    await app.holds('the bubble draws the question as a quotation, over the answer', await page.evaluate((said) => { const all = [...document.querySelectorAll(`${said} [data-testid=user-text]`)].at(-1); return [all.querySelector('blockquote').textContent.trim(), all.lastElementChild.textContent.trim()] }, SAID), [NIGHT, answer])
    await app.looks('one sent, over its answer')
    if (!server.scripted) await app.comes('the number on the button is one less, with no reload', app.button, [WORDS.open(2), '2'])

    await app.dashboard()
    const stands = [[MAP, 'asked', null], [LIST, 'asked', null], [NIGHT, 'answered', WORDS.answered]]
    await app.comes('on its tile the question is answered, after those that wait, and cannot be pressed', () => app.stand(tileOf('queue')), stands)
    await app.looks('the question once it is answered, on its tile')
    await app.opened('queue')
    await app.holds('and so in its panel', [await app.stand(DIALOG), await page.$$eval(`${DIALOG} [data-slot=block-question] button`, (all) => all.length)], [stands, 2])
    await app.looks('the question once it is answered, in its panel')
    await app.press(await app.asked(LIST, DIALOG))
    await page.waitForFunction((dialog) => !document.querySelector(dialog), {}, DIALOG)
    await sleep(TAKES)
    await app.comes('a question pressed in its panel closes it, and is quoted alike; one with nothing suggested has its field alone', async () => [await app.box(), Boolean(await page.$('[data-testid=quoted-suggestion]'))], [{ quoted: [[LIST, '']], own: null, sends: false, caret: [0, 0] }, false])
    await page.keyboard.type('A raincoat.')
    await app.looks('one answered in the user\'s own words')
    await app.send()
    await app.holds('answered in the user\'s own words, it is sent as they are', await asSent(served), [`> ${LIST}\nA raincoat.`, [quoteOf(3)]])
  })
}

async function several(server, mode) {
  await journey([server, mode, asking, withAsked()], async (app) => {
    const { page, served } = app
    await app.quote('queue', NIGHT)
    await page.keyboard.type('Tuesday, after')
    await app.quote('queue', MAP)
    await app.holds('a second question, taken from the page while the first is half answered, is quoted after it, and the first is as it was', await app.box(), { quoted: [[NIGHT, 'Tuesday, after'], [MAP, '']], own: null, sends: true, caret: [1, 0] })
    await app.looks('two quoted, one still to answer')
    await app.dashboard()
    await app.comes('on the dashboard both are marked as in the message', () => app.stand(tileOf('queue')), [[NIGHT, 'quoted', WORDS.quoted], [MAP, 'quoted', WORDS.quoted], [LIST, 'asked', null]])
    await app.looks('two questions in the message, on their tile')
    await app.press(await app.asked(NIGHT, tileOf('queue')))
    await page.waitForFunction((dashboard) => !document.querySelector(dashboard), {}, DASHBOARD)
    await sleep(TAKES)
    await app.holds('a second press on one goes back to its answer, and changes nothing', await app.box(), { quoted: [[NIGHT, 'Tuesday, after'], [MAP, '']], own: null, sends: true, caret: [0, 14] })
    await page.keyboard.type(' the rain')
    await app.press('[data-testid=quoted]:nth-child(2) textarea')
    await page.keyboard.type('Yes, on the thicker paper')
    await app.looks('two answered')
    await served.presenting({ words: 'Both are done.' })
    await app.send()
    await app.holds('two are sent as one message, each question over its answer', await asSent(served), [`> ${NIGHT}\nTuesday, after the rain\n\n> ${MAP}\nYes, on the thicker paper`, [quoteOf(1), quoteOf(2)]])
    await app.looks('two sent, each over its answer')

    await served.queue({ settled: [1, 2], asked: [ASKED[0], { kind: 'answer', question: 'Which train?' }] })
    if (mode.size === 'desktop') await page.mouse.move(0, 0)
    for (const question of [NIGHT, LIST, 'Which train?']) await app.quote('queue', question)
    await page.keyboard.type('The early one')
    await app.press('[data-testid=quoted]:nth-child(1) [data-testid=quoted-suggestion]')
    // Words of the user's own besides, of a message that is about one more thing.
    await app.press('[data-testid=quoted]:nth-child(2) [data-testid=quoted-words]')
    await served.presenting({ words: 'Noted.' })
    await app.send()
    await app.holds('with a third left empty, that one is in neither the text nor the quotes, and stays in the box with the caret in it', [await asSent(served), await app.box()], [
      [`> ${NIGHT}\nTuesday at 20:00\n\n> Which train?\nThe early one`, [quoteOf(4), quoteOf(5)]],
      { quoted: [[LIST, '']], own: null, sends: false, caret: mode.size === 'desktop' ? [0, 0] : (await app.box()).caret },
    ])
    await app.looks('one left empty stays')
  })
}

// 14. The box, with what is quoted in it.
async function takenOut(server, mode) {
  await journey([server, mode, asking, withAsked([ASKED[0], { ...ASKED[1], question: LONG }])], async (app) => {
    const { page } = app
    const cross = (at) => `[data-testid=quoted]:nth-child(${at}) [data-testid=quoted-remove]`
    await page.click('#composer-text')
    await page.keyboard.type('And the trains?')
    await app.quote('queue', NIGHT)
    await app.holds('words already typed stay the message\'s own, and the field with them', await app.box(), { quoted: [[NIGHT, '']], own: 'And the trains?', sends: true, caret: [0, 0] })
    await app.looks('one quoted beside words of the message\'s own')
    await page.keyboard.type('Friday, once the shop is shut')
    await app.press(cross(1))
    const both = 'And the trains?\nFriday, once the shop is shut'
    await app.comes('the cross takes a question out, and leaves what the user wrote under it in the message\'s own field, after what stands there, with the caret behind it', app.box, { quoted: [], own: both, sends: true, caret: ['own', both.length] })
    await app.looks('one taken out again, own words stay')
    await page.$eval('#composer-text', (field) => field.select())
    await page.keyboard.press('Backspace')
    await app.quote('queue', NIGHT)
    await app.press('[data-testid=quoted-suggestion]')
    await app.press(cross(1))
    await app.comes('a suggestion that nobody changed goes with its question', async () => ({ ...await app.box(), caret: null }), { quoted: [], own: '', sends: false, caret: null })

    await app.quote('queue', LONG)
    const words = () => page.$eval('[data-testid=quoted-words]', (each) => [each.localName, each.getAttribute('aria-expanded'), Math.round(each.querySelector('bdi').getBoundingClientRect().height / parseFloat(getComputedStyle(each).lineHeight))])
    await app.comes('a long question is cut at two lines', async () => (await words())[2], 2)
    await app.looks('a long question')
    // On a desktop two lines are all it takes.
    if (mode.size === 'phone') {
      await app.press('[data-testid=quoted-words]')
      const [, isWhole, lines] = await words()
      await app.holds('a press shows it whole', [isWhole, lines > 2], ['true', true])
      await app.looks('a long question, whole')
    } else await app.holds('one that two lines hold is no control', (await words())[0], 'span')
  })
}
const LONG = 'The boat can leave from the old harbour or from the new one, and only the second of them sells its tickets on the day itself, so from which of the two do you want to start?'

// Panels that no server has, of random names, each of whose questions has a
// number of the queue's.
const strangeOf = (count) => {
  const name = `x${randomUUID().slice(0, 8)}`
  return { id: `${name}:${name} ${name}`, title: `The ${name}`, items: Array.from({ length: count }, (_, at) => ({ number: at + 1, revision: 7 + at, asks: 'answer', question: `${name}, number ${at + 1}?`, suggestion: at % 2 ? null : 'As you think best', why: null, file: null, time: new Date(NOW).toISOString(), answered: false })) }
}
async function ofAnyPanel(server, mode) {
  const strange = strangeOf(3)
  await journey([server, mode, asking, async (served) => {
    served.stub.state.asking = [strange]
    await served.queue({ asked: ASKED })
  }], async (app) => {
    const { page, served } = app
    const [{ question }] = strange.items
    await app.quote('queue', NIGHT)
    await app.quote(strange.id, question)
    await app.dashboard()
    await app.comes('a question of a panel of a random name is marked there, and none of its number elsewhere is but the one that is quoted', async () => [(await app.stand(tileOf(strange.id))).map(([, state]) => state), (await app.stand(tileOf('queue'))).map(([, state]) => state)], [['quoted', 'asked', 'asked'], ['quoted', 'asked', 'asked']])
    await app.back()
    await app.press('[data-testid=quoted]:nth-child(2) textarea')
    await page.keyboard.type('The second')
    await app.send()
    await app.holds('answered alone, it is sent by its panel, its number and its revision, and the other of its number stays', [await asSent(served), (await app.box()).quoted], [[`> ${question}\nThe second`, [quoteOf(1, 7, strange.id)]], [[NIGHT, '']]])
    await app.dashboard()
    await app.comes('and it alone is answered', async () => [(await app.stand(tileOf(strange.id))).map(([, state]) => state), (await app.stand(tileOf('queue'))).map(([, state]) => state)], [['asked', 'asked', 'answered'], ['quoted', 'asked', 'asked']])
    await app.back()

    // The eleventh.
    served.stub.state.asking = [strangeOf(10)]
    const [{ id, items }] = served.stub.state.asking
    for (const { question: each } of items.slice(0, 9)) await app.quote(id, each, true)
    await app.holds('ten are quoted', (await app.box()).quoted.length, 10)
    await app.quote(id, items[9].question, true)
    const { quoted, caret } = await app.box()
    await app.holds('an eleventh is not, and leads to the box all the same, where a sentence says why, with the caret in the field that is written in next', [quoted.length, caret, await app.says('[data-testid=quoted-sentences]')], [10, [9, 0], WORDS.tooMany])
    await app.looks('an eleventh, and why it is not there')
  })
}

// A reply of three bubbles, each as long as one may wait for.
const BUBBLES = ['One moment', 'Then the second', 'And last the third'].map((first) => `${first}, ${'with enough said in it to be waited for, '.repeat(5)}and no more.`)
async function whileReplying(server, mode) {
  await journey([server, mode, { ...asking, paced: true }, withAsked()], async (app) => {
    const { page, served } = app
    const sends = async () => (mode.viewport.hasTouch ? pressSend(page, app.press) : (await page.focus('[data-testid=composer] textarea'), page.keyboard.press('Enter')))
    // What the conversation says last, a bubble at a time, by how each begins.
    const drawn = () => page.$$eval(SAID, (all) => all.at(-1).closest('main').innerText.match(/One moment|Then the second|And last the third|Which night suits dinner\?/g))
    const reply = await served.presenting({ words: BUBBLES.join('\n\n'), held: true })
    await page.click('#composer-text')
    await page.keyboard.type('Is it done?')
    await sends()
    await app.comes('a reply begins, its first bubble alone', drawn, ['One moment'])
    await app.quote('queue', NIGHT)
    await app.press('[data-testid=quoted-suggestion]')
    await app.comes('while a reply is written a question is quoted and answered, and only sending waits', async () => ({ ...await app.box(), caret: null }), { quoted: [[NIGHT, 'Tuesday at 20:00']], own: null, sends: false, caret: null })
    await reply.land()
    await app.comes('once the reply is whole it can be sent', async () => (await app.box()).sends, true)
    const held = await drawn()
    await sends()
    await app.comes('though its last bubbles are held still, which are then drawn before it', async () => [held.length < 3, await drawn()], [true, ['One moment', 'Then the second', 'And last the third', NIGHT]])
  })
}

// One, three and ten quoted at the widths of phones, over a keyboard and
// without it, and in text twice as large: what is out of reach or past a side.
const KEYBOARD = 300
const TEN = Array.from({ length: 10 }, (_, at) => ({ kind: at % 3 === 1 ? 'review' : 'answer', question: at % 3 === 2 ? `${at + 1}. ${LONG}` : `${at + 1}. Which night suits dinner?`, recommendation: at % 3 === 2 ? 'From the new one, where nothing has to be paid before the day' : 'Tuesday at 20:00', file: at % 3 === 1 ? 'oltrarno-map.png' : null }))
async function inTheBox(server, mode) {
  await journey([server, mode, { ...asking, ...long() }, withAsked(TEN)], async (app) => {
    const { page } = app
    const measured = () => page.evaluate(() => {
      const boxOf = (selector) => document.querySelector(selector)?.getBoundingClientRect()
      const [top, card, row, region, view] = ['[data-testid=top]', '[data-testid=composer-card]', '[data-testid=composer-row]', '[data-testid=composer-quoted]', 'main[data-testid=conversation-view]'].map(boxOf)
      const height = window.innerHeight
      const at = document.activeElement.getBoundingClientRect()
      const isKeyboard = height < 520
      return [
        ...(row.bottom > height + 0.5 || row.top < top.bottom ? [`the row from ${row.top} to ${row.bottom} of ${height}`] : []),
        ...(row.bottom > card.bottom + 0.5 ? [`the row ends ${row.bottom - card.bottom} past the card`] : []),
        ...(card.top - Math.max(top.bottom, view.top) < 24 ? [`${card.top - Math.max(top.bottom, view.top)} of the conversation in sight`] : []),
        ...(isKeyboard && region.height > height / 2 + 0.5 ? [`what is quoted ${region.height} high of ${height}`] : []),
        ...(at.top < region.top - 0.5 || at.bottom > region.bottom + 0.5 ? [`the field with the caret from ${at.top} to ${at.bottom}, in what is quoted from ${region.top} to ${region.bottom}`] : []),
        ...window.e2e.audit().problems,
      ]
    })
    let count = 0
    for (const quoted of [1, 3, 10]) {
      for (; count < quoted; count += 1) await app.quote('queue', `${count + 1}. `, true)
      for (const [width, tall] of [[320, 568], [360, 740], [390, 844], [430, 932]]) {
        for (const keyboard of [false, true]) {
          await page.setViewport({ ...mode.viewport, width, height: tall - (keyboard ? KEYBOARD : 0) })
          await sleep(SETTLED)
          await app.holds(`${quoted} quoted, at ${width}${keyboard ? ', over a keyboard' : ''}: the row in reach and the top and a line of the conversation in sight, the field with the caret whole, ${keyboard ? 'what is quoted at most half of what is seen, ' : ''}every word and control as it is held to and nothing past the side`, await measured(), [])
          if ([320, 390].includes(width)) await page.screenshot({ path: path.join(SHOTS, server.pictures, `dashboard, ${quoted} quoted${keyboard ? ' over a keyboard' : ''}, at ${width}, ${mode.theme}.png`) })
        }
      }
      await page.setViewport(mode.viewport)
      await page.evaluate(() => (document.documentElement.style.fontSize = '200%'))
      for (const width of [320, 390]) {
        await page.setViewport({ ...mode.viewport, width })
        await sleep(SETTLED)
        const past = await page.evaluate(() => { const row = document.querySelector('[data-testid=composer-row]').getBoundingClientRect(); return [...window.e2e.pastTheSide(document.querySelectorAll('[data-testid=composer] *')), ...(row.bottom > window.innerHeight + 0.5 ? [`the row ends at ${row.bottom}`] : [])] })
        await app.holds(`${quoted} quoted, at ${width}, in text of 200%: nothing of the box past the side, and its row in reach`, past, [])
        if (width === 390) await page.screenshot({ path: path.join(SHOTS, server.pictures, `dashboard, ${quoted} quoted in text of 200 per cent, ${mode.theme}.png`) })
      }
      await page.evaluate(() => (document.documentElement.style.fontSize = ''))
      await page.setViewport(mode.viewport)
      await sleep(SETTLED)
    }
  })
  await underAFile(server, mode)
}

// The same under a file and over five lines of the user's own, as a keyboard
// rises, on the smallest phones and in text twice as large too: the row is whole
// whatever is there; the field that has the caret is in view, an answer under the
// last line of its question; and all the rest can be scrolled to. With nothing
// quoted, all of it stands there at once, wherever it did before anything could
// be quoted. Each phone is its width, its height without the keyboard and over
// it, and how large its text is.
const SMALL = [[320, 568, 268], [320, 568, 315], [375, 667, 407], [390, 844, 544], [390, 844, 544, 2], [320, 568, 315, 2], [390, 844, 844]]
// The lowest windows, each its width, its height, how large its text is, and how
// much of the question's last line may be out of view over its answer: none; a
// quarter, which is blank over its letters; or all of it, where the row and a line
// of the answer leave it no room.
const LOW = [[390, 300, 1, 0], [320, 268, 1, 0], [320, 315, 2, 0], [844, 190, 1, 0.25], [812, 175, 1, 1]]
async function underAFile(server, mode) {
  await journey([server, mode, { ...asking, ...long() }, withAsked(TEN)], async (app) => {
    const { page } = app
    await (await page.$('[data-testid=composer-files]')).uploadFile(path.join(scratch, 'notes.md'))
    await page.waitForSelector('[data-testid=tray-item][data-state=arrived]')
    await page.focus('#composer-text')
    await page.keyboard.type('One\nTwo\nThree\nFour\nFive')
    const measured = (isWhole, out = 0) => page.evaluate((isWhole, out) => {
      const boxOf = (what) => (typeof what === 'string' ? document.querySelector(what) : what).getBoundingClientRect()
      const [top, card, row, send, above] = ['top', 'composer-card', 'composer-row', 'composer-send', 'composer-above'].map((name) => boxOf(`[data-testid=${name}]`))
      const at = document.activeElement
      const field = boxOf(at)
      const question = at.closest('[data-testid=quoted]')?.querySelector('[data-testid=quoted-words] bdi')
      const line = (element) => parseFloat(getComputedStyle(element).lineHeight)
      const inView = (from, to) => Math.min(to, above.bottom) - Math.max(from, above.top)
      const scroller = document.querySelector('[data-testid=composer-above]')
      const stood = scroller.scrollTop
      const ends = [[0, () => boxOf('[data-testid=file-tray]').top >= above.top - 0.5], [scroller.scrollHeight, () => boxOf('#composer-text').bottom <= above.bottom + 0.5]].map(([to, isThere]) => ((scroller.scrollTop = to), isThere()))
      scroller.scrollTop = stood
      return [
        ...(ends.includes(false) ? [`scrolled to its beginning and its end, the file and the user's lines are in view: ${ends}`] : []),
        ...(row.bottom > Math.min(window.innerHeight, card.bottom) + 0.5 || send.top < above.bottom - 0.5 || card.top < top.bottom ? [`the row from ${row.top} to ${row.bottom} of ${window.innerHeight}, in a card from ${card.top} to ${card.bottom}`] : []),
        ...(inView(field.top, field.bottom) < Math.min(field.height, line(at)) ? [`the field with the caret from ${field.top} to ${field.bottom}, in view from ${above.top} to ${above.bottom}`] : []),
        ...(question && out < 1 && inView(boxOf(question).bottom - line(question), boxOf(question).bottom) < line(question) * (1 - out) - 0.5 ? [`the last line of its question ends at ${boxOf(question).bottom}, in view from ${above.top} to ${above.bottom}`] : []),
        ...(isWhole && scroller.scrollHeight > scroller.clientHeight ? [`${scroller.scrollHeight - scroller.clientHeight} of it out of view`] : []),
        ...window.e2e.pastTheSide(document.querySelectorAll('[data-testid=composer] *')),
      ]
    }, isWhole, out)
    // Where the line with the caret stands, as far as it is in view: the browser
    // leaves a little of the line's leading below, for which a quarter is allowed.
    const caretsLine = () => page.evaluate(() => {
      const at = document.activeElement
      const [field, above] = [at, document.querySelector('[data-testid=composer-above]')].map((each) => each.getBoundingClientRect())
      const [line, padding] = ['lineHeight', 'paddingTop'].map((name) => parseFloat(getComputedStyle(at)[name]))
      const top = field.top + padding + (at.value.slice(0, at.selectionStart).split('\n').length - 1) * line - at.scrollTop
      const seen = Math.min(top + line, field.bottom, above.bottom) - Math.max(top, field.top, above.top)
      return seen < line * 0.75 ? [`the line with the caret from ${top}, ${seen} of it in view`] : []
    })
    // Each answer, one about a file and one not, as it grows in the lowest windows.
    const asItGrows = async () => {
      for (const [width, height, text, out] of LOW) {
        await page.evaluate((size) => (document.activeElement.blur(), (document.documentElement.style.fontSize = size)), text === 1 ? '' : `${text * 100}%`)
        await page.setViewport({ ...mode.viewport, width, height })
        await sleep(SETTLED)
        for (const at of [2, 3]) {
          const field = `[data-testid=quoted]:nth-child(${at}) textarea`
          const found = []
          await page.focus(field)
          for (let lines = 1; lines <= 8; lines += 1) {
            await page.keyboard.type(lines === 1 ? 'One' : '\nOne more')
            await sleep(60)
            if ([1, 4, 8].includes(lines)) found.push(...[...await measured(false, out), ...await caretsLine()].map((problem) => `${lines} lines: ${problem}`))
          }
          await app.holds(`an answer of one line, four and eight, to question ${at}, at ${width} by ${height}${text === 1 ? '' : `, in text of ${text * 100}%`}: the row whole, the line with the caret in view${out === 1 ? '' : ' and the last line of the question over it'}`, found, [])
          if (at === 2) await page.screenshot({ path: path.join(SHOTS, server.pictures, `dashboard, an answer of eight lines at ${width} by ${height}${text === 1 ? '' : ' in larger text'}, ${mode.theme}.png`) })
          await page.$eval(field, (each) => each.select())
          await page.keyboard.press('Backspace')
        }
      }
      await page.evaluate(() => (document.documentElement.style.fontSize = ''))
    }
    let count = 0
    for (const quoted of [0, 1, 3, 10]) {
      for (; count < quoted; count += 1) await app.quote('queue', `${count + 1}. `, true)
      for (const [where, field] of [['an answer', '[data-testid=quoted]:last-child textarea'], ['the message\'s own field', '#composer-text']].slice(quoted ? 0 : 1)) {
        for (const [width, tall, height, text = 1] of SMALL) {
          await page.evaluate((size) => (document.activeElement.blur(), (document.documentElement.style.fontSize = size)), text === 1 ? '' : `${text * 100}%`)
          await page.setViewport({ ...mode.viewport, width, height: tall })
          await sleep(SETTLED)
          await page.focus(field)
          await page.setViewport({ ...mode.viewport, width, height })
          await sleep(SETTLED)
          const isWhole = !quoted && height > (text === 1 ? 268 : 315)
          await app.holds(`${quoted} quoted under a file and over five lines, the caret in ${where}, at ${width} by ${height}${text === 1 ? '' : `, in text of ${text * 100}%`}: the row whole, the field with the caret in view${where === 'an answer' ? ' under the last line of its question' : ''}, ${isWhole ? 'and all the rest with it' : 'and all the rest to be scrolled to'}`, await measured(isWhole), [])
          await page.screenshot({ path: path.join(SHOTS, server.pictures, `dashboard, ${quoted} quoted beside a file and five lines, the caret in ${where.replace('\'s', '')}, at ${width} by ${height}${text === 1 ? '' : ' in larger text'}, ${mode.theme}.png`) })
        }
        await page.evaluate(() => (document.documentElement.style.fontSize = ''))
      }
      if (quoted === 3) await asItGrows()
      await page.setViewport(mode.viewport)
      await sleep(SETTLED)
    }
    // On the smallest of them, from the user's own lines up, answer by answer,
    // and down again by a press on the card; and each field, of one line, as it
    // takes a new one, before anything is written there.
    const [width, , height] = SMALL[0]
    await page.focus('#composer-text')
    await page.setViewport({ ...mode.viewport, width, height })
    await sleep(SETTLED)
    const found = []
    for (let at = count; at > 0; at -= 1) {
      await page.focus(`[data-testid=quoted]:nth-child(${at}) textarea`)
      await sleep(100)
      found.push(...await measured(false))
    }
    await page.$eval('[data-testid=composer-row]', (row) => row.click())
    await sleep(100)
    found.push(...await measured(false))
    await app.holds('the caret taken from the lines up through ten answers, and by a press on the card to the lines again: each in view, an answer under the last line of its question', found, [])
    const isWithin = () => page.evaluate(() => document.activeElement.getBoundingClientRect().bottom <= document.querySelector('[data-testid=composer-above]').getBoundingClientRect().bottom + 0.5)
    const seen = []
    for (const field of ['[data-testid=quoted]:last-child textarea', '#composer-text']) {
      await page.focus(field)
      await page.$eval(field, (each) => each.select())
      await page.keyboard.type('One')
      for (let line = 0; line < 2; line += 1) {
        await page.keyboard.press('Enter')
        await sleep(100)
        seen.push(await isWithin())
      }
    }
    await app.holds('an answer and the user\'s own lines are in view to their end as they grow by a line', seen, [true, true, true, true])
  })
}

// 15. The file of a quoted question.
async function itsFile(server, mode) {
  const TICKETS = 'Are these the right tickets?'
  const outputs = [...made(), { path: 'tickets.pdf', at: path.join(scratch, 'pdf'), changed: NOW - 70 * HOUR }]
  await journey([server, mode, { ...asking, outputs }, withAsked([ASKED[1], ASKED[2], { ...ASKED[1], question: TICKETS, file: 'tickets.pdf' }, { ...ASKED[1], question: 'And the old ideas?', file: 'ideas.txt' }])], async (app) => {
    const { page, served } = app
    // A share sheet, which headless Chrome has not, where a phone has one.
    await page.evaluate((isPhone) => {
      window.__shared = []
      if (!isPhone) return
      Object.defineProperty(navigator, 'canShare', { configurable: true, value: () => true })
      Object.defineProperty(navigator, 'share', { configurable: true, value: async ({ files }) => void window.__shared.push(...files.map(({ name, type, size }) => [name, type, size > 0])) })
    }, mode.size === 'phone')
    await served.outputGone('ideas.txt')
    for (const question of [MAP, LIST, TICKETS, 'And the old ideas?']) await app.quote('queue', question, true)
    await page.keyboard.type('Keep them')
    const file = (at) => `[data-testid=quoted]:nth-child(${at}) [data-testid=quoted-file]`
    const last = ['And the old ideas?', 'Keep them']
    const stands = async (at) => [await page.evaluate((link) => document.activeElement === document.querySelector(link), file(at)), (await app.box()).quoted[3], await page.$eval(CONVERSATION, (view) => view.checkVisibility())]
    await app.holds('each file is a link named by it, a picture as it is drawn, and one that is gone is none: its mark and its name stand there', await page.$$eval('[data-testid=quoted]', (all) => all.map((each) => [each.querySelector('[data-testid=quoted-file]')?.getAttribute('aria-label').replace(/[\u2068\u2069]/g, '') ?? null, Boolean(each.querySelector('[data-testid=quoted-file] img')), each.querySelector('[data-testid=quoted-file-named]')?.textContent.trim() ?? null])), [['Open oltrarno-map.png', true, null], ['Open packing-list.md', false, null], ['Open tickets.pdf', false, null], [null, false, 'ideas.txt']])
    await app.looks('four quoted, three about a file and one whose file is gone')
    await app.press(file(1))
    await page.waitForSelector('[data-testid=picture-viewer][open]')
    await app.holds('a picture opens in the viewer, at the address that it is drawn from', await page.evaluate((link) => document.querySelector('[data-testid=viewer-picture]').getAttribute('src') === document.querySelector(`${link} img`).getAttribute('src'), file(1)), true)
    await page.keyboard.press('Escape')
    await page.waitForFunction(() => !document.querySelector('[data-testid=picture-viewer][open]'))
    await app.comes('closed, the focus is on that file in the box, and the answers are as they were', () => stands(1), [true, last, true])
    for (const [how, leave] of [['the way back', app.press], ['Escape', () => page.keyboard.press('Escape')]]) {
      await app.press(file(2))
      await page.waitForSelector('[data-testid=reader-view]')
      await page.waitForFunction(() => document.querySelector('[data-testid=reader-view]').textContent.includes('Made for the purpose.'))
      if (how === 'Escape') await app.looks('the file of a quoted question in the reader')
      await goBack(page, leave)
      await app.comes(`a text opens in the reader, and ${how} leads to the box, with the focus on that file and the answers as they were`, () => stands(2), [true, last, true])
    }
    const says = () => app.says('[data-testid=quoted-sentences]')
    if (mode.size === 'desktop') {
      const tab = page.browserContext().waitForTarget((target) => target.url().includes('/api/outputs/tickets.pdf?version='), { timeout: 5000 })
      await app.press(file(3))
      await (await (await tab).page())?.close()
      return app.holds('any other opens in a new tab, where the device shares none', [(await app.box()).quoted[3], await says()], [last, null])
    }
    await app.press(file(3))
    await app.comes('any other goes to the share sheet, where the device has one', () => page.evaluate(() => window.__shared), [['tickets.pdf', 'application/pdf', true]])
    // Its bytes gone meanwhile: a file is read once for as many presses, and so
    // another is read between.
    await served.outputsWritten([{ ...outputs.at(-1), path: 'other.pdf' }])
    await served.queue({ asked: [{ ...ASKED[1], question: 'Or these?', file: 'other.pdf' }] })
    await app.quote('queue', 'Or these?', true)
    await served.outputGone('other.pdf')
    refuse(410, '/api/outputs/other.pdf')
    await app.press(file(5))
    await app.comes('one that cannot be read to be shared says so where the tray\'s sentences stand', says, 'Could not open other.pdf.')
    await app.looks('a file that could not be read to be shared')
    // The name of a file that is gone stands between the question and its answer.
    await page.focus('[data-testid=quoted]:nth-child(4) textarea')
    await page.setViewport({ ...mode.viewport, width: LOW[0][0], height: LOW[0][1] })
    await sleep(SETTLED)
    await page.keyboard.type('\nand\nthe new\nones')
    await sleep(SETTLED)
    await app.holds('in a low window an answer of four lines, with the name of a file that is gone over it, leaves the last line of its question in view', await page.evaluate(() => {
      const [above, field, question] = [document.querySelector('[data-testid=composer-above]'), document.activeElement, document.activeElement.closest('[data-testid=quoted]').querySelector('[data-testid=quoted-words] bdi')].map((each) => each.getBoundingClientRect())
      return [question.bottom - 20 >= above.top - 0.5, field.bottom <= above.bottom + 0.5]
    }), [true, true])
  })
}
async function cameBack(server, mode) {
  await journey([server, mode, asking, withAsked()], async (app) => {
    const { page, served } = app
    const input = await page.$('[data-testid=composer-files]')
    await input.uploadFile(path.join(scratch, 'notes.md'))
    await page.waitForSelector('[data-testid=tray-item][data-state=arrived]')
    await app.quote('queue', NIGHT)
    await app.press('[data-testid=quoted-suggestion]')
    await app.quote('queue', LIST)
    await app.press('[data-testid=quoted]:nth-child(1) [data-testid=quoted-words]')
    // The server forgets a file that no message has named within a day.
    await served.later()
    refuse(400, '/api/messages')
    await pressSend(page, app.press)
    await page.waitForFunction(() => document.querySelector('[data-testid=tray-sentences]')?.textContent.includes('had expired'))
    await page.waitForSelector('[data-testid=tray-item][data-state=arrived]')
    await app.comes('a message that the server refuses for a file it no longer has brings its quotes back as quotes, with their answers, before the one that had stayed, and no raw text', async () => ({ ...await app.box(), caret: null }), { quoted: [[NIGHT, 'Tuesday at 20:00'], [LIST, '']], own: null, sends: true, caret: null })
    await app.looks('a message that came back, its quotes with it')
    const before = await page.$$eval(SAID, (all) => all.length)
    await pressSend(page, app.press)
    await page.waitForFunction((said, count) => document.querySelectorAll(said).length >= count, {}, SAID, before + 2)
    await app.holds('sent again, it is the message it was', await asSent(served), [`> ${NIGHT}\nTuesday at 20:00`, [quoteOf(1)]])
  })
}

// 16. A question rewritten while it stands in the box.
async function rewritten(server, mode) {
  await journey([server, mode, asking, withAsked()], async (app) => {
    const { page, served } = app
    const anew = 'Which evening suits dinner, now that the market is shut?'
    await app.quote('queue', NIGHT)
    await page.keyboard.type('Friday')
    await served.queue({ rewritten: [{ number: 1, kind: 'answer', question: anew, recommendation: 'Thursday' }] })
    await app.dashboard()
    await app.comes('rewritten by the agent while it stands in the box, a question is another on the dashboard, and is not marked', () => app.stand(tileOf('queue')), [[anew, 'asked', null], [MAP, 'asked', null], [LIST, 'asked', null]])
    await app.back()
    await app.holds('and the words in the box are those that the user was shown', (await app.box()).quoted, [[NIGHT, 'Friday']])
    await page.focus('[data-testid=quoted-answer]')
    await app.send()
    await app.holds('sent, it goes with the words and the revision that the user was shown', await asSent(served), [`> ${NIGHT}\nFriday`, [quoteOf(1, 1)]])
    await app.dashboard()
    await app.comes('and the question goes on waiting', () => app.stand(tileOf('queue')), [[anew, 'asked', null], [MAP, 'asked', null], [LIST, 'asked', null]])
    await app.back()
    // Quoted again after it has changed, it takes the old one's place.
    await app.quote('queue', anew)
    await page.keyboard.type('Thursday, then')
    await served.queue({ rewritten: [{ number: 1, kind: 'answer', question: `${NIGHT} Again.`, recommendation: 'Thursday' }] })
    await app.quote('queue', `${NIGHT} Again.`)
    await app.holds('a press on one that has changed since it was quoted puts the new one in its place, and keeps the answer', await app.box(), { quoted: [[`${NIGHT} Again.`, 'Thursday, then']], own: null, sends: true, caret: [0, 14] })
    await app.send()
    await app.holds('and it goes with the new one\'s revision', await asSent(served), [`> ${NIGHT} Again.\nThursday, then`, [quoteOf(1, 3)]])
  })
}

// 17. Two pages of the App, on the real server.
async function onTwoPages(server, mode) {
  await journey([server, mode, asking, withAsked()], async (app) => {
    const { page, served } = app
    const context = await chrome.browser.createBrowserContext()
    const other = await openedIn(context, served, server, mode)
    try {
      for (const on of [app, other]) await on.page.evaluate(() => (window.__same = true))
      await other.dashboard()
      await other.opened('queue')
      await other.page.evaluate((button) => button.focus(), await other.asked(NIGHT, DIALOG))
      await app.quote('queue', NIGHT)
      await app.press('[data-testid=quoted-suggestion]')
      const reply = await served.presenting({ words: 'It is arranged.', held: true, thinking: true })
      if (mode.viewport.hasTouch) await pressSend(page, app.press)
      else await page.keyboard.press('Enter')
      const waiting = [[MAP, 'asked', null], [LIST, 'asked', null], [NIGHT, 'answered', WORDS.answered]]
      await other.comes('answered on one page, the question is answered on the other as soon as the message is heard, in the panel that is open there, whose title has the focus that the question had', async () => [await other.stand(DIALOG), await other.page.evaluate((dialog) => document.activeElement === document.querySelector(`${dialog} h2`), DIALOG)], [waiting, true])
      await other.closed()
      await other.back()
      for (const on of [app, other]) await on.comes('the number on the button is one less, with no reload, while the reply is still to come', async () => [await on.button(), await on.page.evaluate(() => window.__same)], [[WORDS.open(2), '2'], true])
      await reply.speak()
      await reply.land()
      await page.waitForFunction((said) => [...document.querySelectorAll(said)].at(-1).textContent.includes('It is arranged.'), {}, SAID)
      await app.comes('and stays so once the reply is there', app.button, [WORDS.open(2), '2'])

      await served.unreachable()
      await app.quote('queue', LIST)
      await page.keyboard.type('A raincoat')
      if (mode.viewport.hasTouch) await pressSend(page, app.press)
      else await page.keyboard.press('Enter')
      await page.waitForFunction(() => [...document.querySelectorAll('button')].some((each) => each.textContent.trim() === 'Resend'))
      for (const on of [app, other]) await on.comes('a message that gets no reply leaves its question waiting again, on both pages', on.button, [WORDS.open(2), '2'])
      await other.dashboard()
      await other.comes('as it stands on its tile', () => other.stand(tileOf('queue')), [[MAP, 'asked', null], [LIST, 'asked', null], [NIGHT, 'answered', WORDS.answered]])
      await other.back()
      await page.evaluate(() => [...document.querySelectorAll('button')].find((each) => each.textContent.trim() === 'Resend').click())
      for (const on of [app, other]) await on.comes('sent again, it brings its quote again, and the question is answered on both', on.button, [WORDS.open(1), '1'])
      await app.holds('the message is the one it was', await asSent(served), [`> ${LIST}\nA raincoat`, [quoteOf(3)]])
    } finally {
      await context.close()
    }
  })
}

// 18. The second tap of a double tap.
async function doubleTaps(server, mode) {
  await journey([server, mode, { ...asking, ...long() }, async (served, given) => (await filledFurther(served, given), await withAsked()(served))], async (app) => {
    const { page } = app
    const views = () => page.evaluate((conversation, dashboard, dialog) => ({ conversation: document.querySelector(conversation).checkVisibility(), dashboard: Boolean(document.querySelector(dashboard)), panel: Boolean(document.querySelector(dialog)), agent: Boolean(document.querySelector('[data-testid=agent-dialog][open]')) }), CONVERSATION, DASHBOARD, DIALOG)
    // Tried again where the machine was late with the second tap.
    const inTime = async (selector, before, how) => {
      for (let tries = 0; tries < 5; tries += 1) {
        await before()
        const on = await tapTwice(page, selector, how)
        if (on !== null) return on
      }
      return null
    }
    const [onDashboard, inConversation] = [{ conversation: false, dashboard: true, panel: false, agent: false }, { conversation: true, dashboard: false, panel: false, agent: false }]
    const toConversation = async () => {
      while (await page.$(`${DIALOG}, [data-testid=agent-dialog][open]`)) await page.keyboard.press('Escape'), await sleep(TAKES)
      if (await page.$(DASHBOARD)) await app.back()
    }
    const toDashboard = async () => (await toConversation(), await app.dashboard())
    const onTile = await inTime(BUTTON, toConversation)
    await app.holds('a double tap on the dashboard\'s button, with a tile under the thumb, brings the dashboard and opens no panel', [Boolean(onTile), await views()], [true, onDashboard])
    console.log(`${app.where}: the second tap on the button fell on ${onTile}`)
    await app.holds('a double tap on the circle, where the agent stands, brings the conversation and does not open the agent\'s dialog', [await inTime(BACK, toDashboard), await views()], ['open-agent', inConversation])
    if (!server.scripted) {
      // Where the panel that was left is shown no more. Over one that opens again
      // the second tap is for the guard of the kit's own dialog to take.
      const left = '#back-to-conversation'
      const toReader = async () => {
        await app.served.shows('files', true)
        await toDashboard()
        await app.opened('files')
        await app.press(linkOf('florence-itinerary.md'))
        await page.waitForSelector(left)
        await sleep(TAKES)
        const before = app.reads()
        await app.served.shows('files', false)
        for (const until = Date.now() + 5000; app.reads() === before && Date.now() < until; ) await sleep(40)
        await sleep(SETTLED)
      }
      await app.holds('a double tap on the reader\'s circle, where the dashboard\'s own comes under the finger, brings the dashboard and does not leave it', [await inTime(left, toReader), await views()], ['dashboard-back', onDashboard])
    }
    const QUESTION = `${tileOf('queue')} [data-slot=block-question] button`
    const on = await inTime(QUESTION, async () => (await toDashboard(), await page.$eval(QUESTION, (button) => button.scrollIntoView({ block: 'center' }))))
    await app.holds('a double tap on a question brings its answer once, and presses nothing there', [on !== null, await views(), (await app.box()).quoted], [true, inConversation, [[NIGHT, '']]])
    const LAST = '[data-testid=quoted]:last-child [data-testid=quoted-remove]'
    const bothAnswered = async () => {
      // Once one is sent, the agent asks it anew.
      if (!(await app.box()).quoted.length) await app.served.queue({ asked: [ASKED[0]] })
      for (const question of [NIGHT, MAP]) if (!(await app.box()).quoted.some(([words]) => words === question)) await app.quote('queue', question)
      while (await page.$('[data-testid=quoted-suggestion]')) await app.press('[data-testid=quoted-suggestion]'), await sleep(SETTLED)
    }
    const crossed = await inTime(LAST, bothAnswered)
    await app.holds('a double tap on the last question\'s cross takes out that one alone, though the cross of the one above it comes under the finger', [crossed, (await app.box()).quoted], ['quoted-remove', [[NIGHT, 'Tuesday at 20:00']]])
    await app.served.presenting({ words: 'It is arranged.' })
    const sends = await inTime(LAST, bothAnswered, { gap: 200, second: '[data-testid=composer-send]' })
    await app.comes('Send pressed 200 ms after a cross, in the row, which stays where it was, sends the message with what is left', async () => [sends, (await app.box()).quoted, (await asSent(app.served))[0]], ['composer-send', [], `> ${NIGHT}\nTuesday at 20:00`])
  })
}

// 19. The memory updated while the user writes, and once the user has left.
async function whileUpdating(server, mode) {
  // An update held while the user does something in the box, and what is typed
  // once it has ended.
  const updating = (meanwhile, then, what, meant) => journey([server, mode, asking, withAsked()], async (app) => {
    const { page } = app
    let end = null
    const hold = (request) => (new URL(request.url()).pathname === '/api/new-session' ? (end = () => request.continue()) : request.continue())
    await meanwhile.before?.(app)
    await page.setRequestInterception(true)
    page.on('request', hold)
    await app.press('#update-now')
    await app.press('#update-go')
    for (const until = Date.now() + 5000; !end && Date.now() < until; ) await sleep(20)
    await meanwhile.during(app)
    await end()
    await page.waitForFunction(() => !document.querySelector('#update-now'))
    await sleep(SETTLED)
    await page.keyboard.type(then)
    page.off('request', hold)
    await page.setRequestInterception(false)
    await app.holds(what, await app.box(), meant)
  })
  await updating({
    before: async (app) => { for (const question of [NIGHT, MAP]) await app.quote('queue', question) },
    during: async (app) => { await app.press('[data-testid=quoted]:nth-child(1) textarea'); await app.page.keyboard.type('Friday, ') },
  }, 'after nine', 'the memory\'s update ends while the first of two is being answered, and the rest of the answer goes there too', { quoted: [[NIGHT, 'Friday, after nine'], [MAP, '']], own: null, sends: true, caret: [0, 18] })
  await updating({
    during: async (app) => {
      await app.press('#composer-text')
      await app.page.keyboard.type('We leave on Monday.')
      for (let back = 0; back < 'leave on Monday.'.length; back += 1) await app.page.keyboard.press('ArrowLeft')
      await app.press(CONVERSATION)
      await app.holds('a press on the conversation takes the caret out of the box', typeof (await app.box()).caret, 'string')
    },
  }, 'all ', 'the update ends once the user has pressed outside the box in the middle of a sentence, and what is typed next goes where the caret stood', { quoted: [], own: 'We all leave on Monday.', sends: true, caret: ['own', 7] })
}

// 20. A file in an opened panel. Five of them, as many as the server's own list
// holds, the newest first; what each panel's row says, a line at a time, and
// whether it is a link; and what is over the page.
const READER = '[data-testid=reader-view]'
const VIEWER = '[data-testid=picture-viewer][open]'
const [CHART, TIMES, COSTS, FEES, PHOTOS] = ['harbour-plan.png', 'ferry-times.md', 'papers/sail-costs.csv', 'mooring-fees.pdf', 'harbour-photos.zip']
const drawing = await chrome.browser.newPage()
await drawing.setViewport({ width: 900, height: 540 })
for (const [name, turn] of [['chart', 0], ['chart again', 120]]) {
  await drawing.setContent(`<style>body{margin:0}svg{display:block;width:900px;height:540px;filter:hue-rotate(${turn}deg)}</style>${await readFile(new URL('./kit/block-picture.svg', import.meta.url), 'utf8')}`)
  await writeFile(path.join(scratch, name), await drawing.screenshot({ type: 'png' }))
}
await drawing.close()
await writeFile(path.join(scratch, 'times'), `# The ferries\n\n${Array.from({ length: 12 }, (_, at) => `- The ${at + 7}:15, from the ${at % 2 ? 'old' : 'new'} quay.`).join('\n')}\n`)
await writeFile(path.join(scratch, 'costs'), 'what,cost\nsail,120\nrope,14\n')
const KINDS = [[CHART, 1, 'chart'], [FEES, 2, 'pdf'], [PHOTOS, 3, 'archive'], [COSTS, 4, 'costs'], [TIMES, 5, 'times']]
const listed = (files) => files.map(([where, hours, bytes, more]) => ({ path: where, at: path.join(scratch, bytes), changed: NOW - hours * HOUR, ...more }))
const linkOf = (where) => `${DIALOG} a[data-key="${where}"]`
const nameOf = (where) => where.split('/').at(-1)
const sizeOf = async (bytes) => {
  const { size } = await stat(path.join(scratch, bytes))
  return size < 1024 ? `${size} bytes` : `${Math.round(size / 1024)} KB`
}
const ONLY_KINDS = 'Only JPEG, PNG and WebP images, PDFs and UTF-8 text files can be opened here.'
const [NOT_READ, GONE_FILE] = ['The server cannot read this file, so it cannot be opened here.', 'No longer on the server']

// What an App does with the files of an opened panel.
function filesOf(app, { size, viewport }) {
  const { page } = app
  const it = {
    rows: () => page.$$eval(`${DIALOG} [data-slot=block-list] li`, (rows) => rows.map((row) => [row.querySelector('a') ? 'link' : row.dataset.state ?? 'words', ...[...row.querySelector('[data-slot=item-content]').children, ...row.querySelectorAll('[role=alert]')].map((line) => line.textContent.replace(/[\u2068\u2069]/g, '').trim())])),
    // Whether the panel is open; how far it and the page are scrolled; and what
    // has the focus: a file's row, by its path, the panel's title or anything
    // else.
    stands: () => page.evaluate((dialog, dashboard) => {
      const [panel, at] = [document.querySelector(dialog), document.activeElement]
      return { open: Boolean(panel?.open), page: Math.round(document.querySelector(dashboard)?.scrollTop ?? -1), panel: Math.round(panel?.querySelector('[data-testid=panel-body]').scrollTop ?? -1), focus: at === panel?.querySelector('h2') ? 'its title' : at.dataset.key ?? at.dataset.testid ?? at.localName }
    }, DIALOG, DASHBOARD),
    over: () => page.evaluate((viewer, reader) => [document.querySelector(viewer) && 'the viewer', document.querySelector(reader) && 'the reader'].filter(Boolean), VIEWER, READER),
    view: async (where) => {
      await app.press(linkOf(where))
      await page.waitForSelector(VIEWER)
    },
    read: async (where, words) => {
      await app.press(linkOf(where))
      await page.waitForFunction((reader, words) => document.querySelector(reader)?.textContent.includes(words), {}, READER, words)
      await sleep(SETTLED)
    },
    // The two ways out of the reader, and of the viewer.
    WAYS: [['the circle', () => goBack(page, app.press)], ['Escape', () => goBack(page, () => page.keyboard.press('Escape'))]],
    CLOSES: [['its control', () => app.press(`${VIEWER} [data-testid=viewer-close]`)], ['Escape', () => page.keyboard.press('Escape')]],
    viewed: () => page.waitForFunction((viewer) => !document.querySelector(viewer), {}, VIEWER),
    // A share sheet, which headless Chrome has not, where a phone has one.
    shares: () => page.evaluate((isPhone) => {
      window.__shared = []
      if (!isPhone) return
      Object.defineProperty(navigator, 'canShare', { configurable: true, value: () => true })
      Object.defineProperty(navigator, 'share', { configurable: true, value: async ({ files }) => void window.__shared.push(...files.map(({ name, type, size }) => [name, type, size > 0])) })
    }, size === 'phone'),
    // What of a row is too faint on what is drawn behind it, from pixels: a row
    // that is pressed is shaded over its words too, and so is each ink of it.
    faint: async (row) => {
      const shade = await page.$$eval(`${row} a`, (links) => links.map((link) => getComputedStyle(link, '::after').backgroundColor.match(/[\d.]+/g).map(Number)).find(([, , , share = 1]) => share > 0) ?? [0, 0, 0, 0])
      const shaded = ({ ink, ...each }) => ({ ...each, ink: [...[0, 1, 2].map((at) => ink[at] * (1 - shade[3]) + shade[at] * shade[3]), ink[3]] })
      const inks = await leastUnder(page, (await inksOff(page, row)).map(shaded))
      await inksBack(page, row)
      return inks.length ? inks.filter(({ ratio, held }) => !(ratio >= held)).map(({ name, ratio }) => `${name} at ${ratio.toFixed(2)}`) : ['nothing was read']
    },
    // What is wrong at each width a phone may have, and in larger text, or at
    // this width alone.
    sides: async () => {
      const found = []
      for (const [width, text] of size === 'phone' ? [[320], [360], [390], [430], [320, '200%'], [390, '200%']] : [[viewport.width], [viewport.width, '200%']]) {
        await page.evaluate((text) => (document.documentElement.style.fontSize = text), text ?? '')
        await page.setViewport({ ...viewport, width })
        await sleep(SETTLED)
        found.push(...await page.evaluate((dialog, where) => {
          const root = document.querySelector(dialog)
          const links = [...root.querySelectorAll('a')].map((link) => link.getBoundingClientRect())
          return [...window.e2e.audit().problems, ...window.e2e.pastTheSide(root.querySelectorAll('*')), ...links.filter(({ width, height }) => width < 44 || height < 44).map(({ width, height }) => `a file ${width} by ${height}`)].map((what) => `${where}: ${what}`)
        }, DIALOG, `at ${width}${text ? `, in text of ${text}` : ''}`))
      }
      await page.evaluate(() => (document.documentElement.style.fontSize = ''))
      await page.setViewport(viewport)
      await sleep(SETTLED)
      return found
    },
  }
  return it
}

async function eachKind(server, mode) {
  await journey([server, mode, { ...FILLED, outputs: listed(KINDS) }, filled], async (app) => {
    const { page } = app
    const files = filesOf(app, mode)
    await files.shares()
    await app.dashboard()
    await app.holds('on its tile a file is no link', await page.$$eval(`${tileOf('files')} a`, (links) => links.length), 0)
    await app.opened('files')
    await app.comes('opened, each file says its kind and its size and is a link, and one that does not open says why and is none', files.rows, [
      ['link', CHART, `PNG image · ${await sizeOf('chart')}`],
      ['link', FEES, `PDF · ${await sizeOf('pdf')}`],
      ['lost', PHOTOS, ONLY_KINDS],
      ['link', nameOf(COSTS), `CSV · ${await sizeOf('costs')}`],
      ['link', TIMES, `Markdown · ${await sizeOf('times')}`],
    ])
    await page.waitForFunction((link) => document.querySelector(`${link} img`)?.naturalWidth > 0, {}, linkOf(CHART))
    await app.looks('files in an opened panel')
    await app.holds('its files at the widths of phones and in text twice as large: every word at 4.5 to 1, every control 44 by 44, nothing past the side', await files.sides(), [])

    // Each row's words and marks, as it stands, pressed, and with the focus of
    // the keyboard; and its shade and its ring are seen.
    const row = `${DIALOG} li:has(${linkOf(TIMES).replace(`${DIALOG} `, '')})`
    const drawn = () => page.$eval(linkOf(TIMES), (link) => { const { backgroundColor, outlineStyle } = getComputedStyle(link, '::after'); return [backgroundColor !== 'rgba(0, 0, 0, 0)', outlineStyle === 'solid'] })
    const faint = await files.faint(`${DIALOG} [data-slot=block-list]`)
    const seen = [await drawn()]
    await page.hover(linkOf(TIMES))
    await page.mouse.down()
    await sleep(SETTLED)
    seen.push(await drawn())
    faint.push(...(await files.faint(row)).map((what) => `pressed, ${what}`))
    await app.looks('a file of an opened panel pressed')
    // Let go of elsewhere it opens nothing.
    await page.mouse.move(0, 0)
    await page.mouse.up()
    await page.$eval(linkOf(TIMES), (link) => (link.blur(), link.focus({ focusVisible: true })))
    await sleep(SETTLED)
    seen.push(await drawn())
    faint.push(...(await files.faint(row)).map((what) => `in focus, ${what}`))
    await app.looks('a file of an opened panel with the focus of the keyboard')
    await app.holds('its files, from pixels, at rest, pressed and in focus; a press shades the whole of a row, and the focus of a key rings it', [faint, seen, await files.over()], [[], [[false, false], [true, false], [false, true]], []])

    for (const [how, close] of files.CLOSES) {
      await files.view(CHART)
      await app.holds('a picture opens in the viewer over the panel, at the address that it is drawn from and its row leads to', await page.evaluate((viewer, link) => [document.querySelector(`${viewer} [data-testid=viewer-picture]`).getAttribute('src') === document.querySelector(link).getAttribute('href'), document.querySelector(`${link} img`).getAttribute('src') === document.querySelector(link).getAttribute('href')], VIEWER, linkOf(CHART)), [true, true])
      if (how === 'Escape') await app.looks('a picture of an opened panel in the viewer')
      await close()
      await files.viewed()
      await app.comes(`the viewer closed by ${how}, the panel is open still, with the focus on the picture's row`, files.stands, { open: true, page: 0, panel: 0, focus: CHART })
    }
    await page.keyboard.press('Escape')
    await app.comes('and the next Escape closes the panel, with the focus on its tile', async () => [Boolean(await page.$(DIALOG)), await app.focused(), Boolean(await page.$(DASHBOARD))], [false, 'files', true])
    await app.opened('files')

    for (const [where, words] of [[TIMES, 'from the new quay'], [COSTS, 'rope']]) {
      for (const [how, leave] of files.WAYS) {
        await files.read(where, words)
        const way = await page.$eval('#back-to-conversation', (circle) => [circle.getAttribute('aria-label'), circle.textContent.trim()])
        if (where === TIMES && how === 'Escape') await app.looks('a file of an opened panel in the reader')
        await leave()
        await app.comes(`${nameOf(where)} opens in the reader, whose way back is named for the dashboard, and ${how} leads to its row in the panel, open again`, async () => [way, await files.over(), await files.stands()], [['Back to the dashboard', ''], [], { open: true, page: 0, panel: 0, focus: where }])
      }
    }
    await app.looks('the panel as the way back leaves it')

    if (mode.size === 'desktop') {
      const tab = page.browserContext().waitForTarget((target) => target.url().includes(`/api/outputs/${FEES}?version=`), { timeout: 5000 })
      await app.press(linkOf(FEES))
      await (await (await tab).page())?.close()
      await app.holds('a PDF opens in a new tab, where the device shares none, with the panel still open', [await files.stands(), await files.over()], [{ open: true, page: 0, panel: 0, focus: FEES }, []])
    } else {
      await app.press(linkOf(FEES))
      await app.comes('a PDF goes to the share sheet, where the device has one, with the panel still open', async () => [await page.evaluate(() => window.__shared), await files.stands()], [[[FEES, 'application/pdf', true]], { open: true, page: 0, panel: 0, focus: FEES }])
    }
    await app.press(`${DIALOG} li:nth-child(3)`)
    await app.holds('a press on a file that does not open does nothing', [await files.over(), (await files.stands()).open], [[], true])
    await app.closed()
    await app.back()
  })
}

// Those that do not open, with one that is gone where the server is the stub,
// whose list keeps it; and one that cannot be read to be shared.
async function notOpened(server, mode) {
  const lost = path.join(scratch, `lost-${randomUUID()}`)
  await copyFile(path.join(scratch, 'words'), lost)
  const outputs = [...listed([[FEES, 1, 'pdf'], ['old-fees.pdf', 2, 'pdf'], [PHOTOS, 3, 'archive'], ['locked-notes.md', 4, 'words', { unreadable: true }]]), ...(server.scripted ? [{ path: 'lost-notes.md', at: lost, changed: NOW - 5 * HOUR }] : [])]
  await journey([server, mode, { ...FILLED, outputs }, filled], async (app) => {
    const { page, served } = app
    const files = filesOf(app, mode)
    await files.shares()
    await rm(lost)
    await app.dashboard()
    await app.opened('files')
    const shut = [['lost', PHOTOS, ONLY_KINDS], ['lost', 'locked-notes.md', NOT_READ], ...(server.scripted ? [['lost', 'lost-notes.md', GONE_FILE]] : [])]
    await app.comes(`a file refused for its kind, one that the server cannot read${server.scripted ? ' and one that is gone' : ''} each say why, and are no link`, async () => (await files.rows()).slice(2), shut)
    await app.looks('files that do not open')
    await app.holds('their words and marks from pixels, and their sides', [await files.faint(`${DIALOG} [data-slot=block-list]`), await files.sides()], [[], []])
    if (mode.size === 'phone') {
      const said = async () => (await files.rows()).slice(0, 2).map((row) => row.slice(3))
      await served.outputGone('old-fees.pdf')
      refuse(410, '/api/outputs/old-fees.pdf')
      await app.press(linkOf('old-fees.pdf'))
      await app.comes('one that cannot be read to be shared says so under its own row', said, [[], ['Could not open old-fees.pdf.']])
      await app.looks('a file of an opened panel that could not be read to be shared')
      await app.holds('that sentence from pixels, and its sides', [await files.faint(`${DIALOG} li:nth-child(2)`), await files.sides()], [[], []])
      await app.press(linkOf(FEES))
      await app.comes('until the next press, which shares another', async () => [await said(), await page.evaluate(() => window.__shared)], [[[], []], [[FEES, 'application/pdf', true]]])
    }
    await app.closed()
    await app.back()
  })
}

// 21. The way back, in a window so low that the panel scrolls, from a page that
// is long.
async function backWhereItStood(server, mode) {
  const low = { ...mode, viewport: { ...mode.viewport, height: 420 } }
  await journey([server, low, { ...FILLED, ...long(), outputs: listed(KINDS) }, filledFurther], async (app) => {
    const { page } = app
    const files = filesOf(app, low)
    await page.$eval(CONVERSATION, (view) => (view.scrollTop = view.scrollHeight / 2))
    await sleep(SETTLED)
    const conversation = () => page.$eval(CONVERSATION, (view) => [view.checkVisibility(), Math.round(view.scrollTop), Math.round(view.querySelectorAll('[data-testid=message-text]')[20]?.getBoundingClientRect().top)])
    const left = await conversation()
    await app.dashboard()
    // Its tile just under the top.
    await page.$eval(tileOf('files'), (tile) => (tile.closest('main').scrollTop += tile.getBoundingClientRect().top - window.e2e.topEdge() - 8))
    await sleep(SETTLED)
    await app.opened('files')
    await page.$eval(`${DIALOG} [data-testid=panel-body]`, (body) => (body.scrollTop = body.scrollHeight))
    await sleep(SETTLED)
    const topOf = () => page.$eval(linkOf(TIMES), (link) => Math.round(link.getBoundingClientRect().top)).catch(() => null)
    const stood = { ...await files.stands(), focus: TIMES }
    const top = await topOf()
    await app.holds('a long page, scrolled, with a panel over it that is scrolled to its end', [stood.page > 40, stood.panel > 40], [true, true])
    for (const [how, leave] of files.WAYS) {
      await files.read(TIMES, 'from the new quay')
      await app.holds('the conversation is on the page beneath the reader, not drawn', await page.$eval(CONVERSATION, (view) => view.checkVisibility()), false)
      await leave()
      await sleep(SETTLED)
      await app.comes(`${how} leads to the panel where it stood: the page, the panel and the row, which has the focus`, async () => [await files.stands(), await topOf()], [stood, top])
    }
    await app.looks('the way back to the end of an opened panel')
    await page.keyboard.press('Escape')
    await app.comes('the panel closed, the focus is on its tile', async () => [Boolean(await page.$(DIALOG)), await app.focused()], [false, 'files'])
    await page.keyboard.press('Escape')
    await sleep(TAKES)
    await app.comes('and the conversation stands where it was left, its end far below', conversation, left)
  })
}

// A file that goes, once its panel has been read, and before it is.
async function goneMeanwhile(server, mode) {
  await journey([server, mode, { ...FILLED, outputs: listed(KINDS) }, filled], async (app) => {
    const { page, served } = app
    const files = filesOf(app, mode)
    await app.dashboard()
    await app.opened('files')
    await page.waitForSelector(linkOf(TIMES))
    await served.outputGone(TIMES)
    refuse(410, `/api/outputs/${TIMES}`)
    await app.press(linkOf(TIMES))
    await app.comes('a file that is gone since its panel was read is said to be by the reader', () => app.says('[data-testid=reader-gone] [data-slot=alert-description]'), `${TIMES} is no longer on the server.`)
    await goBack(page, app.press)
    await app.comes('and the way back leads to its panel, which has it no more, with the focus on the panel\'s title', async () => [(await files.rows()).map(([, name]) => name), (await files.stands()).open, (await files.stands()).focus], [[CHART, FEES, PHOTOS, nameOf(COSTS)], true, 'its title'])
    await app.closed()
    await app.back()
  })
}

// A picture whose row moves, goes or opens no more while it is viewed.
async function viewedMeanwhile(server, mode) {
  await journey([server, mode, { ...FILLED, outputs: listed(KINDS) }, filled], async (app) => {
    const { page, served } = app
    const files = filesOf(app, mode)
    const TIDES = 'tide-table.md'
    // Nothing tells of a file written by hand: what a run says has the dashboard
    // read again. A file that was read once is listed as it was while nothing of it
    // has changed, so that one that is to open no more is written anew.
    const written = async (...outputs) => (await served.outputsWritten(listed(outputs)), await served.ran(run()))
    const gone = async (where) => (await served.outputGone(where), await served.ran(run()))
    // The picture's row, by its place and whether it is a link, or null for none.
    const row = async () => {
      const rows = await files.rows()
      const at = rows.findIndex(([, name]) => name === CHART)
      return at < 0 ? null : [at, rows[at][0]]
    }
    await app.dashboard()
    for (const [at, [what, change, is, focus]] of [
      ['has moved down, as a file came above it, the focus is on it', () => written([TIDES, 0.5, 'words']), [1, 'link'], CHART],
      ['has gone, the focus is on the panel\'s title', () => gone(CHART), null, 'its title'],
      ['opens no more, the focus is on the panel\'s title', () => written([CHART, 0.9, 'chart again', { unreadable: true }]), [1, 'lost'], 'its title'],
    ].entries()) {
      await written([CHART, 1, 'chart'])
      await app.opened('files')
      await files.view(CHART)
      await change()
      await app.comes('the panel beneath the viewer is read again', row, is)
      const [how, close] = files.CLOSES[at % 2]
      await close()
      await files.viewed()
      await app.comes(`the viewer closed by ${how} over a panel where the row of its picture ${what}`, async () => { const { open, focus } = await files.stands(); return [open, focus] }, [true, focus])
      await page.keyboard.press('Escape')
      await app.comes('and the next Escape closes the panel alone, with the focus on its tile', async () => [Boolean(await page.$(DIALOG)), await app.focused(), Boolean(await page.$(DASHBOARD))], [false, 'files', true])
      await sleep(TAKES)
    }
    await app.back()
  })
}

// A panel that another device hides while a file of it is read.
async function hiddenMeanwhile(server, mode) {
  await journey([server, mode, { ...FILLED, outputs: listed(KINDS) }, filled], async (app) => {
    const { page, served } = app
    const files = filesOf(app, mode)
    await app.dashboard()
    await app.opened('files')
    await files.read(TIMES, 'from the new quay')
    const before = app.reads()
    await served.shows('files', false)
    for (const until = Date.now() + 5000; app.reads() === before && Date.now() < until; ) await sleep(40)
    await sleep(SETTLED)
    await goBack(page, app.press)
    const now = async () => [(await files.stands()).open, await app.focused(), await app.says('[data-testid=dashboard-refused] [role=alert]')]
    await app.comes('a panel hidden on another device while a file of it is read is not opened again: the focus is on the page\'s title, and the page says by its title that it has gone', now, [false, 'dashboard-title', WORDS.gone('Recent files')])
    await app.looks('a panel that was hidden while a file of it was read')
    await app.opened('memory')
    await app.holds('which goes as the user goes on', await page.$('[data-testid=dashboard-refused]'), null)
    await app.closed()
    await app.back()

    // And where the user goes back at once, with nothing done there.
    await served.shows('files', true)
    await app.dashboard()
    await app.opened('files')
    await files.read(TIMES, 'from the new quay')
    const again = app.reads()
    await served.shows('files', false)
    for (const until = Date.now() + 5000; app.reads() === again && Date.now() < until; ) await sleep(40)
    await sleep(SETTLED)
    await goBack(page, app.press)
    await app.comes('said once more of another way back', now, [false, 'dashboard-title', WORDS.gone('Recent files')])
    await app.back()
    await app.dashboard()
    await app.holds('it is not said again at the next opening', await page.$('[data-testid=dashboard-refused]'), null)
    await app.back()
  })
}

// 22. One picture, wherever it is.
async function onePicture(server) {
  const ASKS = { ...ASKED[1], question: 'Is this the plan to print?', file: CHART }
  await journey([server, MODES[0], { ...FILLED, outputs: listed(KINDS) }, async (served) => (await filled(served, server), await served.queue({ asked: [ASKS] }))], async (app) => {
    const { page, served } = app
    const files = filesOf(app, MODES[0])
    const asked = new Set()
    page.on('request', (request) => {
      const { pathname, search } = new URL(request.url())
      if (pathname.startsWith('/api/outputs/')) asked.add(pathname + search)
    })
    const drawn = []
    const drawnIn = async (where) => {
      await page.waitForFunction((where) => [...document.querySelectorAll(`${where} img`)].some((img) => img.naturalWidth > 0), {}, where)
      drawn.push(...await page.$$eval(`${where} img`, (all) => all.map((img) => img.getAttribute('src'))))
    }
    const viewed = async () => {
      await page.waitForSelector(VIEWER)
      await drawnIn(VIEWER)
      await page.keyboard.press('Escape')
      await files.viewed()
    }
    const everywhere = async (isQuoted) => {
      await app.dashboard()
      await drawnIn(tileOf('files'))
      await app.opened('files')
      await drawnIn(DIALOG)
      await app.press(linkOf(CHART))
      await viewed()
      await app.closed()
      await app.opened('queue')
      await drawnIn(DIALOG)
      if (isQuoted) {
        await app.press(await app.asked(ASKS.question, DIALOG))
        await page.waitForSelector('[data-testid=quoted-file]')
        await sleep(TAKES)
        await drawnIn('[data-testid=quoted-file]')
        await app.press('[data-testid=quoted-file]')
        await viewed()
      } else {
        await app.closed()
        await app.back()
      }
      await app.press('#open-files')
      await app.press(await page.waitForFunction((name) => [...document.querySelectorAll('[data-testid=file-link]')].find((each) => each.textContent.includes(name)), {}, CHART))
      await viewed()
      await goBack(page, app.press)
    }
    await everywhere(true)
    const [one] = asked
    await app.holds('a picture that is listed and asked about is asked for at one address, on the tile, in both panels, quoted in the message box, in the viewer and out of the Files view', [[...asked], [...new Set(drawn)], drawn.length >= 7], [[one], [one], true])
    // A question that stands in the box is drawn in its panel without its file.
    await app.press('[data-testid=quoted-remove]')
    await sleep(TAKES)
    await served.outputsWritten([{ path: CHART, at: path.join(scratch, 'chart again'), changed: NOW }])
    asked.clear()
    drawn.length = 0
    await everywhere(false)
    const [again, ...more] = [...asked].filter((address) => address !== one)
    await app.holds('written again at its path it is asked for at one new one', [again !== undefined, more, [...new Set(drawn)]], [true, [], [again]])
  })
}

// 23. Files of a panel that no server has.
async function filesOfAnyPanel(server, mode) {
  const { id, title } = strangeOf(0)
  const outputs = listed(KINDS)
  const NOTES = { [TIMES]: { note: 'Checked against the board on the quay' }, [COSTS]: { note: 'So far', detail: 'Two bills are to come' } }
  await journey([server, mode, { ...FILLED, outputs }, async (served) => {
    await filled(served, server)
    served.stub.state.listing = [{ id, title, files: outputs.map(({ path: where, changed }) => ({ path: where, changed, ...NOTES[where] })) }]
  }], async (app) => {
    const { page } = app
    const files = filesOf(app, mode)
    await app.dashboard()
    await app.opened(id)
    await app.comes('in a panel of a random name each file opens as in any other, with a note or a detail that it has besides on the line above its kind', async () => (await files.rows()).map((row) => row.slice(0, -1)), [['link', CHART], ['link', FEES], ['lost', PHOTOS], ['link', nameOf(COSTS), 'So far · Two bills are to come'], ['link', TIMES, 'Checked against the board on the quay']])
    await app.looks('files of a panel of a random name, two with a note')
    await files.view(CHART)
    await page.keyboard.press('Escape')
    await files.viewed()
    for (const [how, leave] of files.WAYS) {
      await files.read(TIMES, 'from the new quay')
      await leave()
      await app.comes(`and ${how} leads from the reader to that panel and that row`, async () => [await app.says(`${DIALOG} h2`), await files.stands()], [title, { open: true, page: (await files.stands()).page, panel: 0, focus: TIMES }])
    }
    await app.closed()
    await app.back()
  })
}

// ----- Arranging.

const EDIT = '[data-testid=dashboard-edit]'
const BAR = '[data-testid=arrange-bar]'
const REFUSED = '[data-testid=dashboard-refused]'
const pickOf = (id) => `${tileOf(id)} [data-testid=tile-pick]`
const controlOf = (name) => `[data-testid=arrange-${name}]`
const showOf = (id) => `[data-testid=not-shown] [data-panel="${id}"]`
const MAIL = 'account:claude.ai Example Mail'
// How long a finger rests to lift a tile as the page is read, and a little more.
const RESTS = 580

// What an App's page is arranged by, and how it then stands.
function arrangingOf(app, server, { size, viewport }) {
  const { page, served } = app
  const it = {
    // Edit or Done, once it takes a press.
    turn: async () => {
      await sleep(TAKES)
      await app.press(EDIT)
      await sleep(SETTLED)
    },
    // A tile picked, where it is not yet, brought midway in the view, clear of the
    // bar.
    pick: async (id) => {
      if ((await it.picked()) === id) return
      await it.inView(id)
      await app.press(pickOf(id))
      await sleep(SETTLED)
    },
    inView: async (id) => {
      await page.$eval(tileOf(id), (tile) => tile.scrollIntoView({ block: 'center' }))
      await sleep(SETTLED)
    },
    // A control of the bar's, by its name, and one that shows a panel.
    act: async (name) => {
      await app.press(controlOf(name))
      await sleep(SETTLED)
    },
    show: async (id) => {
      await app.press(showOf(id))
      await sleep(SETTLED)
    },
    isArranging: () => page.$eval(EDIT, (button) => button.textContent.trim() === 'Done').catch(() => null),
    isSaving: () => page.$eval(EDIT, (button) => button.querySelector('[data-slot=spinner]') !== null).catch(() => null),
    picked: () => page.$eval(BAR, (bar) => bar.closest('[data-panel]').dataset.panel).catch(() => null),
    held: () => page.$eval(`${DASHBOARD} [data-slot=wall-place]`, (place) => place.parentElement.querySelector('[data-panel]').dataset.panel).catch(() => null),
    // The tiles as they are drawn, in their order, each by its ID and its size.
    stands: () => page.$$eval(`${DASHBOARD} [data-testid=dashboard-tile]`, (tiles) => tiles.map((tile) => `${tile.dataset.panel}, ${tile.querySelector('[data-testid=panel-tile]').dataset.size}`)),
    sizeOf: async (id) => (await it.stands()).find((each) => each.startsWith(`${id}, `))?.split(', ')[1] ?? null,
    // What the server has: every panel in its order, by its ID and its size, those
    // that are not shown in brackets.
    kept: async () => (await (await fetch(`${served.url}${PATH}`)).json()).panels.map(({ id, shown, size }) => `${shown ? id : `(${id})`}, ${size}`),
    // Once every change has its answer.
    settled: () => page.waitForFunction((edit) => !document.querySelector(`${edit} [data-slot=spinner]`), { timeout: 5000 }, EDIT),
    refusal: () => app.says(`${REFUSED} [role=alert]`),
    // The App loaded anew, on its dashboard.
    reload: async () => {
      await page.reload({ waitUntil: 'load' })
      await page.waitForSelector(BUTTON, { visible: true })
      await sleep(SETTLED)
      await app.dashboard()
      await page.waitForSelector(`${DASHBOARD} [data-testid=dashboard-tile]`)
    },
    // A state measured at the phone's own width and at the narrowest there is.
    looks: async (what) => {
      await app.looks(what)
      if (size !== 'phone') return
      await page.setViewport({ ...viewport, width: 320 })
      await app.looks(`${what}, at 320`)
      await page.setViewport(viewport)
      await sleep(SETTLED)
    },
  }
  return it
}

// 24. By presses.
async function arrangedByPresses(server, mode) {
  await journey([server, mode, FILLED, filledFurther], async (app) => {
    const { page, served } = app
    const page1 = arrangingOf(app, server, mode)
    const context = await chrome.browser.createBrowserContext()
    try {
      // On the real server a second device has the page open all the while.
      const elsewhere = async () => {
        const other = await openedIn(context, served, server, mode)
        await other.dashboard()
        await other.page.waitForSelector(`${DASHBOARD} [data-testid=dashboard-tile]`)
        await other.page.evaluate(() => (window.__same = true))
        return other
      }
      const there = server.scripted ? null : await elsewhere()
      await app.dashboard()
      await page.waitForSelector(tileOf('queue'))
      const last = (await app.tiles()).at(-1)
      if (mode.viewport.hasTouch) {
        await app.holds('two quick taps on Edit leave the page arranged', [await tapTwice(page, EDIT), await page1.isArranging()], ['dashboard-edit', true])
        await page1.turn()
      }
      await page1.turn()
      await app.holds('Edit begins arranging, with no way back until Done', [await page1.isArranging(), await page.$(BACK)], [true, null])
      await page1.looks('arranging, with no tile picked')
      await page1.pick(last)
      await page1.act('first')
      await app.holds('the last tile is first in two presses, and still picked', [(await app.tiles())[0], await page1.picked()], [last, last])
      await page1.looks('arranging, with a tile picked')
      const places = []
      for (const step of ['later', 'earlier']) {
        await page1.act(step)
        places.push((await app.tiles()).indexOf(last))
      }
      await app.holds('later takes it from the first place, and earlier back there', [places[0] > 0, places[1]], [true, 0])
      for (const size of ['wide', 'tall', 'small', 'tall']) {
        await page1.act(size)
        await app.holds(`and its size is ${size} as that is pressed`, [await page1.sizeOf(last), await page.$eval(`${BAR} [aria-pressed=true]`, (on) => on.dataset.testid)], [size, `arrange-${size}`])
        await app.looks(`arranging, a tile made ${size}`)
      }
      await page1.pick('memory')
      await page1.act('hide')
      await app.holds('a tile that is hidden is under the others, by its title, with none picked', [(await app.tiles()).includes('memory'), await app.says(showOf('memory')), await page1.picked()], [false, 'Memory', null])
      await page.$eval('[data-testid=not-shown]', (section) => section.scrollIntoView({ block: 'center' }))
      await page1.looks('what is not shown, under the tiles')
      await page1.show(MAIL)
      await app.holds('one that is shown again stands among the tiles, and is picked', [(await app.tiles()).includes(MAIL), await page.$(showOf(MAIL)), await page1.picked()], [true, null, MAIL])
      await page1.settled()
      await page1.turn()
      await app.holds('Done ends arranging, with the way back there again', [await page1.isArranging(), Boolean(await page.$(BACK)), await page.$('[data-testid=dashboard-foot]')], [false, true, null])
      await page.$eval(DASHBOARD, (view) => (view.scrollTop = 0))
      await app.looks('arranged, and read again')
      const [stands, kept] = [await page1.stands(), await page1.kept()]
      await app.holds('the server has it: that tile first and tall, the one hidden and the one shown', [kept[0], kept.includes('(memory), small'), kept.includes(`${MAIL}, small`)], [`${last}, tall`, true, true])
      await page1.reload()
      await app.comes('the same stands there after a reload', page1.stands, stands)
      const other = there ?? await elsewhere()
      await other.comes(`and on a second device${there ? ', with no reload there' : ''}`, async () => [await arrangingOf(other, server, mode).stands(), await other.page.evaluate(() => window.__same)], [stands, true])
      await other.looks('the page as a second device has it')
      if (!served.restart) return
      await restarted(served, page, other.page)
      await page1.reload()
      await app.comes('and after a restart of the server', page1.stands, stands)
    } finally {
      await context.close()
    }
  })
}

// 25. By keys alone.
async function arrangedByKeys(server, mode) {
  await journey([server, mode, FILLED, filledFurther], async (app) => {
    const { page } = app
    const it = arrangingOf(app, server, mode)
    const focus = () => page.evaluate(() => [document.activeElement.dataset.testid ?? document.activeElement.id, document.activeElement.closest('[data-panel]')?.dataset.panel ?? null])
    const wrong = []
    // Keys pressed, one after another; and what has the focus after, and what else
    // is then so.
    const step = async (keys, meant, isSo = () => true) => {
      for (const key of keys) await page.keyboard.press(key)
      await sleep(SETTLED)
      const [found, so] = [await focus(), await isSo()]
      if (JSON.stringify(found) !== JSON.stringify(meant) || !so) wrong.push(`${keys.slice(0, 3)} gives the focus to ${found}, where ${meant} is meant, and what was asked for is ${so ? '' : 'not '}so`)
    }
    const until = async (key, isThere, most = 80) => {
      for (let press = 0; press < most; press += 1) {
        await page.keyboard.press(key)
        if (isThere(await focus())) return
      }
    }
    const back = async (isThere) => {
      await page.keyboard.down('Shift')
      await until('Tab', isThere)
      await page.keyboard.up('Shift')
    }
    await app.dashboard()
    await page.waitForSelector(tileOf('queue'))
    const tiles = await app.tiles()
    const last = tiles.at(-1)
    const isFirst = async () => (await app.tiles())[0] === last
    await step(['Tab'], ['dashboard-edit', null])
    await step(['Enter'], ['dashboard-edit', null], it.isArranging)
    await step(['Tab'], ['tile-pick', tiles[0]])
    await until('Tab', ([, panel]) => panel === last)
    await step(['Enter'], ['arrange-first', last], async () => (await it.picked()) === last)
    await step(['Enter'], ['arrange-first', last], isFirst)
    await step(['ArrowRight', 'ArrowRight', 'Enter'], ['arrange-later', last], async () => !(await isFirst()))
    await step(['ArrowLeft', 'Enter'], ['arrange-earlier', last], isFirst)
    await step(['ArrowRight', 'ArrowRight', 'ArrowRight', 'Enter'], ['arrange-wide', last], async () => (await it.sizeOf(last)) === 'wide')
    await step(['ArrowRight', 'Space'], ['arrange-tall', last], async () => (await it.sizeOf(last)) === 'tall')
    await app.looks('arranged by keys, with the focus in the bar')
    await step(['Escape'], ['tile-pick', last], it.isArranging)
    await step(['Enter'], ['tile-pick', last], async () => (await it.picked()) === null)
    await step(['Enter'], ['arrange-later', last])
    await until('ArrowLeft', ([handle]) => handle === 'arrange-hide', 8)
    const next = (await app.tiles())[1]
    await step(['Enter'], ['tile-pick', next], async () => !(await app.tiles()).includes(last))
    await until('Tab', ([, panel]) => panel === last)
    await step(['Enter'], ['tile-pick', last], async () => (await app.tiles()).includes(last) && (await it.picked()) === last)
    await it.settled()
    await back(([handle]) => handle === 'dashboard-edit')
    await step(['Enter'], ['dashboard-edit', null], async () => (await it.isArranging()) === false)
    await app.holds('every arrangement is made by keys alone, from Edit to Done: the last tile first, later and earlier, wide and tall, hidden and shown again, with the focus where it is meant after each step', wrong, [])
    await app.holds('and the server has it', (await it.kept())[0], `${last}, tall`)
    await step(['Escape'], ['open-dashboard', null])
    await app.holds('and the next Escape leaves for the conversation', wrong, [])
  })
}

// 26. By a drag.
async function arrangedByDrag(server, mode) {
  await journey([server, mode, FILLED, filledFurther], async (app) => {
    const { page } = app
    const it = arrangingOf(app, server, mode)
    const byTouch = mode.viewport.hasTouch
    const hand = await handOf(page, byTouch)
    const middleOf = async (what) => {
      const { x, y, width, height } = await (typeof what === 'string' ? await page.waitForSelector(what) : what).boundingBox()
      return [x + width / 2, y + height / 2]
    }
    // Takes the tile of the questions by the first of them, and carries it to where
    // a tile stands that is drawn after two others at the least.
    const carry = async (isRead) => {
      const by = isRead ? await app.asked(NIGHT, tileOf('queue')) : pickOf('queue')
      const at = await middleOf(by)
      if (isRead) await hand.down(...at), await sleep(RESTS)
      else await hand.lift(...at)
      const lifted = await it.held()
      const [x, y] = await middleOf(tileOf((await app.tiles())[4]))
      // A little below, so that the place it would take is seen from under it.
      await hand.to(x, y + 40, 16)
      await sleep(SETTLED)
      return lifted
    }
    await app.dashboard()
    await page.waitForSelector(tileOf('queue'))
    const before = await it.stands()
    if (!byTouch) await it.turn()
    const lifted = await carry(byTouch)
    await app.holds(byTouch ? 'a finger that rests on a question as the page is read lifts its tile, and begins arranging with it in the hand' : 'a mouse lifts a tile in Edit', [lifted, await it.held(), await it.isArranging()], ['queue', 'queue', true])
    await app.looks('a tile in the hand, over the place it would take')
    await hand.up()
    await sleep(SETTLED)
    const after = await it.stands()
    await app.holds('let go, it stands there, past two others at the least, is the one picked, and nothing was opened, quoted or left', [(await app.tiles()).indexOf('queue') >= 2, after.length, await it.picked(), await page.$(DIALOG), (await app.box()).quoted, Boolean(await page.$(DASHBOARD))], [true, before.length, 'queue', null, [], true])
    await app.looks('a tile let go, and picked')
    await it.settled()

    // Escape, with a tile in the hand, and twice after.
    await it.inView('queue')
    const kept = await it.kept()
    const at = await middleOf(pickOf('queue'))
    await hand.lift(...at)
    await hand.to(...await middleOf(tileOf((await app.tiles()).find((id) => id !== 'queue'))), 12)
    const inHand = await it.held()
    const seen = []
    for (let time = 0; time < 3; time += 1) {
      await page.keyboard.press('Escape')
      await sleep(SETTLED)
      if (time === 0) await hand.up(), await sleep(SETTLED)
      seen.push([await it.held(), await it.isArranging(), Boolean(await page.$(DASHBOARD))])
      if (time === 0) await app.holds('Escape puts a tile that is carried back where it was, and asks for nothing', [inHand, await it.stands(), await it.kept(), await page.$(DIALOG)], ['queue', after, kept, null])
    }
    await app.holds('and then ends arranging, and then leaves for the conversation', [seen, await app.focused()], [[[null, true, true], [null, false, true], [null, null, false]], 'open-dashboard'])
    await sleep(TAKES)
    await app.dashboard()
    await app.comes('where the page opens again as it was arranged, to be read', async () => [await it.stands(), await it.isArranging()], [after, false])
  })
}

// 27. At 40 panels.
const filledForty = async (served, server) => {
  await filled(served, server)
  for (let at = 0; at < 35; at += 1) {
    await served.connected(`made-up-${at}`)
    await served.shows(`connection:made-up-${at}`, true)
  }
}
async function fortyArranged(server) {
  await journey([server, MODES[0], FILLED, filledForty], async (app) => {
    const { page } = app
    const it = arrangingOf(app, server, MODES[0])
    await app.dashboard()
    await page.waitForSelector(tileOf('queue'))
    const [count, last] = [(await app.tiles()).length, (await app.tiles()).at(-1)]
    await it.turn()
    await it.pick(last)
    await it.act('first')
    await it.settled()
    await app.holds('at 40 panels and more, the last is made first in two presses, brought into view there', [count >= 40, (await app.tiles())[0], (await it.kept())[0].split(', ')[0], await page.$eval(tileOf(last), (tile) => tile.getBoundingClientRect().top >= window.e2e.topEdge() - 1)], [true, last, last, true])
    await app.looks('at 40 panels, the last made first')
    // From a press to the server's answer.
    const times = []
    for (const step of ['later', 'earlier', 'later', 'earlier', 'later']) {
      await page.evaluate(() => {
        performance.clearResourceTimings()
        addEventListener('click', ({ timeStamp }) => (window.__pressed = timeStamp), { capture: true, once: true })
      })
      await it.act(step)
      await it.settled()
      times.push(await (await page.waitForFunction((path) => {
        const [first] = performance.getEntriesByType('resource').filter(({ name, startTime, responseEnd }) => new URL(name).pathname === path && startTime >= window.__pressed && responseEnd > 0)
        return first && first.responseEnd - window.__pressed
      }, {}, PATH)).jsonValue())
    }
    console.log(`at 40 panels, on ${server.name}, from the press on a step to the server's answer: ${times.map(Math.round).join(', ')} ms, the median ${Math.round(times.toSorted((a, b) => a - b)[2])} ms`)

    // The one that is last now, by a finger that carries it to the top of what is
    // seen, where the page moves by itself until its beginning.
    const end = (await app.tiles()).at(-1)
    await page.$eval(DASHBOARD, (view) => (view.scrollTop = view.scrollHeight))
    await it.inView(end)
    const hand = await handOf(page, true)
    const { x, y, width } = await (await page.$(pickOf(end))).boundingBox()
    await hand.lift(x + width / 2, y + 20)
    const from = await page.$eval(DASHBOARD, (view) => view.scrollTop)
    const edge = await page.evaluate(() => window.e2e.topEdge())
    await hand.to(x + width / 2, edge + 12, 20)
    await page.waitForFunction((view) => document.querySelector(view).scrollTop === 0, { timeout: 15000 }, DASHBOARD)
    await hand.to(80, edge + 24, 10)
    await sleep(SETTLED)
    await hand.up()
    await sleep(SETTLED)
    await it.settled()
    await app.holds('and one is carried from the page\'s end to its beginning by one finger, the page moving under it', [from > 1000, (await app.tiles())[0], (await it.kept())[0].split(', ')[0]], [true, end, end])
  })
}

// 28. Changes on their way.
async function onTheirWay(server, mode) {
  await journey([server, mode, FILLED, filledFurther], async (app) => {
    const { page } = app
    const it = arrangingOf(app, server, mode)
    await app.dashboard()
    await page.waitForSelector(tileOf('queue'))
    // The first change is held on its way to the server until it is let go.
    const puts = []
    let letGo
    const gate = new Promise((resolve) => (letGo = resolve))
    const hold = async (request) => {
      if (request.method() === 'PUT') puts.push(`${new URL(request.url()).pathname.slice(PATH.length)} ${Object.keys(JSON.parse(request.postData()))}`)
      if (request.method() === 'PUT' && puts.length === 1) await gate
      await request.continue()
    }
    await page.setRequestInterception(true)
    page.on('request', hold)
    const tiles = await app.tiles()
    await it.turn()
    await it.pick(tiles.at(-1))
    await it.act('first')
    await it.pick(tiles.at(-2))
    await it.act('first')
    await it.act('tall')
    await it.pick('usage')
    await it.act('hide')
    const drawn = await it.stands()
    await app.holds('an order, another over it, a size and a hide are each there as they are asked for, with the first alone on its way and Done saying that they are being saved', [drawn.slice(0, 2), drawn.some((each) => each.startsWith('usage, ')), puts, await it.isSaving()], [[`${tiles.at(-2)}, tall`, `${tiles.at(-1)}, small`], false, [' order'], true])
    await app.looks('changes on their way')
    letGo()
    await it.settled()
    await app.holds('once each is answered, in its turn, nothing has moved', [await it.stands(), puts, await it.refusal()], [drawn, [' order', ' order', `/${encodeURIComponent(tiles.at(-2))} size`, '/usage shown'], null])
    page.off('request', hold)
    await page.setRequestInterception(false)
    const kept = await it.kept()
    await app.holds('and the server has them all', [kept[0], kept[1].split(', ')[0], kept.includes('(usage), small')], [`${tiles.at(-2)}, tall`, tiles.at(-1), true])
    await it.reload()
    await app.comes('as the page then loaded anew has', it.stands, drawn)
  })
}

// 29. What is not kept.
async function notKept(server, mode) {
  await journey([server, mode, FILLED, filledFurther], async (app) => {
    const { page, served } = app
    const { stub } = served
    const it = arrangingOf(app, server, mode)
    await app.dashboard()
    await page.waitForSelector(tileOf('queue'))
    const last = (await app.tiles()).at(-1)
    // Each change by a tile of its own and a control of the bar's, and the route
    // that it is asked for by.
    const CHANGES = { order: [last, 'first', PATH], size: ['context', 'tall', `${PATH}/context`], hide: ['memory', 'hide', `${PATH}/memory`] }
    // How each comes to nothing, which gives what ends that.
    const refusedBy = (status, kind) => async (route) => {
      refuse(status, route)
      stub.changeDashboard((change) => change.refuse(status, kind))
      return async () => {}
    }
    const FATES = {
      ...(server.scripted && { 'refused': [refusedBy(500, 'failed'), WORDS.notSaved], 'refused as of a newer version': [refusedBy(409, 'newer_version'), WORDS.newer] }),
      'not reached': [() => outOfReach(page), `${WORDS.notSaved} ${WORDS.silent}`],
    }
    await it.turn()
    for (const [fate, [comes, says]] of Object.entries(FATES)) for (const [what, [id, control, route]] of Object.entries(CHANGES)) {
      const [before, kept] = [await it.stands(), await it.kept()]
      await it.pick(id)
      const ends = await comes(route)
      await it.act(control)
      await app.comes(`${what} ${fate}: every tile is as it was, and why is said over the bar`, async () => [await it.stands(), (await it.refusal())?.startsWith(says) ?? null], [before, true])
      if (what === 'size') await it.looks(`a change that was not kept, ${fate}`)
      await ends()
      await app.holds(`${what} ${fate}: the server has nothing of it`, await it.kept(), kept)
      await sleep(TAKES)
      await app.press(`${REFUSED} button`)
      await sleep(SETTLED)
      await it.settled()
      const made = await it.stands()
      const isMade = what === 'order' ? made[0].startsWith(`${last}, `) : what === 'size' ? made.includes('context, tall') : !made.some((each) => each.startsWith('memory, '))
      await app.comes(`${what} ${fate}: Retry makes it, and nothing more is said`, async () => [isMade, await it.refusal(), JSON.stringify(await it.kept()) === JSON.stringify(kept)], [true, null, false])
      // As it was, for the next.
      if (what === 'order') await it.pick(last), await it.act('later'), await it.act('later')
      if (what === 'size') await it.act('small')
      if (what === 'hide') await it.show('memory')
      await it.settled()
    }
    if (!server.scripted) return

    // A panel that is gone, of which the App has not heard.
    await served.disconnected(TRAINS)
    refuse(404, PATH)
    await it.pick(last)
    const names = (await app.tiles()).filter((id) => id !== `connection:${TRAINS}`)
    await it.act('first')
    await app.comes('an order that names a panel gone meanwhile is refused whole, with why, and the panel is there no more', async () => [await it.refusal(), (await app.tiles()).includes(`connection:${TRAINS}`), (await app.tiles())[0] === last], [WORDS.notArranged, false, false])
    await sleep(TAKES)
    await app.press(`${REFUSED} button`)
    await sleep(SETTLED)
    await it.settled()
    await app.holds('and its Retry makes it of the ones there are, and keeps the rest', [(await app.tiles())[0], (await app.tiles()).toSorted(), await it.refusal(), (await it.kept())[0].split(', ')[0]], [last, names.toSorted(), null, last])

    // Said while the view is open, and not at the next opening.
    await (await refusedBy(500, 'failed'))(`${PATH}/context`)
    await it.pick('context')
    await it.act('tall')
    await app.comes('one more is refused, and said', it.refusal, WORDS.notSaved)
    await it.turn()
    await app.holds('after Done too', await it.refusal(), WORDS.notSaved)
    await app.looks('a change that was not kept, after Done')
    await app.back()
    await app.dashboard()
    await app.holds('and is not said again at the next opening', [await it.refusal(), await it.sizeOf('context')], [null, 'small'])

    // Refused only once the view was left.
    let answer
    refuse(500, `${PATH}/context`)
    stub.changeDashboard(async (change) => (await new Promise((resolve) => (answer = resolve)), change.refuse(500, 'failed')))
    await it.turn()
    await it.pick('context')
    await it.act('tall')
    await it.turn()
    await app.back()
    answer()
    await sleep(SETTLED)
    const said = []
    for (let time = 0; time < 2; time += 1) {
      await app.dashboard()
      said.push(await it.refusal())
      await app.back()
    }
    await app.holds('one that is lost while the dashboard is closed is said at the next opening, and not at the one after', said, [WORDS.notSaved, null])

    // Kept, though its answer was lost, however often the browser asks again on a
    // connection that broke.
    refuse('net::ERR_EMPTY_RESPONSE', `${PATH}/context`)
    for (let each = 0; each < 12; each += 1) stub.changeDashboard((change) => (change.keep(), change.drop()))
    await app.dashboard()
    await it.turn()
    await it.pick('context')
    await it.act('tall')
    await it.settled()
    await app.comes('a size that the server kept, though its answer was lost, is there once the server is reached again, and nothing is said of it', async () => [await it.sizeOf('context'), await it.refusal(), (await it.kept()).includes('context, tall')], ['tall', null, true])
  })
}

// 30. Gone while it is held.
async function goneWhileHeld(server, mode) {
  await journey([server, mode, FILLED, filledFurther], async (app) => {
    const { page, served } = app
    const it = arrangingOf(app, server, mode)
    const [ID, puts] = [`connection:${TRAINS}`, []]
    page.on('request', (request) => request.method() === 'PUT' && puts.push(request.url()))
    await app.dashboard()
    await it.turn()
    await it.inView(ID)
    const hand = await handOf(page, mode.viewport.hasTouch)
    const { x, y, width, height } = await (await page.$(pickOf(ID))).boundingBox()
    await hand.lift(x + width / 2, y + height / 2)
    await hand.to(x + width / 2, y + height / 2 - 60, 6)
    const held = await it.held()
    await served.disconnected(TRAINS)
    await app.comes('a server taken out of the list on another device while its tile is in the hand takes the tile with it', async () => [held, await it.held(), (await app.tiles()).includes(ID)], [ID, null, false])
    await hand.up()
    await sleep(TAKES)
    await app.holds('and the finger that lets go presses nothing and asks for no order: the page is arranged still, with none picked', [puts, await it.isArranging(), await it.picked(), await page.$(DIALOG)], [[], true, null, null])
    await app.looks('a tile that went while it was in the hand')
  })
}

// 31. A permission request over a page that is arranged, each by itself, since a
// server asks once.
async function askedMeanwhile(server, mode) {
  for (const isHeld of [true, false]) {
    await journey([server, mode, FILLED, filledFurther], async (app) => {
      const { page, served } = app
      const it = arrangingOf(app, server, mode)
      const hand = await handOf(page, mode.viewport.hasTouch)
      await app.dashboard()
      await it.turn()
      await it.inView('usage')
      if (isHeld) {
        const { x, y, width, height } = await (await page.$(pickOf('usage'))).boundingBox()
        await hand.lift(x + width / 2, y + height / 2)
        await hand.to(x + width / 2, y + height / 2 + 40, 6)
      }
      const before = await it.held()
      const answeredThere = await served.asking()
      await page.waitForSelector(`[data-testid=answer-allow]${FREE}`, { timeout: 8000 })
      if (isHeld) await hand.up()
      await sleep(TAKES)
      const what = isHeld ? 'that opens while a tile is in the hand' : 'over a page that is arranged'
      await app.looks(`a permission request ${what}`)
      await app.press('[data-testid=answer-allow]')
      await answeredThere()
      await page.waitForFunction(() => !document.querySelector('[data-testid=permission-request]'))
      await app.holds(`a permission request ${what} is answered there, and leaves nothing held, and arranging goes on`, [before, await it.held(), await it.isArranging(), Boolean(await page.$(DASHBOARD))], [isHeld ? 'usage' : null, null, true, true])
      await it.pick('context')
      await it.act('tall')
      await app.holds('with a tile picked and sized after it as before', [await it.picked(), await it.sizeOf('context')], ['context', 'tall'])
      await it.settled()
    })
  }
}

// 32. The number, with the panel that counts hidden.
async function theNumberHidden(server, mode) {
  await journey([server, mode, FILLED, filled], async (app) => {
    const { page } = app
    const it = arrangingOf(app, server, mode)
    const seen = [await app.button()]
    await app.dashboard()
    await it.turn()
    await it.pick('queue')
    await it.act('hide')
    await app.comes('as what asks is looked for under the tiles, what hiding it does is said there', () => app.says('[data-testid=not-shown] h2 + p'), WORDS.hiding)
    await page.$eval('[data-testid=not-shown]', (section) => section.scrollIntoView({ block: 'center' }))
    await it.looks('what hiding a panel does')
    await it.settled()
    await it.turn()
    await app.holds('and nothing of it as the page is read', await page.$('[data-testid=not-shown]'), null)
    await app.back()
    seen.push(await app.button())
    await app.dashboard()
    await it.turn()
    await it.show('queue')
    await it.settled()
    await it.turn()
    await app.back()
    seen.push(await app.button())
    await app.holds('the number on the button goes as the panel that counts is hidden, and is back as it is shown again', seen, [[WORDS.open(3), '3'], [WORDS.title, null], [WORDS.open(3), '3']])
  })
}

// 33. A server nobody has heard of.
async function randomArranged(server, mode) {
  const name = `x${randomUUID().slice(0, 8)}`
  const ID = `connection:${name}`
  await journey([server, mode, FILLED, async (served) => (await filled(served, server), await served.connected(name))], async (app) => {
    const { page } = app
    const it = arrangingOf(app, server, mode)
    await app.dashboard()
    await it.turn()
    await page.waitForSelector(showOf(ID))
    await it.show(ID)
    await it.act('wide')
    await it.act('first')
    await app.holds('a server under a random name is shown, sized and moved as any other', [(await it.stands())[0], await it.picked(), await app.says(`${tileOf(ID)} [data-testid=tile-title]`)], [`${ID}, wide`, ID, name])
    await app.looks('a server under a random name, shown, wide and first')
    await it.settled()
    await it.turn()
    await it.reload()
    await app.comes('and has its place and its size after a reload', async () => (await it.stands())[0], `${ID}, wide`)
  })
}

const ANNOUNCES = 'the stub keeps no stream of notices, by which an App hears of a change'
const JOURNEYS = [
  { run: alike, once: true },
  { run: quotesOfAnyForm, once: true },
  { run: wayThere },
  { run: withNothing },
  { run: withSomething },
  { run: theRow, sizes: ['phone'], stubAlone: 'the stub gives a model of any name' },
  { run: theNumber, sizes: ['phone'], realAlone: ANNOUNCES },
  { run: arrivesMeanwhile, realAlone: ANNOUNCES },
  { run: randomServer, realAlone: ANNOUNCES },
  { run: states, stubAlone: 'a read held, refused with a 500 or dropped is a fault, which the drive scripts' },
  { run: ages },
  { run: askedAgain },
  { run: theSubagents },
  { run: workMeanwhile, realAlone: ANNOUNCES },
  { run: readsCounted, once: true, realAlone: ANNOUNCES },
  { run: lostMeanwhile, once: true, realAlone: ANNOUNCES },
  { run: answering },
  { run: several },
  { run: takenOut },
  { run: ofAnyPanel, stubAlone: 'no server has another panel that asks' },
  { run: whileReplying },
  { run: inTheBox, sizes: ['phone'], stubAlone: 'what is measured is the App\'s own layout' },
  { run: itsFile },
  { run: cameBack },
  { run: rewritten },
  { run: onTwoPages, realAlone: ANNOUNCES },
  { run: doubleTaps, sizes: ['phone'] },
  { run: whileUpdating, sizes: ['desktop'] },
  { run: eachKind },
  { run: notOpened },
  { run: backWhereItStood },
  { run: goneMeanwhile, sizes: ['phone'] },
  { run: viewedMeanwhile, realAlone: ANNOUNCES },
  { run: hiddenMeanwhile, realAlone: ANNOUNCES },
  { run: onePicture, once: true },
  { run: filesOfAnyPanel, stubAlone: 'no server has another panel that lists files' },
  { run: arrangedByPresses },
  { run: arrangedByKeys, sizes: ['desktop'] },
  { run: arrangedByDrag },
  { run: onTheirWay },
  { run: notKept },
  { run: goneWhileHeld, realAlone: ANNOUNCES },
  { run: askedMeanwhile },
  { run: theNumberHidden },
  { run: randomArranged },
  { run: fortyArranged, once: true, realAlone: 'what is timed is the server\'s own answer' },
  { run: unread, once: true, realAlone: ANNOUNCES },
  { run: forty, once: true, realAlone: 'what is timed is the server\'s own answer' },
]

const ONLY = process.argv.slice(2)
try {
  await runJourneys(ONLY.length ? JOURNEYS.filter(({ run: { name } }) => ONLY.includes(name)) : JOURNEYS, MODES, record)
  record(QUIET, quiet().length === 0, quiet().join(' | '))
} catch (error) {
  record('the run goes on to its end', false, String(error?.stack ?? error))
} finally {
  await chrome.close()
  await rm(scratch, { recursive: true, force: true })
}
const failed = results.filter(({ ok }) => !ok).length
console.log(`${results.length - failed} passed, ${failed} failed`)
process.exit(failed ? 1 : 0)
