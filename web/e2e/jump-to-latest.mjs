// The way back to the latest message: a round button with a down arrow,
// centred a small step above the box, offered once something has arrived
// below since the user left the end, and otherwise while more than one whole
// screen of the conversation lies below what is shown. The built App,
// against the stub, in headless Chrome, at a phone's size and a desktop's,
// in light and in dark. It is not shown at the end, at the opening or in a
// short conversation, nor while a reply streams in view; it is shown past
// one screen from the end and not before, and goes once the user is back
// within it. Its place, centred over the box and above it, its size, and
// the kit's glass it stands on, at rest and focused, against the theme, its
// arrow at 3 to 1 at the least over a conversation all black and all white,
// read from pixels; its place above the
// box as the box grows and as a phone's keyboard takes the window's foot,
// and inside a phone's safe areas on its side; the order the keyboard
// reaches it in, its name, and no announcement. A reply arriving while the user is scrolled up
// moves nothing, however little they scrolled, by a finger, a wheel or a
// key, whether it arrives in pieces or its messages are paced, and also as
// they scroll in the moment its words are drawn; back at the end, they are
// taken along again. So it is as the end moves by each other way, on a phone:
// the box grows and is emptied, the keyboard rises and falls, the top grows by
// the banner, and the phone is turned; and the App opens at its end from an
// iPhone's home screen, where the page is drawn beneath the status area: the
// phone gives it its safe areas only in its first frame, and the screen's
// whole height after them. A conversation that could not be read opens at
// its end too once it can be again, wherever the user had scrolled it and
// whatever was left of it; and a user who has scrolled up is left where they
// stand by a view that is hidden and shown again, also where an older page
// arrives meanwhile. After Update now, where every message is drawn again as
// an earlier one's, more tightly, the message that the user is reading stands
// where it stood, on the device that pressed it and on any other, however many
// there are above it. On the device that pressed, whose messages leave the page
// until they are read again, that is so however soon they are back; a user at the
// end is still at it, and one whose message is none of the newest thirty, which
// are all that is back, is shown the latest. So it is too where the dashboard is
// in front for a part of that, however it is opened and left; and one so near
// the end that it comes up to them is at it then, and is taken along. The way
// back is offered to one who
// reads near the end too, once the next session has a message, though it comes by the
// same answer as the end of the last one, as to a phone that wakes in the
// morning, and though the old ones below lose more of their height than it has. A
// press travels, through more than one place, to
// the end, while a reply goes on arriving, and the conversation follows it
// again; the button goes, and the focus is left on the latest message's own
// control, never the body or the box. A scroll of the user's own takes over a
// travel at once. Under reduced motion it comes, goes and
// arrives at once. A conversation of 1,000 messages is crossed by a
// travel too, and how long that takes is printed. Long messages of the
// user's written with marks, drawn formatted, change none of it. Each check is named,
// and a check that fails says what it found. Run after `npm run build`:
// node e2e/jump-to-latest.mjs.

import { mkdtemp, readFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import puppeteer from 'puppeteer-core'
import { QUIET, listen, measure, quiet, refuse } from './drive.mjs'
import { glassLook } from './kit/glass.mjs'
import { inksBack, inksOff, leastUnder, overColour, ringSeen } from './pixels.mjs'
import { createStub } from './stub.mjs'
import { askedOfGlass } from './unasked.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const APP = path.resolve(HERE, '../../src/theophilus/app_files')
const CHROME = process.env.CHROME_PATH ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const fixtures = JSON.parse(await readFile(path.join(HERE, 'fixtures.json'), 'utf8'))
const PHONE = { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
const DESKTOP = { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false, hasTouch: false }
// The open session's ID, as the server gives one.
const SESSION = '5a1c'.repeat(8)
const MODES = [
  { size: 'phone', viewport: PHONE, theme: 'light' },
  { size: 'phone', viewport: PHONE, theme: 'dark' },
  { size: 'desktop', viewport: DESKTOP, theme: 'light' },
  { size: 'desktop', viewport: DESKTOP, theme: 'dark' },
]
const BUTTON = '[data-testid=jump-to-latest-button]'
const GLASS = '[data-testid=jump-to-latest]'
const SCROLLER = 'main[data-testid=conversation-view]'
const TILE = '[data-testid=reply-tile]'
// The kit's transition, and a little more.
const SETTLED = 350

const profile = await mkdtemp(path.join(tmpdir(), 'theophilus-jump-to-latest-'))
const browser = await puppeteer.launch({
  executablePath: CHROME,
  headless: true,
  userDataDir: profile,
  protocolTimeout: 120000,
  args: ['--headless=new', '--use-mock-keychain', '--password-store=basic', '--no-first-run', '--no-default-browser-check',
    '--disable-background-networking', '--disable-component-update', '--disable-sync', '--disable-extensions'],
})

const results = []
function record(name, ok, detail) {
  results.push({ name, ok, detail })
  console.log(`${ok ? 'pass' : 'FAIL'}: ${name}${detail && !ok ? ` (${detail})` : ''}`)
}
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))
const round = (value) => Math.round(value * 10) / 10

// A long message of hers written with marks, taller than a phone's screen of
// the conversation once it is drawn formatted.
const TYPED = Array.from({ length: 6 }, (_, day) => `**Day ${day + 1}**, *early*:\n\n- the [Duomo](https://example.com/duomo)\n- the ~~Uffizi~~ \`Bargello\`\n\n> Open daily.\n\n\`\`\`\nmake day-${day + 1}\n\`\`\``).join('\n\n')

// A conversation of `count` messages, hers and his in turn, each two or
// three lines on a phone, or hers what is `typed`.
function conversation(count, typed) {
  const t = Date.now()
  return Array.from({ length: count }, (_, i) => ({
    id: i ? `m${i}` : 'first_words',
    sender: i % 2 ? 'user' : 'agent',
    text: (i % 2 && typed) || `Message number ${i}, long enough to take a line or two on a phone, so that the conversation scrolls a long way.`,
    time: new Date(t - (count + 5 - i) * 60000).toISOString(),
  }))
}

// The App on a conversation of `count` messages, at its end, with a note
// in the page of whether the button was ever there since it opened; given a
// phone's safe `areas`, over and under the page, in the frame the view first
// goes to its end in, before its scroll is told. The browser gives a page
// its areas in a frame of its own choosing, so here the App's rules read
// them from the page.
async function open({ viewport, theme, reduced = false, count = 60, paced = false, areas = null, typed = null }) {
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
  stub.state.session = SESSION
  stub.state.messages = conversation(count, typed)
  stub.state.paced.on = paced
  const url = await stub.start()
  const context = await browser.createBrowserContext()
  const page = await context.newPage()
  await listen(page)
  await measure(page)
  await page.emulate({ viewport, userAgent: await browser.userAgent() })
  await page.emulateMediaFeatures([
    { name: 'prefers-color-scheme', value: theme },
    { name: 'prefers-reduced-motion', value: reduced ? 'reduce' : 'no-preference' },
  ])
  await page.evaluateOnNewDocument((selector) => {
    window.__everShown = false
    new MutationObserver(() => {
      if (document.querySelector(selector)) window.__everShown = true
    }).observe(document, { childList: true, subtree: true })
  }, BUTTON)
  if (areas) {
    await page.setRequestInterception(true)
    page.on('request', async (request) => {
      if (request.resourceType() !== 'stylesheet') return request.continue()
      const given = await (await fetch(request.url())).text()
      await request.respond({ status: 200, contentType: 'text/css', body: given.replaceAll(/env\(safe-area-inset-(top|bottom)\)/g, 'var(--area-$1, 0px)') })
    })
    await page.evaluateOnNewDocument(areasAtOnce, SCROLLER, areas)
  }
  await page.goto(url, { waitUntil: 'networkidle0' })
  await page.waitForSelector('#composer-text')
  await page.waitForFunction((wanted) => document.querySelectorAll('[data-testid=agent-message], [data-testid=user-message]').length === wanted, {}, count)
  await sleep(500)
  return { page, stub, close: async () => { await context.close(); await stub.stop() } }
}

// Runs in the page as it opens: gives it the safe `areas` once the view has
// first gone to an end below its start.
function areasAtOnce(selector, areas) {
  const place = Object.getOwnPropertyDescriptor(Element.prototype, 'scrollTop')
  new MutationObserver((_, observer) => {
    const scroller = document.querySelector(selector)
    if (!scroller) return
    observer.disconnect()
    Object.defineProperty(scroller, 'scrollTop', {
      configurable: true,
      get: () => place.get.call(scroller),
      set(value) {
        place.set.call(scroller, value)
        if (!place.get.call(scroller)) return
        delete scroller.scrollTop
        queueMicrotask(() => {
          for (const [side, area] of Object.entries(areas)) document.documentElement.style.setProperty(`--area-${side}`, `${area}px`)
        })
      },
    })
  }).observe(document, { childList: true, subtree: true })
}

// How far the conversation is from its end, and the height of a screen of
// it: what it shows below the App's top, which it passes under.
const view = (page) =>
  page.$eval(SCROLLER, (scroller) => ({
    below: scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight,
    height: scroller.clientHeight - (window.e2e.topEdge() - scroller.getBoundingClientRect().top),
    top: scroller.scrollTop,
  }))
// The first message that begins in view, or the one that says `words`: what it
// says, how many are above it, where it stands in the window, and where the view
// is scrolled to.
const readBy = (page, words = null) =>
  page.$eval(SCROLLER, (scroller, words) => {
    const says = (message) => message.querySelector('[data-testid=message-text]').textContent
    const messages = [...scroller.querySelectorAll('[data-testid$=-message]')]
    const at = messages.findIndex((message) => (words === null ? message.getBoundingClientRect().top >= window.e2e.topEdge() : says(message) === words))
    return { words: says(messages[at]), above: at, top: messages[at].getBoundingClientRect().top, scrolled: scroller.scrollTop }
  }, words)
// Scrolls the conversation to `below` from its end, as the user would,
// and lets the button come or go.
async function scrollTo(page, below) {
  await page.$eval(SCROLLER, (scroller, below) => (scroller.scrollTop = scroller.scrollHeight - scroller.clientHeight - below), below)
  await sleep(SETTLED)
}
const shown = (page) => page.$(BUTTON).then((button) => button !== null)
const everShown = (page) => page.evaluate(() => window.__everShown)
const forgetShown = (page) => page.evaluate(() => (window.__everShown = false))

// Every place the conversation is scrolled to from now on, with its time.
const watchTravel = (page) =>
  page.$eval(SCROLLER, (scroller) => {
    window.__places = []
    scroller.addEventListener('scroll', () => window.__places.push({ at: performance.now(), top: scroller.scrollTop, below: scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight }))
    window.__pressedAt = null
    document.addEventListener('click', () => (window.__pressedAt ??= performance.now()), { capture: true })
  })
const places = (page) => page.evaluate(() => ({ places: window.__places.splice(0), pressedAt: window.__pressedAt }))

// What a travel did: how many places it passed through between where it
// began and the end, whether it only ever went down, where it ended, and
// how long it took from the press.
function travelled({ places: seen, pressedAt }, from) {
  const tops = seen.map((place) => place.top)
  const last = seen.at(-1)
  return {
    between: new Set(tops.slice(0, -1).filter((top) => top > from + 1)).size,
    down: tops.every((top, index) => index === 0 || top >= tops[index - 1] - 1),
    endedBelow: last ? round(last.below) : null,
    took: last && pressedAt !== null ? Math.round(last.at - pressedAt) : null,
  }
}
// Waits until the conversation is at its end, for `within` at the most,
// and lets it settle; where it ended is for the checks to read.
async function arrived(page, within = 3000) {
  await page.waitForFunction((selector) => {
    const scroller = document.querySelector(selector)
    return scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight < 1
  }, { timeout: within, polling: 'raf' }, SCROLLER).catch(() => undefined)
  await sleep(SETTLED)
}

// Moves the keyboard's focus to the button by Tab, from the control
// before it, focused where it stands so that nothing scrolls, and lets the
// kit's transition of its ring end.
async function tabToButton(page) {
  await page.$eval(BUTTON, (button) => {
    const all = [...document.querySelectorAll('button, [href], input, textarea, [tabindex]:not([tabindex="-1"])')]
    all[all.indexOf(button) - 1]?.focus({ preventScroll: true })
  })
  await page.keyboard.press('Tab')
  await sleep(SETTLED)
}

async function press(page, touch) {
  if (touch) await page.tap(BUTTON)
  else await page.click(BUTTON)
}

// Runs in the page: what is not drawn as the brief draws the way back, but
// its glass, which glassLook reads. A target of 44 square, the whole of a
// circle of the kit's glass; the arrow at the App's stroke and the icon's
// size, in the text's colour; centred over the box and over the
// conversation, its circle a small step, 8, above the conversation's foot,
// and the whole of it above the box.
function latestLook() {
  const { colour, themed } = window.e2e
  const problems = []
  const want = (label, found, meant) => {
    if (found !== meant) problems.push(`${label}: ${found}, where the brief gives ${meant}`)
  }
  const near = (label, found, meant) => {
    if (Math.abs(found - meant) > 0.5) problems.push(`${label}: ${Math.round(found * 100) / 100}, where the brief gives ${meant}`)
  }
  const button = document.querySelector('[data-testid=jump-to-latest-button]')
  const box = button.getBoundingClientRect()
  const glass = button.closest('[data-slot=glass]')
  const circle = glass?.getBoundingClientRect()
  const spacing = (steps) => steps * parseFloat(themed('width', '--spacing'))
  want('its target', `${box.width} by ${box.height}`, '44 by 44')
  want('its circle of glass', circle && [circle.left, circle.top, circle.width, circle.height].join(' '), [box.left, box.top, 44, 44].join(' '))
  const arrow = button.querySelector('svg')
  const drawn = arrow.getBoundingClientRect()
  want('its arrow\'s stroke', arrow.getAttribute('stroke-width'), '1.75')
  want('its arrow\'s size', `${drawn.width} by ${drawn.height}`, `${themed('width', '--spacing-icon')} by ${themed('height', '--spacing-icon')}`.replace(/px/g, ''))
  want('its arrow\'s colour', getComputedStyle(arrow).color, colour('foreground'))
  want('its arrow, a down arrow', [...arrow.classList].some((name) => name.startsWith('lucide-arrow-down')), true)
  const scroller = document.querySelector('main[data-testid=conversation-view]').getBoundingClientRect()
  const card = document.querySelector('[data-testid=composer-card]').getBoundingClientRect()
  near('its middle from the box\'s', (box.left + box.right) / 2 - (card.left + card.right) / 2, 0)
  near('its middle from the conversation\'s', (box.left + box.right) / 2 - (scroller.left + scroller.right) / 2, 0)
  near('its circle\'s foot above the conversation\'s', scroller.bottom - box.bottom, spacing(2))
  if (box.bottom > card.top) problems.push(`its foot at ${box.bottom}, past the box's top at ${card.top}`)
  return problems
}

// The arrow over the conversation made one colour, black and then white, at
// its least contrast with what is drawn beneath it, read from pixels.
async function arrowHeld(page) {
  const held = []
  for (const over of ['black', 'white']) {
    held.push(await overColour(page, SCROLLER, over, async () => {
      const [arrow] = await leastUnder(page, await inksOff(page, GLASS))
      await inksBack(page, GLASS)
      return { over, ratio: Math.round(arrow.ratio * 100) / 100 }
    }, GLASS))
  }
  return held
}

// The button's distance above the box's top, and its middle.
const placeOverBox = (page) =>
  page.evaluate((selector) => {
    const box = document.querySelector(selector).getBoundingClientRect()
    const card = document.querySelector('[data-testid=composer-card]').getBoundingClientRect()
    return { above: Math.round((card.top - box.bottom) * 10) / 10, middle: Math.round(((box.left + box.right) / 2 - (card.left + card.right) / 2) * 10) / 10, top: card.top }
  }, BUTTON)

// A reply arriving piece by piece, a paragraph every `every`
// milliseconds, until it is told to end, the second not before `goesOn`. A
// paragraph is drawn once it is whole.
function slowReply(stub, { pieces = 60, every = 120, goesOn = null } = {}) {
  const control = { ended: false }
  stub.script(async (turn) => {
    turn.record()
    let text = ''
    for (let piece = 0; piece < pieces && !control.ended; piece += 1) {
      const words = `Piece ${piece} of the plan, with the trains and the times written out in full.\n\n`
      text += words
      turn.piece(words)
      await turn.wait(every)
      await goesOn
    }
    turn.reply(text)
  })
  return control
}

// A reply of short messages that lands at once and is not ended until it is
// told to be, so that the App, with the pause between messages on, draws
// one a second.
function pacedReply(stub, { messages = 30 } = {}) {
  const control = { ended: false }
  stub.script(async (turn) => {
    turn.record()
    const text = Array.from({ length: messages }, (_, message) => `Stop ${message}.`).join('\n\n')
    turn.piece(`${text}\n\n`)
    while (!control.ended) await turn.wait(50)
    turn.reply(text)
  })
  return control
}

// The middle of what the conversation shows.
const middle = (page) =>
  page.$eval(SCROLLER, (scroller) => {
    const drawn = scroller.getBoundingClientRect()
    return { x: drawn.left + drawn.width / 2, y: drawn.top + drawn.height / 2 }
  })

// How a user scrolls the conversation a little up from its end, by less than
// a hundred points, and back down past it: a finger, which rests before it
// lifts so that nothing glides on; a wheel; and the keyboard, from the latest
// message's own control.
const drag = async (page, by) => {
  const cdp = await page.createCDPSession()
  const { x, y } = await middle(page)
  const finger = (type, ...touchPoints) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints })
  await finger('touchStart', { x, y: y - by / 2 })
  for (let step = 1; step <= 6; step += 1) await finger('touchMove', { x, y: y - by / 2 + (by * step) / 6 })
  await sleep(150)
  await finger('touchEnd')
  await cdp.detach()
}
const wheel = async (page, by) => {
  const { x, y } = await middle(page)
  await page.mouse.move(x, y)
  await page.mouse.wheel({ deltaY: -by })
}
const key = async (page, name) => {
  await page.$$eval('[data-testid=message-more]', (controls) => controls.at(-1).focus({ preventScroll: true }))
  await page.keyboard.press(name)
}
const WAYS = {
  'a finger': {
    up: (page) => drag(page, 60),
    back: async (page) => {
      for (let swipe = 0; swipe < 4; swipe += 1) await drag(page, -500)
    },
  },
  'a wheel': { up: (page) => wheel(page, 40), back: (page) => wheel(page, -2000) },
  'a key': { up: (page) => key(page, 'ArrowUp'), back: (page) => key(page, 'End') },
}
// The phone's window at another size, and its messages kept from the App.
async function windowOf(page, size) {
  await page.setViewport({ ...PHONE, ...size })
  await sleep(SETTLED)
}
const silent = (request) => (new URL(request.url()).pathname === '/api/messages' ? request.abort() : request.continue())
// Each other way the end moves on a phone, there and back: five more lines
// typed in the box, and deleted; the keyboard, risen and fallen, as the
// window it leaves; the banner, as the server falls silent and answers again;
// and the phone, turned on its side and back.
const MOVES = {
  'the box grows by five lines': async (page) => {
    await page.click('#composer-text')
    for (let line = 0; line < 5; line += 1) {
      await page.keyboard.type(`Line ${line}`)
      await page.keyboard.press('Enter')
    }
  },
  'the box is emptied': async (page) => {
    await page.$eval('#composer-text', (box) => box.select())
    await page.keyboard.press('Backspace')
  },
  'the keyboard rises': (page) => windowOf(page, { height: PHONE.height - 300 }),
  'the keyboard falls': (page) => windowOf(page, {}),
  'the top grows by the banner': async (page) => {
    await page.setRequestInterception(true)
    page.on('request', silent)
    refuse('net::ERR_FAILED', '/api/messages')
    await page.evaluate(() => window.dispatchEvent(new Event('online')))
    await page.waitForSelector('[data-testid=banner]')
  },
  'the banner goes': async (page) => {
    page.off('request', silent)
    await page.setRequestInterception(false)
    await page.evaluate(() => window.dispatchEvent(new Event('online')))
    await page.waitForFunction(() => !document.querySelector('[data-testid=banner]'))
  },
  'the phone is turned on its side': (page) => windowOf(page, { width: PHONE.height, height: PHONE.width }),
  'the phone is turned back': (page) => windowOf(page, {}),
}

// Waits until `more` tiles of the reply arriving have been drawn from now.
async function drawn(page, more) {
  const now = await page.$$eval(TILE, (tiles) => tiles.length)
  await page.waitForFunction((tile, wanted) => document.querySelectorAll(tile).length >= wanted, { timeout: 20000 }, TILE, now + more)
}

async function send(page, text) {
  await page.click('#composer-text')
  await page.keyboard.type(text)
  await page.click('[data-testid=composer-send]')
}

try {
  for (const { size, viewport, theme } of MODES) {
    const mode = `${size}, ${theme}`
    const touch = viewport.hasTouch

    // 1. Not shown at the end, at the opening, or before one screen; shown
    // past it; gone once back within it. Its look, its place, its name,
    // its order and its ring.
    {
      const { page, close } = await open({ viewport, theme })
      try {
        const start = await view(page)
        record(`${mode}: a long conversation opens at its end with no way back drawn, from the opening on`, start.below < 1 && !(await everShown(page)), JSON.stringify({ ...start, everShown: await everShown(page) }))
        await scrollTo(page, start.height - 8)
        const within = await shown(page)
        await scrollTo(page, start.height + 8)
        const past = await shown(page)
        await scrollTo(page, start.height - 8)
        const back = await shown(page)
        record(`${mode}: the way back is shown past one screen from the end, and not within it, before or after`, !within && past && !back, JSON.stringify({ within, past, back, height: start.height }))

        await scrollTo(page, 3 * start.height)
        const look = await page.evaluate(latestLook)
        look.push(...(await page.$$eval(GLASS, glassLook)))
        record(`${mode}: the way back is a round button of 44 on a circle of the kit's glass, its arrow at the App's stroke, centred a small step above the box`, look.length === 0, look.join('; '))
        const arrow = await arrowHeld(page)
        console.log(`  ${mode}: its arrow, ${arrow.map(({ over, ratio }) => `${ratio} over ${over}`).join(', ')}`)
        record(`${mode}: over a conversation all black and all white, its arrow holds 3 to 1 against the glass`, arrow.length === 2 && arrow.every(({ ratio }) => ratio >= 3), JSON.stringify(arrow))

        const facts = await page.evaluate((selector) => {
          const button = document.querySelector(selector)
          return {
            title: button.title,
            live: button.closest('[aria-live], [role=status], [role=alert], [role=log]') !== null,
            hidden: button.closest('[aria-hidden=true], [inert]') !== null,
          }
        }, BUTTON)
        const node = await page.accessibility.snapshot({ root: await page.$(BUTTON), interestingOnly: false })
        record(`${mode}: the way back is a button named "Jump to latest", in no live region`,
          node?.role === 'button' && node?.name === 'Jump to latest' && facts.title === 'Jump to latest' && !facts.live && !facts.hidden, JSON.stringify({ role: node?.role, name: node?.name, ...facts }))

        const order = await page.evaluate((selector) => {
          const all = [...document.querySelectorAll('button, [href], input, textarea, [tabindex]:not([tabindex="-1"])')].filter((element) => element.tabIndex >= 0 && !element.disabled)
          const at = all.indexOf(document.querySelector(selector))
          const name = (element) => element?.dataset.testid ?? element?.id ?? element?.tagName
          return { before: name(all[at - 1]), after: name(all[at + 1]), lastMessage: all[at - 1] === [...document.querySelectorAll('[data-testid=message-more]')].at(-1) }
        }, BUTTON)
        record(`${mode}: the keyboard reaches the way back after the latest message's control and before the box`, order.lastMessage && order.after === 'composer-text', JSON.stringify(order))

        await tabToButton(page)
        const rings = []
        for (const over of ['black', 'white']) rings.push(await overColour(page, SCROLLER, over, () => ringSeen(page), GLASS))
        const focused = await page.$eval(BUTTON, (button) => button.matches(':focus-visible'))
        record(`${mode}: the way back, reached by Tab, has the kit's ring, which holds 3 to 1 against what is on its inner side, over a conversation all black and all white`, focused && rings.every((ring) => ring.drawn === 'the theme\'s' && ring.ratio >= 3), `${focused} ${JSON.stringify(rings)}`)
        const ground = await askedOfGlass(page, 'the ground inside a ring', record)
        ground(`${mode}: on the inner side of the way back's ring is the page's ground, over a conversation all black and all white`, rings.every((ring) => ring.onGround), JSON.stringify(rings))
        await page.$eval(BUTTON, (button) => button.blur())

        // It keeps its place above the box as the box grows, and comes back
        // with it as the box is emptied.
        const before = await placeOverBox(page)
        await page.click('#composer-text')
        await page.keyboard.type('Ciao Rowan,')
        for (const line of ['the trains to Pisa leave every half hour,', 'and the fast ones take fifty minutes,', 'so we could be at the tower by eleven.']) {
          if (touch) await page.keyboard.press('Enter')
          else {
            await page.keyboard.down('Shift')
            await page.keyboard.press('Enter')
            await page.keyboard.up('Shift')
          }
          await page.keyboard.type(line)
        }
        await sleep(SETTLED)
        const grown = await placeOverBox(page)
        await page.$eval('#composer-text', (box) => box.select())
        await page.keyboard.press('Backspace')
        await sleep(SETTLED)
        const emptied = await placeOverBox(page)
        await page.$eval('#composer-text', (box) => box.blur())
        record(`${mode}: the way back keeps its place over the box as the box grows and as it is emptied`,
          grown.top < before.top - 40 && [grown, emptied].every((place) => place.above === before.above && Math.abs(place.middle) <= 0.5) && Math.abs(emptied.top - before.top) < 0.5,
          JSON.stringify({ before, grown, emptied }))

        // A phone's keyboard taking the window's foot: the App's frame
        // fitted to what is left above it, as the App fits it.
        const whole = await page.evaluate(() => document.documentElement.style.getPropertyValue('--app-height'))
        await page.evaluate((whole) => document.documentElement.style.setProperty('--app-height', `${parseFloat(whole) - 300}px`), whole)
        await sleep(SETTLED)
        const keyboard = await placeOverBox(page)
        await page.evaluate((whole) => document.documentElement.style.setProperty('--app-height', whole), whole)
        await sleep(SETTLED)
        record(`${mode}: the way back keeps its place over the box as a phone's keyboard takes the window's foot`,
          Math.abs(keyboard.top - (before.top - 300)) < 0.5 && keyboard.above === before.above && Math.abs(keyboard.middle) <= 0.5,
          JSON.stringify({ whole, before, keyboard }))

        await scrollTo(page, 0)
        record(`${mode}: the way back goes when the user scrolls back to the end`, !(await shown(page)), '')
      } catch (error) {
        record(`${mode}: the way back, shown and placed, the walk`, false, error.message.split('\n')[0])
      } finally {
        await close()
      }
    }

    // 2. A reply streaming in view brings no way back. Scrolled up while it
    // arrives, nothing moves and the way back is offered. A press travels
    // to the end through more than one place while the reply goes on
    // arriving, and the conversation follows it again; the button goes,
    // and the focus does not fall to the body or the box.
    {
      const { page, stub, close } = await open({ viewport, theme })
      try {
        const reply = slowReply(stub)
        await forgetShown(page)
        await send(page, 'Could you write out the whole day?')
        await page.waitForSelector('[data-testid=agent-message] [aria-busy=true]')
        await sleep(1200)
        const streaming = await view(page)
        record(`${mode}: while a reply streams in view, the conversation follows it and no way back is drawn`, streaming.below < 1 && !(await everShown(page)), JSON.stringify({ ...streaming, everShown: await everShown(page) }))

        await page.$eval(SCROLLER, (scroller) => (scroller.scrollTop = 0))
        await sleep(SETTLED)
        const up = await view(page)
        await sleep(800)
        const later = await view(page)
        record(`${mode}: a reply arriving while the user is scrolled up moves nothing`, up.top === 0 && later.top === 0 && later.below > up.below, JSON.stringify({ up, later }))
        record(`${mode}: scrolled up while a reply arrives, the way back is shown`, await shown(page), '')

        await watchTravel(page)
        await press(page, touch)
        await arrived(page)
        const travel = travelled(await places(page), 0)
        const after = []
        for (let look = 0; look < 4; look += 1) {
          await sleep(250)
          after.push(round((await view(page)).below))
        }
        const grew = await page.$$eval('[data-testid=agent-message] [data-testid=message-text]', (replies) => replies.at(-1).textContent.length)
        await sleep(400)
        const grewMore = await page.$$eval('[data-testid=agent-message] [data-testid=message-text]', (replies) => replies.at(-1).textContent.length)
        const focus = await page.evaluate(() => ({ body: document.activeElement === document.body, box: document.activeElement?.id === 'composer-text' }))
        record(`${mode}: a press travels through more than one place, only down, to the end, while the reply goes on arriving`,
          travel.between > 1 && travel.down && travel.endedBelow !== null && travel.endedBelow < 1, JSON.stringify(travel))
        record(`${mode}: after a press, the conversation follows the reply arriving, and the way back is gone`,
          after.every((below) => below < 1) && grewMore > grew && !(await shown(page)), JSON.stringify({ after, grew, grewMore }))
        record(`${mode}: after a press, the focus is on neither the body nor the box`, !focus.body && !focus.box, JSON.stringify(focus))
        reply.ended = true
        await page.waitForFunction(() => !document.querySelector('[data-testid=agent-message] [aria-busy=true]'), { timeout: 5000 })
      } catch (error) {
        record(`${mode}: a press while a reply arrives, the walk`, false, error.message.split('\n')[0])
      } finally {
        await close()
      }
    }

    // 3. A press by the keyboard leaves the focus on the latest message's
    // control, its ring round the message; a scroll of the user's own
    // during a travel takes it over at once.
    {
      const { page, close } = await open({ viewport, theme, count: 200 })
      try {
        await scrollTo(page, 1e6)
        await tabToButton(page)
        await page.keyboard.press('Enter')
        await arrived(page)
        const focus = await page.evaluate(() => {
          const latest = [...document.querySelectorAll('[data-testid=message-more]')].at(-1)
          const scroller = document.querySelector('main[data-testid=conversation-view]')
          return { latest: document.activeElement === latest, ring: latest.matches(':focus-visible'), gone: !document.querySelector('[data-testid=jump-to-latest-button]'), below: scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight }
        })
        record(`${mode}: a press by the keyboard takes the conversation to its end and leaves the focus on the latest message's own control, by the keyboard's ring`, focus.latest && focus.ring && focus.gone && focus.below < 1, JSON.stringify(focus))

        await page.evaluate(() => document.activeElement?.blur())
        await scrollTo(page, 1e6)
        await watchTravel(page)
        await press(page, touch)
        await sleep(150)
        const box = await page.$eval(SCROLLER, (scroller) => {
          const drawn = scroller.getBoundingClientRect()
          return { x: drawn.left + drawn.width / 2, y: drawn.top + drawn.height / 3 }
        })
        await page.mouse.move(box.x, box.y)
        await page.mouse.wheel({ deltaY: -400 })
        await sleep(600)
        const taken = await view(page)
        await sleep(600)
        const still = await view(page)
        record(`${mode}: a scroll of the user's own during a travel takes it over, short of the end, and the way back is offered again`,
          taken.below > taken.height && still.top === taken.top && (await shown(page)), JSON.stringify({ taken, still }))
      } catch (error) {
        record(`${mode}: the focus after a press, and a travel taken over, the walk`, false, error.message.split('\n')[0])
      } finally {
        await close()
      }
    }

    // 4. Under reduced motion the way back comes and goes at once, and a
    // press arrives at once.
    {
      const { page, close } = await open({ viewport, theme, reduced: true })
      try {
        await page.$eval(SCROLLER, (scroller) => (scroller.scrollTop = 0))
        await page.waitForSelector(BUTTON)
        const coming = await page.$eval('[data-testid=jump-to-latest]', (foot) => getComputedStyle(foot).animationName)
        await watchTravel(page)
        await press(page, touch)
        // Three frames: Vue takes the button away on the second frame after
        // the one it is told on, with no animation to wait for.
        const atOnce = await page.evaluate((selector) => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(() => {
          const scroller = document.querySelector(selector)
          resolve({ below: scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight, foot: document.querySelector('[data-testid=jump-to-latest]') !== null })
        })))), SCROLLER)
        await sleep(SETTLED)
        const travel = travelled(await places(page), 0)
        record(`${mode}, reduced motion: the way back comes with no animation, and a press arrives at the end at once and takes the button away at once`,
          coming === 'none' && atOnce.below < 1 && !atOnce.foot && travel.between === 0, JSON.stringify({ coming, atOnce, travel }))
      } catch (error) {
        record(`${mode}, reduced motion: the walk`, false, error.message.split('\n')[0])
      } finally {
        await close()
      }
    }

    // 5. A short conversation never offers it, even at its top.
    {
      const { page, close } = await open({ viewport, theme, count: 4 })
      try {
        await scrollTo(page, 1e6)
        const top = await view(page)
        record(`${mode}: a short conversation draws no way back, at its end or its top`, top.top === 0 && !(await everShown(page)), JSON.stringify({ ...top, everShown: await everShown(page) }))
      } catch (error) {
        record(`${mode}: a short conversation, the walk`, false, error.message.split('\n')[0])
      } finally {
        await close()
      }
    }
  }

  // 6. A phone on its side, with the safe areas of a phone with a notch:
  // the way back stands inside them, centred over the box and above it.
  for (const theme of ['light', 'dark']) {
    const { page, close } = await open({ viewport: { ...PHONE, width: 844, height: 390 }, theme })
    try {
      const cdp = await page.createCDPSession()
      let given = 'given'
      await cdp.send('Emulation.setSafeAreaInsetsOverride', { insets: { top: 0, bottom: 21, left: 47, right: 47 } }).catch((error) => (given = error.message))
      await sleep(SETTLED)
      await scrollTo(page, 1e6)
      const look = await page.evaluate(latestLook)
      const side = await page.$eval(BUTTON, (button) => {
        const box = button.getBoundingClientRect()
        return { left: box.left, right: box.right, width: innerWidth }
      })
      record(`phone on its side, ${theme}: the way back stands inside the safe areas, centred a small step above the box`,
        given === 'given' && look.length === 0 && side.left >= 47 && side.right <= side.width - 47, JSON.stringify({ given, look, side }))
    } catch (error) {
      record(`phone on its side, ${theme}: the walk`, false, error.message.split('\n')[0])
    } finally {
      await close()
    }
  }

  // 7. The longest conversation the server sends, 1,000 messages, crossed
  // from its top: a travel still, arriving at the end.
  for (const viewport of [PHONE, DESKTOP]) {
    const size = viewport === PHONE ? 'phone' : 'desktop'
    const { page, close } = await open({ viewport, theme: 'light', count: 1000 })
    try {
      await scrollTo(page, 1e6)
      const from = await view(page)
      await watchTravel(page)
      await press(page, viewport.hasTouch)
      await arrived(page)
      const travel = travelled(await places(page), 0)
      console.log(`  ${size}: 1,000 messages, ${Math.round(from.below / from.height)} screens, crossed in ${travel.took} ms through ${travel.between} places`)
      record(`${size}: a conversation of 1,000 messages is crossed by a travel through more than one place, to the end, within a second`,
        travel.between > 1 && travel.down && travel.endedBelow < 1 && travel.took !== null && travel.took < 1000, JSON.stringify({ screens: Math.round(from.below / from.height), ...travel }))
    } catch (error) {
      record(`${size}: 1,000 messages, the walk`, false, error.message.split('\n')[0])
    } finally {
      await close()
    }
  }

  // 8. Scrolled up by a little while a reply arrives, by each way, the
  // conversation stays where the user left it, with the reply going on under
  // it; scrolled back to its end, it follows the reply again. Then a scroll
  // the browser has yet to tell the App of, made in the page as the reply's
  // next words are drawn, which is the moment the App follows them in.
  for (const viewport of [PHONE, DESKTOP]) {
    const size = viewport === PHONE ? 'phone' : 'desktop'
    for (const way of viewport.hasTouch ? ['a finger'] : ['a wheel', 'a key']) {
      for (const paced of [false, true]) {
        const how = `${size}, scrolled up a little by ${way} while a reply ${paced ? 'is drawn one message at a time' : 'arrives in pieces'}`
        const { page, stub, close } = await open({ viewport, theme: 'light', paced })
        try {
          const reply = paced ? pacedReply(stub) : slowReply(stub, { pieces: 200 })
          await send(page, 'Could you write out the whole day?')
          await drawn(page, 2)
          await WAYS[way].up(page)
          await drawn(page, 2)
          const left = await view(page)
          await drawn(page, 2)
          const later = await view(page)
          record(`${how}: the conversation stays where it was left`, left.below > 1 && later.top === left.top && later.below > left.below, JSON.stringify({ left, later }))
          record(`${how}: less than a screen from the end, the way back is shown, since more has arrived there`, later.below < later.height && (await shown(page)), JSON.stringify(later))
          await WAYS[way].back(page)
          await drawn(page, 2)
          const back = await view(page)
          await sleep(SETTLED)
          record(`${how}: back at the end, the conversation follows it again, and the way back is gone`, back.below < 1 && back.top > later.top && !(await shown(page)), JSON.stringify({ later, back }))
          reply.ended = true
        } catch (error) {
          record(`${how}: the walk`, false, error.message.split('\n')[0])
        } finally {
          await close()
        }
      }
    }

    const { page, stub, close } = await open({ viewport, theme: 'light' })
    try {
      const reply = slowReply(stub, { pieces: 200 })
      await send(page, 'Could you write out the whole day?')
      await drawn(page, 2)
      const put = await page.$eval(SCROLLER, (scroller) => new Promise((resolve) => {
        const observer = new MutationObserver(() => {
          observer.disconnect()
          scroller.scrollTop -= 1500
          resolve(scroller.scrollTop)
        })
        observer.observe(scroller, { childList: true, subtree: true })
      }))
      await drawn(page, 2)
      const later = await view(page)
      record(`${size}: scrolled up in the moment a reply's words are drawn, the conversation stays where it was put`, later.top === put && later.below > later.height, JSON.stringify({ put, later }))
      reply.ended = true
    } catch (error) {
      record(`${size}: scrolled up in the moment a reply's words are drawn, the walk`, false, error.message.split('\n')[0])
    } finally {
      await close()
    }
  }

  // Long messages of hers written with marks, drawn formatted: the
  // conversation opens at its end, goes to it as she sends another, follows
  // the reply, and stays where she leaves it.
  for (const viewport of [PHONE, DESKTOP]) {
    const how = `${viewport === PHONE ? 'phone' : 'desktop'}, long messages of the user's written with marks`
    const { page, stub, close } = await open({ viewport, theme: 'light', typed: TYPED })
    try {
      const tall = await page.$$eval('[data-testid=user-text]', (all) => all.at(-1).getBoundingClientRect().height)
      const opened = { ...(await view(page)), everShown: await everShown(page), tall }
      record(`${how}: the conversation opens at its end with no way back drawn`, opened.below < 1 && !opened.everShown && tall > opened.height, JSON.stringify(opened))
      const reply = slowReply(stub, { pieces: 200 })
      await scrollTo(page, 2 * opened.height)
      await page.click('#composer-text')
      await page.keyboard.sendCharacter(TYPED)
      await page.click('[data-testid=composer-send]')
      await drawn(page, 2)
      const sent = await view(page)
      record(`${how}: one more is sent, and the conversation goes to its end and follows the reply`, sent.below < 1 && sent.top > opened.top + tall, JSON.stringify({ opened, sent }))
      await scrollTo(page, tall)
      const left = await view(page)
      await drawn(page, 2)
      const later = await view(page)
      record(`${how}: scrolled up while the reply arrives, the conversation stays where it was left`, later.top === left.top && later.below > left.below, JSON.stringify({ left, later }))
      reply.ended = true
    } catch (error) {
      record(`${how}, the walk`, false, error.message.split('\n')[0])
    } finally {
      await close()
    }
  }

  // 9. The end moved by each other way while a reply arrives, on a phone: at
  // the end, the conversation stays there; scrolled up a little, it stays
  // where it was left, or, on a phone turned, which wraps its messages anew,
  // where the turn put it. With the keyboard up and the user up a little, a
  // keyboard that falls leaves the end in view, and it is followed from
  // there. And drawn beneath an iPhone's status area it opens at its end.
  for (const up of [false, true]) {
    const who = up ? 'scrolled up a little' : 'at the end'
    const { page, stub, close } = await open({ viewport: PHONE, theme: 'light' })
    try {
      const reply = slowReply(stub, { pieces: 400, every: 250 })
      await send(page, 'Could you write out the whole day?')
      await drawn(page, 1)
      if (up) await WAYS['a finger'].up(page)
      let stood = await view(page)
      for (const [move, made] of Object.entries(MOVES)) {
        await made(page)
        await sleep(SETTLED)
        const moved = await view(page)
        await drawn(page, 1)
        const later = await view(page)
        const kept = move.startsWith('the phone is turned') || moved.top === stood.top
        record(`phone, ${who} while a reply arrives, and ${move}: the conversation stays ${up ? 'where it was left' : 'at its end'}`,
          up ? moved.below > 1 && kept && later.top === moved.top && later.below > moved.below : moved.below < 1 && later.below < 1, JSON.stringify({ stood, moved, later }))
        stood = later
      }
      reply.ended = true
    } catch (error) {
      record(`phone, ${who} as the end moves by each other way, the walk`, false, error.message.split('\n')[0])
    } finally {
      await close()
    }
  }
  {
    const { page, stub, close } = await open({ viewport: PHONE, theme: 'light' })
    try {
      let release
      const reply = slowReply(stub, { goesOn: new Promise((resolve) => (release = resolve)) })
      await send(page, 'Could you write out the whole day?')
      await page.waitForSelector('[data-testid=agent-message] [aria-busy=true]')
      await MOVES['the keyboard rises'](page)
      await WAYS['a finger'].up(page)
      const up = await view(page)
      await MOVES['the keyboard falls'](page)
      const fell = await view(page)
      release()
      await drawn(page, 2)
      const later = await view(page)
      record('phone, scrolled up a little over the keyboard, which falls: the end is in view, and is followed from there', up.below > 1 && fell.below < 1 && later.below < 1, JSON.stringify({ up, fell, later }))
      reply.ended = true
    } catch (error) {
      record('phone, scrolled up a little over the keyboard, which falls, the walk', false, error.message.split('\n')[0])
    } finally {
      await close()
    }
  }
  {
    // From the home screen the page is first given a height that is short by
    // the status area's.
    const AREAS = { top: 62, bottom: 34 }
    const { page, close } = await open({ viewport: { ...PHONE, height: PHONE.height - AREAS.top }, theme: 'light', areas: AREAS })
    try {
      const read = async () => ({
        ...(await view(page)),
        everShown: await everShown(page),
        row: await page.$eval('#open-agent', (agent) => agent.getBoundingClientRect().top),
        foot: await page.$eval('[data-testid=foot]', (foot) => foot.getBoundingClientRect().bottom - foot.querySelector('[data-testid=composer]').getBoundingClientRect().bottom),
      })
      const opened = await read()
      await windowOf(page, {})
      const whole = await read()
      record('phone, drawn beneath its status area from the home screen, its safe areas given in its first frame and the whole height after them: the conversation opens at its end, and stays there, with no way back drawn',
        whole.height > opened.height && [opened, whole].every((each) => each.row >= AREAS.top && each.foot === AREAS.bottom && each.below < 1 && !each.everShown), JSON.stringify({ opened, whole }))
    } catch (error) {
      record('phone, drawn beneath its status area from the home screen, the walk', false, error.message.split('\n')[0])
    } finally {
      await close()
    }
  }

  // 10. Scrolled up as the conversation can no longer be read, so that none
  // of it is shown but what had no answer: once it can be, it opens at its
  // end, as it does when the App opens, whether what was left of it was less
  // than the view shows or more.
  const messages = (page, count) => page.waitForFunction((wanted) => document.querySelectorAll('[data-testid=agent-message], [data-testid=user-message]').length === wanted, {}, count)
  const readAgain = (page) => page.evaluate(() => window.dispatchEvent(new Event('online')))
  const NARROW = { ...PHONE, width: 320, height: 568 }
  for (const { shape, viewport, refused = false } of [
    { shape: 'phone', viewport: PHONE },
    { shape: 'a narrow phone', viewport: NARROW },
    { shape: 'a narrow phone, its keyboard up', viewport: { ...NARROW, height: 315 } },
    { shape: 'a phone on its side', viewport: { ...PHONE, width: 844, height: 390 } },
    { shape: 'desktop', viewport: DESKTOP },
    { shape: 'phone, a message refused', viewport: PHONE, refused: true },
  ]) {
    const { page, stub, close } = await open({ viewport, theme: 'light' })
    try {
      if (refused) {
        stub.script(async (turn) => turn.refuse(400, 'invalid_character', 'half of a surrogate pair'))
        refuse(400, '/api/messages')
        await send(page, 'Could you write out the whole day, hour by hour? '.repeat(24))
        await page.waitForSelector('[data-testid=message-failure]')
      }
      const kept = refused ? 1 : 0
      await scrollTo(page, 1500)
      stub.state.conversationShut = 'key_or_file'
      for (const read of ['/api/messages', '/api/memory']) refuse(503, read)
      await readAgain(page)
      await messages(page, kept)
      await sleep(SETTLED)
      const whileShut = { ...(await view(page)), shown: await shown(page) }
      stub.state.conversationShut = null
      await readAgain(page)
      await messages(page, 60 + kept)
      await sleep(SETTLED)
      const opened = { ...(await view(page)), shown: await shown(page) }
      record(`${shape}: scrolled up as the conversation can no longer be read, it opens at its end once it can be, with no way back drawn`,
        opened.below < 1 && !opened.shown, JSON.stringify({ whileShut, opened }))
    } catch (error) {
      record(`${shape}: a conversation that can no longer be read, the walk`, false, error.message.split('\n')[0])
    } finally {
      await close()
    }
  }

  // 11. The view hidden, as behind another of the App's, while a reply
  // arrives, and shown again, also where it is scrolled in the frame it is
  // shown in: a user who has scrolled up is left where they were.
  for (const [size, viewport] of [['phone', PHONE], ['desktop', DESKTOP]]) {
    const { page, stub, close } = await open({ viewport, theme: 'light' })
    try {
      let release
      const reply = slowReply(stub, { goesOn: new Promise((resolve) => (release = resolve)) })
      await send(page, 'Could you write out the whole day?')
      await page.waitForSelector('[data-testid=agent-message] [aria-busy=true]')
      // Hidden until two more tiles have arrived, and shown scrolled by `by`.
      const behind = async (by) => {
        await page.$eval(SCROLLER, (scroller) => (scroller.style.display = 'none'))
        await drawn(page, 2)
        await sleep(SETTLED)
        await page.$eval(SCROLLER, (scroller, by) => {
          scroller.style.display = ''
          if (by) scroller.scrollTop += by
        }, by)
        await sleep(SETTLED)
        return view(page)
      }
      await scrollTo(page, 1500)
      release()
      const stood = await view(page)
      const again = await behind(0)
      const moved = await behind(-40)
      await scrollTo(page, 0)
      const atEnd = await behind(0)
      record(`${size}: the view hidden while a reply arrives, and shown again, leaves a user who had scrolled up where they were, and takes one at the end along`,
        Math.abs(again.top - stood.top) < 1 && Math.abs(moved.top - stood.top + 40) < 1 && atEnd.below < 1, JSON.stringify({ stood, again, moved, atEnd }))
      reply.ended = true
    } catch (error) {
      record(`${size}: the view hidden and shown again, the walk`, false, error.message.split('\n')[0])
    } finally {
      await close()
    }
  }

  // 12. An older page that arrives while the view is hidden, as where the user
  // asked for it and went to another of the App's: once the view is shown
  // again, the message they were reading stands where it stood.
  for (const [size, viewport] of [['phone', PHONE], ['desktop', DESKTOP]]) {
    const { page, stub, close } = await open({ viewport, theme: 'light' })
    try {
      stub.state.earlier = conversation(75).map((message) => ({ ...message, id: null, session: 'before' })).reverse()
      await readAgain(page)
      await messages(page, 90)
      await page.$eval(SCROLLER, (scroller) => (scroller.scrollTop = 0))
      await sleep(SETTLED)
      const stood = await page.$$eval('[data-place]', (places) => {
        const read = places.find((place) => place.getBoundingClientRect().top >= window.e2e.topEdge())
        read.dataset.read = ''
        return read.getBoundingClientRect().top
      })
      const seen = []
      for (const count of [120, 135]) {
        // Asked for and hidden at once, so that the page finds it hidden.
        await page.$eval(SCROLLER, (scroller) => {
          document.querySelector('#earlier-messages').click()
          scroller.style.display = 'none'
        })
        await messages(page, count)
        await sleep(SETTLED)
        await page.$eval(SCROLLER, (scroller) => (scroller.style.display = ''))
        await sleep(SETTLED)
        seen.push(await page.$eval('[data-read]', (read) => read.getBoundingClientRect().top))
      }
      record(`${size}: an older page that arrives while the view is hidden leaves the message the user was reading where it stood, once it is shown again, and so does the last`,
        seen.every((top) => Math.abs(top - stood) <= 1), JSON.stringify({ stood, seen }))
    } catch (error) {
      record(`${size}: an older page that arrives while the view is hidden, the walk`, false, error.message.split('\n')[0])
    } finally {
      await close()
    }
  }

  // 13. Update now, whose messages leave the page for as long as the App
  // takes to read them again, now as earlier ones: that is no conversation
  // that could not be read, and it takes no user who has scrolled up to the
  // end. The message that is read stands where it stood, by its words, on the
  // device that pressed, where the newest thirty are back; and on another, whose
  // messages are drawn as earlier ones at once, all of them.
  for (const [size, viewport, count] of [['phone', PHONE, 40], ['phone, a long conversation', PHONE, 120], ['desktop', DESKTOP, 40]]) {
    const { page, stub, close } = await open({ viewport, theme: 'light', count })
    try {
      const said = stub.state.messages.map((message) => ({ ...message, session: SESSION })).reverse()
      stub.state.afterNewSession = () => {
        stub.state.earlier = said
        stub.state.earlierSessions[SESSION] = { consolidation: 'pending', wrapped_up_at: null }
      }
      await page.setRequestInterception(true)
      page.on('request', async (request) => {
        if (new URL(request.url()).pathname === '/api/messages') await sleep(200)
        await request.continue()
      })
      const other = await page.browserContext().newPage()
      await listen(other)
      await measure(other)
      await other.emulate({ viewport, userAgent: await browser.userAgent() })
      await other.goto(page.url(), { waitUntil: 'networkidle0' })
      await messages(other, count)
      await sleep(SETTLED)
      await scrollTo(other, 900)
      const stood = await readBy(other)
      await page.bringToFront()
      await scrollTo(page, 1500)
      const read = await readBy(page)
      await page.click('#update-now')
      await page.waitForSelector('#update-go')
      await page.click('#update-go')
      await messages(page, 0)
      await page.waitForSelector('[data-testid=earlier] [data-testid=message-text]')
      await sleep(SETTLED)
      const updated = { ...(await view(page)), shown: await shown(page) }
      const kept = await readBy(page, read.words)
      record(`${size}: Update now takes no user who had scrolled up to the end, and offers them the way there`, updated.below > updated.height && updated.shown, JSON.stringify(updated))
      await other.bringToFront()
      await readAgain(other)
      await other.waitForSelector('[data-testid=earlier] [data-testid=message-text]')
      await sleep(SETTLED)
      const left = await readBy(other, stood.words)
      const [above, isEarlier] = await other.$eval(SCROLLER, (scroller) => [scroller.querySelectorAll('[data-testid$=-message]').length, !scroller.querySelector('[data-testid=message-more]')])
      console.log(`  ${size}: of the jump of a message with ${stood.above} above it, ${Math.abs(left.top - stood.top).toFixed(1)} points are left, where the view moved by ${(stood.scrolled - left.scrolled).toFixed(1)}`)
      record(`${size}: Update now leaves the message that is read where it stood on the device that pressed it, and on another, among all of them as earlier ones`,
        Math.abs(kept.top - read.top) <= 1 && above === count && isEarlier && stood.scrolled - left.scrolled > 12 && Math.abs(left.top - stood.top) <= 1, JSON.stringify({ read, kept, stood, left, above, isEarlier }))
    } catch (error) {
      record(`${size}: Update now for a user who has scrolled up, the walk`, false, error.message.split('\n')[0])
    } finally {
      await close()
    }
  }

  // And there however soon its messages are back, before the page is next laid
  // out or after: a user at the end is still at it, one who reads one of the
  // newest thirty is left with it, and one who reads another, which is not back,
  // is shown the latest.
  for (const held of [0, 200]) {
    for (const { who, below, stays } of [
      { who: 'at the end', below: 0, stays: false },
      { who: 'who reads one of the newest thirty', below: 1500, stays: true },
      { who: 'who reads one before them', below: 6000, stays: false },
    ]) {
      const { page, stub, close } = await open({ viewport: PHONE, theme: 'light', count: 120 })
      try {
        const said = stub.state.messages.map((message) => ({ ...message, session: SESSION })).reverse()
        stub.state.afterNewSession = () => (stub.state.earlier = said)
        if (held) {
          await page.setRequestInterception(true)
          page.on('request', async (request) => {
            if (new URL(request.url()).pathname === '/api/messages') await sleep(held)
            await request.continue()
          })
        }
        await scrollTo(page, below)
        const read = await readBy(page)
        await page.click('#update-now')
        await page.waitForSelector('#update-go')
        await page.click('#update-go')
        await messages(page, 30)
        await sleep(SETTLED)
        const after = { ...(await view(page)), shown: await shown(page) }
        const kept = stays ? await readBy(page, read.words) : null
        record(`phone: Update now, its messages back ${held ? `${held} ms later` : 'at once'}, ${stays ? 'leaves the message where it stood and offers the way to the latest to' : 'shows the latest to'} a user ${who}`,
          stays ? Math.abs(kept.top - read.top) <= 1 && after.shown : after.below < 1 && !after.shown, JSON.stringify({ read, kept, after }))
      } catch (error) {
        record(`phone: Update now, its messages back ${held ? `${held} ms later` : 'at once'}, for a user ${who}, the walk`, false, error.message.split('\n')[0])
      } finally {
        await close()
      }
    }
  }

  // 14. A session that has ended, and what the next one holds by then, in one
  // answer, as a phone finds it that wakes in the morning: read within a screen
  // of the end, so that nothing but what has come below offers the way there. A
  // message alone is less high than what those below the reader have lost, and
  // with none nothing has come.
  const MORNING = [
    { id: 'n1', sender: 'user', text: 'Good morning.', time: new Date().toISOString() },
    { id: 'n2', sender: 'agent', text: 'Good morning, Ines.', time: new Date().toISOString() },
  ]
  for (const [size, viewport] of [['phone', PHONE], ['desktop', DESKTOP]]) {
    for (const { what, next, below, behind } of [
      { what: 'a message and its reply', next: 2, below: 150 },
      { what: 'a message and its reply, behind another view', next: 2, below: 150, behind: true },
      { what: 'a message alone', next: 1, below: 400 },
      { what: 'nothing', next: 0, below: 400 },
    ]) {
      const { page, stub, close } = await open({ viewport, theme: 'light', count: 40 })
      try {
        await scrollTo(page, below)
        const before = { ...(await readBy(page)), shown: await shown(page) }
        const height = () => page.$eval(SCROLLER, (scroller) => scroller.scrollHeight)
        const was = await height()
        const show = (display) => page.$eval(SCROLLER, (scroller, display) => (scroller.style.display = display), display)
        if (behind) await show('none')
        stub.state.earlier = stub.state.messages.map((message) => ({ ...message, session: SESSION })).reverse()
        stub.state.session = '7e2d'.repeat(8)
        stub.state.messages = MORNING.slice(0, next)
        await readAgain(page)
        await messages(page, 40 + next)
        await sleep(SETTLED)
        if (behind) await show('')
        await sleep(SETTLED)
        const after = { ...(await readBy(page, before.words)), shown: await shown(page), grown: (await height()) - was, end: await view(page) }
        console.log(`  ${size}: a session ended, and ${what}: the conversation's height changes by ${round(after.grown)}, and it ends ${round(after.end.below)} below`)
        record(`${size}: a session that ends, and in the next ${what}, by one answer, leaves the message that is read where it stood and ${next ? 'offers' : 'does not offer'} the way to the latest`,
          !before.shown && after.shown === next > 0 && after.end.below < after.end.height && Math.abs(after.top - before.top) <= 1 && (next !== 1 || after.grown < 0), JSON.stringify({ before, after }))
      } catch (error) {
        record(`${size}: a session that ends, and in the next ${what}, the walk`, false, error.message.split('\n')[0])
      } finally {
        await close()
      }
    }
  }

  // 15. Update now with the dashboard in front for a part of it, in the orders
  // in which the conversation is not in front as its messages leave the page,
  // or as they are back. One who reads one of the newest thirty finds it where
  // it stood, and is offered the way to the latest; one who reads another, which
  // is not back, is at the end, is offered nothing, and is taken along from there.
  // So is one near the end, where no note is added there and the messages in view
  // lose more of their height than the user had scrolled up by.
  const BEFORE = 'before the server has answered'
  const AWAY = 'while its messages are away'
  const HERE_AGAIN = 'once they are back'
  for (const [size, viewport] of [['phone', PHONE], ['desktop', DESKTOP]]) {
    for (const { opened, left, below, stays, who = 'who reads one before the newest thirty', isNoted = true } of [
      { opened: AWAY, left: HERE_AGAIN, below: 1200, stays: true },
      { opened: BEFORE, left: AWAY, below: 1200, stays: true },
      { opened: BEFORE, left: HERE_AGAIN, below: 6000, stays: false },
      { opened: AWAY, left: HERE_AGAIN, below: 40, stays: false, who: 'whom the end comes up to', isNoted: false },
    ]) {
      const name = `${size}: Update now, the dashboard opened ${opened} and left ${left}`
      const { page, stub, close } = await open({ viewport, theme: 'light', count: 120 })
      try {
        const said = stub.state.messages.map((message) => ({ ...message, session: SESSION })).reverse()
        stub.state.afterNewSession = () => {
          stub.state.earlier = said
          if (isNoted) stub.state.earlierSessions[SESSION] = { consolidation: 'pending', wrapped_up_at: null }
        }
        // Each of the two requests is held until it is let go.
        const [answer, back] = ['/api/new-session', '/api/messages'].map((asked) => {
          const held = { asked }
          held.until = new Promise((resolve) => (held.letGo = resolve))
          return held
        })
        await page.setRequestInterception(true)
        page.on('request', async (request) => {
          await [answer, back].find(({ asked }) => asked === new URL(request.url()).pathname)?.until
          await request.continue()
        })
        const inFront = async (control) => {
          await page.click(control)
          await sleep(SETTLED)
        }
        await scrollTo(page, below)
        const read = await readBy(page)
        await page.click('#update-now')
        await page.waitForSelector('#update-go')
        await page.click('#update-go')
        for (const now of [BEFORE, AWAY, HERE_AGAIN]) {
          if (now === AWAY) answer.letGo()
          if (now === HERE_AGAIN) back.letGo()
          if (now !== BEFORE) await messages(page, now === AWAY ? 0 : 30)
          await sleep(SETTLED)
          if (now === opened) await inFront('#open-dashboard')
          if (now === left) await inFront('[data-testid=dashboard-back]')
        }
        const after = { ...(await view(page)), shown: await shown(page) }
        if (stays) {
          const kept = await readBy(page, read.words)
          record(`${name}, leaves the message where it stood and offers the way to the latest to a user who reads one of the newest thirty`,
            Math.abs(kept.top - read.top) <= 1 && after.shown, JSON.stringify({ read, kept, after }))
          continue
        }
        stub.state.session = '7e2d'.repeat(8)
        stub.state.messages = MORNING
        await readAgain(page)
        await messages(page, 30 + MORNING.length)
        await sleep(SETTLED)
        const next = { ...(await view(page)), shown: await shown(page) }
        record(`${name}, shows the latest to a user ${who}, and takes them along as the next message comes`,
          [after, next].every((each) => each.below < 1 && !each.shown), JSON.stringify({ read, after, next }))
      } catch (error) {
        record(`${name}, the walk`, false, error.message.split('\n')[0])
      } finally {
        await close()
      }
    }
  }

  record(QUIET, quiet().length === 0, quiet().join(' | '))
} catch (error) {
  console.error(error)
  results.push({ name: 'the run itself', ok: false, detail: String(error) })
} finally {
  await browser.close()
  await rm(profile, { recursive: true, force: true })
}
const failedCount = results.filter((result) => !result.ok).length
console.log(`${results.length - failedCount} passed, ${failedCount} failed`)
process.exit(failedCount ? 1 : 0)
