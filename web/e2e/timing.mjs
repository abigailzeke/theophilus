// The conversation's timing: her message from the press to its time, the
// agent's thinking drawn on his side, and, with its feature on, his reply's
// bubbles paced, against each server of servers.mjs, the stub and then the
// real server, in headless Chrome, at a phone's size in light and dark and
// at a desktop's. Every journey reads what was drawn at every frame.
//
// 1. A reply that says nothing at first: her message says that it is being
//    sent until the server has it, and from then on, though the provider
//    has said nothing, shows its time, with the three dots in a tile where
//    his reply will stand; his first words then take the dots' place, with
//    nothing moved; and one status, on the page before her message and
//    after the reply, says each in turn.
// 2. The same, whose stream is opened by a keep-alive before her message is
//    recorded: it is still being sent until then.
// 3. The same, whose first thing drawn is a card: the dots stand under it
//    for as long as the reply is written, and its time once it has ended.
// 4. The same, that asks for permission first: no dots stand under the
//    request.
// 5. With the feature on, a reply of three tiles that lands at once: the
//    first is drawn as it comes, and each after it once its time has passed
//    behind the dots since the one before, the reply's time under the last
//    alone, the conversation following its end, and the status with it.
// 6. The same, as she sends another message: what is held is drawn in the
//    frame her message is, before it.
// 7. The same, as she sends another from another device: what is held is
//    drawn, and one set of dots stands, for the next reply.
// 8. The same, as reduced motion is turned on: what is held is drawn.
// 9. The same in a browser with no Intl.Segmenter: the App opens, and paces
//    it as in any other.
// 10. The same reply on another device, as it is read there: whole, at once.
// 11. The same under reduced motion: whole, at once, its dots still.
// 12. The same with the feature off, in a browser with no Intl.Segmenter:
//     whole, at once.
// 13. A reply whose stream falls quiet after its first words, as while a
//     tool runs, in a conversation longer than the view: the words are
//     drawn, and the dots under them stay in view.
// 14. The conversation come back to in the middle of a reply, from Settings,
//     Files and a message's log, and the App opened then on another device:
//     each time the status is on the page, empty, before it says who is
//     replying.
//
// Each check holds on a Mac that is busy, whose pages draw few frames and
// late: what must happen while bubbles are held has a reply held for longer
// than it takes (LONG), and a time is read against the one asked for, by the
// frames before and after it (waitsOf), or by how many of them passed.
//
// It writes its pictures to TIMING_SHOTS, or to e2e/shots, the real
// server's to its folder `real` there. The real server is started with
// PYTHON, as servers.mjs says.

import { mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { launchChrome } from './chrome.mjs'
import { FREE, QUIET, listen, measure, quiet } from './drive.mjs'
import { dotsLook, dotsStill } from './kit/typing-dots.mjs'
import { repliesLook } from './messages-look.mjs'
import { SERVERS, runJourneys, whereOf } from './servers.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const SHOTS = path.resolve(process.env.TIMING_SHOTS ?? path.join(HERE, 'shots'))
const fixtures = JSON.parse(await readFile(path.join(HERE, 'fixtures.json'), 'utf8'))

const PHONE = { width: 390, height: 844, deviceScaleFactor: 3, isMobile: true, hasTouch: true }
const DESKTOP = { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false, hasTouch: false }
const MODES = [
  { size: 'phone', viewport: PHONE, theme: 'light' },
  { size: 'phone', viewport: PHONE, theme: 'dark' },
  { size: 'desktop', viewport: DESKTOP, theme: 'light' },
]
const CONVERSATION = 'main[data-testid=conversation-view]'
// Past the kit's transitions.
const SETTLED = 350

// A reply of three tiles, and how long each after the first waits: 700 ms
// and 35 more for each of its characters.
const REPLY = ['The dome is free at 10:30 on Friday.', 'I would go up first, before the heat. Shall I book it?', 'The Baptistery is next door, and opens at 8:15.']
const WAITS = [2590, 2345]
// A reply of five tiles, and how long each after the first would wait by
// itself, longer together than the 10 s a reply's tiles are held at the
// most: with the feature on, some of it is held for all of them.
const LONG = [
  REPLY[0],
  'Go up first. It is cool then. The queue is short. The light is good.',
  'Then the Baptistery. It is next door. It opens at 8:15. It takes an hour.',
  'Lunch is at one. The market is near. It is loud. The soup is worth it.',
  'The train is at five. It is direct. Seats are free. Shall I book one?',
]
const LONG_WAITS = [3080, 3255, 3150, 3115]
const PACED = { paced_bubbles: true }

const scratch = await mkdtemp(path.join(tmpdir(), 'theophilus-timing-e2e-'))
const chrome = await launchChrome('theophilus-timing')

const results = []
function record(name, ok, detail) {
  results.push({ name, ok, detail })
  console.log(`${ok ? 'pass' : 'FAIL'}: ${name}${detail && !ok ? ` (${detail})` : ''}`)
}
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

// The App over a short conversation, against a server of its own, or, given
// `served`, against one already begun, as another device opens it.
async function open(server, { size, viewport, theme }, { features = {}, reduced = false, segmenter = true, served: begun = null, before = 0, hearing = false } = {}) {
  const t = Date.now()
  const served = begun ?? (await server.begin({
    messages: [
      ...Array.from({ length: before }, (_, index) => ({ id: `b${index}`, sender: 'user', text: `Line ${index + 1} of the plan.`, time: new Date(t - (60 - index) * 60000).toISOString() })),
      { id: 'm0', sender: 'user', text: 'We land in Florence on Thursday.', time: new Date(t - 5 * 60000).toISOString() },
      { id: null, sender: 'agent', text: 'Noted. I will keep Friday for the Duomo.', time: new Date(t - 4 * 60000).toISOString() },
    ],
    features,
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
    const page = await context.newPage()
    await page.emulate({ viewport, userAgent: await chrome.browser.userAgent() })
    await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }, { name: 'prefers-reduced-motion', value: reduced ? 'reduce' : 'no-preference' }])
    await listen(page, { label: whereOf(server, { size, theme }) })
    await measure(page)
    if (!segmenter) await page.evaluateOnNewDocument(() => delete Intl.Segmenter)
    if (hearing) await page.evaluateOnNewDocument(hearStatuses)
    await page.goto(served.url, { waitUntil: 'load' })
    await page.waitForSelector('#composer-text')
    await page.waitForFunction(() => document.querySelectorAll('[data-testid=agent-message]').length > 0)
    await sleep(SETTLED)
    return {
      page,
      served,
      server,
      close,
      // The reply whole on the server, whatever of it is still held here.
      ended: async () => {
        for (const started = Date.now(); (await served.read()).messages[0].sender !== 'agent'; await sleep(25)) {
          if (Date.now() - started > 10000) throw new Error('the server recorded no reply within 10 s')
        }
      },
      send: async (words) => {
        await page.$eval('#composer-text', (box) => box.focus())
        await page.keyboard.type(words)
        const button = await page.waitForSelector(`[data-testid=composer-send]${FREE}`)
        if (viewport.hasTouch) await button.tap()
        else await button.click()
      },
      shoot: async (what) => {
        if (size === 'phone') await page.screenshot({ path: path.join(SHOTS, server.pictures, `timing-${what}-${theme}.png`) })
      },
    }
  } catch (error) {
    await close().catch(() => {})
    throw error
  }
}

// Runs in the page, from its start: what each status the conversation has
// says, in turn, one for each time its view is mounted: as it is put on the
// page, 50 ms after, half the time it is to stand there empty, and at each
// change.
function hearStatuses() {
  window.__statuses = []
  let status = null
  let says = []
  new MutationObserver(() => {
    const now = document.querySelector('[data-testid=conversation-status]')
    if (now === status) {
      if (now && says.at(-1) !== now.textContent) says.push(now.textContent)
      return
    }
    status = now
    if (!now) return
    const heard = (says = [now.textContent])
    window.__statuses.push(heard)
    setTimeout(() => heard.push(now.textContent), 50)
  }).observe(document, { childList: true, subtree: true, characterData: true })
}

// Runs in the page: reads, at every frame until stopped, what is drawn of
// the message of hers whose words are `words` and of the reply after it, and
// when, by the clock the App's own waits are kept by.
function watchFrames(words) {
  window.__frames = []
  window.__watching = true
  // Each thing the conversation's status says, from what it says now, for
  // as long as the element it is now is on the page.
  const status = document.querySelector('[data-testid=conversation-status]')
  window.__said = [status.textContent]
  new MutationObserver(() => {
    if (status.isConnected && status.textContent !== window.__said.at(-1)) window.__said.push(status.textContent)
  }).observe(document.body, { childList: true, subtree: true, characterData: true })
  const take = () => {
    const view = document.querySelector('main[data-testid=conversation-view]')
    const hers = [...document.querySelectorAll('[data-testid=user-message]')]
    const mine = hers.find((message) => message.querySelector('[data-testid=message-text]')?.textContent.includes(words))
    let his = mine?.nextElementSibling
    while (his && !his.matches('[data-testid=agent-message], [data-testid=user-message]')) his = his.nextElementSibling
    if (his?.matches('[data-testid=user-message]')) his = null
    const tiles = his ? [...his.querySelectorAll('[data-testid=reply-tile]')] : []
    const dots = his?.querySelector('[data-testid=typing]') ?? null
    // Where the reply's first tile stands, words or dots, from the foot of
    // her message above it.
    const first = (tiles[0] ?? dots)?.getBoundingClientRect()
    window.__frames.push({
      at: performance.now(),
      sent: Boolean(mine),
      sending: mine?.querySelector('[data-testid=message-status]')?.textContent ?? null,
      timed: Boolean(mine?.querySelector('[data-testid=stamp]')),
      tiles: tiles.length,
      cards: his?.querySelectorAll('[data-testid=file-card]').length ?? 0,
      dots: Boolean(dots),
      ended: Boolean(his?.querySelector('[data-testid=stamp]')),
      after: mine ? hers.indexOf(mine) < hers.length - 1 : false,
      first: first ? [Math.round(first.left * 10) / 10, Math.round((first.top - mine.getBoundingClientRect().bottom) * 10) / 10] : null,
      status: status.textContent,
      below: view.scrollHeight - view.scrollTop - view.clientHeight,
    })
    if (window.__watching) requestAnimationFrame(take)
  }
  requestAnimationFrame(take)
}
const framesOf = (page) =>
  page.evaluate(() => {
    window.__watching = false
    return window.__frames
  })
const until = (page, wanted, timeout = 10000) => page.waitForFunction((given) => Object.entries(given).every(([name, value]) => window.__frames?.at(-1)?.[name] === value), { timeout }, wanted)

// The moments each count of tiles was first drawn at.
function drawnAt(frames) {
  const moments = []
  for (const frame of frames) if (moments[frame.tiles] === undefined) moments[frame.tiles] = frame.at
  return moments
}

// The wait of each tile after the first, each `asked` for so many
// milliseconds, as the frames tell it, more loosely the fewer there were: the
// least it can have been, over the frames with the tile before and without
// it, and the most, from the frame before those to the one after; and how
// many of them were drawn once it was due.
function waitsOf(frames, asked) {
  const first = (count) => frames.findIndex((frame) => frame.tiles >= count)
  return asked.map((wait, index) => {
    const [from, to] = [first(index + 1), first(index + 2)]
    return {
      asked: wait,
      least: Math.round(frames[to - 1].at - frames[from].at),
      most: Math.round(frames[to].at - frames[from - 1].at),
      late: frames.slice(from, to).filter((frame) => frame.at > frames[from].at + wait).length,
    }
  })
}

async function held(app, where, state) {
  const found = await app.page.evaluate(() => window.e2e.audit())
  record(`${where}: ${state}: every word holds 4.5 to 1 against what is behind it, every control is 44 by 44 points at the least, and nothing runs past the window's side`, found.problems.length === 0, found.problems.join(' | '))
}
// Every status of the conversation: its words, and whether it is unseen and
// in something that is busy; and all that the one it had said, in turn.
const statuses = (page) => page.$$eval('[data-testid=conversation-view] [role=status]', (each) => each.map((status) => [status.textContent, window.e2e.unseen(status), status.closest('[aria-busy=true]') !== null]))
const saidBy = (page) => page.evaluate(() => window.__said)
const SAID = ['', 'Sending…', 'Rowan is replying', '']
// The reply written and drawn whole.
const whole = (page) => page.waitForFunction(() => !document.querySelector('[data-testid=agent-message] [aria-busy=true], [data-testid=typing]'))

// 1. A reply that says nothing at first, then its words.
async function thinking(server, mode) {
  const where = whereOf(server, mode)
  const app = await open(server, mode)
  const { page } = app
  try {
    const turn = await app.served.presenting({ words: `${REPLY[0]}\n\n`, thinking: true, held: true })
    await page.evaluate(watchFrames, 'Plan my Friday.')
    await app.send('Plan my Friday.')
    // Sent, though he has said nothing, and will not until he is let; and
    // thirty frames of his thinking.
    await until(page, { sending: null, timed: true, dots: true })
    await page.waitForFunction(() => window.__frames.filter((frame) => frame.dots).length > 30)
    const look = await page.$eval('[data-testid=typing] [data-slot=typing-dots]', dotsLook)
    const stands = await page.evaluate(repliesLook)
    record(`${where}: the dots stand in a tile of his at the column's edge, drawn as the kit draws them`, look.length === 0 && stands.length === 0, [...look, ...stands].join(' | '))
    const said = await statuses(page)
    record(`${where}: one status, unseen and in nothing that is busy, says who is replying`, JSON.stringify(said) === JSON.stringify([['Rowan is replying', true, false]]), JSON.stringify(said))
    await held(app, where, 'her message just sent, and his dots')
    await app.shoot('sent-and-thinking')
    await turn.speak()
    await until(page, { tiles: 1 })
    await sleep(SETTLED)
    const frames = await framesOf(page)
    const shown = frames.filter((frame) => frame.sent)
    const sending = shown.filter((frame) => frame.sending !== null)
    const waiting = shown.slice(sending.length, shown.findIndex((frame) => frame.tiles))
    record(`${where}: "Sending…" stands with no time and no dots until the server has the message, and from then on her time and his dots stand, for as long as the reply says nothing`,
      sending.every((frame) => frame.sending === 'Sending…' && !frame.timed && !frame.dots) && waiting.every((frame) => frame.dots) && shown.slice(sending.length).every((frame) => frame.sending === null && frame.timed),
      JSON.stringify({ sending: sending.length, waiting: waiting.length }))
    console.log(`  ${where}: her message was marked sent ${Math.round(waiting[0].at - shown[0].at)} ms after it was drawn`)
    const first = frames.find((frame) => frame.tiles === 1)
    record(`${where}: his first words take the dots' place, and the dots stand after them for the rest`, JSON.stringify(first.first) === JSON.stringify(waiting.at(-1).first) && first.dots && first.below < 2, JSON.stringify({ dots: waiting.at(-1).first, words: first }))
    await turn.land()
    await whole(page)
    const all = await saidBy(page)
    record(`${where}: the one status, on the page from before her message to after the reply, says that it is being sent, then who is replying, then nothing`, JSON.stringify(all) === JSON.stringify(SAID), JSON.stringify(all))
  } finally {
    await app.close()
  }
}

// 2. A reply whose stream a keep-alive opens before her message is
// recorded, as while the first words are written.
async function keptAlive(server, mode) {
  const where = whereOf(server, mode)
  const app = await open(server, mode)
  const { page } = app
  try {
    const { stub } = app.served
    stub.state.keepAlive = 100
    let recorded = () => {}
    let answered = () => {}
    const recording = new Promise((resolve) => (recorded = resolve))
    const answering = new Promise((resolve) => (answered = resolve))
    stub.script(async (turn) => {
      await recording
      turn.record()
      await answering
      turn.reply('Friday it is.')
    })
    await page.evaluate(watchFrames, 'Plan my Friday.')
    await app.send('Plan my Friday.')
    await until(page, { sent: true })
    // For some ten keep-alives.
    await sleep(1000)
    const asked = await page.evaluate(() => window.__frames.at(-1).at)
    recorded()
    await until(page, { sending: null, dots: true })
    answered()
    await until(page, { ended: true })
    const frames = (await framesOf(page)).filter((frame) => frame.sent)
    const sending = frames.filter((frame) => frame.sending !== null)
    const after = frames.slice(sending.length)
    record(`${where}: a keep-alive before her message is recorded leaves it "Sending…", with no time and no dots, until it is`,
      after[0].at > asked && sending.every((frame) => frame.sending === 'Sending…' && !frame.timed && !frame.dots) && after.every((frame) => frame.sending === null && frame.timed) && after[0].dots,
      JSON.stringify({ early: asked - after[0].at, sending: sending.length, after: after.length }))
    const all = await saidBy(page)
    record(`${where}: and the status says so for as long`, JSON.stringify(all) === JSON.stringify(SAID), JSON.stringify(all))
  } finally {
    await app.close()
  }
}

// 3. A reply whose first thing drawn is a card, and which is that alone.
async function underACard(server, mode) {
  const where = whereOf(server, mode)
  const app = await open(server, mode)
  const { page } = app
  try {
    const turn = await app.served.presenting({ files: [path.join(scratch, 'friday.md')], thinking: true, held: true })
    await page.evaluate(watchFrames, 'Write Friday up.')
    await app.send('Write Friday up.')
    await until(page, { dots: true })
    await sleep(SETTLED)
    await turn.speak()
    await until(page, { cards: 1 })
    await sleep(SETTLED)
    const look = await page.$eval('[data-testid=typing] [data-slot=typing-dots]', dotsLook)
    const stands = await page.evaluate(repliesLook)
    const places = await page.evaluate(() => {
      const his = [...document.querySelectorAll('[data-testid=agent-message]')].at(-1)
      const [card, dots] = ['[data-testid=file-card]', '[data-testid=typing]'].map((each) => his.querySelector(each).getBoundingClientRect())
      return { gap: dots.top - card.bottom, left: dots.left - card.left }
    })
    record(`${where}: the dots stand under the card, in a tile of his at the column's edge, as far under it as a tile stands under another`,
      look.length === 0 && stands.length === 0 && Math.abs(places.gap - 4) < 0.5 && Math.abs(places.left) < 0.5, JSON.stringify({ look, stands, places }))
    await held(app, where, 'his dots under a card')
    await app.shoot('dots-under-a-card')
    await turn.land()
    await until(page, { ended: true })
    await sleep(SETTLED)
    const carded = (await framesOf(page)).filter((frame) => frame.cards)
    const writing = carded.filter((frame) => !frame.ended)
    record(`${where}: they stand under it in every frame while the reply is written, with no time, and the time stands in every one after`,
      writing.length > 5 && writing.every((frame) => frame.dots) && carded.slice(writing.length).every((frame) => frame.ended && !frame.dots), JSON.stringify({ carded: carded.length, writing: writing.length }))
    record(`${where}: the conversation follows the card, the dots and the time to its end`, carded.at(-1).below < 2 && writing.at(-1).below < 2, JSON.stringify([writing.at(-1), carded.at(-1)]))
    await held(app, where, 'a card and its time')
    await app.shoot('a-card-and-its-time')
  } finally {
    await app.close()
  }
}

// 4. A reply that asks for permission first.
async function givesWayToARequest(server, mode) {
  const where = whereOf(server, mode)
  const app = await open(server, mode)
  const { page } = app
  try {
    app.served.stub?.script(async (turn) => {
      turn.record()
      await turn.wait(400)
      const request = turn.permission({ ...fixtures.waiting, id: undefined, seconds_left: 570 })
      await turn.answered(request.id)
      turn.reply('The tests pass.')
    })
    await app.send('Run the tests, please.')
    await page.waitForSelector('[data-testid=permission-request]')
    await sleep(SETTLED)
    const under = await page.evaluate(() => ({ dots: document.querySelectorAll('[data-testid=typing]').length, said: document.querySelector('[data-testid=conversation-status]').textContent }))
    record(`${where}: no dots stand under a permission request, though the reply is still on its way`, under.dots === 0 && under.said === 'Rowan is replying', JSON.stringify(under))
    await page.waitForSelector(`[data-testid=answer-allow]${FREE}`, { timeout: 5000 })
    await page.click('[data-testid=answer-allow]')
    await page.waitForFunction(() => !document.querySelector('[data-testid=permission-request]'))
    await whole(page)
  } finally {
    await app.close()
  }
}

// 5 and 9. With the feature on, a reply of three tiles.
async function paced(server, mode, given = {}) {
  const where = `${whereOf(server, mode)}${given.segmenter === false ? ', with no Intl.Segmenter' : ''}`
  const app = await open(server, mode, { features: PACED, ...given })
  const { page } = app
  try {
    await app.served.presenting({ words: REPLY.join('\n\n') })
    await page.evaluate(watchFrames, 'And Friday?')
    await app.send('And Friday?')
    await until(page, { tiles: 1 })
    await app.ended()
    const looked = await page.evaluate(repliesLook)
    await held(app, where, 'his second bubble waiting behind the dots')
    await app.shoot('second-bubble-waiting')
    await until(page, { ended: true })
    await sleep(SETTLED)
    const frames = await framesOf(page)
    const [, first, ...rest] = drawnAt(frames)
    // The real server's stand-in says a word every 20 ms, and the time a
    // tile takes to come is credited to its wait. After a stall, a frame or
    // two may be drawn before the timer that was due meanwhile.
    const waits = waitsOf(frames, WAITS)
    record(`${where}: each tile after the first is drawn once its own time has passed since the one before, one at a time`,
      waits.every(({ asked, most, late }) => most >= asked && late <= 2), JSON.stringify(waits))
    console.log(`  ${where}: his second and third tiles came ${rest.map((at, index) => Math.round(at - [first, ...rest][index])).join(' and ')} ms after the one before`)
    const waiting = frames.filter((frame) => frame.tiles && frame.at < rest.at(-1))
    record(`${where}: the dots stand behind every tile drawn but the last, in every frame, and the reply's time under the last alone`,
      looked.length === 0 && waiting.every((frame) => frame.dots && !frame.ended) && frames.at(-1).tiles === 3 && !frames.at(-1).dots && frames.at(-1).ended, JSON.stringify({ looked, last: frames.at(-1) }))
    const left = frames.filter((frame) => frame.tiles && frame.below > 2)
    record(`${where}: the conversation follows each tile to its end in the very frame that draws it`, left.length === 0, JSON.stringify(left.slice(0, 5)))
    const lasted = frames.filter((frame) => frame.tiles).every((frame) => frame.status === (frame.ended ? '' : 'Rowan is replying'))
    const all = await saidBy(page)
    record(`${where}: the one status lasts until the last tile is drawn`, lasted && JSON.stringify(all) === JSON.stringify(SAID), JSON.stringify(all))
  } finally {
    await app.close()
  }
}

const pacedPlainly = (server, mode) => paced(server, mode, { segmenter: false })

// 6. She sends another message while some of the reply is held.
async function overtaken(server, mode) {
  const where = whereOf(server, mode)
  const app = await open(server, mode, { features: PACED })
  const { page } = app
  try {
    await app.served.presenting({ words: LONG.join('\n\n') })
    await page.evaluate(watchFrames, 'And Friday?')
    await app.send('And Friday?')
    await until(page, { tiles: 1 })
    await app.ended()
    const turn = await app.served.presenting({ words: 'Booked.', thinking: true })
    await app.send('Book it.')
    await until(page, { after: true })
    const frames = await framesOf(page)
    const before = frames.filter((frame) => !frame.after).at(-1)
    const hers = frames.find((frame) => frame.after)
    record(`${where}: as she sends another message, what is held is drawn in the same frame, before hers`,
      before.tiles < LONG.length && before.dots && hers.tiles === LONG.length && !hers.dots && hers.ended, JSON.stringify({ before, hers }))
    await turn.speak()
    await whole(page)
  } finally {
    await app.close()
  }
}

// 7. She sends another message from another device while some of the reply
// is held here.
async function overtakenElsewhere(server, mode) {
  const where = whereOf(server, mode)
  const app = await open(server, mode, { features: PACED })
  const other = await open(server, mode, { served: app.served }).catch(async (error) => {
    await app.close()
    throw error
  })
  try {
    await app.served.presenting({ words: LONG.join('\n\n') })
    await app.page.evaluate(watchFrames, 'And Friday?')
    await app.send('And Friday?')
    await until(app.page, { tiles: 1 })
    await app.ended()
    const turn = await app.served.presenting({ words: 'Booked.', thinking: true })
    await other.page.evaluate(() => window.dispatchEvent(new Event('online')))
    await other.send('Book it.')
    await other.page.waitForSelector('[data-testid=typing]')
    await app.page.evaluate(() => window.dispatchEvent(new Event('online')))
    await until(app.page, { after: true })
    await sleep(SETTLED)
    const frames = await framesOf(app.page)
    const before = frames.filter((frame) => !frame.after).at(-1)
    const hers = frames.filter((frame) => frame.after)
    const sets = await app.page.$$eval('[data-testid=typing]', (each) => each.length)
    record(`${where}: as she sends another message from another device, what is held is drawn before hers, and one set of dots stands, for the next reply`,
      before.tiles < LONG.length && before.dots && hers.every((frame) => frame.tiles === LONG.length && !frame.dots && frame.ended) && sets === 1, JSON.stringify({ before, hers: hers[0], sets }))
    await turn.speak()
    await whole(other.page)
  } finally {
    await other.close()
    await app.close()
  }
}

// 8. Reduced motion turned on while some of the reply is held.
async function stilled(server, mode) {
  const where = whereOf(server, mode)
  const app = await open(server, mode, { features: PACED })
  const { page } = app
  try {
    await app.served.presenting({ words: LONG.join('\n\n') })
    await page.evaluate(watchFrames, 'And Friday?')
    await app.send('And Friday?')
    await until(page, { tiles: 1 })
    await app.ended()
    const asked = await page.evaluate(() => performance.now())
    await page.emulateMediaFeatures([{ name: 'prefers-reduced-motion', value: 'reduce' }])
    await until(page, { ended: true }, 20000)
    const frames = await framesOf(page)
    const at = frames.findIndex((frame) => frame.ended)
    const [before, ended] = [frames[at - 1], frames[at]]
    // More than the next tile, which would have come alone.
    record(`${where}: as reduced motion is turned on, all that is held is drawn, in one frame`,
      ended.at > asked && ended.tiles === LONG.length && before.dots && before.tiles < LONG.length - 1, JSON.stringify({ took: ended.at - asked, before, ended }))
  } finally {
    await app.close()
  }
}

// 10. The same reply, as another device reads it, each time its network
// comes back, so that it needs no notice, which the stub does not give.
async function onAnotherDevice(server, mode) {
  const where = whereOf(server, mode)
  const app = await open(server, mode, { features: PACED })
  const other = await open(server, mode, { served: app.served }).catch(async (error) => {
    await app.close()
    throw error
  })
  try {
    const turn = await app.served.presenting({ words: LONG.join('\n\n'), thinking: true })
    for (const each of [app, other]) await each.page.evaluate(watchFrames, 'And Friday?')
    await app.send('And Friday?')
    await until(app.page, { dots: true })
    await other.page.evaluate(() => window.dispatchEvent(new Event('online')))
    await until(other.page, { dots: true })
    await turn.speak()
    await until(app.page, { tiles: 1 })
    await app.ended()
    await other.page.evaluate(() => window.dispatchEvent(new Event('online')))
    await until(other.page, { ended: true }, 20000)
    const here = await app.page.$$eval('[data-testid=typing]', (each) => each.length)
    const frames = await framesOf(other.page)
    const counts = [...new Set(frames.filter((frame) => frame.dots || frame.tiles).map((frame) => frame.tiles))]
    record(`${where}: another device draws the reply whole as it reads it, while it is still held on the one that asked`, JSON.stringify(counts) === JSON.stringify([0, LONG.length]) && here === 1, JSON.stringify({ counts, here }))
  } finally {
    await other.close()
    await app.close()
  }
}

// 11 and 12. The same reply with nothing to pace it.
const atOnce = (what, given) => {
  const run = async (server, mode) => {
    const where = whereOf(server, mode)
    const app = await open(server, mode, given)
    const { page } = app
    try {
      const turn = await app.served.presenting({ words: LONG.join('\n\n'), thinking: true })
      await page.evaluate(watchFrames, 'And Friday?')
      await app.send('And Friday?')
      await until(page, { dots: true })
      const still = given.reduced ? await page.$eval('[data-testid=typing] [data-slot=typing-dots]', dotsStill) : []
      await turn.speak()
      await until(page, { ended: true }, 20000)
      const frames = await framesOf(page)
      // The real server's stand-in says a tile's words in some 300 ms, and
      // each tile held would be missing for the whole of its wait.
      const waits = waitsOf(frames, LONG_WAITS)
      const ended = frames.find((frame) => frame.ended)
      record(`${where}: ${what}, every tile is drawn as it comes, and none is held`, waits.every(({ asked, least }) => least < asked - 500) && ended.tiles === LONG.length && !ended.dots && still.length === 0, JSON.stringify({ waits, ended, still }))
    } finally {
      await app.close()
    }
  }
  Object.defineProperty(run, 'name', { value: what })
  return run
}

// 13. A reply whose stream falls quiet after its first words.
async function fallsQuiet(server, mode) {
  const where = whereOf(server, mode)
  const app = await open(server, mode, { before: 16 })
  const { page } = app
  try {
    const turn = await app.served.presenting({ words: 'I will look the fares up now.', held: true })
    await page.evaluate(watchFrames, 'And the train?')
    await app.send('And the train?')
    await until(page, { tiles: 1, dots: true })
    await sleep(SETTLED)
    const last = (await framesOf(page)).at(-1)
    const long = await page.$eval(CONVERSATION, (view) => view.scrollHeight > view.clientHeight + 200)
    record(`${where}: as the stream falls quiet, the words said are drawn and the dots under them are in view`, long && last.dots && last.below < 2, JSON.stringify({ long, last }))
    await turn.land()
    await whole(page)
  } finally {
    await app.close()
  }
}

// 14. The conversation's view mounted in the middle of a reply.
async function comeBackTo(server, mode) {
  const where = whereOf(server, mode)
  const app = await open(server, mode, { hearing: true })
  const { page } = app
  const press = async (what) => (await page.waitForSelector(`${what}${FREE}`)).click()
  const replying = (on) => on.waitForFunction(() => document.querySelector('[data-testid=conversation-status]')?.textContent === 'Rowan is replying')
  const heard = (on) => on.evaluate(() => window.__statuses)
  try {
    const turn = await app.served.presenting({ words: REPLY[0], thinking: true })
    await app.send('Plan my Friday.')
    await replying(page)
    for (const [view, ways] of [
      ['settings-page', ['#open-settings']],
      ['files-view', ['#open-files']],
      ['log-screen', ['[data-testid=user-message]:has(+ [data-testid=agent-message] [data-testid=typing]) [data-testid=message-text]', '[data-testid=message-menu] button']],
    ]) {
      for (const way of ways) await press(way)
      await page.waitForSelector(`[data-testid=${view}]`)
      await press('#back-to-conversation')
      await replying(page)
    }
    const BACK = ['', '', 'Rowan is replying']
    const [, ...back] = await heard(page)
    record(`${where}: come back to from Settings, Files and the log in the middle of a reply, the conversation has its status empty before it says who is replying`, JSON.stringify(back) === JSON.stringify([BACK, BACK, BACK]), JSON.stringify(back))
    const other = await open(server, mode, { served: app.served, hearing: true })
    try {
      await replying(other.page)
      const opened = await heard(other.page)
      record(`${where}: and so has the App opened then on another device`, JSON.stringify(opened) === JSON.stringify([BACK]), JSON.stringify(opened))
    } finally {
      await other.close()
    }
    await turn.speak()
    await whole(page)
  } finally {
    await app.close()
  }
}

const JOURNEYS = [
  { run: thinking },
  { run: keptAlive, sizes: ['desktop'], stubAlone: 'the real server here records a message at once; its own tests hold a keep-alive before that' },
  { run: underACard },
  { run: givesWayToARequest },
  { run: paced },
  { run: pacedPlainly, sizes: ['desktop'] },
  { run: overtaken, sizes: ['desktop'] },
  { run: overtakenElsewhere, sizes: ['desktop'] },
  { run: stilled, sizes: ['desktop'] },
  { run: onAnotherDevice, sizes: ['desktop'] },
  { run: atOnce('under reduced motion, with the feature on', { features: PACED, reduced: true }), sizes: ['desktop'] },
  { run: atOnce('with the feature off and no Intl.Segmenter', { segmenter: false }), sizes: ['desktop'] },
  { run: fallsQuiet, sizes: ['phone'] },
  { run: comeBackTo, sizes: ['desktop'] },
]

try {
  await writeFile(path.join(scratch, 'friday.md'), '# Friday\n\n- 8:15: the Baptistery.\n- 10:30: the dome.\n')
  for (const server of SERVERS) await mkdir(path.join(SHOTS, server.pictures), { recursive: true })
  await runJourneys(JOURNEYS, MODES, record)
  record(QUIET, quiet().length === 0, quiet().join(' | '))
} catch (error) {
  console.error(error)
  results.push({ name: 'the run itself', ok: false, detail: String(error) })
} finally {
  await chrome.close()
  await rm(scratch, { recursive: true, force: true })
}
const failedCount = results.filter((result) => !result.ok).length
console.log(`${results.length - failedCount} passed, ${failedCount} failed`)
process.exit(failedCount ? 1 : 0)
