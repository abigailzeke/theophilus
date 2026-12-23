// The end-to-end test of the agent's first words: the built App,
// served by the stub, driven in headless Chrome at a phone's size in light
// and in dark, and at a desktop's width. A new user confirms the two names,
// and the agent's first message is drawn as it is written, as any message
// of the agent's is, with Send held as during any reply and the line for an
// empty session gone, and a paragraph drawn only once it is whole; then
// the user writes, and the page loaded again
// shows the first words first, and a reply cut into three tiles. A second
// user's first words fail, and the conversation is empty and takes a
// message. At every step it fails if the page is wider than its window,
// and on any message in the browser's console. It holds the looks of the
// messages as A draws them: the suggested answers, her tiles and his, a
// reply's tiles, with no portrait, where they begin and how wide they
// reach, while it is written, whole and with its menu open, the room
// between them, and the opening's portrait. It writes a screenshot of each
// moment to E2E_SHOTS, or to e2e/shots.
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
import { answersLook, faceLook, focusByKeyboard, marksLook, noteLook, repliesLook, replyRingLook, tilesLook } from './messages-look.mjs'
import { createStub } from './stub.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const APP = path.resolve(HERE, '../../src/theophilus/app_files')
const SHOTS = path.resolve(process.env.E2E_SHOTS ?? path.join(HERE, 'shots'))
const CHROME = process.env.CHROME_PATH ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const fixtures = JSON.parse(await readFile(path.join(HERE, 'fixtures.json'), 'utf8'))

const PHONE = { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
const VARIANTS = [
  { name: 'phone-light', scheme: 'light', viewport: PHONE },
  { name: 'phone-dark', scheme: 'dark', viewport: PHONE },
  { name: 'desktop', scheme: 'light', viewport: { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false, hasTouch: false } },
]

// The first words: a paragraph that arrives whole before the gate, and one
// still being written after it.
const GREETING = 'Good evening, Sam. I am Theo.\n\n'
const REST =
  'I keep our conversation in my memory, and I can search it, work with files in my Workspace and look things up on the web. How would you like me to be?'
const WORDS = GREETING + REST
// A reply of three tiles: a paragraph; a paragraph and its list; and a
// paragraph.
const TILED = 'I will keep it short.\n\nOne thing at a time:\n\n- what you ask for\n- nothing you cannot undo\n\nThat is how I will work.'

const browserProfile = await mkdtemp(path.join(tmpdir(), 'theophilus-first-words-e2e-'))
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
  for (const variant of VARIANTS) {
    await run(variant)
    console.log(`passed: first words, ${variant.name}`)
  }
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

async function run(variant) {

  async function open(stub) {
    const context = await browser.createBrowserContext()
    const page = await context.newPage()
    await page.emulate({ viewport: variant.viewport, userAgent: await browser.userAgent() })
    await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: variant.scheme }])
    await page.emulateTimezone('Europe/London')
    await listen(page, { label: variant.name })
    await measure(page)
    await page.goto(stub.url, { waitUntil: 'networkidle0' })
    return { page, context }
  }

  async function check(page, step) {
    const wide = await page.evaluate(() => {
      const width = window.innerWidth
      const found = []
      if (document.documentElement.scrollWidth > width) found.push(`the document is ${document.documentElement.scrollWidth} wide`)
      for (const element of document.querySelectorAll('[data-testid=top], [data-testid=message-text], [data-testid=composer], [data-testid=message-row]')) {
        const box = element.getBoundingClientRect()
        if (box.width && (box.right > width + 0.5 || box.left < -0.5)) found.push(`${element.className} runs from ${Math.round(box.left)} to ${Math.round(box.right)}`)
      }
      for (const element of document.querySelectorAll('[data-testid=conversation-view], [data-testid=message-text]')) {
        if (element.scrollWidth > element.clientWidth + 1) found.push(`${element.className} holds ${element.scrollWidth} in ${element.clientWidth}`)
      }
      return found
    })
    assert.deepEqual(wide, [], `${variant.name}, ${step}: wider than the window`)
    assert.deepEqual(heard, [], `${variant.name}, ${step}: messages in the console`)
  }

  const shot = async (page, name) => {
    await sleep(150)
    await page.screenshot({ path: path.join(SHOTS, `${variant.name}-first-words-${name}.png`) })
  }

  // A new user, whose agent's first words are written while they watch.
  const stub = createStub({ root: APP, fixtures })
  await stub.start()
  let release
  const gate = new Promise((resolve) => (release = resolve))
  stub.firstWords(async (words) => {
    words.piece(GREETING)
    await gate
    for (let at = 0; at < REST.length; at += 8) {
      words.piece(REST.slice(at, at + 8))
      await words.wait(2)
    }
    words.reply(WORDS, 12000, 200000)
  })
  const { page, context } = await open(stub)
  try {
    await page.waitForSelector('#name-user')
    await page.type('#name-agent', 'Theo')
    await page.type('#name-user', 'Sam')
    await page.click('[data-testid=names-form] button[type=submit]')
    await page.waitForSelector('#composer-text')

    // Written as any message of the agent's is, with Send held.
    await waitText(page, '[data-testid=agent-message] [data-testid=message-text]', 'Good evening, Sam. I am Theo.')
    assert.ok(await page.$('[data-testid=agent-message] [aria-busy=true]'), 'the first words are shown as being written')
    assert.equal(await page.$('[data-testid=conversation-none]'), null, 'the line for an empty session is gone while they are written')
    assert.equal(await page.$('[data-testid=user-message] [data-testid=message-text]'), null, 'no message of the user’s comes before them')
    await page.type('#composer-text', 'Calm and brief, please.')
    assert.equal(await page.$eval('[data-testid=composer-send]', (button) => button.disabled), true, 'Send is held while they are written')
    // "Update now", at the top, is not offered while they are written: not
    // drawn, since there is nothing of the user's to update the memory
    // from, or else held.
    await page.waitForSelector('[data-testid=conversation-top]')
    assert.equal(
      await page.evaluate(() => {
        const control = document.querySelector('#update-now')
        return control === null || control.getAttribute('aria-disabled') === 'true'
      }),
      true,
      'Update now waits while they are written',
    )
    assert.deepEqual(await page.evaluate(repliesLook), [], `${variant.name}: a reply being written, where it stands`)
    await check(page, 'the first words being written')
    await shot(page, '01-writing')

    // The paragraph still being written is drawn only once it is whole: no
    // part of it is ever drawn alone.
    const drawn = []
    let watching = true
    const sampling = (async () => {
      while (watching) {
        drawn.push(await page.$eval('[data-testid=agent-message] [data-testid=message-text]', (reply) => reply.textContent.replace(/\s+/g, ' ')).catch(() => ''))
        await sleep(15)
      }
    })()
    release()
    await waitText(page, '[data-testid=agent-message] [data-testid=message-text]', 'How would you like me to be?')
    watching = false
    await sampling
    const parts = drawn.filter((text) => text.includes('I keep our') && !text.includes('How would you like me to be?'))
    assert.deepEqual(parts, [], 'a paragraph is drawn only once it is whole')
    await page.waitForFunction(() => !document.querySelector('[data-testid=agent-message] [aria-busy=true]'))
    await waitText(page, '[data-testid=context-ring] [data-testid=meter-ring-says]', '6%')
    assert.equal(stub.state.firstWordsStarts, 1)
    assert.deepEqual(
      stub.state.messages.map((message) => [message.sender, message.id]),
      [['agent', 'first_words']],
    )
    assert.equal(await page.$('[data-testid=message-more]'), null, 'the first words belong to no message of the user’s, so have no menu')
    await check(page, 'the first words')
    // The suggested answers, as A draws them, at rest and with the
    // keyboard's focus; and the opening's portrait at its size.
    assert.deepEqual(await page.evaluate(answersLook), [], `${variant.name}: the suggested answers`)
    // At rest: the pointer away from the answers, where the names' form had
    // it, and the kit's transition over.
    await page.mouse.move(0, 0)
    await sleep(300)
    assert.deepEqual(await page.evaluate(faceLook, '[data-testid=suggested-answers] button:last-of-type', 'ground'), [], `${variant.name}: a suggested answer at rest`)
    await page.keyboard.down('Shift')
    await page.keyboard.press('Tab')
    await page.keyboard.up('Shift')
    // The kit's transition of the ring's colour, over.
    await sleep(300)
    assert.deepEqual(await page.evaluate(faceLook, '[data-testid=suggested-answers] button:last-of-type', 'focused'), [], `${variant.name}: a suggested answer focused`)
    await page.focus('#composer-text')
    const opening = await page.$eval('[data-testid=opening] [data-testid=agent-portrait]', (portrait) => {
      const box = portrait.getBoundingClientRect()
      const wanted = window.e2e.themed('width', '--spacing-portrait-opening')
      return { found: [`${box.width}px`, `${box.height}px`], wanted: [wanted, wanted] }
    })
    assert.deepEqual(opening.found, opening.wanted, `${variant.name}: the opening's portrait at its size`)
    await shot(page, '02-written')

    // The user writes, and is answered after them.
    await page.waitForFunction(() => !document.querySelector('[data-testid=composer-send]').disabled)
    await page.click('[data-testid=composer-send]')
    await waitText(page, '[data-testid=user-message] [data-testid=message-text]', 'Calm and brief, please.')
    await waitText(page, '[data-testid=agent-message] [data-testid=message-text]', 'Noted. That is all.')
    const order = await page.$$eval('[data-testid=message-text]', (bubbles) => bubbles.map((bubble) => (bubble.closest('[data-testid=user-message]') ? 'user' : 'agent')))
    assert.deepEqual(order, ['agent', 'user', 'agent'])
    await check(page, 'the user’s first message')

    // The page loaded again: the first words come first, and none start.
    await page.reload({ waitUntil: 'networkidle0' })
    await waitText(page, '[data-testid=agent-message] [data-testid=message-text]', 'How would you like me to be?')
    const again = await page.$$eval('[data-testid=message-text]', (bubbles) => bubbles.map((bubble) => bubble.textContent.replace(/\s+/g, ' ').trim()))
    assert.match(again[0], /Good evening, Sam\. I am Theo\./)
    assert.equal(again.length, 3)
    assert.equal(stub.state.firstWordsStarts, 1)
    await check(page, 'the page loaded again')
    await shot(page, '03-loaded-again')

    // A reply cut into three tiles, one message to every count and to a
    // screen reader, with its time once and no portrait; and the looks of
    // every message on the page.
    stub.script(async (turn) => {
      turn.record()
      turn.reply(TILED, 14000, 200000)
    })
    await page.type('#composer-text', 'How will you work?')
    await page.waitForFunction(() => !document.querySelector('[data-testid=composer-send]').disabled)
    await page.click('[data-testid=composer-send]')
    await waitText(page, '[data-testid=agent-message] [data-testid=message-text]', 'That is how I will work.')
    const tiled = await page.$$eval('[data-testid=agent-message]', (replies) => {
      const last = replies.at(-1)
      return {
        replies: replies.length,
        tiles: [...last.querySelectorAll('[data-testid=reply-tile]')].map((tile) => tile.textContent.replace(/\s+/g, ' ').trim()),
        stamps: last.querySelectorAll('[data-testid=stamp]').length,
        said: last.querySelector('[data-testid=message-text]').textContent.replace(/\s+/g, ' ').trim(),
      }
    })
    assert.deepEqual(tiled, {
      replies: 3,
      tiles: ['I will keep it short.', 'One thing at a time: what you ask for nothing you cannot undo', 'That is how I will work.'],
      stamps: 1,
      said: 'Theo: I will keep it short. One thing at a time: what you ask for nothing you cannot undo That is how I will work.',
    })
    assert.deepEqual(await page.evaluate(tilesLook), [], `${variant.name}: the messages' looks`)
    assert.deepEqual(await page.evaluate(repliesLook), [], `${variant.name}: the replies, where they stand`)
    assert.deepEqual(await page.evaluate(marksLook), [], `${variant.name}: the days' headings and the times`)
    // Its control reached by Tab draws the ring round all of its tiles.
    const replies = await page.$$('[data-testid=agent-message]')
    await focusByKeyboard(page, '[data-testid=agent-message]:last-child [data-testid=message-more]')
    assert.deepEqual(await page.evaluate(replyRingLook, replies.length - 1), [], `${variant.name}: the ring round a reply's tiles`)
    await page.$eval('[data-testid=agent-message]:last-child [data-testid=message-more]', (control) => control.blur())
    // A tap on its last tile opens its menu, which moves nothing: it stands
    // no taller than the time it takes the place of; and a second tap shuts
    // it.
    const tiles = await replies.at(-1).$$('[data-testid=reply-tile]')
    const placed = () => replies.at(-1).evaluate((reply) => [reply.getBoundingClientRect().top, reply.getBoundingClientRect().height])
    const shut = await placed()
    await tiles.at(-1).click()
    await replies.at(-1).waitForSelector('[data-testid=message-menu]')
    const open = await placed()
    assert.deepEqual(open, shut, `${variant.name}: the reply, its menu opened by a tap on its last tile, where it stood`)
    assert.deepEqual(await page.evaluate(repliesLook), [], `${variant.name}: a reply with its menu open, where it stands`)
    await tiles.at(-1).click()
    await page.waitForFunction(() => !document.querySelector('[data-testid=message-menu]'))
    await check(page, 'a reply in three tiles')
    await shot(page, '05-reply-in-tiles')
  } finally {
    await page.close().catch(() => undefined)
    await context.close().catch(() => undefined)
    await stub.stop()
  }

  // A second user, whose agent's first words fail: the conversation is
  // empty, and takes a message.
  const failing = createStub({ root: APP, fixtures })
  await failing.start()
  failing.firstWords(async (words) => {
    words.piece('Good eve')
    await words.wait(400)
    words.error('provider_unavailable', 'The provider could not be reached, so the agent’s first words were not written.')
  })
  const second = await open(failing)
  try {
    await second.page.waitForSelector('#name-user')
    await second.page.type('#name-agent', 'Theo')
    await second.page.type('#name-user', 'Ana')
    await second.page.click('[data-testid=names-form] button[type=submit]')
    await second.page.waitForSelector('#composer-text')
    // Being written, and then failed: nothing of their unfinished paragraph
    // is drawn, the three dots standing for it.
    await second.page.waitForSelector('[data-testid=agent-message] [aria-busy=true]')
    assert.equal(await second.page.$('[data-testid=agent-message] [data-testid=reply-tile]'), null, 'nothing of a paragraph not yet whole is drawn')
    assert.deepEqual(await second.page.evaluate(repliesLook), [], `${variant.name}: a reply of its dots alone, where it stands`)
    await waitFor(() => failing.state.firstWordsStarts === 1 && failing.state.writing === null)
    await second.page.waitForFunction(() => !document.querySelector('[data-testid=agent-message] [data-testid=message-text]'))
    await waitText(second.page, '[data-testid=conversation-none]', 'No messages yet.')
    assert.deepEqual(await second.page.evaluate(noteLook, '[data-testid=conversation-none]', 'muted-foreground'), [], `${variant.name}: the note of an empty conversation`)
    assert.equal(await second.page.$('[data-testid=agent-message] [data-testid=message-text]'), null, 'nothing of the failed first words is shown')
    await second.page.type('#composer-text', 'Hello?')
    await second.page.waitForFunction(() => !document.querySelector('[data-testid=composer-send]').disabled)
    await second.page.click('[data-testid=composer-send]')
    await waitText(second.page, '[data-testid=agent-message] [data-testid=message-text]', 'Noted. That is all.')
    assert.deepEqual(
      failing.state.messages.map((message) => message.sender),
      ['user', 'agent'],
    )
    await check(second.page, 'the first words failed')
    await shot(second.page, '04-failed')
  } finally {
    await second.page.close().catch(() => undefined)
    await second.context.close().catch(() => undefined)
    await failing.stop()
  }
}

function sleep(milliseconds) {
  return new Promise((resolve) => setTimeout(resolve, milliseconds))
}

async function waitFor(found, milliseconds = 10000) {
  const ends = Date.now() + milliseconds
  while (!found()) {
    if (Date.now() > ends) throw new Error('waited, and it never came')
    await sleep(25)
  }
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
