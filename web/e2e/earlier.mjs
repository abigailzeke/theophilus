// The end-to-end test of the whole conversation, readable from the App:
// the built App,
// served by the stub, driven in headless Chrome at a phone's size, 390 by
// 844 points at a scale of 2, in light and in dark. It opens on a fourth
// day, over a conversation of
// four sessions on three days before it, which it reads back, a page at a
// time, to its very first message, the agent's first words: one page ends
// between two sessions, the next inside one, and the control goes when
// none is older. At each page it holds the reader's place; it checks the
// plaque where each session ended in each state, a session tried again,
// and Update now. At each screen it measures the contrast of every piece
// of text against what is behind it, the earlier messages' wherever they
// are on the page, and fails below 4.5 to 1, or a control under 44 by 44
// points; it fails if anything runs past the side of the page, if the
// newest message is not in view when the App opens, and on any message in
// the browser's console. It holds the looks A draws: the earlier messages'
// pale tiles beside the open session's, every reply's tiles and time from
// the column's edge with no portrait, the notes where sessions ended,
// and "Show earlier messages" and Retry at rest and with the keyboard's
// focus. It writes a picture of each screen, named by the screen and the
// theme, and an overview sheet for each theme, to EARLIER_SHOTS, or to
// e2e/shots.
//
// Chrome is the one on this machine (CHROME_PATH), started headless with a
// profile of its own in a temporary folder; it opens no window.

import assert from 'node:assert/strict'
import { mkdir, mkdtemp, readFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import puppeteer from 'puppeteer-core'
import { QUIET, heard, listen, measure, quiet } from './drive.mjs'
import { faceLook, focusByKeyboard, marksLook, noteLook, repliesLook, tilesLook } from './messages-look.mjs'
import { createStub } from './stub.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const APP = path.resolve(HERE, '../../src/theophilus/app_files')
const SHOTS = path.resolve(process.env.EARLIER_SHOTS ?? path.join(HERE, 'shots'))
const CHROME = process.env.CHROME_PATH ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const fixtures = JSON.parse(await readFile(path.join(HERE, 'fixtures.json'), 'utf8'))

const PHONE = { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
const THEMES = ['light', 'dark']
const MINUTE = 60 * 1000
const DAY = 24 * 60

// A sample use case, the trip to Florence, with its user and agent, Ines
// and Rowan. Times are counted in minutes from
// today's midnight, by UTC, the page's own zone.
const midnight = new Date()
midnight.setUTCHours(0, 0, 0, 0)
const at = (minutes) => new Date(midnight.getTime() + minutes * MINUTE).toISOString()
const FIRST = 'Hello Ines, I’m Rowan. I remember what you tell me, since every message is kept. How would you like me to be?'
const ASKED = ['Calm and brief, please.', 'Can you plan my mornings in Florence?', 'Is the Uffizi open early on a Sunday?', 'And the Duomo?', 'What about Siena?', 'Book it, please.']
const SAID = ['Gladly.', 'Friday the Baptistery, at 8:15.', 'Yes, from 8:15. Yours is booked for 8:30.', 'Before the queues, then.', 'A day trip, by the regional train.', 'Done.']

// A session's messages, oldest first: the user's and the agent's in turn,
// from the minute given, a minute apart.
function session(name, count, from, last = []) {
  const said = []
  for (let index = 0; index < count - last.length; index += 1) {
    const text = index % 2 ? SAID[(index >> 1) % SAID.length] : ASKED[(index >> 1) % ASKED.length]
    // The user's carry their conversation ID, as the server gives them.
    said.push({ session: name, sender: index % 2 ? 'agent' : 'user', text: `${text} (${name}, ${index + 1})`, time: at(from + index), ...(index % 2 ? {} : { id: `${name}/m-${index}` }) })
  }
  for (const [index, [sender, text]] of last.entries()) {
    const at_ = from + count - last.length + index
    said.push({ session: name, sender, text, time: at(at_), ...(sender === 'user' ? { id: `${name}/m-${at_}` } : {}) })
  }
  return said
}

// The conversation before today, oldest first: the agent's first words,
// then three sessions on three days, yesterday's ending with the train fare
// to Siena.
const CONVERSATION = [
  { session: 's-0', sender: 'agent', text: FIRST, time: at(-3 * DAY + 20 * 60) },
  ...session('s-1', 35, -3 * DAY + 20 * 60 + 2),
  ...session('s-2', 22, -2 * DAY + 19 * 60),
  ...session('s-3', 8, -DAY + 21 * 60 + 2, [
    ['user', 'Could you check the train fare to Siena each morning until I’ve booked?'],
    ['agent', 'Today the 9:10 from Santa Maria Novella is €9.90, and it reaches Siena in an hour and a half. I’ll look again each morning and tell you when it changes.'],
    ['user', 'Is that a fast train?'],
    ['agent', 'A regional, but direct: no change at Empoli.'],
  ]),
]
const WRAPPED = (minutes) => ({ consolidation: 'failed', wrapped_up_at: at(minutes) })
const STATES = {
  's-0': { consolidation: 'done', wrapped_up_at: null },
  's-1': WRAPPED(-3 * DAY + 21 * 60),
  's-2': { consolidation: 'done', wrapped_up_at: null },
  's-3': { consolidation: 'done', wrapped_up_at: null },
}
const TODAY = [
  { id: 'd4-1', sender: 'user', text: 'Morning! Has the fare changed?', time: at(472) },
  { id: null, sender: 'agent', text: 'Morning, Ines. No: the 9:10 on the 15th is still €9.90. I’ll tell you when it moves.', time: at(472.1) },
  { id: 'd4-2', sender: 'user', text: 'And what was Sunday again?', time: at(473) },
  { id: null, sender: 'agent', text: 'The Uffizi, booked for 8:30. You wanted to be in before the crowds.', time: at(473.1) },
]

// The plaque says what became of the memory's update, with no
// name and no time in its sentence.
const KEPT = 'Memory updated'
const TAKING = 'Updating memory…'
const said = (message) => `${message.sender === 'user' ? 'You' : 'Rowan'}: ${message.text}`

const browserProfile = await mkdtemp(path.join(tmpdir(), 'theophilus-earlier-e2e-'))
await mkdir(SHOTS, { recursive: true })

const browser = await puppeteer.launch({
  executablePath: CHROME,
  protocolTimeout: 60000,
  headless: true,
  userDataDir: browserProfile,
  args: [
    '--headless=new',
    '--use-mock-keychain',
    '--password-store=basic',
    '--no-first-run',
    '--no-default-browser-check',
    '--disable-background-networking',
    '--disable-component-update',
    '--disable-sync',
    '--disable-default-apps',
    '--disable-extensions',
    '--disable-domain-reliability',
    '--disable-client-side-phishing-detection',
    '--metrics-recording-only',
    '--no-pings',
    '--disable-features=Translate,OptimizationHints,MediaRouter,AutofillServerCommunication',
  ],
})

let failed = false
try {
  for (const theme of THEMES) {
    const lowest = await run(theme)
    console.log(`passed: the whole conversation, ${theme}; lowest contrast ${lowest.contrast.toFixed(2)} (${lowest.contrastWhere}); earlier messages at least ${lowest.muted.toFixed(2)}`)
  }
  for (const theme of THEMES) await overview(theme)
  assert.deepEqual(quiet(), [], QUIET)
  console.log(`passed: ${QUIET}`)
} catch (error) {
  failed = true
  console.error(error)
} finally {
  await browser.close()
  await rm(browserProfile, { recursive: true, force: true })
}
process.exit(failed ? 1 : 0)

async function run(theme) {
  const lowest = { contrast: 99, contrastWhere: '', muted: 99 }
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
  await stub.start()

  const context = await browser.createBrowserContext()
  const page = await context.newPage()
  await page.emulate({ viewport: PHONE, userAgent: await browser.userAgent() })
  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
  await page.emulateTimezone('UTC')
  await listen(page, { label: theme })
  await measure(page)

  // Measures the screen as it stands, and the earlier messages wherever
  // they are on the page, and keeps a picture of it, or with no name, none.
  async function screen(name, step) {
    if (name) await sleep(250)
    const found = await page.evaluate(() => window.e2e.audit())
    assert.deepEqual(found.problems, [], `${theme}, ${step}`)
    assert.deepEqual(heard, [], `${theme}, ${step}: messages in the console`)
    if (found.lowest < lowest.contrast) {
      lowest.contrast = found.lowest
      lowest.contrastWhere = `${step}: ${found.lowestWhere}`
    }
    const muted = await page.evaluate(earlierContrast)
    assert.deepEqual(muted.problems, [], `${theme}, ${step}: the earlier messages`)
    if (muted.counted) lowest.muted = Math.min(lowest.muted, muted.lowest)
    if (name) await page.screenshot({ path: path.join(SHOTS, `earlier-${name}-${theme}.png`) })
  }
  const earlierShown = () => page.$$eval('[data-testid=earlier] [data-testid=message-text]', (bubbles) => bubbles.map((bubble) => bubble.textContent.replace(/\s+/g, ' ').trim()))
  const scrollTo = (selector, block) => page.$eval(selector, (element, where) => element.scrollIntoView({ block: where }), block)

  // Presses "Earlier messages", and fails unless what the reader was
  // looking at stays where it was when the page arrives.
  async function earlierPlease(count) {
    const before = await page.evaluate(() => {
      const view = document.querySelector('[data-testid=conversation-view]').getBoundingClientRect()
      const seen = [...document.querySelectorAll('[data-testid=earlier] [data-testid=message-text]')].find((bubble) => bubble.getBoundingClientRect().top >= view.top)
      seen.dataset.watched = 'yes'
      return seen.getBoundingClientRect().top
    })
    await page.click('#earlier-messages')
    await page.waitForFunction((wanted) => document.querySelectorAll('[data-testid=earlier] [data-testid=message-text]').length === wanted, { polling: 50 }, count)
    await sleep(150)
    const after = await page.$eval('[data-watched="yes"]', (seen) => {
      delete seen.dataset.watched
      return seen.getBoundingClientRect().top
    })
    assert.ok(Math.abs(after - before) <= 1, `the page moved under the reader when the earlier messages came: ${before} to ${after}`)
  }

  try {
    // A fourth day: the open session's messages, and the thirty before
    // them, yesterday's last, kept, and the day before's.
    stub.state.session = 'today'
    stub.state.messages = TODAY.map((message) => ({ ...message }))
    stub.state.context = { tokens: 4000, window: 200000 }
    stub.state.earlier = [...CONVERSATION].reverse()
    stub.state.earlierSessions = structuredClone(STATES)
    stub.state.unsaved = [{ id: 's-1', wrapped_up_at: STATES['s-1'].wrapped_up_at }]
    await page.goto(stub.url, { waitUntil: 'networkidle0' })
    await page.waitForSelector('#composer-text')
    await waitText(page, '[data-testid=session-says]', KEPT)
    // The first page ends between two sessions: yesterday's eight and the
    // day before's twenty-two.
    assert.deepEqual(await earlierShown(), CONVERSATION.slice(-30).map(said))
    assert.equal(await page.$eval('#earlier-messages', (button) => button.textContent.trim()), 'Show earlier messages')
    assert.equal(await page.$('[data-testid=opening]'), null, 'no opening while older messages are to be asked for')
    assert.equal(await page.$$eval('[data-testid=session-says]', (plaques) => plaques.length), 2, 'a plaque where each session shown ended')
    assert.equal(await page.$('[data-testid=conversation-none]'), null)
    assert.equal(stub.log.filter((entry) => entry.path === '/api/messages').length, 1, 'one request opens the conversation')
    await inView(page, 'the newest message of the open session is in view')
    // Quieter: the earlier messages' tiles are the pale ones, hers green
    // and his grey, where the open session's are her green and his white
    // or night tile; every reply, earlier or open, stands at the column's
    // edge with no portrait; and the note where each session ended is the
    // App's.
    assert.deepEqual(await page.evaluate(tilesLook), [], `${theme}: the messages' looks`)
    assert.deepEqual(await page.evaluate(repliesLook), [], `${theme}: the replies, where they stand`)
    assert.deepEqual(await page.evaluate(marksLook), [], `${theme}: the days' headings and the times`)
    assert.deepEqual(await page.evaluate(noteLook, '[data-testid=session-says]', 'muted-foreground'), [], `${theme}: the notes where sessions ended`)
    // The plaque's sentence is one run, never broken round the agent's name.
    const lines = await page.$eval('[data-testid=session-says]', (plaque) => {
      const runs = [...plaque.children]
      return { runs: runs.map((run) => run.dataset.testid), lines: new Set([...(runs[0]?.getClientRects() ?? [])].map((rect) => Math.round(rect.top))).size }
    })
    assert.deepEqual(lines.runs, ['note-says'])
    assert.ok(lines.lines >= 1 && lines.lines <= 2, `the plaque takes ${lines.lines} lines`)
    await screen('01-fourth-day', 'a fourth day')

    // Nothing earlier is tapped for "What happened".
    await scrollTo('[data-testid=earlier] [data-testid=agent-message] [data-testid=message-text]', 'center')
    await page.click('[data-testid=earlier] [data-testid=agent-message] [data-testid=message-text]')
    await page.click('[data-testid=earlier] [data-testid=user-message] [data-testid=message-text]')
    assert.equal(await page.$('[data-testid=message-menu]'), null, 'a tap on an earlier message shows nothing')
    assert.equal(await page.$$eval('[data-testid=earlier] button, [data-testid=earlier] [data-testid=message-more]', (each) => each.length), 0)

    // At the top, "Earlier messages", A's plain pill, at rest and with the
    // keyboard's focus.
    await page.$eval('[data-testid=conversation-view]', (view) => (view.scrollTop = 0))
    assert.deepEqual(await page.evaluate(faceLook, '#earlier-messages', 'rest'), [], `${theme}: Show earlier messages at rest`)
    await focusByKeyboard(page, '#earlier-messages')
    assert.deepEqual(await page.evaluate(faceLook, '#earlier-messages', 'focused'), [], `${theme}: Show earlier messages focused`)
    await page.$eval('#earlier-messages', (button) => button.blur())
    await screen('02-earlier-messages', 'the top, with Earlier messages')

    // The page before ends inside a session: thirty of the first session's
    // thirty-five, and the reader stays where they were.
    await earlierPlease(60)
    assert.deepEqual(await earlierShown(), CONVERSATION.slice(-60).map(said))
    await screen('03-a-page-arrived', 'a page arrived, the reader in place')
    // The first session's end, which could not be saved: its plaque is the
    // App's line with its control, and it is not said again at the end.
    await scrollTo('[data-testid=session-unsaved]', 'center')
    assert.match(await page.$eval('[data-testid=session-unsaved] [data-testid=unsaved-says]', (line) => line.textContent.trim()), /^The memory update of \w+ \d+ \w+ at 21:00 failed\.$/)
    assert.equal(await page.$$eval('[data-testid=unsaved-says]', (each) => each.length), 1, 'it is said once')
    // The App's note in its warning's amber, its Retry A's plain pill.
    assert.deepEqual(await page.evaluate(noteLook, '[data-testid=session-unsaved]', 'warning'), [], `${theme}: the note of a session not saved`)
    assert.deepEqual(await page.evaluate(faceLook, '[data-testid=session-unsaved] [data-testid=unsaved-retry]', 'rest'), [], `${theme}: Retry at rest`)
    await focusByKeyboard(page, '[data-testid=session-unsaved] [data-testid=unsaved-retry]')
    assert.deepEqual(await page.evaluate(faceLook, '[data-testid=session-unsaved] [data-testid=unsaved-retry]', 'focused'), [], `${theme}: Retry focused`)
    await page.$eval('[data-testid=session-unsaved] [data-testid=unsaved-retry]', (button) => button.blur())
    await screen('04-could-not-be-saved', 'a session that could not be saved')

    // The last page: the rest of the first session and the first words;
    // the control goes, and the portrait and the name head the
    // conversation.
    await page.$eval('[data-testid=conversation-view]', (view) => (view.scrollTop = 0))
    await earlierPlease(66)
    assert.equal(await page.$('#earlier-messages'), null, 'no control once none is older')
    const all = await earlierShown()
    assert.deepEqual(all, CONVERSATION.map(said), 'every earlier message once, in order, the first words first')
    assert.equal(new Set(all).size, all.length)
    assert.deepEqual(stub.log.filter((entry) => entry.path === '/api/messages').length, 3)
    await page.$eval('[data-testid=conversation-view]', (view) => (view.scrollTop = 0))
    assert.equal(await page.$eval('[data-testid=opening] [data-testid=opening-name]', (name) => name.textContent.trim()), 'Rowan')
    assert.deepEqual(await page.evaluate(repliesLook), [], `${theme}: every reply read back, where it stands`)
    await screen('05-the-first-message', 'the conversation’s first message')

    // Tried again: the server answers, and the memory takes it in.
    stub.state.earlierSessions['s-1'] = { consolidation: 'pending', wrapped_up_at: null }
    await scrollTo('[data-testid=session-unsaved]', 'center')
    await clickButton(page, 'Retry')
    await page.waitForFunction(() => !document.querySelector('[data-testid=session-unsaved]'))
    // Its plaque keeps the time its line said, though the server's
    // reading gives none: under it.
    const retried = await page.$$eval('[data-testid=session-end]', (ends) =>
      ends.map((end) => `${end.querySelector('[data-testid=session-says]')?.textContent.trim()} | ${end.querySelector('[data-testid=stamp]')?.textContent.trim() ?? ''}`).filter((said) => said.startsWith('Updating memory')),
    )
    assert.equal(retried.length, 1)
    assert.equal(retried[0], 'Updating memory… | 21:00')
    assert.equal(stub.log.filter((entry) => entry.path === '/api/unsaved-sessions/s-1/retry').length, 1)
    await page.evaluate(() => [...document.querySelectorAll('[data-testid=session-says]')].find((plaque) => plaque.textContent.includes('Updating memory')).scrollIntoView({ block: 'center' }))
    await screen('06-tried-again', 'the session tried again')

    // "Update now", at the top: today's conversation joins the earlier
    // messages, as the memory takes it in, and the line for an empty
    // session is not said.
    stub.state.afterNewSession = () => {
      stub.state.earlier = [...TODAY.map(({ id, sender, text, time }) => ({ session: 'today', sender, text, time, ...(id ? { id } : {}) })).reverse(), ...stub.state.earlier]
      stub.state.earlierSessions.today = { consolidation: 'pending', wrapped_up_at: null }
    }
    await page.click('#update-now')
    await page.waitForSelector('#update-go')
    await page.click('#update-go')
    // Once it is done the open session is empty, so nothing is left to
    // update. Update now is hidden from the moment it is confirmed, so the
    // update is over once no message is the open session's too.
    await page.waitForFunction(() => !document.querySelector('#update-now') && ![...document.querySelectorAll('[data-testid=message-text]')].some((bubble) => !bubble.closest('[data-testid=earlier]')), { polling: 50 })
    await page.waitForFunction(() => [...document.querySelectorAll('[data-testid=session-says]')].at(-1)?.textContent.includes('Updating memory'))
    assert.deepEqual((await earlierShown()).slice(-4), TODAY.map(said))
    assert.equal(await page.$$eval('[data-testid=message-text]', (bubbles) => bubbles.filter((bubble) => !bubble.closest('[data-testid=earlier]')).length), 0, 'none of it is the open session’s')
    assert.equal(await page.$('[data-testid=conversation-none]'), null)
    await inView(page, 'the plaque is in view', '[data-testid=session-says]')
    await screen('07-after-new-session', 'after Update now')
    return lowest
  } finally {
    await page.close().catch(() => undefined)
    await context.close().catch(() => undefined)
    await stub.stop()
  }
}

// Every picture of a theme on one sheet.
async function overview(theme) {
  const names = [
    ['01-fourth-day', 'Opened on a fourth day'],
    ['02-earlier-messages', 'At the top'],
    ['03-a-page-arrived', 'A page arrived'],
    ['04-could-not-be-saved', 'Could not be saved'],
    ['05-the-first-message', 'The first message'],
    ['06-tried-again', 'Tried again'],
    ['07-after-new-session', 'After Update now'],
  ]
  const figures = []
  for (const [name, caption] of names) {
    const data = await readFile(path.join(SHOTS, `earlier-${name}-${theme}.png`))
    figures.push(`<figure><img src="data:image/png;base64,${data.toString('base64')}"><figcaption>${caption}</figcaption></figure>`)
  }
  const ground = theme === 'dark' ? '#0b0f10' : '#dfe4e3'
  const ink = theme === 'dark' ? '#e4ebe9' : '#1b2223'
  const html = `<!doctype html><meta charset="utf-8"><style>
    body { margin: 0; padding: 40px; background: ${ground}; color: ${ink}; font-family: Optima, sans-serif; }
    h1 { margin: 0 0 24px; font-weight: 500; font-size: 34px; }
    main { display: grid; grid-template-columns: repeat(4, 390px); gap: 32px 28px; }
    figure { margin: 0; } img { width: 390px; display: block; border-radius: 10px; box-shadow: 0 6px 24px rgba(0,0,0,.25); }
    figcaption { margin-top: 10px; font-size: 17px; }
  </style><h1>The whole conversation, readable · ${theme}</h1><main>${figures.join('')}</main>`
  const page = await browser.newPage()
  try {
    await page.setViewport({ width: 40 * 2 + 4 * 390 + 3 * 28, height: 400, deviceScaleFactor: 1 })
    await page.setContent(html, { waitUntil: 'load' })
    await page.screenshot({ path: path.join(SHOTS, `earlier-overview-${theme}.png`), fullPage: true })
  } finally {
    await page.close()
  }
}

// Fails unless the last element that selector finds lies whole within what
// is seen of the conversation, below the top it passes under, as the view
// that follows the newest shows it.
async function inView(page, what, selector = '[data-testid=conversation-view] [data-testid=message-text]') {
  await sleep(200)
  const placed = await page.evaluate((where) => {
    const view = document.querySelector('[data-testid=conversation-view]').getBoundingClientRect()
    const all = [...document.querySelectorAll(where)]
    const last = all[all.length - 1]
    if (!last) return null
    const box = last.getBoundingClientRect()
    return { top: box.top, bottom: box.bottom, viewTop: window.e2e.topEdge(), viewBottom: view.bottom }
  }, selector)
  assert.ok(placed && placed.top >= placed.viewTop - 0.5 && placed.bottom <= placed.viewBottom + 0.5, `${what}: ${JSON.stringify(placed)}`)
}


function sleep(milliseconds) {
  return new Promise((resolve) => setTimeout(resolve, milliseconds))
}

async function clickButton(page, text) {
  const button = await page.waitForSelector(`::-p-xpath(//button[normalize-space(.)="${text}"])`, { visible: true })
  await button.click()
}

async function waitText(page, selector, text, timeout = 10000) {
  try {
    await page.waitForFunction(
      (where, wanted) => [...document.querySelectorAll(where)].some((element) => element.textContent.replace(/\s+/g, ' ').includes(wanted)),
      { timeout, polling: 100 },
      selector,
      text,
    )
  } catch (error) {
    const found = await page.$$eval(selector, (elements) => elements.map((element) => element.textContent.replace(/\s+/g, ' ').trim())).catch(() => [])
    throw new Error(`waited for “${text}” in ${selector}, and found ${JSON.stringify(found)}`, { cause: error })
  }
}

// The contrast of the earlier messages' text, wherever it is on the page,
// and how many elements of text they hold.
function earlierContrast() {
  const earlier = document.querySelector('[data-testid=earlier]')
  const elements = earlier ? window.e2e.texts(earlier, { anywhere: true }) : []
  return { ...window.e2e.contrast(elements), counted: elements.length }
}
