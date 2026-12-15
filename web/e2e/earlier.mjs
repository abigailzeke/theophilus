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
// the browser's console. It writes a picture of each screen, named by the
// screen and the theme, and an overview sheet for each theme, to
// EARLIER_SHOTS, or to e2e/shots.
//
// Chrome is the one on this machine (CHROME_PATH), started headless with a
// profile of its own in a temporary folder; it opens no window.

import assert from 'node:assert/strict'
import { mkdir, mkdtemp, readFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import puppeteer from 'puppeteer-core'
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

// The design's own use case, the trip to Florence, with its
// sample user and agent, Ines and Rowan. Times are counted in minutes from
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
// then three sessions on three days, yesterday's ending as the design's
// second day has it.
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
} catch (error) {
  failed = true
  console.error(error)
} finally {
  await browser.close()
  await rm(browserProfile, { recursive: true, force: true })
}
process.exit(failed ? 1 : 0)

async function run(theme) {
  const problems = []
  const lowest = { contrast: 99, contrastWhere: '', muted: 99 }
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
  await stub.start()

  const context = await browser.createBrowserContext()
  const page = await context.newPage()
  await page.emulate({ viewport: PHONE, userAgent: await browser.userAgent() })
  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
  await page.emulateTimezone('UTC')
  await page.evaluateOnNewDocument(() => {
    document.addEventListener('securitypolicyviolation', (event) => {
      console.error(`Content Security Policy refused ${event.blockedURI || 'inline'} under ${event.violatedDirective}`)
    })
  })
  page.on('console', (message) => problems.push(`${theme}, console ${message.type()}: ${message.text()}`))
  page.on('pageerror', (error) => problems.push(`${theme}, page error: ${error.message}`))

  // Measures the screen as it stands, and the earlier messages wherever
  // they are on the page, and keeps a picture of it, or with no name, none.
  async function screen(name, step) {
    if (name) await sleep(250)
    const found = await page.evaluate(audit, false)
    assert.deepEqual(found.problems, [], `${theme}, ${step}`)
    assert.deepEqual(problems, [], `${theme}, ${step}: messages in the console`)
    if (found.lowest < lowest.contrast) {
      lowest.contrast = found.lowest
      lowest.contrastWhere = `${step}: ${found.lowestWhere}`
    }
    const muted = await page.evaluate(audit, true)
    assert.deepEqual(muted.problems, [], `${theme}, ${step}: the earlier messages`)
    if (muted.counted) lowest.muted = Math.min(lowest.muted, muted.lowest)
    if (name) await page.screenshot({ path: path.join(SHOTS, `earlier-${name}-${theme}.png`) })
  }
  const earlierShown = () => page.$$eval('.earlier .bubble', (bubbles) => bubbles.map((bubble) => bubble.textContent.replace(/\s+/g, ' ').trim()))
  const scrollTo = (selector, block) => page.$eval(selector, (element, where) => element.scrollIntoView({ block: where }), block)

  // Presses "Earlier messages", and fails unless what the reader was
  // looking at stays where it was when the page arrives.
  async function earlierPlease(count) {
    const before = await page.evaluate(() => {
      const view = document.querySelector('.conversation').getBoundingClientRect()
      const seen = [...document.querySelectorAll('.earlier .bubble')].find((bubble) => bubble.getBoundingClientRect().top >= view.top)
      seen.dataset.watched = 'yes'
      return seen.getBoundingClientRect().top
    })
    await page.click('#earlier-messages')
    await page.waitForFunction((wanted) => document.querySelectorAll('.earlier .bubble').length === wanted, { polling: 50 }, count)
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
    await page.waitForSelector('.composer-text')
    await waitText(page, '.session-says', KEPT)
    // The first page ends between two sessions: yesterday's eight and the
    // day before's twenty-two.
    assert.deepEqual(await earlierShown(), CONVERSATION.slice(-30).map(said))
    assert.equal(await page.$eval('#earlier-messages', (button) => button.textContent.trim()), 'Show earlier messages')
    assert.equal(await page.$('.opening'), null, 'no opening while older messages are to be asked for')
    assert.equal(await page.$$eval('.session-says', (plaques) => plaques.length), 2, 'a plaque where each session shown ended')
    assert.equal(await page.$('.conversation-none'), null)
    assert.equal(stub.log.filter((entry) => entry.path === '/api/messages').length, 1, 'one request opens the conversation')
    await inView(page, 'the newest message of the open session is in view')
    // Muted: the earlier messages' tiles are open, their words in the
    // App's muted colour, where the open session's are filled and in ink.
    const looks = await page.evaluate(() => {
      const look = (element) => ({ ground: getComputedStyle(element).backgroundColor, ink: getComputedStyle(element).color })
      return {
        muted: getComputedStyle(document.querySelector('.earlier .stamp')).color,
        earlier: [...document.querySelectorAll('.earlier .bubble')].map(look),
        open: [...document.querySelectorAll('.bubble')].filter((bubble) => !bubble.closest('.earlier')).map(look),
      }
    })
    for (const each of looks.earlier) assert.deepEqual(each, { ground: 'rgba(0, 0, 0, 0)', ink: looks.muted }, 'an earlier message is muted')
    for (const each of looks.open) {
      assert.notEqual(each.ground, 'rgba(0, 0, 0, 0)', 'a message of the open session is in a filled tile')
      assert.notEqual(each.ink, looks.muted, 'a message of the open session is not muted')
    }
    // The plaque's sentence is one run, never broken round the agent's name.
    const lines = await page.$eval('.session-says', (plaque) => {
      const runs = [...plaque.children]
      return { runs: runs.map((run) => run.className), lines: new Set([...(runs[0]?.getClientRects() ?? [])].map((rect) => Math.round(rect.top))).size }
    })
    assert.deepEqual(lines.runs, ['note-says'])
    assert.ok(lines.lines >= 1 && lines.lines <= 2, `the plaque takes ${lines.lines} lines`)
    await screen('01-fourth-day', 'a fourth day')

    // Nothing earlier is tapped for "What happened".
    await scrollTo('.earlier .bubble-agent', 'center')
    await page.click('.earlier .bubble-agent')
    await page.click('.earlier .bubble-user')
    assert.equal(await page.$('.message-menu'), null, 'a tap on an earlier message shows nothing')
    assert.equal(await page.$$eval('.earlier button, .earlier .message-more', (each) => each.length), 0)

    // At the top, "Earlier messages".
    await page.$eval('.conversation', (view) => (view.scrollTop = 0))
    await screen('02-earlier-messages', 'the top, with Earlier messages')

    // The page before ends inside a session: thirty of the first session's
    // thirty-five, and the reader stays where they were.
    await earlierPlease(60)
    assert.deepEqual(await earlierShown(), CONVERSATION.slice(-60).map(said))
    await screen('03-a-page-arrived', 'a page arrived, the reader in place')
    // The first session's end, which could not be saved: its plaque is the
    // App's line with its control, and it is not said again at the end.
    await scrollTo('.session-unsaved', 'center')
    assert.match(await page.$eval('.session-unsaved .unsaved-says', (line) => line.textContent.trim()), /^The memory update of \w+ \d+ \w+ at 21:00 failed\.$/)
    assert.equal(await page.$$eval('.unsaved-says', (each) => each.length), 1, 'it is said once')
    await screen('04-could-not-be-saved', 'a session that could not be saved')

    // The last page: the rest of the first session and the first words;
    // the control goes, and the portrait and the name head the
    // conversation.
    await page.$eval('.conversation', (view) => (view.scrollTop = 0))
    await earlierPlease(66)
    assert.equal(await page.$('#earlier-messages'), null, 'no control once none is older')
    const all = await earlierShown()
    assert.deepEqual(all, CONVERSATION.map(said), 'every earlier message once, in order, the first words first')
    assert.equal(new Set(all).size, all.length)
    assert.deepEqual(stub.log.filter((entry) => entry.path === '/api/messages').length, 3)
    await page.$eval('.conversation', (view) => (view.scrollTop = 0))
    assert.equal(await page.$eval('.opening .opening-name', (name) => name.textContent.trim()), 'Rowan')
    await screen('05-the-first-message', 'the conversation’s first message')

    // Tried again: the server answers, and the memory takes it in.
    stub.state.earlierSessions['s-1'] = { consolidation: 'pending', wrapped_up_at: null }
    await scrollTo('.session-unsaved', 'center')
    await clickButton(page, 'Retry')
    await page.waitForFunction(() => !document.querySelector('.session-unsaved'))
    // Its plaque keeps the time its line said, though the server's
    // reading gives none: under it.
    const retried = await page.$$eval('.session-end', (ends) =>
      ends.map((end) => `${end.querySelector('.session-says')?.textContent.trim()} | ${end.querySelector('.stamp')?.textContent.trim() ?? ''}`).filter((said) => said.startsWith('Updating memory')),
    )
    assert.equal(retried.length, 1)
    assert.equal(retried[0], 'Updating memory… | 21:00')
    assert.equal(stub.log.filter((entry) => entry.path === '/api/unsaved-sessions/s-1/retry').length, 1)
    await page.evaluate(() => [...document.querySelectorAll('.session-says')].find((plaque) => plaque.textContent.includes('Updating memory')).scrollIntoView({ block: 'center' }))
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
    await page.waitForFunction(() => !document.querySelector('#update-now') && ![...document.querySelectorAll('.bubble')].some((bubble) => !bubble.closest('.earlier')), { polling: 50 })
    await page.waitForFunction(() => [...document.querySelectorAll('.session-says')].at(-1)?.textContent.includes('Updating memory'))
    assert.deepEqual((await earlierShown()).slice(-4), TODAY.map(said))
    assert.equal(await page.$$eval('.bubble', (bubbles) => bubbles.filter((bubble) => !bubble.closest('.earlier')).length), 0, 'none of it is the open session’s')
    assert.equal(await page.$('.conversation-none'), null)
    await inView(page, 'the plaque is in view', '.session-says')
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

// Fails unless the last element that selector finds lies whole within the
// conversation's own box, as the view that follows the newest shows it.
async function inView(page, what, selector = '.conversation .bubble') {
  await sleep(200)
  const placed = await page.evaluate((where) => {
    const view = document.querySelector('.conversation').getBoundingClientRect()
    const all = [...document.querySelectorAll(where)]
    const last = all[all.length - 1]
    if (!last) return null
    const box = last.getBoundingClientRect()
    return { top: box.top, bottom: box.bottom, viewTop: view.top, viewBottom: view.bottom }
  }, selector)
  assert.ok(placed && placed.top >= placed.viewTop - 0.5 && placed.bottom <= placed.viewBottom + 0.5, `${what}: ${JSON.stringify(placed)}`)
}

// The measure of a screen, run in the page, as e2e/loggia.mjs measures it:
// its width; every piece of text against what is behind it, with the
// placeholder of an empty box; and every control's size, the control of a
// message, which is not drawn, left out. With muted, it measures the text
// of the earlier messages alone, wherever it is on the page, and nothing
// else.
function audit(muted) {
  const problems = []
  const width = window.innerWidth
  if (!muted && document.documentElement.scrollWidth > width) problems.push(`the page is ${document.documentElement.scrollWidth} wide`)
  const parse = (colour) => {
    const found = colour.match(/rgba?\(([^)]+)\)/)
    if (!found) return null
    const parts = found[1].split(/[ ,/]+/).filter(Boolean).map(Number)
    return { r: parts[0], g: parts[1], b: parts[2], a: parts.length > 3 ? parts[3] : 1 }
  }
  const lum = ({ r, g, b }) => {
    const f = (v) => {
      v /= 255
      return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4)
    }
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)
  }
  const blend = (top, under) => ({ r: top.r * top.a + under.r * (1 - top.a), g: top.g * top.a + under.g * (1 - top.a), b: top.b * top.a + under.b * (1 - top.a), a: 1 })
  const behind = (element) => {
    const layers = []
    for (let at = element; at; at = at.parentElement) {
      const background = parse(getComputedStyle(at).backgroundColor)
      if (background && background.a > 0) layers.push(background)
      if (background && background.a === 1) break
    }
    let colour = parse(getComputedStyle(document.body).backgroundColor) ?? { r: 255, g: 255, b: 255, a: 1 }
    for (let index = layers.length - 1; index >= 0; index -= 1) colour = blend(layers[index], colour)
    return colour
  }
  const opacity = (element) => {
    let found = 1
    for (let at = element; at; at = at.parentElement) found *= Number(getComputedStyle(at).opacity)
    return found
  }
  const unseen = (element) => {
    for (let at = element; at; at = at.parentElement) {
      const style = getComputedStyle(at)
      if (style.visibility === 'hidden' || style.display === 'none') return true
      if (at.classList?.contains('visually-hidden') || at.classList?.contains('message-more')) return true
    }
    return false
  }
  const ratio = (a, b) => {
    const [high, low] = [lum(a), lum(b)].sort((x, y) => y - x)
    return (high + 0.05) / (low + 0.05)
  }
  let lowest = 99
  let lowestWhere = ''
  let counted = 0
  const seen = new Set()
  const walker = document.createTreeWalker(muted ? (document.querySelector('.earlier') ?? document.createElement('i')) : document.body, NodeFilter.SHOW_TEXT)
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    if (!node.textContent.trim()) continue
    const element = node.parentElement
    if (!element || seen.has(element) || unseen(element)) continue
    seen.add(element)
    const box = element.getBoundingClientRect()
    if (!box.width || !box.height) continue
    if (!muted && (box.bottom < 0 || box.top > window.innerHeight)) continue
    counted += 1
    const under = behind(element)
    const fg = parse(getComputedStyle(element).color)
    const shown = blend({ ...fg, a: fg.a * opacity(element) }, under)
    const found = ratio(shown, under)
    if (found < lowest) {
      lowest = found
      lowestWhere = `"${node.textContent.trim().slice(0, 30)}" (${element.className || element.tagName})`
    }
    if (found < 4.5) problems.push(`contrast ${found.toFixed(2)}: "${node.textContent.trim().slice(0, 40)}" (${element.className || element.tagName})`)
  }
  if (muted) return { problems, lowest, lowestWhere, counted }
  for (const box of document.querySelectorAll('textarea, input')) {
    if (unseen(box) || box.value || !box.placeholder) continue
    const under = behind(box)
    const found = ratio(blend(parse(getComputedStyle(box, '::placeholder').color), under), under)
    if (found < lowest) {
      lowest = found
      lowestWhere = `the placeholder "${box.placeholder}"`
    }
    if (found < 4.5) problems.push(`contrast ${found.toFixed(2)}: the placeholder "${box.placeholder}"`)
  }
  for (const control of document.querySelectorAll('button, input, textarea, summary, select')) {
    if (unseen(control)) continue
    const box = control.getBoundingClientRect()
    if (!box.width) continue
    const what = (control.getAttribute('aria-label') || control.textContent || control.placeholder || control.value || control.tagName).trim().slice(0, 30)
    if (box.width < 44 - 0.5 || box.height < 44 - 0.5) problems.push(`a control of ${Math.round(box.width)} by ${Math.round(box.height)}: "${what}"`)
  }
  for (const element of document.querySelectorAll('body *')) {
    if (unseen(element)) continue
    const box = element.getBoundingClientRect()
    if (!box.width || !box.height) continue
    let left = box.left
    let right = box.right
    for (let at = element.parentElement; at; at = at.parentElement) {
      if (getComputedStyle(at).overflowX !== 'visible') {
        const clip = at.getBoundingClientRect()
        left = Math.max(left, clip.left)
        right = Math.min(right, clip.right)
      }
    }
    if (right > left && (left < -0.5 || right > width + 0.5)) problems.push(`past the side: ${element.tagName}.${element.className?.baseVal ?? element.className}`)
  }
  return { problems, lowest, lowestWhere, counted }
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
