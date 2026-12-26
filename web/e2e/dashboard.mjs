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
//    ground of the top there; and nothing on it to press but the tiles, Retry
//    and the way back.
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
//    Retry held until the answer, and heard.
// 6. How old a reading is: the age on the context's tile and on the usage's, and
//    "As of" in each of them opened, on a second device alike, and after a
//    restart of the server; and none where the server gives no time.
// 7. An opened panel asked for again by a key; and a permission request over an
//    opened panel, answered there.
// 8. The time from the press on the button to the first number on the page, at
//    40 panels, on the real server: said, and not held.
// 9. The stub's dashboard held to the real server's, over the same
//    conversation, files, queue, run and subagents, but for the times.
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
import { mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { launchChrome } from './chrome.mjs'
import { FREE, QUIET, listen, measure, openRefusals, quiet, refuse } from './drive.mjs'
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
const DASHBOARD = 'main[data-testid=dashboard-view]'
const BUTTON = '#open-dashboard'
const BACK = '[data-testid=dashboard-back]'
const TITLE = '[data-testid=dashboard-title]'
const DIALOG = '[data-testid=panel-dialog]'
const tileOf = (id) => `${DASHBOARD} [data-panel="${id}"]`
// Past the kit's transitions, the longest of which is the theme's base; and past
// the time in which a dialog of the kit's takes no press.
const SETTLED = 350
const OPENED = 500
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
  two: '2 panels could not be refreshed.',
  refreshing: 'Refreshing…',
  empty: 'No panels are shown.',
  gone: (title) => `${title} is no longer on the dashboard.`,
  refresh: (title) => `Refresh ${title}`,
  memoryDown: 'The memory is unavailable.',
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

const answered = async (url, id, text) => (await fetch(`${url}/api/messages`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id, text }) })).text()

// The stub's answers held to the real server's: just started; once a run has
// reported and a reply is there; as the queue's items are asked, answered and
// settled; with subagents in each of their states; once the window of the usage that a run reported has passed; as
// panels are shown and hidden; and as the memory is lost and back.
const ANSWERS = []
const TIME = /^\d{4}-\d\d-\d\dT[\d:.]+(?:Z|[+-]\d\d:\d\d)$/
async function alike(server) {
  const served = await server.begin({ ...said(), outputs: made(), updates: true })
  const answers = {}
  const read = async () => (await (await fetch(`${served.url}/api/dashboard`)).json()).panels
  try {
    answers.started = await read()
    await served.connected(TRAINS)
    await served.ran(run())
    await served.presenting({ words: 'Noted.' })
    await answered(served.url, 'm2', 'Thank you.')
    // The numbers that the real server's stand-in gives with its first reply.
    if (server.scripted) served.stub.state.context = { tokens: 183000, window: 1000000 }
    answers.ran = await read()
    for (const change of [{ asked: ASKED }, { answered: [2] }, { settled: [1] }, { answered: [3] }, { settled: [2, 3] }]) answers[JSON.stringify(change)] = [await served.queue(change), await read()]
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
    await served.disconnected(TRAINS)
    answers.gone = await read()
  } finally {
    await served.end()
  }
  ANSWERS.push(JSON.stringify(answers, (_, value) => (typeof value === 'string' && TIME.test(value) ? 'a time' : value), 1).split('\n'))
  if (ANSWERS.length < 2) return
  const [stub, real] = ANSWERS
  const at = real.findIndex((line, index) => line !== stub[index])
  record('the stub\'s dashboard is the real server\'s, but for the times: just started, after a run and a reply, as items of the queue are asked, answered and settled, with subagents in each of their states and more than a list holds, once the usage\'s window has passed, as panels are shown and hidden, with the memory lost and back, and once a server is taken out of the user\'s list', at < 0 && real.length === stub.length && real.length > 1000, `from line ${at}: ${stub.slice(at - 6, at + 6).join('')} | ${real.slice(at - 6, at + 6).join('')}`)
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
  const press = async (selector) => {
    const element = await page.waitForSelector(selector)
    await element.evaluate((each) => {
      const box = each.getBoundingClientRect()
      if (!each.closest('[data-testid=top]') && (box.top < window.e2e.topEdge() || box.bottom > window.innerHeight)) each.scrollIntoView({ block: 'center' })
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
  return {
    page, where, press, says, holds, comes, focused,
    reads: () => reads,
    button: () => page.$eval(BUTTON, (button) => [button.getAttribute('aria-label'), button.querySelector('[data-slot=count-badge]')?.textContent.trim() ?? null]),
    // The state measured, and its picture.
    looks: async (what) => {
      await sleep(SETTLED)
      const { problems } = await page.evaluate(() => window.e2e.audit())
      record(`${where}: ${what}: every word at 4.5 to 1, every control 44 by 44, nothing past the side`, problems.length === 0, problems.join(' | '))
      await page.screenshot({ path: path.join(SHOTS, server.pictures, `dashboard, ${what}, ${size}, ${theme}.png`) })
    },
    dashboard: async () => {
      await press(BUTTON)
      await page.waitForSelector(DASHBOARD)
      await page.waitForFunction((title) => document.activeElement === document.querySelector(title), {}, TITLE)
    },
    back: async () => {
      await press(BACK)
      await page.waitForFunction((button) => document.activeElement?.matches(button), {}, BUTTON)
    },
    // The panel of a tile opened by a press on it, once it takes a press; and
    // closed by its control.
    opened: async (id) => {
      await press(tileOf(id))
      await page.waitForSelector(DIALOG)
      await sleep(OPENED)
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
      await app.comes(`left by ${how} for the conversation, where it stood, with the focus on the button`, async () => [await app.focused(), ...await stood()], ['open-dashboard', ...before])
    }

    await app.dashboard()
    await page.waitForSelector(tileOf('queue'))
    await sleep(SETTLED)
    await app.looks('as it first opens')
    const controls = await page.evaluate(() => [...document.querySelectorAll('[data-testid=app] :is(button, a, input, textarea, [tabindex="0"])')].filter((each) => each.checkVisibility()).map((each) => each.dataset.testid))
    await app.holds('nothing on it can be pressed but a tile and the way back', [...new Set(controls)], ['dashboard-back', 'tile-title'])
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
    const count = (await app.tiles()).length
    await page.$eval(DASHBOARD, (view) => (view.scrollTop = view.scrollHeight))
    const walked = await tabBack(page, DASHBOARD, `${tileOf((await app.tiles()).at(-1))} button`)
    record(`${where}: Tab backwards from the last tile leaves every one of ${count} wholly below the top, with no view moved by the App, and goes on to the way back`, walked.stops === count - 1 && walked.hidden.length === 0 && walked.moved === 0 && walked.left === 'dashboard-back', JSON.stringify(walked))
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
          const model = document.querySelector('[data-testid=model-menu-trigger] bdi').getBoundingClientRect()
          return [
            ...controls.filter(([, box]) => box.width < 43.5 || box.height < 43.5).map(([name, box]) => `${name} is ${box.width} by ${box.height}`),
            ...controls.filter(([, box]) => box.left < card.left || box.right > card.right).map(([name]) => `${name} is past the card`),
            ...controls.slice(1).filter(([, box], at) => box.left < controls[at][1].right - 0.5).map(([name]) => `${name} lies over the one before it`),
            ...(new Set(controls.map(([, box]) => Math.round(box.top + box.height / 2))).size === 1 ? [] : ['the row is on more than one line']),
            ...(badge && (badge.right > model.left || badge.top < card.top) ? ['the badge is over the name of the model or past the card'] : []),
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
  const PATH = '/api/dashboard'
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

    // Every read of the dashboard out of the App's reach, until the function that
    // it gives is called: a server that does not answer.
    const unreached = async () => {
      const refusals = openRefusals(page, 'net::ERR_FAILED', PATH)
      const drop = (request) => (new URL(request.url()).pathname === PATH ? request.abort() : request.continue())
      await page.setRequestInterception(true)
      page.on('request', drop)
      return async () => {
        page.off('request', drop)
        await page.setRequestInterception(false)
        refusals.close()
      }
    }
    // The App reads it as it opens, and the view as it opens.
    const refused = (kind) => async () => {
      for (let each = 0; each < 2; each += 1) {
        refuse(500, PATH)
        stub.readDashboard((read) => read.refuse(500, kind))
      }
      return async () => {}
    }
    let reached
    for (const [what, begin, sentence] of [
      ['not loaded', refused('server_error'), WORDS.failed],
      ['refused', refused('settings_unreadable'), WORDS.unreadable],
      ['the server not reached', unreached, WORDS.unreached],
    ]) {
      reached = await begin()
      await reopened()
      await app.dashboard()
      await app.comes(`${what}: it says so, with Retry`, async () => [await app.says('[data-testid=dashboard-failed] [role=alert]'), await retry()], [sentence, ['Retry', 'false']])
      await app.looks(what)
    }
    // Retry by a key, held until the answer.
    await reached()
    stub.readDashboard(async (read) => (await new Promise((resolve) => (go = resolve)), await read.answer()))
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
    reached = await unreached()
    await app.dashboard()
    await app.comes('the server not reached over what was read: it alone is said, as an alert, with Retry, over every tile', async () => [(await app.says('[data-testid=dashboard-notice] [role=alert]'))?.startsWith(WORDS.silent), (await retry())?.[0], (await app.tiles()).length > 4], [true, 'Retry', true])
    await app.looks('the server not reached over what was read')
    await reached()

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
    await served.restart()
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
    await sleep(OPENED)
    await app.press('[data-testid=answer-allow]')
    await answeredThere()
    await page.waitForFunction(() => !document.querySelector('[data-testid=permission-request]'))
    await app.holds('a permission request over an opened panel is answered there, and leaves the panel open', [await app.says(`${DIALOG} h2`), Boolean(await page.$(DASHBOARD))], ['Memory', true])
    await app.closed()
  })
}

// 8. At 40 panels, on the real server.
async function forty(server) {
  await journey([server, MODES[0], FILLED, async (served) => {
    await filled(served, server)
    for (let at = 0; at < 35; at += 1) {
      await served.connected(`made-up-${at}`)
      await served.shows(`connection:made-up-${at}`, true)
    }
  }], async (app) => {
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
      await app.back()
    }
    console.log(`at 40 panels, on ${server.name}, from the press to the first number on the page: ${times.map(Math.round).join(', ')} ms, the median ${Math.round(times.toSorted((a, b) => a - b)[2])} ms`)
  })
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
    await app.press('[data-testid=composer-send]')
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
    await served.subagents([{ ...part, state: 'done', ended_at: new Date().toISOString() }])
    await sleep(300)
    await page.setOfflineMode(true)
    const others = new AbortController()
    for (let each = 0; isOpen && each < 40; each += 1) await (await fetch(`${served.url}/api/notices`, { signal: others.signal })).body.getReader().read()
    others.abort()
    await sleep(3000)
    await app.holds('one ends just before the connection is lost, and the tile stands as it stood until it is back', [isOpen, await app.first('subagents')], [false, '1 working'])
    await page.setOfflineMode(false)
    await app.comes('and then says that it has ended', () => app.first('subagents'), '1 finished')
    refusals.close()
  })
}

const ANNOUNCES = 'the stub keeps no stream of notices, by which an App hears of a change'
const JOURNEYS = [
  { run: alike, once: true },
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
