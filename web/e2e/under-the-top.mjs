// What scrolls under the top: the conversation, the log and Settings each
// pass beneath the App's translucent top, and nothing is hidden by it at
// rest or by the focus. The built App, against the stub, in headless
// Chrome, at a phone's size and a desktop's, in light and in dark, over a
// long conversation with earlier messages above it, a long log and
// Settings.
//
// At each scroller's start its first content stands wholly below the top,
// and the scroller itself reaches up beneath the top. Scrolled, her tile
// and his, a log entry and a card of Settings each cross the top's lower
// edge and are stacked beneath it: at a point of each under the top, the
// browser hits the top first. Over each view, the top draws no ground and
// no edge of its own, and is as tall as over every other: its ground is a
// layer of its own beneath its words, no mask lies on the words, and every
// word and every control of the top stands on a glass of the kit's. Read
// from pixels over a view made black in light and white in dark, that ground
// is the page's own at full strength at the top's upper edge, the
// theme-color, and falls evenly from there to nothing at its foot, where no
// line is drawn; and where the page is drawn beneath a phone's status area,
// it is whole over that area, and falls evenly from its foot. Over a view all
// black and all white each word of the top holds 4.5 to 1, and each mark and
// the circle of the agent's initial 3 to 1. The words and marks hold it too,
// taken off, against the least favourable pixel of their boxes while his
// text, her tile, and a picture of his and one of hers, black in light and
// white in dark, pass behind them; the memory line is in the ink. As his text
// and her tile pass beneath the top, their letters are seen between the
// glasses as much as the height lets them be: a quarter, half and three
// quarters of the way down, by a quarter, by half and by three quarters.
// Where nothing is blurred, in a browser without the property or while the
// user asks for less transparency or for more contrast, nothing of one is
// seen there, nor through a glass, the arrow's to the latest message among
// them, and every word and mark holds its contrast still. And each control of
// the top, reached by the keyboard, draws the kit's ring, on whose inner
// side is the page's ground, over a view all black and all white. Tab
// backwards from the foot to the start of the conversation, and from the
// end of the log and of Settings to theirs, leaves every focused control
// wholly below the top, and so does Shift+Tab onto a link that lies across
// the top's edge, which the browser brings just below it; and on every
// stop it is the browser that placed the control, from the scroll padding,
// with no view moved by the App. The earlier messages, loaded from the
// start, keep the reading place to the pixel, and their control stands
// clear of the top. The conversation keeps its end in every frame while
// the top grows by the banner, read as each frame is about to be painted.
// The log's pill stands clear below the top. On a desktop Settings' index
// sticks below the top, and a move by it brings its section's heading to
// the top's edge, less the section's margin, with the focus on it. Back
// from the log opened from a message far up the conversation, that message
// stands in view again, its start at the top's lower edge, with the focus
// on its control; and in a conversation shown whole, a reply that grows
// past the screen after the way back from a message's log is followed to
// its end. No ResizeObserver's notice is left for a later frame on the
// way. Each check is named, and a check that fails says what it found. Run
// after `npm run build`: node e2e/under-the-top.mjs.

import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import puppeteer from 'puppeteer-core'
import { QUIET, listen, measure, quiet, refuse } from './drive.mjs'
import { logEntries } from './log-entries.mjs'
import { inksBack, inksOff, leastUnder, overColour, pictureOf, ringSeen } from './pixels.mjs'
import { fileObject } from './servers.mjs'
import { createStub } from './stub.mjs'
import { atStart, evenly, frames, furthestFromEven, groundDrawn, heldOver, lettersBetween, lettersSeen, lettersThrough, scrolled, tabBack, topLook, underTheTop } from './top-look.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const APP = path.resolve(HERE, '../../src/theophilus/app_files')
const CHROME = process.env.CHROME_PATH ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const fixtures = JSON.parse(await readFile(path.join(HERE, 'fixtures.json'), 'utf8'))
const PHONE = { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
const DESKTOP = { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false, hasTouch: false }
const MODES = [
  { size: 'phone', viewport: PHONE, theme: 'light' },
  { size: 'phone', viewport: PHONE, theme: 'dark' },
  { size: 'desktop', viewport: DESKTOP, theme: 'light' },
  { size: 'desktop', viewport: DESKTOP, theme: 'dark' },
]
const CONVERSATION = 'main[data-testid=conversation-view]'
const LOG = '[data-testid=log-screen]'
const SETTINGS = '[data-testid=settings-page]'
const TOP = '[data-testid=top]'
// Past the kit's transitions, the longest of which is the theme's base.
const SETTLED = 350

const profile = await mkdtemp(path.join(tmpdir(), 'theophilus-under-the-top-'))
// A picture the least favourable to the top's words in each theme, one
// colour edge to edge: black under the ink of light, white under the ink of
// dark.
const pictures = await mkdtemp(path.join(tmpdir(), 'theophilus-under-the-top-pictures-'))
const PICTURE = { light: path.join(pictures, 'black.png'), dark: path.join(pictures, 'white.png') }
const SIDES = [768, 576]
const browser = await puppeteer.launch({
  executablePath: CHROME,
  headless: true,
  userDataDir: profile,
  protocolTimeout: 120000,
  args: ['--headless=new', '--use-mock-keychain', '--password-store=basic', '--no-first-run', '--no-default-browser-check',
    '--disable-background-networking', '--disable-component-update', '--disable-sync', '--disable-extensions'],
})

for (const [theme, colour] of [['light', 'black'], ['dark', 'white']]) await writeFile(PICTURE[theme], await pictureOf(browser, colour, ...SIDES))

const results = []
function record(name, ok, detail) {
  results.push({ name, ok, detail })
  console.log(`${ok ? 'pass' : 'FAIL'}: ${name}${detail && !ok ? ` (${detail})` : ''}`)
}
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

// The open session: `count` messages, hers and his in turn, his every
// fifth with a link in it, which the keyboard reaches.
function conversation(count) {
  const t = Date.now()
  return Array.from({ length: count }, (_, i) => ({
    id: i ? `m${i}` : 'first_words',
    sender: i % 2 ? 'user' : 'agent',
    text: i % 2 === 0 && i % 5 === 0
      ? `Reply ${i}: the trains are on [the timetable](https://example.com/timetable-${i}), and the first leaves at 8:15.`
      : `Message number ${i}, long enough to take a line or two on a phone, so that the conversation scrolls a long way.`,
    time: new Date(t - (count + 5 - i) * 60000).toISOString(),
  }))
}

// Two earlier sessions of thirty messages each, newest first, as the
// stub gives them a page of thirty at a time.
function earlier() {
  const t = Date.now() - 2 * 24 * 3600000
  return Array.from({ length: 60 }, (_, i) => ({
    session: i < 30 ? 's-2' : 's-1',
    sender: i % 2 ? 'agent' : 'user',
    text: `Earlier message ${i}, from a session before this one, kept as it was said.`,
    time: new Date(t - i * 60000).toISOString(),
  }))
}

// The App over a conversation, of 60 messages unless others are given,
// with the earlier sessions above it, or none, and the bytes of every
// message's file from the file `picture`, where one is given; with other
// settings of the system's than its theme, as `features`; and, `unblurred`,
// in a browser that has no backdrop-filter, by either of its names, as one
// has none whose stylesheet names a property it does not know.
async function open({ viewport, theme }, { messages = conversation(60), withEarlier = true, picture = null, features = [], unblurred = false } = {}) {
  const files = Object.fromEntries(messages.flatMap((message) => message.files ?? []).map(({ id, name, direction }) => [`/api/files/${id}`, { type: 'image/png', path: picture, name, direction }]))
  const stub = createStub({ root: APP, fixtures: { ...fixtures, files: { ...fixtures.files, ...files } } })
  stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
  // Updated, so that the memory line stands with both its times.
  const from = (hours) => new Date(Date.now() + hours * 3600000).toISOString()
  stub.state.memory = { latest: 'done', updated_at: from(-6.5), day_start_hour: 4, next_update_at: from(3.5) }
  stub.state.messages = messages
  if (withEarlier) {
    stub.state.earlier = earlier()
    stub.state.earlierSessions = { 's-1': { consolidation: 'done', wrapped_up_at: null }, 's-2': { consolidation: 'done', wrapped_up_at: null } }
  }
  stub.keepEntries(logEntries(Date.now()))
  const url = await stub.start()
  const context = await browser.createBrowserContext()
  const page = await context.newPage()
  await listen(page)
  await measure(page)
  await page.emulate({ viewport, userAgent: await browser.userAgent() })
  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }, ...features])
  if (unblurred) {
    await page.setRequestInterception(true)
    page.on('request', async (request) => {
      if (request.resourceType() !== 'stylesheet') return request.continue()
      const given = await (await fetch(request.url())).text()
      await request.respond({ status: 200, contentType: 'text/css', body: given.replaceAll('backdrop-filter', 'no-such-filter') })
    })
  }
  // A ResizeObserver whose notices a change of the top's height would
  // leave for the next frame says so by an error event, which reaches no
  // console: each is counted.
  // Every scroll position the page's scripts set is counted, so that a
  // Tab walk can say whether the App moved a view itself to bring a stop
  // clear of the top, which it must never need to where the browser
  // honours the scroll padding.
  await page.evaluateOnNewDocument(() => {
    window.__scrolled = 0
    const native = Object.getOwnPropertyDescriptor(Element.prototype, 'scrollTop')
    Object.defineProperty(Element.prototype, 'scrollTop', {
      configurable: true,
      get() {
        return native.get.call(this)
      },
      set(value) {
        window.__scrolled += 1
        native.set.call(this, value)
      },
    })
  })
  await page.evaluateOnNewDocument(() => {
    window.__loops = 0
    window.addEventListener('error', (event) => {
      if (/ResizeObserver loop/.test(event.message)) window.__loops += 1
    })
  })
  await page.goto(url, { waitUntil: 'networkidle0' })
  await page.waitForSelector('#composer-text')
  await page.waitForFunction((count) => document.querySelectorAll('[data-testid=agent-message], [data-testid=user-message]').length >= count, {}, messages.length)
  if (picture) {
    // Each picture loads as it nears the view.
    await page.$$eval('[data-testid=file-picture] img', (images) => images.forEach((image) => (image.loading = 'eager')))
    await page.waitForFunction(() => [...document.querySelectorAll('[data-testid=file-picture] img')].every((image) => image.complete && image.naturalWidth > 0))
  }
  await sleep(SETTLED)
  return { page, stub, close: async () => { await context.close(); await stub.stop() } }
}

// The top's words and marks against what passes behind them. Taken off the
// page, each of `contents`, as [what, items, at], the `at`th of the items in
// `scroller`, is moved behind them 4 points at a time, from wholly above
// them to wholly below, and at each step the least contrast of each is read
// from pixels: the least of all, and what it was over. They are then put
// back.
async function wordsHeld(page, scroller, contents) {
  const inks = await inksOff(page, TOP)
  const from = Math.min(...inks.map((each) => each.y))
  const to = Math.max(...inks.map((each) => each.y + each.height))
  const least = inks.map((each) => ({ ...each, ratio: Infinity, over: null }))
  for (const [what, items, at] of contents) {
    const height = await page.$eval(scroller, (view, items, at) => [...view.querySelectorAll(items)].at(at).getBoundingClientRect().height, items, at)
    for (let start = from - height; start <= to; start += 4) {
      await page.$eval(scroller, (view, items, at, start) => {
        view.scrollTop += [...view.querySelectorAll(items)].at(at).getBoundingClientRect().top - start
      }, items, at, start)
      await frames(page)
      const found = await leastUnder(page, inks)
      found.forEach(({ ratio }, index) => {
        if (ratio < least[index].ratio) least[index] = { ...least[index], ratio, over: what }
      })
    }
  }
  await inksBack(page, TOP)
  return least.map((each) => ({ ...each, ratio: Math.round(each.ratio * 100) / 100 }))
}
// The initial, the name, the memory line in its two halves, and the marks of
// Update now, the folder and the gear, each held.
const heldWhole = (least) => least.length === 7 && least.every((each) => each.ratio >= each.held)
const heldWords = (least) => least.map((each) => `${each.name} ${each.ratio} to 1 over ${each.over}`).join(', ')

// The ring of each control of the top over the conversation, all black and
// all white, reached by the keyboard from the first of them on.
async function ringsSeen(page) {
  const seen = []
  for (const over of ['black', 'white']) {
    await overColour(page, CONVERSATION, over, async () => {
      await page.$eval('#open-agent', (first) => first.focus({ preventScroll: true }))
      // Focused from here by the keyboard, which is what draws a ring.
      await page.keyboard.press('Tab')
      await page.keyboard.down('Shift')
      await page.keyboard.press('Tab')
      await page.keyboard.up('Shift')
      for (const wanted of ['open-agent', 'update-now', 'open-files', 'open-settings']) {
        await sleep(SETTLED)
        const on = await page.evaluate(() => document.activeElement?.id)
        seen.push({ on, over, ok: on === wanted, ...(await ringSeen(page)) })
        await page.keyboard.press('Tab')
      }
    })
  }
  await page.evaluate(() => document.activeElement?.blur())
  return seen
}

// Shift+Tab onto a link of a reply that lies across the top's lower edge,
// half under it, from its message's own control, which follows it: whether
// the link took the focus, and where its box then begins from the top's
// lower edge. The browser brings a control it finds partly hidden just
// into view, so this stop falls at the edge itself, where a scroll padding
// short of the top's height would leave it under the top.
async function tabOntoEdge(page) {
  await page.$eval(CONVERSATION, (scroller) => {
    const link = [...scroller.querySelectorAll('[data-testid=agent-message] [data-testid=message-text] a[href]')].at(-3)
    const edge = window.e2e.topEdge()
    const box = link.getBoundingClientRect()
    scroller.scrollTop += box.top - (edge - box.height / 2)
    link.dataset.edge = 'yes'
    link.closest('[data-testid=agent-message]').querySelector('[data-testid=message-more]').focus({ preventScroll: true })
  })
  await frames(page)
  const before = await scrolled(page)
  await page.keyboard.down('Shift')
  await page.keyboard.press('Tab')
  await page.keyboard.up('Shift')
  await frames(page)
  const stop = await page.evaluate(() => {
    const focused = document.activeElement
    const edge = window.e2e.topEdge()
    return { link: focused?.dataset.edge === 'yes', below: Math.round((focused.getBoundingClientRect().top - edge) * 10) / 10 }
  })
  return { ...stop, moved: (await scrolled(page)) - before }
}

// How far the conversation stands from its end in every frame from now
// until endsWatched(), as the frame is about to be painted. It is read in
// a ResizeObserver of the drive's own, which runs after the frame's layout
// and after the App's own observers, created before it, and before the
// frame is painted; a probe outside the App is resized on each frame to
// call it. The probe stands deeper than the App's scrollers, so that the
// depth at which the browser delivers the App's own notices is as it would
// be without it.
const watchEnd = (page) =>
  page.$eval(CONVERSATION, (scroller) => {
    window.__ends = []
    const holder = document.body.appendChild(document.createElement('div'))
    let probe = holder
    for (let depth = 0; depth < 3; depth += 1) probe = probe.appendChild(document.createElement('div'))
    probe.style.height = '1px'
    const observer = new ResizeObserver(() => window.__ends.push(Math.round((scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight) * 10) / 10))
    observer.observe(probe)
    let frames = 0
    let id = 0
    const step = () => {
      frames += 1
      probe.style.width = `${frames % 2 ? 1 : 2}px`
      id = requestAnimationFrame(step)
    }
    id = requestAnimationFrame(step)
    window.__unwatch = () => {
      cancelAnimationFrame(id)
      observer.disconnect()
      holder.remove()
    }
  })
// 5. A conversation shown whole, a reply on its way, and the log of her
// message visited and left while it arrives: the reply, growing past the
// screen afterwards, is followed to its end, as it would be had she not
// gone.
async function followsAfterTheWayBack({ size, viewport, theme }) {
  const mode = `${size}, ${theme}`
  const { page, stub, close } = await open({ viewport, theme }, { messages: [{ id: 'm1', sender: 'user', text: 'Plan the week, please.', time: new Date(Date.now() - 60000).toISOString() }], withEarlier: false })
  try {
    let release
    const gate = new Promise((resolve) => (release = resolve))
    const parts = Array.from({ length: 24 }, (_, i) => `Part ${i + 1} of the plan for the week, long enough to take a line or two on a phone.`)
    stub.script(async (turn) => {
      turn.record()
      turn.piece('Here is the plan.\n\n')
      await gate
      for (const part of parts) {
        turn.piece(`${part}\n\n`)
        await turn.wait(20)
      }
      turn.reply(['Here is the plan.', ...parts].join('\n\n'), 3000, 200000)
    })
    await page.click('#composer-text')
    await page.type('#composer-text', 'Plan the week.')
    await page.click('[data-testid=composer-send]')
    await page.waitForSelector('[data-testid=agent-message] [aria-busy=true]')
    await sleep(SETTLED)
    const shownWhole = await page.$eval(CONVERSATION, (scroller) => scroller.scrollHeight <= scroller.clientHeight + 1)
    await page.click('[data-testid=user-message]:has([data-testid=message-more]) [data-testid=message-text]')
    await page.waitForSelector('[data-testid=message-menu] button')
    await page.click('[data-testid=message-menu] button')
    await page.waitForSelector('[data-testid=log-screen]')
    await sleep(SETTLED)
    await page.click('#back-to-conversation')
    await page.waitForSelector(CONVERSATION)
    await sleep(SETTLED)
    release()
    await page.waitForFunction(() => !document.querySelector('[data-testid=agent-message] [aria-busy=true]'), { timeout: 15000 })
    await sleep(SETTLED)
    const end = await page.$eval(CONVERSATION, (scroller) => ({ below: Math.round(scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight), past: Math.round(scroller.scrollHeight - scroller.clientHeight) }))
    record(`${mode}: in a conversation shown whole, a reply that grows past the screen after the way back from her message's log is followed to its end`,
      shownWhole && end.past > 200 && end.below < 1, JSON.stringify({ shownWhole, ...end }))
  } catch (error) {
    record(`${mode}: the way back in a conversation shown whole, the walk`, false, error.message.split('\n')[0])
  } finally {
    await close()
  }
}

const endsWatched = (page) => page.evaluate(() => (window.__unwatch(), window.__ends.splice(0)))

// 6. A picture the agent presented and one the user sent, each the least
// favourable to the top's words in the theme, passing behind them.
async function wordsOverAPicture({ size, viewport, theme }) {
  const mode = `${size}, ${theme}`
  const colour = theme === 'light' ? 'black' : 'white'
  const messages = conversation(20)
  messages[8].files = [fileObject('0123456789abcdef', 'his.png', 'image/png', 1000, SIDES, 'presented')]
  messages[11].files = [fileObject('fedcba9876543210', 'hers.png', 'image/png', 1000, SIDES, 'sent')]
  const { page, close } = await open({ viewport, theme }, { messages, withEarlier: false, picture: PICTURE[theme] })
  try {
    const least = await wordsHeld(page, CONVERSATION, [[`his picture, ${colour}`, '[data-testid=file-picture]', 0], [`her picture, ${colour}`, '[data-testid=file-picture]', 1]])
    console.log(`  ${mode}: over the pictures, ${heldWords(least)}`)
    record(`${mode}: the top's words hold 4.5 to 1, and its marks 3 to 1, against the least favourable pixel of their boxes while a picture of his and one of hers, ${colour} edge to edge, pass behind them`,
      heldWhole(least), heldWords(least))
  } catch (error) {
    record(`${mode}: the pictures behind the top's words, the walk`, false, error.message.split('\n')[0])
  } finally {
    await close()
  }
}

// 7. Where nothing is blurred beneath the top: the browser cannot, or the
// user asks for less transparency or more contrast. For the last two the
// blur is taken off here, so that what is read is the strength alone.
const SOLID = [
  { why: 'in a browser that blurs nothing', unblurred: true },
  { why: 'with less transparency asked for', features: [{ name: 'prefers-reduced-transparency', value: 'reduce' }] },
  { why: 'with more contrast asked for', features: [{ name: 'prefers-contrast', value: 'more' }] },
]
async function whereNothingIsBlurred({ size, viewport, theme }) {
  for (const { why, ...setting } of SOLID) {
    const mode = `${size}, ${theme}, ${why}`
    const { page, close } = await open({ viewport, theme }, { withEarlier: false, ...setting })
    try {
      await page.evaluate(() => {
        const none = new CSSStyleSheet()
        none.replaceSync('* { backdrop-filter: none !important }')
        document.adoptedStyleSheets = [none]
      })
      const letters = []
      for (const [items, at] of [['[data-testid=agent-message] [data-testid=message-text]', -9], ['[data-testid=user-message] [data-testid=message-text]', -6]]) {
        const { between, below } = await lettersBetween(page, CONVERSATION, items, at)
        const through = []
        for (const glass of [`${TOP} [data-slot=glass]:has(#open-agent)`, `${TOP} [data-slot=glass]:has(#open-settings)`, '[data-testid=jump-to-latest]']) through.push(await lettersThrough(page, CONVERSATION, items, at, glass))
        letters.push({ below, between, through })
      }
      console.log(`  ${mode}: his letters and then hers, ${letters.map(({ below, between, through }) => `${between} as sharp between the glasses and ${through.join(', ')} through the agent's, the controls' and the arrow's, where they are ${below} below the top`).join('; ')}`)
      record(`${mode}: as his text and her tile pass beneath the top and the arrow to the latest message, nothing of a letter of either is seen between the glasses or through one, each less than a fiftieth as sharp there as below the top`,
        letters.every(({ below, between, through }) => below > 60 && [between, ...through].every((most) => most * 50 <= below)), JSON.stringify(letters))
      const held = []
      for (const over of ['black', 'white']) held.push(...(await heldOver(page, CONVERSATION, over)))
      const least = held.toSorted((one, other) => one.ratio / one.held - other.ratio / other.held)[0]
      console.log(`  ${mode}: the least of the top's words and marks, ${least.name} ${least.ratio.toFixed(2)} to 1 over ${least.over}`)
      record(`${mode}: over a view all black and all white, every word of the top holds 4.5 to 1, and every mark and the circle of the initial 3 to 1`, held.length === 16 && held.every(({ ratio, held }) => ratio >= held), held.filter(({ ratio, held }) => !(ratio >= held)).map((each) => `${each.name} ${each.ratio.toFixed(2)} over ${each.over}`).join(', ') || `${held.length} read`)
    } catch (error) {
      record(`${mode}: the walk`, false, error.message.split('\n')[0])
    } finally {
      await close()
    }
  }
}

// 8. The page drawn beneath a phone's status area, which the ground hides
// whole, and from whose foot it falls.
const STATUS_AREA = 62
async function beneathTheStatusArea({ size, viewport, theme }) {
  const mode = `${size}, ${theme}`
  const { page, close } = await open({ viewport, theme }, { withEarlier: false })
  try {
    const session = await page.createCDPSession()
    await session.send('Emulation.setSafeAreaInsetsOverride', { insets: { top: STATUS_AREA } })
    await page.waitForFunction((area) => document.querySelector('[data-testid=top]').getBoundingClientRect().height > area + 44, {}, STATUS_AREA)
    await sleep(SETTLED)
    const { alpha } = await groundDrawn(page, CONVERSATION)
    const furthest = furthestFromEven(alpha, STATUS_AREA * viewport.deviceScaleFactor)
    record(`${mode}: where the page is drawn beneath the phone's status area, the top's ground is whole over all of it, and falls evenly from its foot to nothing at the top's`, furthest.off <= 0.02, JSON.stringify({ rows: alpha.length, ...furthest }))
  } catch (error) {
    record(`${mode}: beneath the phone's status area, the walk`, false, error.message.split('\n')[0])
  } finally {
    await close()
  }
}

try {
  for (const { size, viewport, theme } of MODES) {
    const mode = `${size}, ${theme}`
    const { page, stub, close } = await open({ viewport, theme })
    try {
      // 1. The conversation.
      const start = await page.evaluate(atStart, CONVERSATION)
      record(`${mode}: at the conversation's start, its first content stands wholly below the top, and its scroller reaches up beneath the top`,
        start.gap >= 0 && start.reach <= 0.5, JSON.stringify(start))
      const control = await page.$eval('#earlier-messages', (button) => Math.round((button.getBoundingClientRect().top - window.e2e.topEdge()) * 10) / 10)
      record(`${mode}: at the start, Show earlier messages stands 32 below the top, 93 below the window's upper edge`, Math.abs(control - 32) <= 0.5, `${control} below it`)

      const back = await tabBack(page, CONVERSATION, '#composer-text')
      const atEdge = await tabOntoEdge(page)
      console.log(`  ${mode}: the conversation, ${back.stops} stops by Shift+Tab, the nearest ${back.least} below the top, the last ${back.last}; onto a link across the edge, ${atEdge.below} below it`)
      record(`${mode}: Tab backwards from the box to the conversation's start, and onto a link across the top's edge, leaves every focused control wholly below the top, the link at the edge itself`,
        back.stops > 30 && back.hidden.length === 0 && back.last === 'earlier-messages' && atEdge.link && atEdge.below >= -0.5 && atEdge.below <= 1,
        JSON.stringify({ stops: back.stops, hidden: back.hidden.slice(0, 4), last: back.last, atEdge }))
      const walks = { conversation: back.moved + atEdge.moved }

      // The earlier messages, loaded from the start, keep the reading place.
      await page.$eval(CONVERSATION, (scroller) => (scroller.scrollTop = 0))
      await sleep(100)
      const watched = await page.evaluate(() => {
        const edge = window.e2e.topEdge()
        const seen = [...document.querySelectorAll('[data-testid=message-text]')].find((tile) => tile.getBoundingClientRect().top >= edge)
        seen.dataset.watched = 'yes'
        return seen.getBoundingClientRect().top
      })
      await page.click('#earlier-messages')
      await page.waitForFunction(() => document.querySelectorAll('[data-testid=earlier] [data-testid=message-text]').length === 60, { polling: 50 })
      await sleep(200)
      const after = await page.$eval('[data-watched="yes"]', (seen) => seen.getBoundingClientRect().top)
      record(`${mode}: the earlier messages, loaded from the start, keep the reading place to the pixel`, Math.abs(after - watched) <= 1, `${watched} to ${after}`)

      const hers = await page.evaluate(underTheTop, CONVERSATION, '[data-testid=user-message] [data-testid=message-text]', -6)
      const herLook = await topLook(page, CONVERSATION)
      const his = await page.evaluate(underTheTop, CONVERSATION, '[data-testid=agent-message] [data-testid=message-text]', -9)
      const hisLook = await topLook(page, CONVERSATION)
      record(`${mode}: scrolled, her tile crosses the top's lower edge and is stacked beneath the top there`, hers.crosses && hers.stacked, JSON.stringify(hers))
      record(`${mode}: scrolled, his tile crosses the top's lower edge and is stacked beneath the top there`, his.crosses && his.stacked, JSON.stringify(his))
      record(`${mode}: over them, the top draws no ground or edge of its own, and its ground, a layer beneath its words, is the page's at full strength at its upper edge, the theme-color, and falls evenly to nothing at its foot, with no line; every word and control stands on a glass, and holds its contrast over a view all black and all white, the circle of the initial with them; its memory line is in the ink`,
        herLook.length === 0 && hisLook.length === 0, [...herLook, ...hisLook].join('; '))
      const passing = [await lettersSeen(page, CONVERSATION, '[data-testid=agent-message] [data-testid=message-text]', -9), await lettersSeen(page, CONVERSATION, '[data-testid=user-message] [data-testid=message-text]', -6)]
      console.log(`  ${mode}: between the glasses, his letters and then hers, ${passing.map((each) => each.map(({ down, share }) => `${share} of them seen at ${down} of the way down`).join(', ')).join('; ')}`)
      record(`${mode}: as his text and her tile pass beneath the top, their letters are seen between its glasses evenly more the lower they stand, a quarter, half and three quarters of them a quarter, half and three quarters of the way down`, passing.every(evenly), JSON.stringify(passing))
      const rings = await ringsSeen(page)
      record(`${mode}: each control of the top, reached by the keyboard, draws the kit's ring, on whose inner side is the page's ground, against which it holds 3 to 1, over a view all black and all white`,
        rings.length === 8 && rings.every((ring) => ring.ok && ring.drawn === 'the theme\'s' && ring.onGround && ring.ratio >= 3), JSON.stringify(rings.filter((ring) => !ring.ok || ring.drawn !== 'the theme\'s' || !ring.onGround || ring.ratio < 3)))
      const held = await wordsHeld(page, CONVERSATION, [['his text', '[data-testid=agent-message] [data-testid=message-text]', -9], ['her tile', '[data-testid=user-message] [data-testid=message-text]', -6]])
      console.log(`  ${mode}: over his text and her tile, ${heldWords(held)}`)
      record(`${mode}: the top's words hold 4.5 to 1, and its marks 3 to 1, against the least favourable pixel of their boxes while his text and her tile pass behind them`, heldWhole(held), heldWords(held))

      // The top grows by the banner while the conversation follows its end.
      await page.$eval('#composer-text', (box) => box.focus())
      await page.$eval(CONVERSATION, (scroller) => (scroller.scrollTop = scroller.scrollHeight))
      await sleep(SETTLED)
      const grownFrom = await page.$eval('[data-testid=top]', (top) => top.getBoundingClientRect().height)
      await page.setRequestInterception(true)
      const silence = (request) => (new URL(request.url()).pathname === '/api/messages' ? request.abort() : request.continue())
      page.on('request', silence)
      refuse('net::ERR_FAILED', '/api/messages')
      await watchEnd(page)
      await page.evaluate(() => window.dispatchEvent(new Event('online')))
      await page.waitForSelector('[data-testid=top] [data-testid=banner]')
      await sleep(400)
      const ends = await endsWatched(page)
      const grownTo = await page.$eval('[data-testid=top]', (top) => top.getBoundingClientRect().height)
      page.off('request', silence)
      await page.setRequestInterception(false)
      record(`${mode}: while the top grows by the banner, the conversation stands at its end in every frame, as it is about to be painted`,
        grownTo > grownFrom + 20 && ends.length > 3 && ends.every((below) => below < 1), JSON.stringify({ grownFrom, grownTo, frames: ends.length, worst: Math.max(...ends) }))

      // 2. Settings, on its way to the log.
      await page.click('#open-settings')
      await page.waitForSelector('#open-log')
      await sleep(SETTLED)
      const settingsStart = await page.evaluate(atStart, SETTINGS)
      record(`${mode}: at Settings' start, its first content stands wholly below the top, and its scroller reaches up beneath the top`,
        settingsStart.gap >= 0 && settingsStart.reach <= 0.5, JSON.stringify(settingsStart))
      const card = await page.evaluate(underTheTop, SETTINGS, '#settings-section-session [data-slot=card]', 0)
      const cardLook = await topLook(page, SETTINGS)
      record(`${mode}: scrolled, a card of Settings crosses the top's lower edge and is stacked beneath the top there`, card.crosses && card.stacked, JSON.stringify(card))
      record(`${mode}: over Settings, the top's height, its ground and its glasses are as over the conversation`, cardLook.length === 0, cardLook.join('; '))
      if (size === 'desktop') {
        await page.$eval(SETTINGS, (scroller) => (scroller.scrollTop = 900))
        await sleep(100)
        const stuck = await page.evaluate(() => Math.round((document.querySelector('[data-testid=settings-index]').getBoundingClientRect().top - window.e2e.topEdge()) * 10) / 10)
        record(`${mode}: scrolled, Settings' index sticks below the top, a step clear of it`, stuck >= 15.5 && stuck <= 16.5, `${stuck} below it`)
        await page.$eval('#settings-index-you', (button) => button.focus())
        await page.keyboard.press('Enter')
        await sleep(SETTLED)
        const moved = await page.evaluate(() => {
          const edge = window.e2e.topEdge()
          return {
            section: Math.round((document.getElementById('settings-section-you').getBoundingClientRect().top - edge) * 10) / 10,
            focus: document.activeElement?.id,
            heading: document.getElementById('settings-you').getBoundingClientRect().top - edge >= 0,
            marked: document.querySelector('[data-testid=settings-index] [aria-current]')?.id,
          }
        })
        record(`${mode}: a move by the index brings its section to a step below the top, its heading focused and clear of the top, and marks it`,
          Math.abs(moved.section - 16) <= 1 && moved.focus === 'settings-you' && moved.heading && moved.marked === 'settings-index-you', JSON.stringify(moved))
      }
      const settingsBack = await tabBack(page, SETTINGS, '#open-log')
      record(`${mode}: Tab backwards from the end of Settings to its start leaves every focused control wholly below the top`,
        settingsBack.stops > 10 && settingsBack.hidden.length === 0, JSON.stringify({ stops: settingsBack.stops, hidden: settingsBack.hidden.slice(0, 4), last: settingsBack.last }))

      // 3. The log.
      await page.click('#open-log')
      await page.waitForSelector('[data-testid=log] [data-testid=log-entry-row]')
      await sleep(SETTLED)
      const logStart = await page.evaluate(atStart, LOG)
      record(`${mode}: at the log's start, its first content stands wholly below the top, and its scroller reaches up beneath the top`,
        logStart.gap >= 0 && logStart.reach <= 0.5, JSON.stringify(logStart))
      const entry = await page.evaluate(underTheTop, LOG, '[data-testid=log-entry-row]', 8)
      const entryLook = await topLook(page, LOG)
      record(`${mode}: scrolled, a log entry crosses the top's lower edge and is stacked beneath the top there`, entry.crosses && entry.stacked, JSON.stringify(entry))
      record(`${mode}: over the log, the top's height, its ground and its glasses are as over the conversation`, entryLook.length === 0, entryLook.join('; '))
      const logBack = await tabBack(page, LOG, '[data-testid=log-older]')
      console.log(`  ${mode}: the log, ${logBack.stops} stops by Shift+Tab, the nearest ${logBack.least} below the top, the last ${logBack.last}`)
      record(`${mode}: Tab backwards from the log's end to its start leaves every focused control wholly below the top`,
        logBack.stops > 30 && logBack.hidden.length === 0 && logBack.last === 'log-level', JSON.stringify({ stops: logBack.stops, hidden: logBack.hidden.slice(0, 4), last: logBack.last }))
      walks.settings = settingsBack.moved
      walks.log = logBack.moved
      record(`${mode}: on every Tab stop of the three walks, the browser's own scroll padding placed the control, and the App moved no view to bring it clear of the top`,
        Object.values(walks).every((moved) => moved === 0), JSON.stringify(walks))

      // The pill of newer entries, while the reader is down the log.
      await page.$eval(LOG, (scroller) => (scroller.scrollTop = 1200))
      stub.addEntry({ component: 'agent', name: 'tool_called', level: 'info', fields: { tool: 'Bash', command: 'newer' } })
      await page.waitForSelector('[data-testid=log-pill]', { timeout: 12000 })
      await sleep(SETTLED)
      const pill = await page.evaluate(() => Math.round((document.querySelector('[data-testid=log-pill]').getBoundingClientRect().top - window.e2e.topEdge()) * 10) / 10)
      record(`${mode}: the log's pill of newer entries stands clear below the top`, pill >= 0, `${pill} below it`)
      // 4. Back from the log opened from a message far up the
      // conversation: that message is in view again, its start at the top's
      // lower edge, with the focus on its control.
      await page.click('#back-to-conversation')
      await page.waitForSelector('[data-testid=settings-panel]')
      await page.click('#back-to-conversation')
      await page.waitForSelector('#composer-text')
      await sleep(SETTLED)
      // The message's control, by its id, which outlives the view.
      const asked = await page.$eval(CONVERSATION, (scroller) => {
        scroller.scrollTop = scroller.scrollHeight / 2
        const edge = window.e2e.topEdge()
        const tile = [...scroller.querySelectorAll('[data-testid=agent-message] [data-testid=reply-tile]')].find((each) => each.getBoundingClientRect().top > edge + 40)
        tile.dataset.asked = 'yes'
        return tile.closest('[data-place]').querySelector('[data-testid=message-more]').id
      })
      await page.click('[data-asked=yes]')
      await page.waitForSelector('[data-testid=message-menu] button')
      await page.click('[data-testid=message-menu] button')
      await page.waitForSelector('[data-testid=log-screen]')
      await sleep(SETTLED)
      await page.click('#back-to-conversation')
      await page.waitForSelector(CONVERSATION)
      await sleep(SETTLED)
      const cameBack = await page.evaluate((id) => {
        const control = document.getElementById(id)
        const tile = control?.closest('[data-place]')?.querySelector('[data-testid=reply-tile]')
        const edge = window.e2e.topEdge()
        return {
          focus: document.activeElement === control,
          tile: tile ? Math.round((tile.getBoundingClientRect().top - edge) * 10) / 10 : null,
          view: Math.round(document.querySelector('main[data-testid=conversation-view]').getBoundingClientRect().bottom - edge),
        }
      }, asked)
      record(`${mode}: back from the log opened from a message far up the conversation, that message is in view again, its start at the top's lower edge, with the focus on its control`,
        cameBack.focus && cameBack.tile !== null && cameBack.tile >= -0.5 && cameBack.tile <= 1 && cameBack.tile < cameBack.view, JSON.stringify(cameBack))
      const loops = await page.evaluate(() => window.__loops)
      record(`${mode}: no change of the top's height, the banner's among them, left a ResizeObserver's notice for a later frame`, loops === 0, `${loops} left`)
    } catch (error) {
      record(`${mode}: the walk`, false, error.message.split('\n')[0])
    } finally {
      await close()
    }
    await followsAfterTheWayBack({ size, viewport, theme })
    await wordsOverAPicture({ size, viewport, theme })
    if (size === 'phone') await whereNothingIsBlurred({ size, viewport, theme })
    if (size === 'phone') await beneathTheStatusArea({ size, viewport, theme })
  }
  record(QUIET, quiet().length === 0, quiet().join(' | '))
} catch (error) {
  console.error(error)
  results.push({ name: 'the run itself', ok: false, detail: String(error) })
} finally {
  await browser.close()
  await rm(profile, { recursive: true, force: true })
  await rm(pictures, { recursive: true, force: true })
}
const failedCount = results.filter((result) => !result.ok).length
console.log(`${results.length - failedCount} passed, ${failedCount} failed`)
process.exit(failedCount ? 1 : 0)
