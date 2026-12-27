// Stopping a reply, against each server of servers.mjs, the stub and then the
// real server, in headless Chrome, at a phone's size, by touch, and at a
// desktop's, in light and in dark.
//
// 1. What each server says of a message that is stopped in the middle: the
//    answer to the press, the stream's last event, and the conversation as it
//    is read afterwards, the same on both, but for times and IDs.
// 2. The same of one that is stopped while it waits for the agent's first
//    words, on the real server: its stream ends at once, and it is recorded
//    after them, as stopped, with no reply.
// 3. A reply stopped in the middle, before its first word and after a file was
//    presented: within 100 ms of the press the control is held and "Stopping…"
//    stands under what is drawn, or under the user's message, with no dots; then
//    what was kept, with why under it, and Send again; and all of it once the
//    page is loaded again.
// 4. The same with the pause between messages on: every bubble that was held is
//    drawn at the press, in order.
// 5. A double press on Send, after which the reply goes on; and a press on Stop
//    as the reply ends by itself, with a draft in the box, which stays there.
// 6. The next message, with a file and a thing quoted, written while the reply is
//    stopped, and sent once it has ended.
// 7. A second page of the App, which only reads: its dots and its Stop, a stop
//    asked for there, and the line on both, with Resend on the first alone.
// 8. A message that the server has yet to record, "Stopping…" in place of
//    "Sending…": before the stub records it, and behind the agent's first words
//    on the real server.
// 9. Each of the four endings, with something kept and with nothing, as the
//    stream tells it, and as the messages do, in the open session and in an
//    earlier one.
// 10. A stop that the server refuses, and one it does not answer: each sentence,
//    and the press made again; and the sentence, the row and the line with the
//    caret in view with three things quoted, over a keyboard.
// 11. A reply that comes whole after the press.
// 12. All of it by the keyboard, the focus on the control from Send to Send, with
//    a second Enter at once, which stops nothing; with less motion, in which the
//    ring stands still; and in text of 200%.
// 13. What is typed on after a press on Send, and after one on Stop, by a pointer
//    or a finger: the focus is where it was, in the field with its caret, so that
//    a space goes there, stops nothing and sends nothing.
// 14. A stop that the server takes and never answers, which has failed after 15
//    seconds, as one with no answer, and can be asked for again; and what the
//    server then makes of the first after all, which is how the reply ends.
//
// Each new state is measured by audit(): the contrast of every word, every
// control 44 by 44 points at the least, and nothing past the window's side, at
// 320, 360, 390 and 430; and Stop's square, at rest, pressed and stopping, from
// pixels. A state is pictured in E2E_SHOTS, or in e2e/shots, the real server's in
// its folder `real` there. The real server is started with PYTHON, as servers.mjs
// says. Run after `npm run build`:
//
//   node e2e/stop.mjs [journey ...]
//
// runs the journeys that are named, or all of them.

import { mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { isDeepStrictEqual } from 'node:util'
import { launchChrome } from './chrome.mjs'
import { FREE, QUIET, TAKES, listen, measure, pressSend, quiet, refuse, tapTwice } from './drive.mjs'
import { endedLook, repliesLook } from './messages-look.mjs'
import { drawnAt, inksBack, inksOff, leastUnder, ratioOf, ringSeen } from './pixels.mjs'
import { FIRST_WORDS, SERVERS, runJourneys, whereOf } from './servers.mjs'
import { SHOTS } from './shots.mjs'

const PHONE = { width: 390, height: 844, deviceScaleFactor: 3, isMobile: true, hasTouch: true }
const DESKTOP = { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false, hasTouch: false }
const MODES = ['phone', 'desktop'].flatMap((size) => ['light', 'dark'].map((theme) => ({ size, theme, viewport: size === 'phone' ? PHONE : DESKTOP })))
// Past the kit's transitions.
const SETTLED = 350

const CONTROL = '[data-testid=composer-send]'
const LINE = '[data-testid=reply-ended]'
const REPLY = ['The dome is free at 10:30 on Friday.', 'I would go up first, before the heat. Shall I book it?', 'The Baptistery is next door, and it']
const WHY = {
  stopped: ['This reply was stopped. Any changes the agent made remain.', 'This message was stopped before a reply. Any changes the agent made remain.'],
  timed_out: ['The agent reached the time limit, so this reply is incomplete. Any changes it made remain.', 'The agent reached the time limit, so this message has no reply. Any changes it made remain.'],
  server_stopped: ['The server stopped, so this reply is incomplete. Any changes the agent made remain.', 'The server stopped, so this message has no reply. Any changes the agent made remain.'],
  silent: ['The agent stopped responding, so this reply is incomplete. Any changes it made remain.', 'The agent stopped responding, so this message has no reply. Any changes it made remain.'],
}
const NOT_STOPPED = 'Could not stop the reply.'
const NO_ANSWER = 'Could not stop the reply. The server is not responding.'

const scratch = await mkdtemp(path.join(tmpdir(), 'theophilus-stop-e2e-'))
const chrome = await launchChrome('theophilus-stop')

const results = []
function record(name, ok, detail) {
  results.push({ name, ok, detail })
  console.log(`${ok ? 'pass' : 'FAIL'}: ${name}${detail && !ok ? ` (${detail})` : ''}`)
}
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))
const same = isDeepStrictEqual

const asJson = (url, route, body) => fetch(`${url}${route}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })

// A message sent with no App: each event of its stream as it comes, and what
// waits until one of them is so, or until the stream has ended.
async function sent(url, id, text) {
  const events = []
  let heard = () => {}
  let isOver = false
  const answer = await asJson(url, '/api/messages', { id, text })
  const reading = (async () => {
    let left = ''
    for await (const chunk of answer.body.pipeThrough(new TextDecoderStream())) {
      const [...whole] = `${left}${chunk}`.split('\n\n')
      left = whole.pop()
      for (const each of whole) {
        const [, event, data] = /^event: (\S+)\ndata: (.*)$/s.exec(each) ?? []
        if (event) events.push({ event, ...JSON.parse(data) })
      }
      heard()
    }
    isOver = true
    heard()
  })()
  const until = async (found) => {
    for (const started = Date.now(); !found(); ) {
      if (Date.now() - started > 10000) throw new Error(`the stream of ${id} did not come so far within 10 s: ${JSON.stringify(events)}`)
      await Promise.race([new Promise((resolve) => (heard = resolve)), new Promise((resolve) => setTimeout(resolve, 200))])
    }
  }
  return { events, until, ended: () => until(() => isOver).then(() => reading) }
}
const stop = async (url, id, body = {}) => {
  const answer = await asJson(url, `/api/messages/${id}/stop`, body)
  return [answer.status, await answer.json()]
}
// The conversation as it is read, less its times and IDs, the oldest first.
const said = async (served) => (await served.read()).messages.map(({ sender, text, files, ended }) => ({ sender, text, files, ended })).reverse()

// 1. A message stopped in the middle, as each server says it.
async function asEachServerSaysIt(server) {
  const served = await server.begin()
  try {
    const WORDS = 'The dome is free on Friday, and'
    await served.presenting({ words: WORDS, held: true })
    const message = await sent(served.url, 'm1', 'And Friday?')
    const words = () => message.events.filter(({ event }) => event === 'text').map(({ text }) => text).join('')
    await message.until(() => words() === WORDS)
    const answers = [await stop(served.url, 'm1', { now: true }), await stop(served.url, 'm1')]
    record(`${server.name}: the press is answered 202, that the message is being stopped, and a body that is not {} is refused`, same(answers.map(([status, { error, id, stopping }]) => [status, error ?? { id, stopping }]), [[400, 'bad_request'], [202, { id: 'm1', stopping: true }]]), JSON.stringify(answers))
    await message.ended()
    record(`${server.name}: the stream's last event is the reply, what was said by then, as stopped`, same(message.events.at(-1), { event: 'reply', text: WORDS, context_tokens: null, context_window: null, ended: 'stopped' }), JSON.stringify(message.events.at(-1)))
    const read = await said(served)
    record(`${server.name}: the conversation has what was said as the reply, as stopped`, same(read, [{ sender: 'user', text: 'And Friday?', files: [], ended: null }, { sender: 'agent', text: WORDS, files: [], ended: 'stopped' }]), JSON.stringify(read))
    const later = [await stop(served.url, 'm1'), await stop(served.url, 'never')]
    record(`${server.name}: of one that has ended, and of one it never heard of, it says that there is nothing to stop`, same(later, [[200, { id: 'm1', stopping: false }], [200, { id: 'never', stopping: false }]]), JSON.stringify(later))
    await served.presenting({ words: WORDS, thinking: true })
    const unsaid = await sent(served.url, 'm2', 'And Saturday?')
    await unsaid.until(() => unsaid.events.length > 0)
    await stop(served.url, 'm2')
    await unsaid.ended()
    const [last] = (await said(served)).slice(-1)
    record(`${server.name}: of one that is stopped before its first word nothing is kept, and the message says so`, same([unsaid.events.at(-1), last], [{ event: 'reply', text: '', context_tokens: null, context_window: null, ended: 'stopped' }, { sender: 'user', text: 'And Saturday?', files: [], ended: 'stopped' }]), JSON.stringify([unsaid.events.at(-1), last]))
  } finally {
    await served.end()
  }
}

// 2. A message stopped while it waits for the agent's first words.
async function behindTheFirstWords(server) {
  const served = await server.begin()
  try {
    const release = await served.firstWordsHeld()
    const begun = (await served.read()).first_words
    const message = await sent(served.url, 'm1', 'Good evening.')
    const answer = await stop(served.url, 'm1')
    await message.ended()
    const before = await said(served)
    await release()
    for (const started = Date.now(); (await served.read()).first_words && Date.now() - started < 10000; ) await new Promise((resolve) => setTimeout(resolve, 25))
    const after = await said(served)
    record(`${server.name}: a message stopped behind the agent's first words ends at once, and stands after them once they are said, as stopped, with no reply`,
      same([begun, answer, message.events, before, after], [
        true,
        [202, { id: 'm1', stopping: true }],
        [{ event: 'reply', text: '', context_tokens: null, context_window: null, ended: 'stopped' }],
        [],
        [{ sender: 'agent', text: FIRST_WORDS, files: [], ended: null }, { sender: 'user', text: 'Good evening.', files: [], ended: 'stopped' }],
      ]), JSON.stringify({ begun, answer, events: message.events, before, after }))
  } finally {
    await served.end()
  }
}

// The App over a short conversation, against a server of its own, `prepared`
// before the App opens, or, given `served`, against one that is begun, as another
// device opens it.
async function open(server, { size, theme, viewport }, { served: begun = null, prepared = async () => {}, still = false, unread = false, ...given } = {}) {
  const t = Date.now()
  const at = (minutes) => new Date(t - minutes * 60000).toISOString()
  const served = begun ?? (await server.begin({
    messages: [
      { id: 'm0', sender: 'user', text: 'We land in Florence on Thursday.', time: at(5) },
      { id: null, sender: 'agent', text: 'Noted. I will keep Friday for the Duomo.', time: at(4) },
    ],
    ...given,
  }))
  const context = await chrome.browser.createBrowserContext()
  const close = async () => {
    try {
      await context.close()
    } finally {
      if (!begun) await served.end()
    }
  }
  try {
    await prepared(served)
    const page = await context.newPage()
    await page.emulate({ viewport, userAgent: await chrome.browser.userAgent() })
    await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }, { name: 'prefers-reduced-motion', value: still ? 'reduce' : 'no-preference' }])
    const where = whereOf(server, { size, theme })
    await listen(page, { label: where })
    await measure(page)
    if (unread) await page.evaluateOnNewDocument(readBeforeTheFirstWords)
    // Each stop that the page asks for, by its message.
    const asked = []
    page.on('request', (request) => {
      const [, id] = /\/api\/messages\/([^/]+)\/stop$/.exec(request.url()) ?? []
      if (id) asked.push(id)
    })
    const opened = async () => {
      await page.waitForSelector('#composer-text')
      if (!unread) await page.waitForSelector('[data-testid=agent-message]')
      await sleep(SETTLED)
    }
    await page.goto(served.url, { waitUntil: 'load' })
    await opened()
    const press = (selector) => (viewport.hasTouch ? page.tap(selector) : page.click(selector))
    const type = async (words, field = '#composer-text') => {
      await page.$eval(field, (box) => box.focus())
      await page.keyboard.type(words)
    }
    const app = {
      page, where, served, asked, press, type, close,
      size,
      reload: async () => {
        await page.reload({ waitUntil: 'load' })
        await opened()
      },
      // The messages read again, as the network's coming back has them read, so
      // that no notice is needed, which neither server gives of a message.
      reread: () => page.evaluate(() => window.dispatchEvent(new Event('online'))),
      send: async (words) => {
        await type(words)
        await pressSend(page, press)
      },
      // Stop, once it takes a press.
      stop: async () => {
        await stopStands(app)
        await sleep(TAKES)
        await press(CONTROL)
      },
      holds: (what, found, meant) => record(`${where}: ${what}`, same(found, meant), `${JSON.stringify(found)}, where ${JSON.stringify(meant)} is meant`),
      // Waits until the page is as meant, for 5 seconds, and holds it.
      comes: async (what, meant, read = () => page.evaluate(drawn)) => {
        let found
        for (const until = Date.now() + 5000; Date.now() < until; await sleep(25)) if (same((found = await read()), meant)) break
        app.holds(what, found, meant)
      },
      // The state measured, and its picture.
      looks: async (what) => {
        await sleep(SETTLED)
        const problems = [...(await page.evaluate(() => window.e2e.audit())).problems, ...((await page.$(LINE)) ? await page.evaluate(endedLook) : []), ...(await page.evaluate(repliesLook))]
        record(`${where}: ${what}: every word at 4.5 to 1, every control 44 by 44, nothing past the side, and each line as it is drawn`, problems.length === 0, problems.join(' | '))
        await page.screenshot({ path: path.join(SHOTS, server.pictures, `stop, ${what}, ${size}, ${theme}.png`) })
      },
      // The state at every width, and in text of 200%.
      everywhere: async (what) => {
        const widths = size === 'phone' ? [320, 360, 390, 430] : [viewport.width]
        for (const text of ['', '200%']) {
          await page.evaluate((size) => (document.documentElement.style.fontSize = size), text)
          for (const width of widths) {
            await page.setViewport({ ...viewport, width })
            await sleep(SETTLED)
            app.holds(`${what}, at ${width}${text && `, in text of ${text}`}: each mark in its disc, the ring in the button, each control 44 by 44 and nothing past the side`, await page.evaluate(outOfPlace, CONTROL), [])
            if (text && width === widths[0]) await page.screenshot({ path: path.join(SHOTS, server.pictures, `stop, ${what} at ${width} in text of 200 per cent, ${theme}.png`) })
          }
        }
        await page.evaluate(() => (document.documentElement.style.fontSize = ''))
        await page.setViewport(viewport)
        await sleep(SETTLED)
      },
    }
    return app
  } catch (error) {
    await close().catch(() => {})
    throw error
  }
}

// Runs in the page before the App: the conversation as a device has it that read
// it just before the agent's first words were begun, so that it does not follow
// them, and may send.
function readBeforeTheFirstWords() {
  const { fetch } = window
  window.fetch = async (input, init) => {
    const response = await fetch(input, init)
    if (!String(input).endsWith('/api/messages') || (init?.method ?? 'GET') !== 'GET') return response
    return new Response(JSON.stringify({ ...(await response.json()), first_words: false }), { status: response.status, headers: response.headers })
  }
}

// Runs in the page: what is drawn of the newest message of the user's and of the
// reply to it: the bubbles, the cards, the dots, whether each has its time,
// "Sending…", each line that says how the reply ended, by whose it stands under,
// the buttons of the message, and whether the conversation stands at its end; and
// the control at the end of the box's row,
// what the box says, and what the conversation's one status does.
function drawn() {
  const hers = [...document.querySelectorAll('main [data-testid=user-message]')].at(-1)
  let his = hers.nextElementSibling
  while (his && !his.matches('[data-testid=agent-message]')) his = his.nextElementSibling
  const words = (element) => element.textContent.trim()
  const all = (within, selector) => [...(within?.querySelectorAll(selector) ?? [])]
  const control = document.querySelector('[data-testid=composer-send]')
  const view = document.querySelector('[data-testid=conversation-view]')
  return {
    bubbles: all(his, '[data-testid=reply-tile]').map(words),
    cards: all(his, '[data-testid=file-card]').length,
    dots: all(his, '[data-testid=typing]').length,
    timed: all(his, '[data-testid=stamp]').length === 1,
    sent: all(hers, '[data-testid=stamp]').length === 1,
    sending: all(hers, '[data-testid=message-status]').map(words),
    lines: [...all(hers, '[data-testid=reply-ended]').map((line) => ['hers', words(line)]), ...all(his, '[data-testid=reply-ended]').map((line) => ['his', words(line)])],
    resend: all(hers, 'button:not([data-testid=message-more])').map(words),
    atEnd: view.scrollHeight - view.scrollTop - view.clientHeight < 2,
    control: [control.dataset.state, control.getAttribute('aria-disabled') === 'true', control.querySelectorAll('[data-slot=spinner]').length],
    failed: document.querySelector('[data-testid=composer-not-stopped]')?.textContent.trim() ?? null,
    status: document.querySelector('[data-testid=conversation-status]').textContent,
  }
}
const [HELD, READY, STANDS, STOPPING] = [['send', true, 0], ['send', false, 0], ['stop', false, 0], ['stopping', true, 1]]
const NOTHING = { bubbles: [], cards: 0, dots: 0, timed: false, sent: true, sending: [], lines: [], resend: [], atEnd: true, failed: null }
const stopStands = ({ page }) => page.waitForSelector(`${CONTROL}[data-state=stop]${FREE}`)

// Runs in the page: hears the next press on the control, and says how long after
// it began the control was held and "Stopping…" drawn, with no dots, by the first
// frame that has all of it.
function hearThePress() {
  window.__pressed = new Promise((resolve) => {
    window.addEventListener('click', ({ timeStamp }) => {
      const look = () => {
        const isHeld = document.querySelector('[data-testid=composer-send]').dataset.state === 'stopping'
        const says = [...document.querySelectorAll('[data-testid=reply-ended]')].at(-1)?.textContent.trim() === 'Stopping…'
        if (isHeld && says && !document.querySelector('[data-testid=typing]')) return resolve(performance.now() - timeStamp)
        requestAnimationFrame(look)
      }
      requestAnimationFrame(look)
    }, { capture: true, once: true })
  })
}

// Stop's square, or the arrow, against all that is beneath it, and its ring, where
// it has one, against the disc inside it and the card outside it at sixteen points
// of its round, from pixels: the least of each, at 3 to 1 or more.
async function markSeen(app, what) {
  const { page } = app
  const inks = await inksOff(page, CONTROL)
  const [marks, [ring]] = [inks.filter(({ width }) => width < 40), inks.filter(({ width }) => width >= 40)]
  const least = [Math.min(...(await leastUnder(page, marks)).map(({ ratio }) => ratio))]
  if (ring) {
    // Its line lies from 15 to 18 from the middle of the 44 that it is across.
    const round = [13, 20].flatMap((radius) => Array.from({ length: 16 }, (_, at) => (at * Math.PI) / 8).map((turn) => ({ x: Math.round(ring.x + ring.width / 2 - 0.5 + radius * Math.cos(turn)), y: Math.round(ring.y + ring.height / 2 - 0.5 + radius * Math.sin(turn)) })))
    least.push(Math.min(...(await drawnAt(page, round)).map((under) => ratioOf(ring.ink.slice(0, 3), under))))
  }
  await inksBack(page, CONTROL)
  const said = least.map((each) => each.toFixed(2)).join(', and its ring ')
  record(`${app.where}: ${what}: the mark of the control${ring ? ', and its ring,' : ''} at 3 to 1 on what is beneath and beside it`, marks.length > 0 && least.every((each) => each >= 3), said)
  console.log(`  ${app.where}: ${what}: ${said} to 1`)
}

// Runs in the page: each mark of the control that is not in its disc, its ring
// where that is not in the button, each control of the box under 44 by 44 points,
// and all that runs past the window's side.
function outOfPlace(control) {
  const button = document.querySelector(control)
  const box = button.getBoundingClientRect()
  const inset = parseFloat(getComputedStyle(button, '::before').top)
  const [middle, disc] = [[box.left + box.width / 2, box.top + box.height / 2], box.width / 2 - inset]
  const found = []
  // The arrow, and the square after it, each as far as it is drawn in the 24
  // of its box.
  const marks = button.querySelectorAll(':scope > svg')
  for (const [at, [name, share]] of [['arrow', 14 / 24], ['square', 18 / 24]].entries()) {
    const mark = marks[at].getBoundingClientRect()
    const reach = Math.hypot(mark.width, mark.height) / 2 * share
    const off = Math.hypot(mark.left + mark.width / 2 - middle[0], mark.top + mark.height / 2 - middle[1])
    if (reach + off > disc) found.push(`the ${name} reaches ${(reach + off).toFixed(1)} from the middle of a disc of ${disc.toFixed(1)}`)
  }
  const ring = button.querySelector('[data-slot=spinner]')?.getBoundingClientRect()
  if (ring && (ring.left < box.left - 0.5 || ring.right > box.right + 0.5 || ring.top < box.top - 0.5 || ring.bottom > box.bottom + 0.5)) found.push('the ring outside the button')
  return [...found, ...window.e2e.controls(button.parentElement).problems, ...window.e2e.pastTheSide()]
}

// 3 and 4. A reply stopped in the middle, before its first word, and after a file.
const WAYS = [
  { what: 'in the middle', given: { words: REPLY.join('\n\n') }, drawn: { bubbles: REPLY }, of: 'his' },
  { what: 'before its first word', given: { thinking: true, words: REPLY[0] }, drawn: {}, of: 'hers' },
  { what: 'after a file', given: { words: REPLY[0], files: true }, drawn: { bubbles: [REPLY[0]], cards: 1 }, of: 'his' },
]
async function stopped(server, mode, isPaced = false) {
  const app = await open(server, mode, { paced: isPaced })
  const { page, where } = app
  const under = isPaced ? ', with the pause between messages on' : ''
  try {
    for (const { what, given, drawn: kept, of } of isPaced ? WAYS.slice(0, 2) : WAYS) {
      await app.served.presenting({ ...given, files: given.files ? [path.join(scratch, 'friday.md')] : [], held: true })
      await app.send(`And Friday, ${what}?`)
      const first = isPaced && kept.bubbles ? { ...kept, bubbles: kept.bubbles.slice(0, 1) } : kept
      const writing = { ...NOTHING, ...first, dots: 1, control: STANDS, status: 'Rowan is replying' }
      await app.comes(`a reply stopped ${what}${under}: while it is written, Stop stands in Send's place`, writing)
      if (!isPaced) await app.looks(`a reply being written, ${what}`)
      await sleep(TAKES)
      await page.evaluate(hearThePress)
      await app.press(CONTROL)
      const after = await page.evaluate(() => window.__pressed)
      record(`${where}: ${what}${under}: within 100 ms of the press the control is held and "Stopping…" stands in the dots' place`, after <= 100, `${after.toFixed(0)} ms`)
      const ended = { ...NOTHING, ...kept, timed: of === 'his', lines: [[of, WHY.stopped[of === 'his' ? 0 : 1]]], resend: of === 'hers' ? ['Resend'] : [], control: HELD, status: WHY.stopped[of === 'his' ? 0 : 1] }
      await app.comes(`${what}${under}: what was drawn is kept, with why it ended under it, and Send is back`, ended)
      if (!isPaced) await app.looks(`a reply stopped ${what}`)
      await app.reload()
      await app.comes(`${what}${under}: and so it is once the page is loaded again, with nothing to press`, { ...ended, resend: [], status: '' })
    }
    app.holds(`each press asked for one stop${under}`, app.asked.length, isPaced ? 2 : 3)
  } finally {
    await app.close()
  }
}
const stoppedWhilePaced = (server, mode) => stopped(server, mode, true)

// 5. The second press of a double one on Send, and a press on Stop that comes as
// the reply has just ended by itself: each tried again where the machine was late
// with it, so that it came past the control's first moments.
async function pressedAsItChanges(server, mode) {
  const app = await open(server, mode)
  const { page, served } = app
  const TRIES = 5
  const sent = async () => (await served.read()).messages.filter(({ sender }) => sender === 'user').length - 1
  try {
    let reply
    let on = null
    let count = 0
    for (; count < TRIES && on === null; count += 1) {
      if (count) await reply.land(), await page.waitForSelector(`${CONTROL}[data-state=send]`)
      reply = await served.presenting({ words: REPLY[0], held: true })
      await app.type('And Friday?')
      await page.waitForSelector(`${CONTROL}[data-state=send]${FREE}`)
      await sleep(TAKES)
      if (mode.viewport.hasTouch) on = await tapTwice(page, CONTROL)
      else {
        await page.click(CONTROL, { count: 2, delay: 20 })
        on = 'composer-send'
      }
    }
    const going = { ...NOTHING, bubbles: [REPLY[0]], dots: 1, control: STANDS, status: 'Rowan is replying' }
    await app.comes('a double press on Send sends the message once, and the reply goes on', [going, 'composer-send', [], count], async () => [await page.evaluate(drawn), on, app.asked, await sent()])

    // How long after Send took Stop's place the last press on it began.
    await page.evaluate((control) => {
      const button = document.querySelector(control)
      new MutationObserver(() => (window.__changed = performance.now())).observe(button, { attributeFilter: ['data-state'] })
      window.addEventListener('pointerdown', ({ timeStamp }) => (window.__late = timeStamp - window.__changed), true)
    }, CONTROL)
    let late = Infinity
    for (let tries = 0; tries < TRIES && late >= 400; tries += 1) {
      if (tries) {
        // The draft went with the press that was late.
        reply = await served.presenting({ words: REPLY[0], held: true })
        await app.send('And Friday?')
        await stopStands(app)
        count += 2
      }
      await app.type('And the train back')
      const pressed = page.waitForSelector(`${CONTROL}[data-state=send]`).then(() => app.press(CONTROL))
      await reply.land()
      await pressed
      late = await page.evaluate(() => window.__late)
    }
    await sleep(TAKES)
    const whole = { ...NOTHING, bubbles: [REPLY[0]], timed: true, control: READY, status: '' }
    await app.comes('a press on Stop as the reply ends by itself sends nothing, and stops nothing: the draft stays', [whole, 'And the train back', [], count, true], async () => [await page.evaluate(drawn), await page.$eval('#composer-text', (box) => box.value), app.asked, await sent(), late < 400])
    await app.press(CONTROL)
    await page.waitForFunction(() => document.querySelector('#composer-text').value === '')
    app.holds('and a press after the first moments sends it', (await served.read()).messages.some(({ text }) => text === 'And the train back'), true)
  } finally {
    await app.close()
  }
}

const QUESTIONS = ['Which night suits dinner?', 'Is the map right?', 'Which list for the packing?'].map((question) => ({ kind: 'answer', question }))
// A question of the queue, pressed on the dashboard, and so quoted in the box.
async function quote({ page, press }, words) {
  await press('#open-dashboard')
  const question = await page.waitForFunction((words) => [...document.querySelectorAll('[data-testid=dashboard-view] [data-slot=block-question] button')].find((each) => each.getAttribute('aria-label').includes(words)), {}, words)
  await sleep(TAKES)
  await question.evaluate((button) => button.click())
  await page.waitForFunction((words) => [...document.querySelectorAll('[data-testid=quoted]')].some((each) => each.getAttribute('aria-label') === words), {}, words)
  await sleep(TAKES)
}

// 6. The next message, written while the reply is stopped.
async function writtenMeanwhile(server, mode) {
  const app = await open(server, mode)
  const { page, served } = app
  try {
    await served.queue({ asked: QUESTIONS })
    await served.presenting({ words: REPLY[0], held: true })
    await app.send('And Friday?')
    await stopStands(app)
    await quote(app, QUESTIONS[0].question)
    await page.keyboard.type('Friday')
    await (await page.$('[data-testid=composer-files]')).uploadFile(path.join(scratch, 'friday.md'))
    await page.waitForSelector('[data-testid=tray-item][data-state=arrived]')
    const box = () => page.evaluate(() => [document.querySelector('[data-testid=quoted-answer]')?.value ?? null, document.querySelectorAll('[data-testid=tray-item]').length, document.querySelector('[data-testid=composer-send]').dataset.state, document.activeElement?.dataset.testid])
    const seen = [await box()]
    if (!mode.viewport.hasTouch) {
      await page.keyboard.press('Enter')
      await page.keyboard.press('Escape')
      seen.push(await box())
    }
    app.holds('with an answer and a file in the box Stop stands all the same, and neither Enter nor Escape sends or stops anything', [seen, app.asked], [Array(seen.length).fill(['Friday', 1, 'stop', 'quoted-answer']), []])
    await app.looks('the next message written meanwhile')
    await app.stop()
    await page.waitForSelector(`${LINE}[data-state=stopped]`)
    app.holds('once it is stopped the message is there as it was written, with the caret in it, and Send with it', await box(), ['Friday', 1, 'send', 'quoted-answer'])
    await app.served.presenting({ words: 'It is arranged.' })
    await pressSend(page, app.press)
    await page.waitForFunction(() => document.querySelector('main').innerText.includes('It is arranged.'))
    const [, sent] = (await served.read()).messages
    app.holds('and is sent with its quote and its file', [sent.text, sent.files.map(({ name }) => name)], [`> ${QUESTIONS[0].question}\nFriday`, ['friday.md']])
  } finally {
    await app.close()
  }
}

// 7. A second page of the App, which only reads.
async function fromASecondPage(server, mode) {
  const app = await open(server, mode)
  const other = await open(server, mode, { served: app.served }).catch(async (error) => {
    await app.close()
    throw error
  })
  try {
    for (const { what, given, of } of WAYS.slice(0, 2)) {
      await app.served.presenting({ ...given, held: true })
      await app.send(`And Friday, ${what}?`)
      await stopStands(app)
      if (of === 'his') await app.page.waitForFunction((words) => document.querySelector('main').innerText.includes(words), {}, REPLY[2])
      await other.reread()
      const reading = { ...NOTHING, dots: 1, control: STANDS, status: 'Rowan is replying' }
      await other.comes(`a reply to a message of another device's, stopped ${what}: its dots, and Stop`, reading)
      if (of === 'his') await other.looks('a second page while the reply is written')
      await sleep(TAKES)
      await other.page.evaluate(hearThePress)
      await other.press(CONTROL)
      const after = await other.page.evaluate(() => window.__pressed)
      record(`${other.where}: ${what}: within 100 ms of the press "Stopping…" stands under the message there, in the dots' place`, after <= 100, `${after.toFixed(0)} ms`)
      await app.page.waitForSelector(`${LINE}[data-state=stopped]`)
      await other.reread()
      const kept = of === 'his' ? REPLY : []
      const why = WHY.stopped[of === 'his' ? 0 : 1]
      const ended = { ...NOTHING, bubbles: kept, timed: of === 'his', lines: [[of, why]], control: HELD, status: why }
      await other.comes(`${what}: the page that pressed Stop says why, and has nothing to send again`, ended)
      await app.comes(`${what}: and so does the page that sent it, with Resend where nothing was kept`, { ...ended, resend: of === 'hers' ? ['Resend'] : [] })
      if (of === 'hers') await other.looks('a second page, a message stopped there')
    }
    app.holds('the stops were asked for by the second page alone', [app.asked.length, other.asked.length], [0, 2])
  } finally {
    await other.close()
    await app.close()
  }
}

// 8. A message that the server has yet to record.
async function notYetRecorded(server, mode) {
  const isBehind = !server.scripted
  let release = async () => {}
  const app = await open(server, mode, isBehind ? { messages: [], unread: true, prepared: async (served) => (release = await served.firstWordsHeld()) } : {})
  const { page, served } = app
  try {
    served.stub?.script(async (turn) => {
      await turn.stopped
      await turn.wait(400)
      turn.record()
      turn.reply('', null, null, 'stopped')
    })
    await app.send('Good evening.')
    await app.comes('a message that the server has yet to record is being sent, with Stop in Send\'s place', { ...NOTHING, sent: false, sending: ['Sending…'], control: STANDS, status: 'Sending…' })
    await sleep(TAKES)
    await page.evaluate(hearThePress)
    await app.press(CONTROL)
    const after = await page.evaluate(() => window.__pressed)
    record(`${app.where}: within 100 ms of the press "Stopping…" stands in place of "Sending…"`, after <= 100 && (isBehind || (await page.evaluate(drawn)).sending.length === 0), `${after.toFixed(0)} ms`)
    // The real server records it as the first words end, and not before.
    await app.comes('and then why, with Resend', { ...NOTHING, sent: !isBehind, lines: [['hers', WHY.stopped[1]]], resend: ['Resend'], control: HELD, status: WHY.stopped[1] })
    await release()
    if (!isBehind) return
    await page.waitForFunction(async () => !(await (await fetch('/api/messages')).json()).messages.every(({ sender }) => sender === 'agent'))
    await app.reread()
    await page.waitForSelector('[data-testid=agent-message]')
    const order = await page.$$eval('main [data-testid=message-text]', (all) => all.map((each) => each.textContent.replace(/^(You|Rowan): /, '').trim()))
    app.holds('once the agent\'s first words are said it stands after them', order, [FIRST_WORDS, 'Good evening.'])
  } finally {
    await app.close()
  }
}

// 9. Each ending, as the stream tells it, and as the messages do.
async function eachEnding(server, mode) {
  const causes = Object.keys(WHY)
  const T = Date.now()
  const seeded = (from, session) => causes.flatMap((ended, at) => [
    { id: `k${from}${at}`, sender: 'user', text: 'And Friday?', time: new Date(T - (from - at) * 60000).toISOString(), ended: null, session },
    { id: null, sender: 'agent', text: REPLY[0], time: new Date(T - (from - at) * 60000 + 1000).toISOString(), ended, session },
    { id: `n${from}${at}`, sender: 'user', text: 'And now?', time: new Date(T - (from - at) * 60000 + 2000).toISOString(), ended, session },
  ])
  const app = await open(server, mode, { messages: seeded(20), earlier: seeded(200, 'before').reverse() })
  const { page, served } = app
  try {
    const lines = (within) => page.$$eval(`${within} ${LINE}`, (all) => all.map((line) => [line.dataset.state, line.closest('[data-testid=agent-message]') ? 0 : 1, line.textContent.trim()]))
    const meant = causes.flatMap((cause) => [0, 1].map((at) => [cause, at, WHY[cause][at]]))
    const all = await lines('main')
    app.holds('each ending of the open session and of an earlier one says why, under the reply where something was kept, and else under the message, once each', all, [...meant, ...meant])
    app.holds('with nothing to press', await page.$$eval('[data-testid=message-failure]', (each) => each.length), 0)
    await app.looks('the four endings, in the open session')
    await app.everywhere('the four endings')
    if (mode.size === 'phone') {
      // In a window as tall as all of them.
      await page.setViewport({ ...mode.viewport, height: 1640 })
      await sleep(SETTLED)
      await page.screenshot({ path: path.join(SHOTS, `stop, the four endings in one picture, ${mode.theme}.png`) })
      await page.setViewport(mode.viewport)
      await sleep(SETTLED)
    }
    await page.$eval('[data-testid=earlier]', (earlier) => earlier.querySelector('[data-testid=reply-ended]').scrollIntoView({ block: 'center' }))
    await app.looks('the four endings, in an earlier session')
    for (const cause of causes) {
      for (const [at, words] of [REPLY[0], ''].entries()) {
        served.stub.script(async (turn) => {
          turn.record()
          if (words) turn.piece(words)
          await turn.wait(150)
          turn.reply(words, null, null, cause)
        })
        await app.send('Once more?')
        const isKept = at === 0
        await app.comes(`${cause}, with ${isKept ? 'something' : 'nothing'} kept, as the stream tells it`, { ...NOTHING, bubbles: isKept ? [words] : [], timed: isKept, lines: [[isKept ? 'his' : 'hers', WHY[cause][at]]], resend: isKept ? [] : ['Resend'], control: HELD, status: WHY[cause][at] })
      }
    }
    await app.looks('a message that got no response')
    await app.everywhere('a message that got no response')
  } finally {
    await app.close()
  }
}

// Runs in the page: what of the sentence, the row and the line with the caret is
// out of view in the box.
function outOfView() {
  const boxOf = (selector) => document.querySelector(selector).getBoundingClientRect()
  const [above, row, sentence, top] = ['composer-above', 'composer-row', 'composer-not-stopped', 'top'].map((name) => boxOf(`[data-testid=${name}]`))
  const at = document.activeElement
  const field = at.getBoundingClientRect()
  const [line, padding] = ['lineHeight', 'paddingTop'].map((name) => parseFloat(getComputedStyle(at)[name]))
  const caret = field.top + padding + (at.value.slice(0, at.selectionStart).split('\n').length - 1) * line - at.scrollTop
  // The browser leaves a little of a line's leading below.
  const seen = Math.min(caret + line, field.bottom, above.bottom) - Math.max(caret, field.top, above.top)
  const upper = Math.max(above.top, top.bottom)
  return [
    ...(sentence.top < upper - 0.5 || sentence.bottom > above.bottom + 0.5 ? [`the sentence from ${sentence.top} to ${sentence.bottom}, in view from ${upper} to ${above.bottom}`] : []),
    ...(row.bottom > window.innerHeight + 0.5 || row.top < above.bottom - 0.5 ? [`the row from ${row.top} to ${row.bottom} of ${window.innerHeight}`] : []),
    ...(seen < line * 0.75 ? [`the line with the caret from ${caret}, ${seen} of it in view`] : []),
  ]
}

// 10. A stop that is refused, and one with no answer.
async function notStopped(server, mode) {
  const app = await open(server, mode)
  const { page, served } = app
  const { stub } = served
  try {
    await served.queue({ asked: QUESTIONS })
    const reply = await served.presenting({ words: REPLY[0], held: true })
    await app.send('And Friday?')
    const going = { ...NOTHING, bubbles: [REPLY[0]], dots: 1, control: STANDS, status: 'Rowan is replying' }
    // What the server does with every stop from now on.
    let does = (stop) => stop.answer()
    for (let times = 0; times < 100; times += 1) stub.stopping((stop) => does(stop))
    const messageId = (await served.read()).messages[0].id
    const refusing = () => {
      refuse(500, `/api/messages/${messageId}/stop`)
      does = (stop) => stop.refuse(500, 'failed')
    }
    refusing()
    await app.stop()
    await app.comes('a stop that the server refuses is said in the box, and the reply goes on, with Stop there to be pressed again', { ...going, failed: NOT_STOPPED })
    await app.looks('a stop that was refused')
    // Chrome asks again, as often as it likes, on a connection that was kept and is
    // then dropped, and says so once.
    refuse('net::ERR_EMPTY_RESPONSE', `/api/messages/${messageId}/stop`)
    does = (stop) => stop.drop()
    await app.stop()
    await app.comes('and one that it does not answer says that it is not responding', { ...going, failed: NO_ANSWER })
    await app.looks('a stop with no answer')
    await app.everywhere('a stop with no answer')
    if (mode.size === 'phone') {
      for (const { question } of QUESTIONS) await quote(app, question)
      const [first, last, own] = [['the first answer', '[data-testid=quoted]:nth-child(1) textarea'], ['the last answer', '[data-testid=quoted]:nth-child(3) textarea'], ['the message\'s own field', '#composer-text']]
      const refusedOver = async (what, [where, field]) => {
        for (const [width, height] of [[390, 544], [375, 407]]) {
          await page.setViewport({ ...mode.viewport, width, height })
          await page.focus(field)
          await sleep(SETTLED)
          refusing()
          await app.stop()
          await page.waitForSelector('[data-testid=composer-not-stopped]')
          await sleep(100)
          const found = await page.evaluate(outOfView)
          app.holds(`three quoted at ${width} by ${height}, ${what}, the caret in ${where}: the sentence, the row and the line with the caret are in view`, [await page.evaluate((field) => document.activeElement === document.querySelector(field), field), found], [true, []])
          await page.screenshot({ path: path.join(SHOTS, `stop, a stop refused with three quoted, ${what}, the caret in ${where.replace('\'s', '')}, ${width} by ${height}, ${mode.theme}.png`) })
        }
      }
      for (const field of [first, last]) await refusedOver('the message\'s own field given way', field)
      await page.setViewport(mode.viewport)
      await page.focus(last[1])
      await page.keyboard.type('One\nTwo\nThree\nFour')
      await refusedOver('with an answer of four lines', last)
      await page.evaluate(() => document.activeElement.blur())
      await app.press('[data-testid=quoted]:nth-child(3) [data-testid=quoted-remove]')
      await sleep(TAKES)
      await quote(app, QUESTIONS[2].question)
      for (const field of [first, last, own]) await refusedOver('with four lines of the user\'s own', field)
      await page.setViewport(mode.viewport)
    }
    does = (stop) => stop.answer()
    await app.stop()
    await page.waitForSelector(`${LINE}[data-state=stopped]`)
    app.holds('pressed again it is stopped, and the sentence goes', (await page.evaluate(drawn)).failed, null)
    await reply.land()
  } finally {
    await app.close()
  }
}

// 11. A reply that comes whole after the press.
async function wholeAfterThePress(server, mode) {
  const app = await open(server, mode)
  try {
    app.served.stub.script(async (turn) => {
      turn.record()
      turn.piece(`${REPLY[0]}\n\n`)
      await turn.stopped
      turn.piece(REPLY[1])
      await turn.wait(600)
      turn.reply(`${REPLY[0]}\n\n${REPLY[1]}`, 1200, 200000)
    })
    await app.send('And Friday?')
    await app.stop()
    await app.comes('from the press on nothing more is drawn', { ...NOTHING, bubbles: [REPLY[0]], lines: [['his', 'Stopping…']], control: STOPPING, status: 'Stopping…' })
    await app.comes('a reply that comes whole after the press is whole, and nothing says that it was stopped', { ...NOTHING, bubbles: REPLY.slice(0, 2), timed: true, control: HELD, status: '' })
  } finally {
    await app.close()
  }
}

// 12. By the keyboard alone, with less motion, and in larger text; and the marks
// of the control in each of its states.
async function byTheKeyboard(server, mode) {
  const app = await open(server, mode, { still: true })
  const { page } = app
  try {
    // A turn that ends once the drive lets it, so that what stands meanwhile can
    // be measured.
    let end = () => {}
    const slow = () => {
      const ending = new Promise((resolve) => (end = resolve))
      app.served.stub.script(async (turn) => {
        turn.record()
        turn.piece(REPLY[0])
        await turn.stopped
        await ending
        turn.reply(REPLY[0], null, null, 'stopped')
      })
    }
    slow()
    await app.type('And Friday?')
    while (!(await page.evaluate((control) => document.activeElement.matches(control), CONTROL))) await page.keyboard.press('Tab')
    const ring = await ringSeen(page)
    await page.keyboard.press('Enter')
    await page.keyboard.press('Enter')
    const focused = async () => [await page.evaluate((control) => document.activeElement.matches(control), CONTROL), (await page.evaluate(drawn)).control, app.asked.length]
    await page.waitForSelector(`${CONTROL}[data-state=stop]`)
    await page.waitForFunction((words) => document.querySelector('main').innerText.includes(words), {}, REPLY[0])
    app.holds('sent by Enter on the control, a second Enter at once stops nothing, and the focus is on it still', await focused(), [true, STANDS, 0])
    await sleep(TAKES)
    const stopRing = await ringSeen(page)
    record(`${app.where}: the keyboard's ring round it is the theme's, at 3 to 1, as Send and as Stop`, [ring, stopRing].every((each) => each.drawn === 'the theme\'s' && each.ratio >= 3), JSON.stringify([ring, stopRing]))
    await page.evaluate(() => document.activeElement.blur())
    await markSeen(app, 'Stop at rest')
    await app.looks('Stop at rest')
    const { x, y } = await page.$eval(CONTROL, (control) => { const box = control.getBoundingClientRect(); return { x: box.left + box.width / 2, y: box.top + box.height / 2 } })
    // Under a press that is then taken elsewhere, and presses nothing.
    await page.mouse.move(x, y)
    await page.mouse.down()
    await sleep(SETTLED)
    const face = () => page.$eval(CONTROL, (control) => getComputedStyle(control, '::before').backgroundColor)
    const under = await face()
    await markSeen(app, 'Stop pressed')
    await page.screenshot({ path: path.join(SHOTS, `stop, Stop pressed, ${mode.size}, ${mode.theme}.png`) })
    await page.mouse.move(x - 200, y - 200)
    await page.mouse.up()
    await sleep(SETTLED)
    app.holds('it takes a shade under a press', under !== (await face()), true)
    await page.focus(CONTROL)
    await page.keyboard.press('Enter')
    await page.waitForSelector(`${CONTROL}[data-state=stopping]`)
    app.holds('stopped by Enter, it is held with the focus on it, and Enter and the space bar ask nothing more', (await page.keyboard.press('Enter'), await page.keyboard.press(' '), await focused()), [true, STOPPING, 1])
    const turning = () => page.$eval(`${CONTROL} [data-slot=spinner]`, (ring) => ring.getAnimations().length)
    app.holds('with less motion its ring stands still', await turning(), 0)
    await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: mode.theme }, { name: 'prefers-reduced-motion', value: 'no-preference' }])
    app.holds('and else it turns', await turning(), 1)
    await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: mode.theme }, { name: 'prefers-reduced-motion', value: 'reduce' }])
    await page.evaluate(() => document.activeElement.blur())
    const rest = await face()
    await page.mouse.move(x, y)
    await sleep(SETTLED)
    app.holds('held, it takes no shade under the pointer', await face(), rest)
    await markSeen(app, 'Stop, stopping')
    await app.looks('a reply that is being stopped')
    await app.everywhere('a reply that is being stopped')
    await page.focus(CONTROL)
    end()
    await page.waitForSelector(`${LINE}[data-state=stopped]`)
    app.holds('and as the reply ends it is Send, with the focus on it', await focused(), [true, HELD, 1])
    await page.mouse.move(x - 200, y - 200)
    await page.mouse.move(x, y)
    await sleep(SETTLED)
    app.holds('held as Send, it takes no shade under the pointer either', await face(), await page.evaluate(() => window.e2e.colour('muted')))
    await app.everywhere('a reply that was stopped')
    await app.type('And Saturday?')
    await sleep(TAKES)
    await markSeen(app, 'Send ready')
    app.served.stub.script(async (turn) => (turn.record(), turn.reply('Saturday is free.', 1200, 200000)))
    await page.focus(CONTROL)
    await page.keyboard.press(' ')
    await page.waitForFunction(() => document.querySelector('main').innerText.includes('Saturday is free.'))
    app.holds('and the space bar sends the next', [(await page.evaluate(drawn)).bubbles, await page.evaluate((control) => document.activeElement.matches(control), CONTROL)], [['Saturday is free.'], true])
  } finally {
    await app.close()
  }
}

// 13. The words that are typed on after a press on the control. A space presses
// whatever has the focus, so each is typed once the control takes a press.
async function typedOn(server, mode) {
  const app = await open(server, mode)
  const { page, served } = app
  try {
    const stands = async () => [
      await page.$eval('#composer-text', (field) => [field.value, field.selectionStart]),
      await page.evaluate(() => document.activeElement.id || document.activeElement.dataset.testid || document.activeElement.localName),
      await page.$eval(CONTROL, (control) => control.dataset.state),
      app.asked.length,
      (await served.read()).messages.filter(({ sender }) => sender === 'user').length - 1,
    ]
    await served.presenting({ words: REPLY[0], held: true })
    await app.send('And Friday?')
    await stopStands(app)
    await sleep(TAKES)
    await page.keyboard.type('And the train')
    app.holds('what is typed after a press on Send goes into the field, and the reply goes on', await stands(), [['And the train', 13], 'composer-text', 'stop', 0, 1])
    for (let back = 0; back < ' train'.length; back += 1) await page.keyboard.press('ArrowLeft')
    await app.press(CONTROL)
    await page.waitForSelector(`${LINE}[data-state=stopped]`)
    await sleep(TAKES)
    await page.keyboard.type(' night')
    app.holds('what is typed after a press on Stop goes on where the caret stood, and nothing is sent', await stands(), [['And the night train', 13], 'composer-text', 'send', 1, 1])
  } finally {
    await app.close()
  }
}

// 14. A stop with an answer that does not come. It takes the whole of the App's
// limit, so it is driven once.
async function neverAnswered(server) {
  const app = await open(server, MODES[0])
  const { page, served } = app
  try {
    await served.presenting({ words: REPLY[0], held: true })
    await app.send('And Friday?')
    // The first two stops, each held until the drive lets it be answered.
    const held = []
    for (let times = 0; times < 2; times += 1) served.stub.stopping((stop) => new Promise((resolve) => held.push(() => resolve(stop.answer()))))
    const going = { ...NOTHING, bubbles: [REPLY[0]], dots: 1, control: STANDS, status: 'Rowan is replying' }
    const stopping = { ...going, dots: 0, lines: [['his', 'Stopping…']], control: STOPPING, status: 'Stopping…' }
    await app.stop()
    const asked = Date.now()
    await app.comes('a stop that the server has taken and not answered is being made', stopping)
    await page.waitForSelector('[data-testid=composer-not-stopped]', { timeout: 20000 })
    const after = Date.now() - asked
    record(`${app.where}: it has failed 15 seconds after it was asked for`, Math.abs(after - 15000) < 1000, `${after} ms`)
    await app.comes('and is said as one with no answer, and the reply goes on, with Stop there to be pressed again', { ...going, failed: NO_ANSWER })
    await app.stop()
    await app.comes('pressed again, it is asked for again', [stopping, 2], async () => [await page.evaluate(drawn), app.asked.length])
    held[0]()
    await app.comes('and where the server stops it by the first after all, the reply ends as stopped, and nothing says that it was not', { ...NOTHING, bubbles: [REPLY[0]], timed: true, lines: [['his', WHY.stopped[0]]], control: HELD, status: WHY.stopped[0] })
  } finally {
    await app.close()
  }
}

const JOURNEYS = [
  { run: asEachServerSaysIt, once: true },
  { run: behindTheFirstWords, once: true, realAlone: 'the stub refuses a message that comes while the first words are written' },
  { run: stopped },
  { run: stoppedWhilePaced },
  { run: pressedAsItChanges },
  { run: writtenMeanwhile },
  { run: fromASecondPage },
  { run: notYetRecorded },
  { run: eachEnding, stubAlone: 'no run of the real server\'s here reaches a limit, nor is it stopped in the middle of one' },
  { run: notStopped, stubAlone: 'the real server refuses no stop of the App\'s, and answers each' },
  { run: wholeAfterThePress, stubAlone: 'the real server\'s stand-in ends as it is asked' },
  { run: byTheKeyboard, stubAlone: 'what stands while a reply is being stopped is measured there for as long as the drive holds its end' },
  { run: typedOn },
  { run: neverAnswered, once: true, stubAlone: 'the real server answers each stop as it reads it' },
]

const names = process.argv.slice(2)
const known = JOURNEYS.map(({ run }) => run.name)
try {
  const unknown = names.filter((name) => !known.includes(name))
  if (unknown.length) throw new Error(`no journey is named ${unknown.join(', ')}: the journeys are ${known.join(', ')}`)
  await writeFile(path.join(scratch, 'friday.md'), '# Friday\n\n- 8:15: the Baptistery.\n- 10:30: the dome.\n')
  for (const server of SERVERS) await mkdir(path.join(SHOTS, server.pictures), { recursive: true })
  await runJourneys(names.length ? JOURNEYS.filter(({ run }) => names.includes(run.name)) : JOURNEYS, MODES, record)
  record(QUIET, quiet().length === 0, quiet().join(' | '))
} catch (error) {
  record('the run goes on to its end', false, String(error?.stack ?? error))
} finally {
  await chrome.close()
  await rm(scratch, { recursive: true, force: true })
}
const failedCount = results.filter((result) => !result.ok).length
console.log(`${results.length - failedCount} passed, ${failedCount} failed`)
process.exit(failedCount ? 1 : 0)
