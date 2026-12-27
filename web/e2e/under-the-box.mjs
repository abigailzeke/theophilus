// What passes under the message box: the conversation, down to the screen's own
// edge, beneath a pane of glass that is read whatever passes. The built App,
// against the stub, in headless Chrome, at a phone's size, by touch and with an
// iPhone's safe areas, and at a desktop's, in light and in dark.
//
// 1. The place: the conversation reaches the screen's own edge, and the box stands
//    8 over the room of the home indicator, or over a keyboard, and on a computer
//    20 over the window's foot; and so does the question that takes its place,
//    whose two answers are pressed.
// 2. The end: the last message stands as far over the box in every frame, while a
//    message is sent, the box grows to five lines and is emptied, and takes a file,
//    a question and each band, and as the reply comes.
// 3. A reader, scrolled up: nothing moves by any of that. And the way to the latest
//    is offered just past one screen of what is shown.
// 4. The ground under the box, from pixels: the page's own at the screen's edge, or
//    where a keyboard begins, and evenly less from there to nothing at the foot's
//    upper side, over the least favourable that can pass.
// 5. A press: under the box a tap opens the menu of the message that lies there, a
//    drag from under it or beside it scrolls, and neither on the box reaches what
//    is beneath it; and on a desktop a click and the wheel in the same places, and
//    a file dropped there.
// 6. Every word at 4.5 to 1 and every mark at 3 to 1, from pixels, over black,
//    white, a green bubble, a grey one and a picture: at rest, with words, with all
//    that the box can hold, with Stop, under the pointer and pressed; Stop's edge at
//    3 to 1; the face that the bare controls have then; and the ring of each
//    control.
// 7. Where nothing is blurred, no letter is read through the box or under it.
// 8. Tab, from the conversation's beginning to its end and back: every stop whole
//    between the top and the box, and none placed there by the App.
// 9. The four bands of what went wrong, each in its place, with the row where it
//    was before each came, over a keyboard too; and in a low window with three
//    things quoted. The last of them clear of the dashboard's badge, with one thing
//    quoted, and where it is scrolled into view, with three over a keyboard and
//    with ten without one.
// 10. Every width of a phone, in text of 100, 150 and 200%, with 3 and with 128
//    waiting, with the longest name of a model and a short one.
// 11. Forced colours, at rest and with the focus.
// 12. The box itself, over a keyboard, scrolled up to the first of six things
//    quoted: it stays there as a reply ends, wherever in it the caret is.
//
// Each check is named by the mode, and a check that fails says what it found. The
// pictures go to E2E_SHOTS, or to e2e/shots. Run after `npm run build`:
//
//   node e2e/under-the-box.mjs [journey ...]
//
// runs the journeys that are named, or all of them.

import { mkdtemp, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { apart, bandLook, outOfView, stopEdge, stopRing } from './box-look.mjs'
import { launchChrome } from './chrome.mjs'
import { FREE, QUIET, TAKES, listen, measure, pressSend, quiet, refuse } from './drive.mjs'
import { paneLook } from './kit/glass.mjs'
import { inksBack, inksOff, leastUnder, lineSeen, overColour, pictureOf, ringSeen, sharpest } from './pixels.mjs'
import { fileObject, stubServer } from './servers.mjs'
import { SHOTS } from './shots.mjs'
import { frames, furthestFromEven, groundDrawn, tabThrough } from './top-look.mjs'

const PHONE = { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
const DESKTOP = { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false, hasTouch: false }
const MODES = ['phone', 'desktop'].flatMap((size) => ['light', 'dark'].map((theme) => ({ size, theme, viewport: size === 'phone' ? PHONE : DESKTOP })))
// An iPhone's, over the page and under it, and none.
const AREAS = { top: 62, bottom: 34, left: 0, right: 0 }
const NO_AREAS = { top: 0, bottom: 0, left: 0, right: 0 }
const KEYBOARD = 300
// Past the kit's transitions, the longest of which is the theme's base.
const SETTLED = 350

const CONVERSATION = 'main[data-testid=conversation-view]'
const FOOT = '[data-testid=foot]'
const CARD = '[data-testid=composer-card]'
const FIELD = '#composer-text'
const SEND = '[data-testid=composer-send]'
const LATEST = '[data-testid=jump-to-latest]'
const MODEL = '[data-testid=model-menu-trigger]'
const ATTACH = '[data-testid=composer-attach]'
const DASHBOARD = '#open-dashboard'
const BANDS = { tray: 'tray-sentences', quoted: 'quoted-sentences', stop: 'composer-not-stopped', model: 'model-sentence' }
const band = (name) => `[data-testid=${BANDS[name]}]`

const REPLY = 'The dome is free at 10:30 on Friday, and the Baptistery is next door to it.'
const MORE = Array.from({ length: 6 }, (_, at) => `And part ${at + 1} of the plan, long enough to take a line or two on a phone.`)
// The last of them is about a file.
const QUESTIONS = ['Which night suits dinner?', 'Is the map right?', 'Are these the right tickets?']
const TICKETS = QUESTIONS.at(-1)
const LONG_MODEL = 'claude-sonnet-5-5-20261201-experimental1'

// What the box is given, made here: a picture, a document, a file that is no
// picture whatever its name says, and one that opens nowhere but in a share sheet;
// and a picture the least favourable to the box's words in each theme.
const scratch = await mkdtemp(path.join(tmpdir(), 'theophilus-under-the-box-'))
const at = (name) => path.join(scratch, name)
const chrome = await launchChrome('theophilus-under-the-box')
await writeFile(at('map.png'), await pictureOf(chrome.browser, '#7a9', 320, 240))
await writeFile(at('packing-list.md'), '# Packing\n\n- The good shoes.\n')
await writeFile(at('broken.png'), 'no picture')
await writeFile(at('tickets.pdf'), '%PDF-1.4\n%%EOF\n')
const SIDES = [768, 576]
for (const [theme, colour] of [['light', 'black'], ['dark', 'white']]) await writeFile(at(`${theme}.png`), await pictureOf(chrome.browser, colour, ...SIDES))

const results = []
function record(name, ok, detail) {
  results.push({ name, ok, detail })
  console.log(`${ok ? 'pass' : 'FAIL'}: ${name}${detail && !ok ? ` (${detail})` : ''}`)
}
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))
const round = (value) => Math.round(value * 10) / 10
const two = (value) => Math.round(value * 100) / 100

// The open session: hers and his in turn, long enough to scroll a long way, his
// every fourth with a link in it, which the keyboard reaches.
function conversation(count = 40) {
  const t = Date.now()
  return Array.from({ length: count }, (_, i) => ({
    id: `m${i}`,
    sender: i % 2 ? 'user' : 'agent',
    text: i % 4 === 0
      ? `Reply ${i}: the trains are on [the timetable](https://example.com/timetable-${i}), and the first leaves at 8:15.`
      : `Message number ${i}, long enough to take a line or two on a phone, so that the conversation scrolls a long way.`,
    time: new Date(t - (count + 5 - i) * 60000).toISOString(),
  }))
}

// The App at the end of its conversation, with a model chosen, something to update
// and three things that wait on the dashboard, or as many as `waiting`; and with
// what `given` says besides: other messages with their files; other settings of the
// system's than its theme, as `features`; and, `unblurred`, a browser that has no
// backdrop-filter by either of its names.
async function open({ size, theme, viewport }, { messages = conversation(), files = {}, features = [], waiting = QUESTIONS, model = 'opus', areas = size === 'phone' ? AREAS : NO_AREAS, unblurred = false } = {}) {
  const served = await stubServer.begin({ messages, files })
  const context = await chrome.browser.createBrowserContext()
  const close = async () => {
    try {
      await context.close()
    } finally {
      await served.end()
    }
  }
  try {
    const { stub } = served
    stub.state.models.chosen = { conversation: model }
    stub.state.session = 'open'
    await served.outputsWritten([{ path: 'tickets.pdf', at: at('tickets.pdf'), changed: Date.now() - 3600000 }])
    await served.queue({ asked: waiting.map((question) => ({ kind: 'answer', question, recommendation: 'Tuesday at 20:00', file: question === TICKETS ? 'tickets.pdf' : null })) })
    const page = await context.newPage()
    const where = `${size}, ${theme}`
    await listen(page, { label: where })
    await measure(page)
    await page.emulate({ viewport, userAgent: await chrome.browser.userAgent() })
    await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }, ...features])
    const session = await page.createCDPSession()
    await session.send('Emulation.setSafeAreaInsetsOverride', { insets: areas })
    if (unblurred) {
      await page.setRequestInterception(true)
      page.on('request', async (request) => {
        if (request.resourceType() !== 'stylesheet') return request.continue()
        const given = await (await fetch(request.url())).text()
        await request.respond({ status: 200, contentType: 'text/css', body: given.replaceAll('backdrop-filter', 'no-such-filter') })
      })
    }
    await page.evaluateOnNewDocument(countWhatIsSet)
    await page.evaluateOnNewDocument(shareWhatIsGiven)
    await page.goto(served.url, { waitUntil: 'networkidle0' })
    await page.waitForSelector(MODEL)
    await page.waitForFunction((count) => document.querySelectorAll('[data-testid=agent-message], [data-testid=user-message]').length === count, {}, messages.length)
    await sleep(SETTLED)
    const isPhone = viewport.hasTouch
    const press = (selector) => (isPhone ? page.tap(selector) : page.click(selector))
    const app = {
      page, stub, served, where, isPhone, session, press, close,
      holds: (what, ok, detail) => record(`${where}: ${what}`, ok, typeof detail === 'string' ? detail : JSON.stringify(detail)),
      shoot: (what) => page.screenshot({ path: path.join(SHOTS, `under the box, ${what}, ${size}, ${theme}.png`) }),
      // Another height of the window, as a keyboard gives it where a field has the
      // focus.
      tall: async (height) => {
        await page.setViewport({ ...viewport, height })
        await sleep(SETTLED)
      },
      // Words, a line of them drawn before the next is typed.
      type: async (words) => {
        await page.focus(FIELD)
        for (const [index, line] of words.split('\n').entries()) {
          if (index) await newLine(page, isPhone)
          await page.keyboard.type(line)
          await frames(page)
        }
      },
      empty: async () => {
        await page.focus(FIELD)
        await page.$eval(FIELD, (field) => field.select())
        await page.keyboard.press('Backspace')
      },
      blur: async () => {
        await page.evaluate(() => document.activeElement.blur())
        await sleep(SETTLED)
      },
      // Files, given to the input that the control for them opens.
      choose: async (...names) => (await page.$('[data-testid=composer-files]')).uploadFile(...names.map(at)),
      // A question of the queue, pressed on the dashboard, and so quoted in the box:
      // on its tile, which shows the first few, or, `opened`, in its panel.
      quote: async (question, opened = false) => {
        await press(DASHBOARD)
        if (opened) {
          await (await page.waitForSelector('[data-testid=dashboard-view] [data-panel=queue] [data-testid=tile-title]')).evaluate((title) => title.click())
          await page.waitForSelector('[data-testid=panel-dialog]')
        }
        const control = await page.waitForFunction((words, within) => [...document.querySelectorAll(`${within} [data-slot=block-question] button`)].find((each) => each.getAttribute('aria-label').includes(words)), {}, question, opened ? '[data-testid=panel-dialog]' : '[data-testid=dashboard-view]')
        await sleep(TAKES)
        await control.evaluate((button) => button.click())
        await page.waitForFunction((words) => [...document.querySelectorAll('[data-testid=quoted]')].some((each) => each.getAttribute('aria-label') === words), {}, question)
        await sleep(TAKES)
      },
      // A message sent, whose reply is begun and then held until it is let on, by
      // land().
      reply: async (words = 'And Friday?') => {
        let on = () => {}
        const held = new Promise((resolve) => (on = resolve))
        stub.script(async (turn) => {
          turn.record()
          turn.piece(`${REPLY}\n\n`)
          await Promise.race([held, turn.stopped])
          for (const more of MORE) {
            turn.piece(`${more}\n\n`)
            await turn.wait(60)
          }
          turn.reply([REPLY, ...MORE].join('\n\n'), 1200, 200000)
        })
        await app.type(words)
        await pressSend(page, press)
        await page.waitForSelector(`${SEND}[data-state=stop]${FREE}`)
        await page.waitForFunction((said) => [...document.querySelectorAll('[data-testid=reply-tile]')].at(-1)?.textContent.trim() === said, {}, REPLY)
        await sleep(TAKES)
        return {
          land: async () => {
            on()
            await page.waitForSelector(`${SEND}[data-state=send]`)
            await sleep(SETTLED)
          },
        }
      },
      // What goes wrong with each: a file that is no picture; a quoted file whose
      // bytes are gone as it is shared, as it is where the pointer is a finger's; a
      // stop; and a model that is not saved.
      wrong: {
        tray: () => app.choose('broken.png'),
        quoted: async () => {
          await served.outputGone('tickets.pdf')
          refuse(410, '/api/outputs/tickets.pdf')
          await press('[data-testid=quoted-file]')
        },
        stop: async () => {
          const { messages } = await served.read()
          stub.stopping((stop) => stop.refuse(500, 'failed'))
          refuse(500, `/api/messages/${messages[0].id}/stop`)
          await press(SEND)
        },
        model: async () => {
          const lost = (request) => (request.method() === 'PUT' && new URL(request.url()).pathname === '/api/models' ? request.abort() : request.continue())
          await page.setRequestInterception(true)
          page.on('request', lost)
          refuse('net::ERR_FAILED', '/api/models')
          await press(MODEL)
          const other = await page.waitForSelector('[role=menuitemradio][aria-checked=false]')
          await sleep(SETTLED)
          await (isPhone ? other.tap() : other.click())
          await page.waitForSelector(band('model'))
          page.off('request', lost)
          await page.setRequestInterception(false)
        },
      },
      goesWrong: async (name) => {
        await app.wrong[name]()
        await page.waitForSelector(band(name))
        await sleep(SETTLED)
      },
    }
    return app
  } catch (error) {
    await close().catch(() => {})
    throw error
  }
}

// Runs in the page before the App: counts every scroll position that the page's
// scripts set, so that a walk by Tab can say whether the App moved a view itself;
// and each notice of a ResizeObserver that is left for a later frame, which is told
// by an error event alone.
function countWhatIsSet() {
  window.__scrolled = 0
  window.__loops = 0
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
  window.addEventListener('error', (event) => {
    if (/ResizeObserver loop/.test(event.message)) window.__loops += 1
  })
}

// Runs in the page before the App: a share sheet, which headless Chrome has not.
function shareWhatIsGiven() {
  Object.defineProperty(navigator, 'canShare', { configurable: true, value: () => true })
  Object.defineProperty(navigator, 'share', { configurable: true, value: async () => {} })
}

// A new line in the field: the return key on a phone, and Shift and Enter where
// Enter sends.
async function newLine(page, isPhone) {
  if (!isPhone) await page.keyboard.down('Shift')
  await page.keyboard.press('Enter')
  if (!isPhone) await page.keyboard.up('Shift')
}

const boxOf = (page, selector) => page.$eval(selector, (element) => (({ left, top, right, bottom, width, height }) => ({ left, top, right, bottom, width, height }))(element.getBoundingClientRect()))
const middleOf = ({ left, top, width, height }) => [left + width / 2, top + height / 2]
// Where each control of the row stands, from the window's foot.
const rowOf = (page) => page.$$eval('[data-testid=composer-row] button', (all) => all.map((each) => (({ left, bottom }) => `${Math.round(left)} ${Math.round(innerHeight - bottom)}`)(each.getBoundingClientRect())).join(', '))

// 1. The place.
async function thePlace(mode) {
  const app = await open(mode)
  const { page, press } = app
  const isPhone = mode.size === 'phone'
  const over = isPhone ? AREAS.bottom + 8 : 20
  try {
    const read = () => page.evaluate((view, card) => {
      const [scroller, box] = [view, card].map((part) => document.querySelector(part).getBoundingClientRect())
      return { past: innerHeight - scroller.bottom, over: innerHeight - box.bottom, foot: box.top - window.e2e.footEdge(), side: [box.left, innerWidth - box.right] }
    }, CONVERSATION, CARD)
    const rest = await read()
    app.holds(`the conversation reaches the ${isPhone ? "screen's own edge" : "window's foot"}, and the box stands ${over} over it`, rest.past === 0 && rest.over === over && rest.foot === 4, rest)
    const look = await page.$$eval(CARD, paneLook)
    app.holds('the box is the kit\'s pane of glass', look.length === 0, look.join(' | '))
    if (isPhone) {
      await page.focus(FIELD)
      await app.tall(PHONE.height - KEYBOARD)
      const above = await read()
      app.holds('over a keyboard the conversation reaches where that begins, and the box stands 8 over it', above.past === 0 && above.over === 8, above)
      await app.type('Then the 09:10, and we leave the bags at the hotel.')
      await sleep(SETTLED)
      await app.shoot('over a keyboard with words in it')
      await app.empty()
      await app.tall(PHONE.height)
      await app.blur()
    }

    // The question in the box's place, and each of its answers.
    const started = () => app.stub.log.filter(({ method, path: route }) => method === 'POST' && route === '/api/new-session').length
    const ask = async () => {
      await press('#update-now')
      await page.waitForSelector('#update-question')
      await sleep(SETTLED)
    }
    await ask()
    const question = await page.evaluate(() => ({ over: innerHeight - document.querySelector('#update-question').getBoundingClientRect().bottom, buttons: [...document.querySelectorAll('[data-testid=foot] button')].filter((button) => !window.e2e.unseen(button)).length }))
    app.holds(`the question that takes its place stands ${over} over it too, alone, with its two answers`, question.over === over && question.buttons === 2, question)
    await app.shoot('the question')
    await press('#update-cancel')
    await page.waitForFunction(() => !document.querySelector('#update-question'))
    const kept = started()
    await ask()
    await press('#update-go')
    await page.waitForFunction(() => !document.querySelector('#update-question') && !document.querySelector('#update-now'), { timeout: 10000 })
    app.holds('each of its answers takes a press: Cancel starts nothing, and Update now does', kept === 0 && started() === 1, [kept, started()])
  } finally {
    await app.close()
  }
}

// 2 and 3. In every frame from now on, as it is about to be painted: how far the
// last message stands over the box, how far the conversation is from its end, where
// it is scrolled to, and where the marked message stands. It is read in a
// ResizeObserver of the drive's own, which runs after the App's, created before it;
// a probe outside the App is resized on each frame to call it, deeper than the
// App's scrollers are. A frame in which another view is shown is left out.
const watch = (page) => page.evaluate((view, card) => {
  const [scroller, box] = [view, card].map((part) => document.querySelector(part))
  const edge = window.e2e.topEdge()
  const marked = [...scroller.querySelectorAll('[data-place]')].find((each) => each.getBoundingClientRect().top >= edge)
  window.__seen = []
  let probe = document.body.appendChild(document.createElement('div'))
  for (let depth = 0; depth < 3; depth += 1) probe = probe.appendChild(document.createElement('div'))
  probe.style.height = '1px'
  new ResizeObserver(() => {
    if (!scroller.clientHeight || !box.clientHeight) return
    window.__seen.push({
      over: box.getBoundingClientRect().top - [...scroller.querySelectorAll('[data-place]')].at(-1).getBoundingClientRect().bottom,
      end: scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight,
      top: scroller.scrollTop,
      mark: marked.getBoundingClientRect().top,
      box: box.getBoundingClientRect().height,
    })
  }).observe(probe)
  let isWide = false
  const flip = () => {
    probe.style.width = (isWide = !isWide) ? '2px' : '1px'
    requestAnimationFrame(flip)
  }
  requestAnimationFrame(flip)
}, CONVERSATION, CARD)
const seen = (page) => page.evaluate(() => window.__seen.splice(0))
const spread = (values) => [round(Math.min(...values)), round(Math.max(...values))]

// Everything that changes the box's height while a reply is on its way, one after
// another; `each` hears of every one once it is over.
async function everything(app, reply, each) {
  const { page } = app
  await app.type('One\ntwo\nthree\nfour\nfive')
  await each('five lines typed')
  await app.empty()
  await sleep(SETTLED)
  await each('emptied')
  await app.choose('packing-list.md')
  await page.waitForSelector('[data-testid=tray-item][data-state=arrived]')
  await sleep(SETTLED)
  await each('a file')
  await app.quote(TICKETS)
  await each('a question')
  for (const name of app.isPhone ? ['tray', 'quoted', 'stop', 'model'] : ['tray', 'stop', 'model']) {
    await app.goesWrong(name)
    await each(`the band of the ${name}`)
  }
  await reply.land()
  await each('the reply, whole')
}

async function theEnd(mode) {
  const app = await open(mode)
  const { page } = app
  try {
    const rest = await page.evaluate((card) => document.querySelector(card).getBoundingClientRect().top - [...document.querySelectorAll('[data-testid=stamp]')].at(-1).getBoundingClientRect().bottom, CARD)
    app.holds('at the end the last message, with its time under it, stands 12 over the box', Math.abs(rest - 12) < 0.5, rest)
    await watch(page)
    await sleep(100)
    const [{ over }] = await seen(page)
    const found = []
    const each = async (what) => {
      const all = await seen(page)
      found.push({ what, frames: all.length, over: spread(all.map((one) => one.over)), end: spread(all.map((one) => one.end)), boxes: new Set(all.map((one) => Math.round(one.box))).size })
    }
    const reply = await app.reply()
    await each('a message sent')
    await everything(app, reply, each)
    console.log(`  ${app.where}: the last message ${round(over)} over the box, in ${found.reduce((sum, { frames }) => sum + frames, 0)} frames`)
    app.holds('in every frame the last message stands as far over the box, and the conversation at its end: as a message is sent, the box grows to five lines and is emptied, takes a file, a question and each band, and as the reply comes',
      found.every((one) => one.frames > 3 && one.over.every((far) => Math.abs(far - over) < 1) && one.end.every((below) => Math.abs(below) < 1)) && found[1].boxes >= 5, { over, off: found.filter((one) => !one.over.every((far) => Math.abs(far - over) < 1) || !one.end.every((below) => Math.abs(below) < 1) || one.frames <= 3), boxes: found[1].boxes })
    const loops = await page.evaluate(() => window.__loops)
    app.holds('no notice of a ResizeObserver is left for a later frame by any of it', loops === 0, `${loops} left`)
  } finally {
    await app.close()
  }
}

async function aReader(mode) {
  const app = await open(mode)
  const { page } = app
  try {
    const reply = await app.reply()
    await page.$eval(CONVERSATION, (view) => (view.scrollTop -= 700))
    await sleep(SETTLED)
    await watch(page)
    await sleep(100)
    const [stood] = await seen(page)
    const found = []
    await everything(app, reply, async (what) => {
      const all = await seen(page)
      found.push({ what, frames: all.length, top: spread(all.map(({ top }) => top - stood.top)), mark: spread(all.map(({ mark }) => mark - stood.mark)) })
    })
    app.holds('scrolled up, nothing moves in any frame: as the box grows and is emptied, takes a file, a question and each band, and as a reply comes', found.every(({ frames: count, top, mark }) => count > 3 && [...top, ...mark].every((by) => Math.abs(by) < 0.5)), found.filter(({ frames: count, top, mark }) => count <= 3 || [...top, ...mark].some((by) => Math.abs(by) >= 0.5)))
    const loops = await page.evaluate(() => window.__loops)
    app.holds('and no notice of a ResizeObserver is left for a later frame', loops === 0, `${loops} left`)
  } finally {
    await app.close()
  }

  const fresh = await open(mode)
  try {
    const offered = {}
    for (const by of [-1, 2]) {
      await fresh.page.$eval(CONVERSATION, (view, by) => (view.scrollTop = view.scrollHeight - view.clientHeight - (window.e2e.footEdge() - window.e2e.topEdge()) - by), by)
      await sleep(SETTLED)
      offered[by] = await fresh.page.evaluate((latest) => {
        const arrow = document.querySelector(latest)?.getBoundingClientRect()
        return arrow ? round(window.e2e.footEdge() - arrow.bottom) : null
        function round(value) {
          return Math.round(value * 10) / 10
        }
      }, LATEST)
    }
    fresh.holds('the way to the latest is not offered a point short of one screen from the end, what is between the top and the box, and is two points on, 8 over the foot', offered[-1] === null && offered[2] === 8, offered)
  } finally {
    await fresh.close()
  }
}

// 4. The ground under the box.
async function theGround(mode) {
  const app = await open(mode)
  const { page } = app
  try {
    const drawn = async () => {
      const alpha = (await groundDrawn(page, CONVERSATION, FOOT)).alpha.toReversed()
      return { whole: two(alpha[0]), rows: alpha.length, ...furthestFromEven(alpha) }
    }
    const held = ({ whole, off }) => whole >= 0.98 && off <= 0.02
    const rest = await drawn()
    app.holds('the ground under the box is the page\'s own at the screen\'s edge, and falls evenly from there to nothing at the foot\'s upper side', held(rest), rest)
    const layers = await page.$eval(`${FOOT} > [data-slot=scroll-edge]`, (edge) => [edge.dataset.edge, getComputedStyle(edge).backdropFilter, getComputedStyle(edge).pointerEvents])
    app.holds('it is the kit\'s scroll edge, the lower one, blurs nothing and takes no press', layers.join() === 'bottom,none,none', layers)
    if (mode.size === 'phone') {
      await page.focus(FIELD)
      await app.tall(PHONE.height - KEYBOARD)
      const above = await drawn()
      app.holds('and so over a keyboard, from where that begins', held(above), above)
    }
  } finally {
    await app.close()
  }
}

// 5. A press, a drag and the wheel, under the box, beside it and on it. The message
// that lies at a point is found as the browser finds it, beneath the foot.
async function aPress(mode) {
  const app = await open(mode)
  const { page, session } = app
  const isPhone = mode.size === 'phone'
  try {
    // The top of a message of hers, moved to just under the box.
    const under = async () => {
      const [x, y] = await page.evaluate((view, card) => {
        const [scroller, box] = [view, card].map((part) => document.querySelector(part))
        const tile = [...scroller.querySelectorAll('[data-testid=user-message] [data-testid=message-text]')].at(-6)
        scroller.scrollTop += tile.getBoundingClientRect().top - box.getBoundingClientRect().bottom - 2
        tile.closest('[data-testid=user-message]').dataset.under = 'yes'
        const { left, width } = tile.getBoundingClientRect()
        return [left + width / 2, (box.getBoundingClientRect().bottom + innerHeight) / 2]
      }, CONVERSATION, CARD)
      await sleep(SETTLED)
      return [x, y]
    }
    const press = (x, y) => (isPhone ? page.touchscreen.tap(x, y) : page.mouse.click(x, y))
    const menu = () => page.evaluate(() => {
      const shown = [...document.querySelectorAll('[data-testid=message-menu]')].filter((each) => !window.e2e.unseen(each))
      return { menus: shown.length, ofIt: shown.some((each) => each.closest('[data-under=yes]')), focus: document.activeElement?.id || document.activeElement?.localName }
    })
    const place = await under()
    await press(...place)
    await sleep(SETTLED)
    const opened = await menu()
    app.holds('a press under the box opens the menu of the message that lies there, and gives the box no caret', opened.ofIt && opened.focus !== 'composer-text', opened)
    await press(...(await under()))
    await sleep(SETTLED)

    // How far it scrolls by a finger moved up by 60 from a point, or by the wheel.
    const top = () => page.$eval(CONVERSATION, (view) => view.scrollTop)
    const drags = async (x, y) => {
      const from = await top()
      if (isPhone) {
        const finger = (type, down) => session.send('Input.dispatchTouchEvent', { type, touchPoints: type === 'touchEnd' ? [] : [{ x, y: y - down }] })
        await finger('touchStart', 0)
        for (let step = 1; step <= 6; step += 1) await finger('touchMove', step * 10)
        await finger('touchEnd')
      } else {
        await page.mouse.move(x, y)
        await page.mouse.wheel({ deltaY: 60 })
      }
      await sleep(SETTLED)
      return Math.round((await top()) - from)
    }
    await page.$eval(CONVERSATION, (view) => (view.scrollTop = view.scrollHeight / 2))
    await sleep(SETTLED)
    const box = await boxOf(page, CARD)
    const empty = await page.evaluate((send, model) => {
      const [end, start] = [send, model].map((part) => document.querySelector(part).getBoundingClientRect())
      return [(start.right + end.left) / 2, (end.top + end.bottom) / 2]
    }, SEND, MODEL)
    const far = { under: await drags(box.left + box.width / 2, isPhone ? mode.viewport.height - 6 : box.bottom + 10), beside: await drags(box.left - 6, box.top + box.height / 2), on: await drags(...empty) }
    app.holds(`${isPhone ? 'a finger drawn up' : 'the wheel turned'} under the box or beside it scrolls the conversation, and on the box scrolls nothing`, far.under > 30 && far.beside > 30 && far.on === 0, far)

    // On the box, over a message that lies beneath it.
    await page.evaluate((view, card) => {
      const [scroller, box] = [view, card].map((part) => document.querySelector(part))
      const tile = [...scroller.querySelectorAll('[data-testid=user-message] [data-testid=message-text]')].at(-6)
      scroller.scrollTop += tile.getBoundingClientRect().top - box.getBoundingClientRect().top - 10
    }, CONVERSATION, CARD)
    await sleep(SETTLED)
    await app.blur()
    const before = await menu()
    await press(...empty)
    await sleep(SETTLED)
    const after = await menu()
    app.holds('a press on the box is the box\'s, which gives its field the caret, and opens nothing of what lies beneath it', before.menus === after.menus && after.focus === 'composer-text', { before, after })

    // A file dropped under the box, which the conversation takes, and one on it.
    if (isPhone) return
    const taken = []
    for (const y of [box.bottom + 10, box.top + 10]) {
      for (const type of ['dragEnter', 'dragOver', 'drop']) await session.send('Input.dispatchDragEvent', { type, x: box.left + 200, y, data: { items: [], files: [at('packing-list.md')], dragOperationsMask: 1 } })
      await sleep(SETTLED)
      taken.push((await page.$$('[data-testid=tray-item]')).length)
    }
    app.holds('a file dropped under the box is taken for the message, as one dropped on it', taken.join() === '1,2', taken)
  } finally {
    await app.close()
  }
}

// 6. The words and the marks of the box, taken off it, as inksOff gives them; the
// figures on the badge within the round of it, which their own box is as high as.
const boxInks = async (page) => (await inksOff(page, CARD)).map((ink) => (/^“(?:\d+|99\+)”$/.test(ink.name) ? { ...ink, y: ink.y + 3, height: ink.height - 6 } : ink))
// What the box holds in one state over each of the grounds that can pass beneath it:
// each word and mark by its least contrast, with the edge of Stop's disc and the ring
// round it where they are drawn, as `note` hears it.
async function overEach(page, note) {
  for (const [over, colourOf] of Object.entries(GROUNDS)) {
    await overColour(page, CONVERSATION, await colourOf(page), async () => {
      const { marks, ring } = apart(await boxInks(page))
      const rows = await leastUnder(page, marks)
      if (ring) rows.push({ name: 'Stop\'s ring', held: 3, ratio: await stopRing(page, ring) })
      await inksBack(page, CARD)
      const edge = await stopEdge(page)
      if (edge !== null) rows.push({ name: 'Stop\'s edge', held: 3, ratio: edge })
      note(over, rows)
    })
  }
}
const GROUNDS = { black: () => 'black', white: () => 'white', 'a green bubble': (page) => page.evaluate(() => window.e2e.colour('user-tile')), 'a grey bubble': (page) => page.evaluate(() => window.e2e.colour('muted')) }

async function everyWordAndMark(mode) {
  const picture = fileObject('0123456789abcdef', 'hers.png', 'image/png', 1000, SIDES, 'sent')
  const messages = conversation()
  messages.at(-7).files = [picture]
  const app = await open(mode, { messages, files: { [picture.id]: at(`${mode.theme}.png`) } })
  const { page } = app
  // The least of each kind, pressed or under the pointer apart, and all that is short.
  const least = new Map()
  const short = []
  let count = 0
  // Each of the box's words and marks, over each ground, held to what each holds.
  const note = (state, over, rows) => {
    for (const { name, ratio, held } of rows) {
      count += 1
      if (!(ratio >= held)) short.push(`${name} ${two(ratio)} over ${over}, ${state}`)
      const kind = `${held === 3 ? 'a mark' : 'words'}${/pressed|pointer/.test(state) ? ', held' : ''}`
      if (!least.has(kind) || ratio < least.get(kind).ratio) least.set(kind, { ratio, said: `${name} ${two(ratio)} over ${over}, ${state}` })
    }
  }
  const read = (state, where = page) => overEach(where, (over, rows) => note(state, over, rows))
  // The same while a picture of hers passes beneath the box, 12 points at a time.
  const readPassing = async (state) => {
    const inks = await boxInks(page)
    const [card, height] = [await boxOf(page, CARD), await page.$eval('[data-testid=file-picture]', (tile) => tile.getBoundingClientRect().height)]
    for (let top = card.bottom; top > card.top - height; top -= 12) {
      await page.$eval(CONVERSATION, (view, top) => (view.scrollTop += view.querySelector('[data-testid=file-picture]').getBoundingClientRect().top - top), top)
      await frames(page)
      note(state, 'a picture', await leastUnder(page, inks))
    }
    await inksBack(page, CARD)
  }
  // Each control under the pointer, and pressed and let go of elsewhere, where it
  // does nothing.
  const faceOf = (selector) => page.$eval(selector, (button) => {
    const face = getComputedStyle(button, '::before')
    const drawn = face.content === 'none' ? getComputedStyle(button).backgroundColor : face.backgroundColor
    return ['accent', 'glass-hover', 'pressed'].find((name) => window.e2e.colour(name) === drawn) ?? (window.e2e.parse(drawn).a ? drawn : 'none')
  })
  const held = async (selector, how, readIt) => {
    const [x, y] = middleOf(await boxOf(page, selector))
    await page.mouse.move(x, y)
    if (how === 'pressed') await page.mouse.down()
    await sleep(SETTLED)
    try {
      return await readIt()
    } finally {
      await page.mouse.move(mode.viewport.width / 2, 300)
      if (how === 'pressed') await page.mouse.up()
      await sleep(SETTLED)
    }
  }
  try {
    await read('at rest')
    await page.$eval(CONVERSATION, (view) => (view.scrollTop = view.scrollHeight))
    await readPassing('at rest')
    // A green bubble that begins behind the box and ends under it.
    await page.evaluate((view, card) => {
      const tile = [...document.querySelectorAll('[data-testid=user-message] [data-testid=message-text]')].at(-2)
      document.querySelector(view).scrollTop += tile.getBoundingClientRect().top - document.querySelector(card).getBoundingClientRect().top - 20
    }, CONVERSATION, CARD)
    await sleep(SETTLED)
    await app.shoot('at rest over a green bubble')

    await app.type('Then the 09:10, and we leave the bags at the hotel.')
    await app.blur()
    await read('with words')
    const ways = mode.size === 'desktop' ? ['under the pointer', 'pressed'] : ['pressed']
    const faces = {}
    for (const how of ways) {
      for (const [name, control] of [['plus', ATTACH], ['the dashboard', DASHBOARD], ['Send', SEND]]) {
        await held(control, how, async () => {
          faces[`${name}, ${how}`] = await faceOf(control)
          await read(`with ${name} ${how}`)
        })
      }
      faces[`the gear, ${how}`] = await held('#open-settings', how, () => faceOf('#open-settings'))
    }
    if (mode.size === 'desktop') await held(MODEL, 'under the pointer', async () => {
      faces['the model, under the pointer'] = await faceOf(MODEL)
      await read('with the model under the pointer')
    })
    // A press on the model opens its menu, and what it has then is its press's.
    await app.press(MODEL)
    await page.waitForSelector('[role=menu]')
    await sleep(SETTLED)
    await read('with the model\'s menu open')
    await page.keyboard.press('Escape')
    await page.waitForFunction(() => !document.querySelector('[role=menu]'))
    await app.blur()
    const wanted = { 'plus, pressed': 'pressed', 'the dashboard, pressed': 'pressed', 'the gear, pressed': 'pressed', ...(mode.size === 'desktop' && { 'plus, under the pointer': 'accent', 'the dashboard, under the pointer': 'accent', 'the model, under the pointer': 'accent' }) }
    const other = Object.entries(wanted).filter(([name, face]) => faces[name] !== face)
    app.holds(`pressed, plus and the dashboard have the face that the gear in the top has then${mode.size === 'desktop' ? ', and under the pointer the wash that the model beside them has' : ''}`, other.length === 0, { faces, other })

    // All that the box can hold.
    await app.empty()
    await app.choose('map.png', 'packing-list.md')
    await page.waitForFunction(() => document.querySelectorAll('[data-testid=tray-item][data-state=arrived]').length === 2)
    await app.quote(QUESTIONS[0])
    await app.blur()
    await read('with a picture, a document and a question')
    await page.$eval(CONVERSATION, (view) => (view.scrollTop = view.scrollHeight - view.clientHeight - 150))
    await sleep(SETTLED)
    await app.shoot('with a picture, a document and a question')
    await app.goesWrong('tray')
    await app.goesWrong('model')
    await read('with two bands')
    await app.close()
  } catch (error) {
    await app.close().catch(() => {})
    throw error
  }

  const stops = await open(mode)
  try {
    const { page: other } = stops
    await stops.reply()
    await stops.blur()
    await read('with Stop', other)
    await other.$eval(CONVERSATION, (view) => (view.scrollTop -= 90))
    await sleep(SETTLED)
    await stops.shoot('Stop')
    const [x, y] = middleOf(await boxOf(other, SEND))
    await other.mouse.move(x, y)
    await other.mouse.down()
    await sleep(SETTLED)
    await read('with Stop pressed', other)
    await other.mouse.move(mode.viewport.width / 2, 300)
    await other.mouse.up()
    stops.stub.stopping(() => new Promise(() => {}))
    await stops.press(SEND)
    await other.waitForSelector(`${SEND}[data-state=stopping]`)
    await sleep(SETTLED)
    await read('with Stop held, stopping', other)
  } finally {
    await stops.close()
  }
  for (const { said } of least.values()) console.log(`  ${app.where}: the least, ${said}`)
  app.holds('every word in the box holds 4.5 to 1, a placeholder and a field\'s words among them, and every mark and Stop\'s edge 3 to 1, over black, white, a green bubble, a grey one and a picture: at rest, with words, with all that it can hold and with Stop, and with each control under the pointer or pressed', count > 200 && short.length === 0, `${count} read; ${[...new Set(short)].join(' | ')}`)
}

// The ring of each control, reached by the keyboard from the field on.
async function theRings(mode) {
  const app = await open(mode)
  const { page } = app
  try {
    await app.type('Ready')
    const rings = []
    for (const over of ['black', 'white']) {
      await overColour(page, CONVERSATION, over, async () => {
        await page.focus(FIELD)
        for (const wanted of ['composer-attach', 'open-dashboard', 'model-menu-trigger', 'composer-send']) {
          await page.keyboard.press('Tab')
          await sleep(SETTLED)
          const on = await page.evaluate(() => document.activeElement.dataset.testid)
          rings.push({ on, over, ok: on === wanted, ...(await ringSeen(page)) })
        }
      })
    }
    console.log(`  ${app.where}: the least of the rings, ${Math.min(...rings.map(({ ratio }) => ratio))} to 1`)
    app.holds('each control of the box, reached by the keyboard, draws the kit\'s ring, which holds 3 to 1 against what is on its inner side, over black and over white', rings.length === 8 && rings.every(({ ok, drawn, ratio }) => ok && drawn === 'the theme\'s' && ratio >= 3), rings.filter(({ ok, drawn, ratio }) => !ok || drawn !== 'the theme\'s' || ratio < 3))
  } finally {
    await app.close()
  }
}

// 7. Where nothing is blurred beneath the box: the browser cannot, or the user asks
// for less transparency or for more contrast. For the last two the blur is taken off
// here, so that what is read is the strength of the glass alone.
const SOLID = [
  { why: 'in a browser that blurs nothing', unblurred: true },
  { why: 'with less transparency asked for', features: [{ name: 'prefers-reduced-transparency', value: 'reduce' }] },
  { why: 'with more contrast asked for', features: [{ name: 'prefers-contrast', value: 'more' }] },
]
async function whereNothingIsBlurred(mode) {
  for (const { why, ...setting } of SOLID) {
    const app = await open(mode, setting)
    const { page } = app
    try {
      await page.evaluate(() => {
        const none = new CSSStyleSheet()
        none.replaceSync('* { backdrop-filter: none !important }')
        document.adoptedStyleSheets = [none]
      })
      // Two places of the foot in which it holds nothing: the box down to its
      // controls, with the words of its field taken off, from its very edge, where
      // the ground under it has given way; and the room under the box. And as much
      // of what is shown over it, where the same letters are whole.
      await inksOff(page, CARD)
      const [card, foot] = [await boxOf(page, CARD), await page.evaluate(() => window.e2e.footEdge())]
      const [x, width] = [card.left + 30, Math.min(card.width - 60, 300)]
      const under = { x, width, y: card.bottom + 3, height: mode.viewport.height - card.bottom - 3 }
      const places = [{ x, width, y: card.top + 1, height: 36 }, under, { x, width, y: foot - 60, height: 44 }]
      const letters = []
      // Whether the message lies there now, beneath the box or under it, as the
      // browser finds it: letters that never pass could not be read.
      const lies = ({ x, y, width, height }) => page.evaluate((left, down) => document.elementsFromPoint(left, down).some((each) => each.closest('[data-passing=yes]')), x + width / 2, y + height / 2)
      for (const [items, from] of [['[data-testid=agent-message] [data-testid=message-text]', -5], ['[data-testid=user-message] [data-testid=message-text]', -5]]) {
        await page.$eval(CONVERSATION, (view, items, from) => [...view.querySelectorAll('[data-passing]')].concat([...view.querySelectorAll(items)].at(from)).forEach((each, at, all) => (each.dataset.passing = at === all.length - 1 ? 'yes' : 'no')), items, from)
        const most = places.map(() => 0)
        const passed = places.map(() => 0)
        for (let top = foot - 70; top < mode.viewport.height; top += 3) {
          await page.$eval(CONVERSATION, (view, items, from, top) => (view.scrollTop += [...view.querySelectorAll(items)].at(from).getBoundingClientRect().top - top), items, from, top)
          await frames(page)
          for (const [index, place] of places.entries()) {
            most[index] = Math.max(most[index], await sharpest(page, place))
            passed[index] += (await lies(place)) ? 1 : 0
          }
        }
        letters.push({ through: most[0], under: most[1], over: most[2], passed })
      }
      await inksBack(page, CARD)
      app.holds(`${why}: as his text and her tile pass beneath the box, nothing of a letter of either is read through it or under it, each less than a fiftieth as sharp there as over it`, letters.every(({ through, under: below, over, passed }) => over > 60 && passed.every((times) => times > 3) && Math.max(through, below) * 50 <= over), letters)
      await app.shoot(why)
    } finally {
      await app.close()
    }
  }
}

// 8. Tab, from the conversation's beginning to its end and back.
async function byTab(mode) {
  const app = await open(mode)
  const { page } = app
  try {
    await page.$eval(CONVERSATION, (view) => (view.scrollTop = 0))
    await sleep(SETTLED)
    for (const [how, from, isBack] of [['from its beginning to its end', '#open-settings', false], ['and back', FIELD, true]]) {
      const walk = await tabThrough(page, CONVERSATION, from, isBack)
      console.log(`  ${app.where}: ${walk.stops} stops ${how}, and then ${walk.left}`)
      app.holds(`Tab through the conversation, ${how}: every stop stands whole between the top and the box, and the App set no scroll position for it`, walk.stops > 30 && walk.hidden.length === 0 && walk.moved === 0, { ...walk, hidden: walk.hidden.slice(0, 4) })
    }
  } finally {
    await app.close()
  }
}

// Runs in the page: how far over the dashboard's badge, which begins above the row,
// a band ends. Under 0 the badge lies on it.
const overTheBadge = (band) => document.querySelector('#open-dashboard [data-slot=count-badge]').getBoundingClientRect().top - band.getBoundingClientRect().bottom

// 9. The four bands. A quoted file is shared where the pointer is a finger's, so
// that its band is read on the wide page by touch too.
async function theBands(mode) {
  const app = await open({ ...mode, viewport: { ...mode.viewport, isMobile: true, hasTouch: true } })
  const { page } = app
  const isPhone = mode.size === 'phone'
  try {
    // Each with where it must stand: what is right before it and right after it, by
    // their handles, less what is kept from the eye.
    const beside = (name) => page.$eval(band(name), (each) => {
      const all = [...each.parentElement.children].filter((one) => !window.e2e.unseen(one))
      const nameOf = (one) => one?.dataset.testid ?? one?.localName ?? null
      return [nameOf(each.parentElement), nameOf(all[all.indexOf(each) - 1]), nameOf(all[all.indexOf(each) + 1])]
    })
    const rows = [await rowOf(page)]
    const places = {}
    const looks = []
    const comes = async (name) => {
      await app.goesWrong(name)
      places[name] = await beside(name)
      looks.push(...(await page.$eval(band(name), bandLook)))
      rows.push(await rowOf(page))
    }
    await comes('model')
    if (isPhone) {
      await page.$eval(CONVERSATION, (view) => (view.scrollTop -= 90))
      await sleep(SETTLED)
      await app.shoot('a model that was not saved')
    }
    const reply = await app.reply()
    await app.choose('packing-list.md')
    await page.waitForSelector('[data-testid=tray-item][data-state=arrived]')
    await comes('tray')
    await comes('stop')
    await app.quote(TICKETS)
    await comes('quoted')
    places.stop = await beside('stop')
    app.holds('each band stands where what it is about does: of the files under them in their tray; of what is quoted over all of it; and of a stop and then of a model right over the message\'s own field, or, where that has given way, last of all',
      JSON.stringify(places) === JSON.stringify({ model: ['composer-above', null, 'grow-field'], tray: ['file-tray', 'ul', null], stop: ['composer-above', 'composer-quoted', 'model-sentence'], quoted: ['composer-above', 'file-tray', 'composer-quoted'] }), places)
    app.holds('each is the red band, its mark red and its words in the ink, an alert, its corner in line with the box\'s', looks.length === 0, looks.join(' | '))
    app.holds('the row is where it was before each of them came', new Set(rows).size === 1, rows)
    const over = await page.$eval(band('model'), overTheBadge)
    app.holds('the last of them, with one thing quoted, is clear of the dashboard\'s badge', over >= 0, over)
    const audit = await page.evaluate(() => window.e2e.audit().problems)
    app.holds('with all four, every word and control is as it is held to, and nothing is past the side', audit.length === 0, audit.join(' | '))
    await app.shoot('the four bands')
    await reply.land()
  } finally {
    await app.close()
  }
}

// The last band where what is quoted leaves it no room, so that it is scrolled into
// view, as a keyboard rises or as more is quoted: with words of the user's own under
// it, which are then out of view, and where their field has given way.
const TEN = Array.from({ length: 10 }, (_, at) => `${at + 1}. Which night suits dinner?`)
async function clearOfTheBadge(mode) {
  const app = await open(mode, { waiting: TEN })
  const { page } = app
  try {
    const found = []
    const read = async (what) => found.push({ what, over: await page.$eval(band('stop'), overTheBadge), out: await page.evaluate(outOfView, [BANDS.stop]) })
    const overAKeyboard = async (what) => {
      await app.tall(PHONE.height - KEYBOARD)
      await read(`three over a keyboard, ${what}`)
      await app.shoot(`a stop that failed, three quoted over a keyboard, ${what}`)
      await app.tall(PHONE.height)
    }
    const reply = await app.reply()
    await app.goesWrong('stop')
    await app.type('Then the 09:10.')
    for (const question of TEN.slice(0, 3)) await app.quote(question, true)
    await overAKeyboard('words under it')
    await app.empty()
    await page.focus('[data-testid=quoted]:nth-child(3) textarea')
    await page.waitForFunction((field) => !document.querySelector(field), {}, FIELD)
    await overAKeyboard('nothing under it')
    for (const question of TEN.slice(3)) await app.quote(question, true)
    await read('ten')
    await app.shoot('a stop that failed, ten quoted')
    app.holds('the last band, scrolled into view, is whole there and clear of the dashboard\'s badge: with three quoted over a keyboard, with words under it and with none, and with ten without a keyboard', found.every(({ over, out }) => over >= 0 && out.length === 0), found)
    await reply.land()
  } finally {
    await app.close()
  }
}

// Over a keyboard, and in the low window of a phone of 375 with one up, which has no
// safe areas: three things quoted, with the caret in the last answer. Both of those
// that are the box's own are there more than such a window has the room for.
const [LAST, ANSWER] = ['[data-testid=quoted]:nth-child(3) textarea', '[data-testid=quoted-answer]']
const OVER_A_KEYBOARD = [
  { what: 'a file that was refused', names: ['tray'], field: FIELD },
  { what: 'a quoted file that did not open', names: ['quoted'], quotes: [TICKETS], field: ANSWER },
  { what: 'a stop that failed and a model that was not saved', names: ['stop', 'model'], field: FIELD },
  { what: 'a stop that failed', names: ['stop'], quotes: QUESTIONS, field: LAST, isLow: true },
  { what: 'a model that was not saved', names: ['model'], quotes: QUESTIONS, field: LAST, isLow: true },
  { what: 'both', names: ['stop', 'model'], quotes: QUESTIONS, field: LAST, isLow: true },
]
async function theBandsOverAKeyboard(mode) {
  for (const { what, names, quotes = [], field, isLow = false } of OVER_A_KEYBOARD) {
    const app = await open({ ...mode, viewport: { ...PHONE, width: isLow ? 375 : PHONE.width } }, { areas: isLow ? NO_AREAS : AREAS })
    const { page } = app
    try {
      const reply = await app.reply()
      for (const question of quotes) await app.quote(question)
      await page.focus(field)
      await app.tall(isLow ? 407 : PHONE.height - KEYBOARD)
      const before = await rowOf(page)
      for (const name of names) {
        await app.goesWrong(name)
        await page.focus(field)
        await sleep(SETTLED)
      }
      const isMore = isLow && names.length > 1
      const [row, out] = [await rowOf(page), await page.evaluate(outOfView, isMore ? [] : names.map((name) => BANDS[name]))]
      app.holds(`${isLow ? 'at 375 by 407 with three quoted' : 'over a keyboard'}, ${what}: ${isMore ? '' : 'what is said of it, '}the row, where it was, and the line with the caret are in view`, row === before && out.length === 0, { before, row, out })
      await app.shoot(`${what}, ${isLow ? 'at 375 by 407 with three quoted' : 'over a keyboard'}`)
      await reply.land()
    } finally {
      await app.close()
    }
  }
}

// 10. Every width, in text of three sizes. Runs in the page: each control of the box
// that is under 44 by 44 or has no name; each mark of the row's that is not in its
// disc; what the badge covers; and what is past the side of the box or of the window,
// but in the row of files, which slides sideways.
function outOfShape(isLong) {
  const [card, row] = ['composer-card', 'composer-row'].map((name) => document.querySelector(`[data-testid=${name}]`))
  const box = card.getBoundingClientRect()
  const problems = [...window.e2e.controls(card).problems, ...window.e2e.pastTheSide()]
  for (const control of card.querySelectorAll('button, a[href]')) if (!(control.getAttribute('aria-label') ?? control.textContent).trim()) problems.push(`a control with no name: ${control.dataset.testid}`)
  for (const control of row.querySelectorAll('button')) {
    const name = control.dataset.testid
    const { left, right } = control.getBoundingClientRect()
    if (left < box.left - 0.5 || right > box.right + 0.5) problems.push(`past the box: ${name}`)
    const face = getComputedStyle(control, '::before')
    if (face.content === 'none') continue
    const disc = parseFloat(face.width) / 2
    const [x, y] = ((each) => [each.left + each.width / 2, each.top + each.height / 2])(control.getBoundingClientRect())
    for (const mark of [...control.querySelectorAll(':scope > svg')].filter((each) => !window.e2e.unseen(each))) {
      const drawn = mark.getBoundingClientRect()
      const reach = Math.max(...[[drawn.left, drawn.top], [drawn.right, drawn.bottom]].map(([across, down]) => Math.hypot(across - x, down - y)))
      if (reach > disc + 0.5) problems.push(`the mark of ${name} reaches ${reach.toFixed(1)} in a disc of ${disc}`)
    }
  }
  const [badge, mark, model] = ['#open-dashboard [data-slot=count-badge]', '#open-dashboard svg', '[data-testid=model-menu-trigger] bdi'].map((part) => document.querySelector(part).getBoundingClientRect())
  const field = document.getElementById('composer-text')
  const words = field.getBoundingClientRect().bottom - parseFloat(getComputedStyle(field).paddingBottom)
  if (badge.bottom > mark.top + 0.5) problems.push(`the badge covers ${badge.bottom - mark.top} of the mark`)
  if (badge.right > model.left) problems.push(`the badge covers ${badge.right - model.left} of the model's name`)
  if (badge.top < words - 0.5) problems.push(`the badge covers ${words - badge.top} of the field's words`)
  if (badge.top - document.querySelector('#open-dashboard').getBoundingClientRect().top !== -4) problems.push('the badge begins elsewhere than 4 over its button')
  const cut = document.querySelector('[data-testid=model-menu-trigger] bdi')
  if (cut.scrollWidth > cut.clientWidth + 1 !== isLong) problems.push(`the model's name is ${isLong ? 'not ' : ''}cut, ${cut.scrollWidth} in ${cut.clientWidth}`)
  return problems
}
async function everyWidth(mode) {
  for (const [count, model] of [[3, 'opus'], [128, 'opus'], [3, LONG_MODEL], [128, LONG_MODEL]]) {
    const app = await open(mode, { waiting: Array.from({ length: count }, (_, at) => `Question ${at + 1}?`), model })
    const { page } = app
    try {
      await app.choose('packing-list.md')
      await page.waitForSelector('[data-testid=tray-item][data-state=arrived]')
      await app.type('Then the 09:10, and we leave the bags at the hotel.')
      await app.blur()
      const wrong = []
      for (const text of [100, 150, 200]) {
        await page.evaluate((text) => (document.documentElement.style.fontSize = `${text}%`), text)
        for (const width of [320, 360, 390, 430]) {
          await page.setViewport({ ...mode.viewport, width })
          await sleep(150)
          wrong.push(...(await page.evaluate(outOfShape, model !== 'opus')).map((problem) => `${problem}, at ${width} in text of ${text}%`))
          if (text === 200 && count === 128 && model === 'opus' && [320, 390].includes(width)) await app.shoot(`text of 200 per cent with 99+, at ${width}`)
        }
      }
      app.holds(`at 320, 360, 390 and 430, in text of 100, 150 and 200%, with ${count} waiting and ${model === 'opus' ? 'a short name of a model, whole' : 'the longest'}: each control 44 by 44 and named, each mark in its disc, the badge clear of the mark, of the name and of the words, and nothing past the side`, wrong.length === 0, wrong.join(' | '))
    } finally {
      await app.close()
    }
  }
}

// 11. Forced colours, which draw no shadow.
async function forcedColours(mode) {
  const app = await open(mode, { features: [{ name: 'forced-colors', value: 'active' }] })
  const { page } = app
  try {
    const line = () => page.$eval(CARD, (card) => (({ outlineStyle, outlineWidth, outlineOffset }) => `${outlineStyle} ${outlineWidth} at ${outlineOffset}`)(getComputedStyle(card)))
    const drawn = [await line(), await lineSeen(page, CARD)]
    await app.shoot('forced colours, at rest')
    await page.focus(FIELD)
    await sleep(SETTLED)
    drawn.push(await line(), await lineSeen(page, CARD))
    await app.shoot('forced colours, with the focus')
    app.holds('with forced colours a line of 1 stands round the box at rest, and one of 3 while its field has the focus, each at 3 to 1', drawn[0] === 'solid 1px at -1px' && drawn[2] === 'solid 3px at -3px' && drawn[1] >= 3 && drawn[3] >= 3, drawn)
    const audit = await page.evaluate(() => window.e2e.audit().problems)
    app.holds('and every word and control is as it is held to', audit.length === 0, audit.join(' | '))
  } finally {
    await app.close()
  }
}

// 12. The box, scrolled up over a keyboard to read the first of six questions again
// while a reply is written. Of that question, how far down the window it stands and
// how much of it is in view: where the caret leads the box, once it is scrolled up,
// and when the reply has ended.
const SIX = [...QUESTIONS.slice(0, 2), 'Which train back?', 'Is the late lunch booked?', 'Who has the keys?', 'And which one is first?']
async function theBoxScrolledUp(mode) {
  for (const { where, words, field } of [{ where: 'the last answer', field: '[data-testid=quoted]:nth-child(6) textarea' }, { where: "the message's own field", words: 'Then the 09:10.', field: FIELD }]) {
    const app = await open(mode, { waiting: SIX })
    const { page } = app
    try {
      const reply = await app.reply()
      if (words) await app.type(words)
      for (const question of SIX) await app.quote(question, true)
      await page.focus(field)
      await app.tall(PHONE.height - KEYBOARD)
      const first = () => page.evaluate(() => {
        const [above, question] = ['composer-above', 'quoted'].map((name) => document.querySelector(`[data-testid=${name}]`).getBoundingClientRect())
        return { top: question.top, seen: Math.min(question.bottom, above.bottom) - Math.max(question.top, above.top) }
      })
      const led = await first()
      await page.$$eval('[data-testid=composer-above], [data-testid=composer-quoted]', (all) => all.forEach((each) => (each.scrollTop = 0)))
      await sleep(SETTLED)
      const stood = await first()
      await reply.land()
      const stands = await first()
      const at = await page.evaluate((field) => document.activeElement === document.querySelector(field), field)
      app.holds(`over a keyboard with six quoted, the box scrolled up to the first of them stays there as a reply ends, with the caret in ${where}`, at && led.top < stood.top - 30 && stood.seen > 60 && stands.top === stood.top, { at, led, stood, stands })
    } finally {
      await app.close()
    }
  }
}

const JOURNEYS = [
  { run: thePlace },
  { run: theEnd },
  { run: aReader },
  { run: theGround },
  { run: aPress },
  { run: everyWordAndMark },
  { run: theRings },
  { run: whereNothingIsBlurred, sizes: ['phone'] },
  { run: byTab },
  { run: theBands },
  { run: clearOfTheBadge, sizes: ['phone'] },
  { run: theBandsOverAKeyboard, sizes: ['phone'] },
  { run: everyWidth, sizes: ['phone'] },
  { run: forcedColours },
  { run: theBoxScrolledUp, sizes: ['phone'] },
]

const names = process.argv.slice(2)
let place = 'the drive'
try {
  const unknown = names.filter((name) => !JOURNEYS.some(({ run }) => run.name === name))
  if (unknown.length) throw new Error(`no journey is named ${unknown.join(', ')}: the journeys are ${JOURNEYS.map(({ run }) => run.name).join(', ')}`)
  for (const mode of MODES) {
    for (const { run, sizes = [mode.size] } of JOURNEYS.filter(({ run }) => !names.length || names.includes(run.name))) {
      if (!sizes.includes(mode.size)) continue
      place = `${mode.size}, ${mode.theme}: the journey ${run.name}`
      try {
        await run(mode)
      } catch (error) {
        record(`${place} goes on to its end`, false, String(error?.stack ?? error).split('\n').slice(0, 4).join(' '))
      }
    }
  }
  place = 'the drive'
  record(QUIET, quiet().length === 0, quiet().join(' | '))
} catch (error) {
  record(`${place} goes on to its end`, false, String(error?.stack ?? error))
} finally {
  await chrome.close()
  await rm(scratch, { recursive: true, force: true })
}
const failed = results.filter(({ ok }) => !ok).length
console.log(`${results.length - failed} passed, ${failed} failed`)
process.exit(failed ? 1 : 0)
