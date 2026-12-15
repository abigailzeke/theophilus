// The end-to-end test of the first start, the top of the conversation and
// the memory's updates: the built App, served by the stub, driven in
// headless Chrome at a phone's size, 390 by 844 points at a scale of 2, in
// light and in dark, once at a desktop's width, and at 320 points with a
// name of thirty characters and a model's of twenty. It walks the first
// start, with each field empty and its example dim; the agent's first
// message, with the answers the App suggests under it, which fill the box
// and send nothing, by a tap and by Enter and Space; the top, in one row,
// with the round portrait, the name and the memory's line, on a device
// that has loaded no earlier message, and from half of the context, in
// amber, with the model and the context in the box to type in; "Update
// now", hidden until there is something to update, held while a reply is
// being written, asking first, with the model and the context in view
// under its question, and then updating the memory; the lines
// where the memory was updated, by whom, with their times under them, the
// failed one and the one after a retry; an update the server refuses, its
// sentence on a row of its own under the top's; and the banner of a server
// that does not answer. At each screen it measures the contrast of every
// piece of text against what is behind it, 4.5 to 1, the amber bar against
// its track, 3 to 1, and the size of every control, 44 by 44 points; it
// fails if anything runs past the window's side, and on any message in the
// browser's console. It writes a picture of each screen to E2E_SHOTS, or
// to e2e/shots, each named top-….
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
const SHOTS = path.resolve(process.env.E2E_SHOTS ?? path.join(HERE, 'shots'))
const CHROME = process.env.CHROME_PATH ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const fixtures = JSON.parse(await readFile(path.join(HERE, 'fixtures.json'), 'utf8'))

const PHONE = { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
const NARROW = { ...PHONE, width: 320 }
const DESKTOP = { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false, hasTouch: false }
const ZONE = 'Asia/Singapore'
const HOUR = 60 * 60 * 1000

const FIRST = 'Good evening, Ines. I’m Rowan, and I’m at your service. I keep everything you tell me, so each day I begin where we left off. Hand me a task, a trip to plan, a document to draft, something to find, and I’ll see to it once you allow it. How would you like me to speak to you, and how far should I go before I check with you?'
const LONG_AGENT = 'Bartholomew Fitzwilliam-Hughes'
const LONG_MODEL = 'Claude Sonnet 5.5 1M'
const HALF = 'Update memory to keep replies accurate and token usage low.'

// The next 04:00 in Singapore, as the server writes it.
function nextFour() {
  const now = Date.now()
  const local = new Date(now + 8 * HOUR)
  let next = Date.UTC(local.getUTCFullYear(), local.getUTCMonth(), local.getUTCDate(), 4) - 8 * HOUR
  if (next <= now) next += 24 * HOUR
  return new Date(next).toISOString().replace(/\.\d+Z$/, 'Z')
}
const seconds = (at) => new Date(at).toISOString().replace(/\.\d+Z$/, 'Z')

const browserProfile = await mkdtemp(path.join(tmpdir(), 'theophilus-top-e2e-'))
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
const passed = []
try {
  for (const theme of ['light', 'dark']) passed.push(await walk(theme, PHONE, `phone-${theme}`))
  passed.push(await walk('light', DESKTOP, 'desktop'))
  for (const theme of ['light', 'dark']) passed.push(await narrow(theme))
  passed.push(await noEarlierMessage())
  for (const line of passed) console.log(`passed: ${line}`)
  console.log(`${passed.length} passed, 0 failed`)
} catch (error) {
  failed = true
  console.error(error)
} finally {
  await browser.close()
  await rm(browserProfile, { recursive: true, force: true })
}
process.exit(failed ? 1 : 0)

async function page(viewport, theme, stub) {
  const context = await browser.createBrowserContext()
  const opened = await context.newPage()
  const problems = []
  await opened.emulate({ viewport, userAgent: await browser.userAgent() })
  await opened.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
  await opened.emulateTimezone(ZONE)
  await opened.evaluateOnNewDocument(() => {
    document.addEventListener('securitypolicyviolation', (event) => {
      console.error(`Content Security Policy refused ${event.blockedURI || 'inline'} under ${event.violatedDirective}`)
    })
  })
  // The refusals a step provokes on purpose, each declared before it by its
  // status, or the network's error, and its path. The browser logs each,
  // and that line alone is forgiven, once.
  const expected = []
  opened.on('console', (message) => {
    const text = message.text()
    const failed = /^Failed to load resource: (?:the server responded with a status of (\d+)|(net::\w+))/.exec(text)
    if (failed) {
      const where = new URL(message.location()?.url ?? '', stub.url).pathname
      const what = failed[1] ? Number(failed[1]) : failed[2]
      const index = expected.findIndex((each) => each.what === what && each.path === where)
      if (index >= 0) {
        expected.splice(index, 1)
        return
      }
    }
    problems.push(`console ${message.type()}: ${text}`)
  })
  opened.on('pageerror', (error) => problems.push(`page error: ${error.message}`))
  await opened.goto(stub.url, { waitUntil: 'networkidle0' })
  return {
    page: opened,
    problems,
    expected,
    provoke: (what, path) => expected.push({ what, path }),
    close: async () => {
      await opened.close().catch(() => undefined)
      await context.close().catch(() => undefined)
    },
  }
}

// One theme at one size: the whole walk.
async function walk(theme, viewport, name) {
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: false, agent: 'Theo', user: null }
  stub.state.models.chosen = { conversation: 'opus' }
  stub.state.memory = { latest: null, updated_at: null, day_start_hour: 4, next_update_at: nextFour() }
  await stub.start()
  let release
  const gate = new Promise((resolve) => (release = resolve))
  stub.firstWords(async (words) => {
    words.piece('Good evening, Ines. ')
    await gate
    words.reply(FIRST, 2000, 200000)
  })
  const { page: tab, problems, expected, provoke, close } = await page(viewport, theme, stub)
  const lowest = { contrast: 99, where: '' }
  async function screen(shot, step) {
    await sleep(200)
    const found = await tab.evaluate(audit)
    assert.deepEqual(found.problems, [], `${name}, ${step}`)
    assert.deepEqual(problems, [], `${name}, ${step}: messages in the console`)
    if (found.lowest < lowest.contrast) Object.assign(lowest, { contrast: found.lowest, where: `${step}: ${found.lowestWhere}` })
    if (shot) await tab.screenshot({ path: path.join(SHOTS, `top-${shot}-${name}.png`) })
  }
  try {
    // 1. The first start: what the names are for, and that they stay; each
    // field empty, with its example dim; the portrait round, with no
    // initial; both names required before Continue, which sends nothing
    // while either is empty.
    await tab.waitForSelector('#name-agent')
    const start = await tab.evaluate(() => {
      const field = (id) => {
        const input = document.getElementById(id)
        return { value: input.value, placeholder: input.placeholder, colour: getComputedStyle(input, '::placeholder').color, required: input.required }
      }
      const muted = getComputedStyle(document.querySelector('.names-intro')).color
      return {
        intro: document.querySelector('.names-intro')?.textContent,
        labels: [...document.querySelectorAll('.field label')].map((label) => label.textContent),
        agent: field('name-agent'),
        user: field('name-user'),
        muted,
        initial: document.querySelector('.names .portrait-initial')?.textContent,
      }
    })
    assert.equal(start.intro, 'Choose a name for your agent, and the name it should call you. Names can’t be changed later.')
    assert.deepEqual(start.labels, ['Agent name', 'Your name'])
    assert.deepEqual([start.agent.value, start.agent.placeholder, start.agent.required], ['', 'Rowan', true])
    assert.deepEqual([start.user.value, start.user.placeholder, start.user.required], ['', 'Ines', true])
    assert.equal(start.agent.colour, start.muted, 'the example is drawn dim, in the muted ink')
    assert.equal(start.initial, '')
    await round(tab, '.names .portrait', 128)
    await screen('01-first-start', 'the first start')
    await tab.click('.names-form button[type=submit]')
    await waitText(tab, '#name-agent-error', 'Enter a name for your agent.')
    await waitText(tab, '#name-user-error', 'Enter your name.')
    assert.equal(stub.log.filter((entry) => entry.method === 'PUT' && entry.path === '/api/names').length, 0, 'a placeholder is never sent')
    await screen('01b-first-start-empty', 'Continue with both names empty')
    await tab.type('#name-agent', 'Rowan')
    await tab.type('#name-user', 'Ines')
    await tab.click('.names-form button[type=submit]')
    await tab.waitForSelector('.composer-text')
    assert.deepEqual(stub.state.names, { confirmed: true, agent: 'Rowan', user: 'Ines' })

    // 2. The first message, with no suggestions while it is written, and
    // under it, once written, the answers the App suggests.
    await waitText(tab, '.bubble-agent', 'Good evening, Ines.')
    assert.equal(await tab.$('.suggest'), null, 'no suggestion while the first message is being written')
    release()
    await waitText(tab, '.suggest-says', 'Answer in your own words, or start from one of these.')
    const answers = await tab.$$eval('.suggest-answer', (each) => each.map((answer) => answer.textContent.trim()))
    assert.deepEqual(answers, [
      'Brief and direct. Ask me before anything you can’t undo.',
      'Warm and thorough. Explain what you’re doing as you go.',
      'Plain, like a colleague. Show me a plan before you start.',
    ])
    await round(tab, '.opening .portrait', 100)
    await round(tab, '.top .portrait', 44)
    // The top, before any update and before any message of the user's: the
    // memory's line, and no Update now; the model and the context are in
    // the box to type in.
    const before = await top(tab)
    assert.equal(before.name, 'Rowan')
    assert.equal(before.model, 'Opus')
    assert.equal(before.context, 'Context')
    assert.equal(before.last, 'Memory not updated yet')
    assert.equal(before.next, 'First update at 04:00')
    assert.equal(before.update, null, 'nothing to update yet: Update now is not drawn')
    assert.ok(await tab.$('#open-settings'))
    await oneRow(tab)
    const messagesBefore = stub.log.filter((entry) => entry.method === 'POST' && entry.path === '/api/messages').length
    await tab.$eval('.conversation', (box) => (box.scrollTop = box.scrollHeight))
    await screen('02-first-message', 'the first message, with the suggested answers')
    // A tap fills the box, with the caret at the end, and sends nothing.
    await tab.click('.suggest-answer:nth-of-type(2)')
    let box = await composer(tab)
    assert.deepEqual(box, { value: answers[1], caret: [answers[1].length, answers[1].length], focus: 'composer-text' })
    // Enter and Space on one, from the keyboard, do the same.
    await tab.focus('.suggest-answer:nth-of-type(1)')
    await tab.keyboard.press('Enter')
    box = await composer(tab)
    assert.equal(box.value, answers[0])
    await tab.focus('.suggest-answer:nth-of-type(3)')
    await tab.keyboard.press('Space')
    box = await composer(tab)
    assert.equal(box.value, answers[2])
    assert.equal(stub.log.filter((entry) => entry.method === 'POST' && entry.path === '/api/messages').length, messagesBefore, 'a suggested answer sends nothing')
    await screen('02b-suggested-answer', 'a suggested answer in the box')

    // 3. Sent: the suggestions go, and Update now comes, there being a
    // message of the user's to update the memory from.
    stub.script(async (turn) => {
      turn.record()
      turn.piece('Understood. ')
      turn.reply('Understood. I’ll show you a plan before I start anything.', 18000, 100000)
    })
    await tab.click('.composer-send')
    await waitText(tab, '.bubble-agent', 'I’ll show you a plan before I start anything.')
    await tab.waitForFunction(() => !document.querySelector('.suggest'))
    await tab.waitForSelector('#update-now')
    await waitText(tab, '.composer .context-says', '18%')
    assert.equal(await tab.$('.context-half'), null)
    await oneRow(tab)
    await screen('03-top', 'the top, with Update now')

    // A reply being written holds Update now, which asks nothing then.
    let open
    const held = new Promise((resolve) => (open = resolve))
    stub.script(async (turn) => {
      turn.record()
      turn.piece('Let me think. ')
      await held
      turn.reply('Here is the plan: the Uffizi at 08:15, then Pisa.', 60000, 100000)
    })
    await send(tab, 'Plan Saturday for me.')
    await tab.waitForSelector('.replying')
    await tab.waitForFunction(() => document.getElementById('update-now')?.getAttribute('aria-disabled') === 'true')
    await tab.click('#update-now')
    await sleep(150)
    assert.equal(await tab.$('#update-question'), null, 'Update now asks nothing while a reply is being written')
    assert.equal(stub.log.filter((entry) => entry.path === '/api/new-session').length, 0)
    await oneRow(tab)
    await screen('03b-held', 'Update now held while a reply is being written')
    open()
    await waitText(tab, '.bubble-agent', 'Here is the plan')

    // From half of the context: amber, and the line that says to update.
    await waitText(tab, '.composer .context-says', '60%')
    await tab.waitForSelector('.context-half')
    const half = await top(tab)
    assert.equal(half.next, HALF)
    const amber = await tab.evaluate(amberMeasure)
    assert.ok(amber.bar >= 3, `the amber bar against its track is ${amber.bar.toFixed(2)} to 1`)
    assert.ok(amber.update >= 4.5, `Update now in amber is ${amber.update.toFixed(2)} to 1`)
    assert.equal(amber.same, true, 'the bar and Update now are the same amber')
    await screen('04-half-full', 'the context half full')

    // 4. Update now asks first; Cancel leaves everything as it was.
    await tab.click('#update-now')
    await tab.waitForSelector('#update-question')
    const asked = await tab.evaluate(() => ({
      heading: document.querySelector('#update-question-title')?.textContent,
      says: document.querySelector('#update-question-says')?.textContent.replace(/\s+/g, ' ').trim(),
      name: document.querySelector('#update-question-says bdi')?.textContent,
      answers: [...document.querySelectorAll('#update-question button')].map((button) => button.textContent.trim()),
      focus: document.activeElement?.id,
      box: getComputedStyle(document.querySelector('.composer')).display,
    }))
    assert.deepEqual(asked, {
      heading: 'Update memory now?',
      says: 'Everything so far goes into Rowan’s memory, and context usage resets.',
      name: 'Rowan',
      answers: ['Cancel', 'Update now'],
      focus: 'update-cancel',
      box: 'none',
    })
    // The model and the context stay in view under the question, which
    // stands in place of the box they are shown in.
    const under = await tab.evaluate(() => {
      const row = document.querySelector('.foot-facts')
      const box = row?.getBoundingClientRect()
      const question = document.querySelector('#update-question').getBoundingClientRect()
      return {
        model: row?.querySelector('.facts-model bdi')?.textContent ?? null,
        says: row?.querySelector('.context-says')?.textContent ?? null,
        amber: row?.querySelector('.facts.context-half') != null,
        under: Boolean(box && box.top >= question.bottom - 1),
        inView: Boolean(box && box.top >= 0 && box.bottom <= innerHeight),
      }
    })
    assert.deepEqual(under, { model: 'Opus', says: '60%', amber: true, under: true, inView: true }, 'the model and the context under the question')
    await screen('05-question', 'the question Update now asks')
    await tab.keyboard.press('Escape')
    await tab.waitForFunction(() => !document.querySelector('#update-question'))
    assert.equal(await tab.$('.foot-facts'), null, 'the model and the context go back into the box with the question gone')
    assert.equal(await tab.evaluate(() => document.activeElement?.id), 'update-now')
    assert.equal(stub.log.filter((entry) => entry.path === '/api/new-session').length, 0, 'Cancel starts nothing')

    // Update now: "Updating memory…" while it happens; then the line where
    // the memory was updated, with its time under it, and the top says so.
    stub.state.newSessionDelay = 900
    stub.state.afterNewSession = () => {
      const kept = stub.state.wrappedUp
      stub.state.earlier = kept.messages.map(({ id, sender, text, time }) => ({ session: kept.session, sender, text, time, id: sender === 'user' ? id : null })).reverse()
      stub.state.earlierSessions = { [kept.session]: { consolidation: 'pending', wrapped_up_at: kept.at, wrapped_up_by: 'user' } }
    }
    await tab.click('#update-now')
    await tab.waitForSelector('#update-go')
    await tab.click('#update-go')
    await waitText(tab, '.top .memory-last', 'Updating memory…')
    // While it works, from half the context too: when the next update is
    // due, never the line that asks for one, and no Update now.
    assert.equal((await top(tab)).next, 'Next update at 04:00')
    await oneRow(tab)
    await screen('06-updating', 'updating memory')
    await tab.waitForFunction(() => !document.querySelector('#update-now'))
    await waitText(tab, '.session-end .session-says', 'Updating memory…')
    // The memory's own read says it is still working: the top says so,
    // and never that the memory was updated just now.
    await sleep(300)
    assert.equal((await top(tab)).last, 'Updating memory…')
    assert.equal((await top(tab)).update, null)
    const pending = await plaque(tab)
    assert.match(pending.stamp ?? '', /^\d\d:\d\d$/, 'its time stands under it')
    assert.doesNotMatch(pending.says, /\d\d:\d\d|session/i, 'no time and no session in the sentence')
    assert.equal(stub.log.filter((entry) => entry.method === 'POST' && entry.path === '/api/new-session').length, 1, 'through POST /api/new-session')
    // Done, by the user, as the memory says: the top counts from it.
    stub.state.earlierSessions[stub.state.wrappedUp.session].consolidation = 'done'
    stub.state.memory = { ...stub.state.memory, latest: 'done', updated_at: stub.state.wrappedUp.at }
    await tab.reload({ waitUntil: 'networkidle0' })
    await waitText(tab, '.session-end .session-says', 'Memory updated by you')
    await waitText(tab, '.top .memory-last', 'Memory updated just now')
    const done = await plaque(tab)
    assert.equal(done.stamp, pending.stamp)
    assert.equal(done.says, 'Memory updated by you')
    await tab.$eval('.conversation', (box) => (box.scrollTop = box.scrollHeight))
    await screen('07-after-update', 'after the memory was updated')

    // 6. A memory update that failed, and its retry, word for word;
    // the top says that the latest update failed, with no time.
    stub.state.unsaved = [{ id: 'gone', wrapped_up_at: '2026-12-13T04:00:00+08:00' }]
    stub.state.memory = { ...stub.state.memory, latest: 'failed' }
    await tab.reload({ waitUntil: 'networkidle0' })
    await waitText(tab, '.unsaved-says', 'The memory update of Sunday 13 December at 04:00 failed.')
    await waitText(tab, '.top .memory-last', 'Memory update failed')
    await screen('08-failed', 'a memory update that failed')
    await clickText(tab, '.unsaved button', 'Retry')
    await waitText(tab, '.note', 'Retrying the memory update of Sunday 13 December at 04:00.')
    await screen('09-retried', 'a retry')

    // 7. An update the server refuses: its sentence on a row of its own,
    // under the top's row, the full width of the top.
    stub.state.unsaved = []
    stub.state.memory = { ...stub.state.memory, latest: 'done' }
    stub.script(async (turn) => {
      turn.record()
      turn.reply('The Uffizi opens at 08:15.', 30000, 100000)
    })
    await send(tab, 'When does the Uffizi open?')
    await waitText(tab, '.bubble-agent', 'The Uffizi opens at 08:15.')
    await tab.waitForSelector('#update-now:not([aria-disabled])')
    stub.state.memoryDown = true
    await tab.click('#update-now')
    await tab.waitForSelector('#update-go')
    provoke(503, '/api/new-session')
    await tab.click('#update-go')
    await waitText(tab, '.top .memory-sentence', 'Could not update memory. The memory is unavailable.')
    await sleep(200)
    assert.deepEqual(expected, [], 'the refusal the step provoked was logged')
    await oneRow(tab)
    await sentenceRow(tab)
    await screen('10-refused', 'an update the server refused, with its sentence')
    stub.state.memoryDown = false

    // 8. A server that does not answer: the banner under the top's row.
    await tab.setRequestInterception(true)
    const silence = (request) => (new URL(request.url()).pathname === '/api/messages' ? request.abort() : request.continue())
    tab.on('request', silence)
    provoke('net::ERR_FAILED', '/api/messages')
    await tab.evaluate(() => window.dispatchEvent(new Event('online')))
    await waitText(tab, '.top .banner', 'The server is not responding.')
    await sleep(200)
    assert.deepEqual(expected, [], 'the read the step refused was logged')
    await oneRow(tab)
    await screen('11-banner', 'the banner of a server that does not answer')
    tab.off('request', silence)
    await tab.setRequestInterception(false)
    return `${name}: the first start, the first message and its suggestions, the top, Update now, the lines of the memory; lowest contrast ${lowest.contrast.toFixed(2)} (${lowest.where})`
  } finally {
    await close()
    await stub.stop()
  }
}

// 4, at 320 points: a name of thirty characters, a model's of twenty and
// the half-full line, the name cut with an ellipsis, nothing past the side,
// and the top covering no message.
async function narrow(theme) {
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: true, agent: LONG_AGENT, user: 'Ines' }
  stub.state.models.chosen = { conversation: LONG_MODEL }
  stub.state.memory = { latest: 'done', updated_at: seconds(Date.now() - 6 * HOUR), day_start_hour: 4, next_update_at: nextFour() }
  stub.state.session = 'open'
  stub.state.messages = [
    { id: 'u1', sender: 'user', text: 'Plan Saturday for me: the Uffizi, and Pisa if it fits.', time: new Date(Date.now() - 2 * 60000).toISOString() },
    { id: null, sender: 'agent', text: 'The Uffizi at 08:15, then the 13:28 train to Pisa, back by 19:00.', time: new Date(Date.now() - 60000).toISOString() },
  ]
  stub.state.context = { tokens: 61000, window: 100000 }
  await stub.start()
  const { page: tab, problems, close } = await page(NARROW, theme, stub)
  try {
    await tab.waitForSelector('#update-now')
    await waitText(tab, '.top .memory-next', HALF)
    await sleep(200)
    await oneRow(tab)
    const found = await tab.evaluate(audit)
    assert.deepEqual(found.problems, [], `320 points, ${theme}`)
    assert.deepEqual(problems, [], `320 points, ${theme}: messages in the console`)
    const measured = await tab.evaluate(() => {
      const name = document.querySelector('.who-name')
      const model = document.querySelector('.facts-model')
      const half = document.querySelector('.memory-next')
      const top = document.querySelector('.top').getBoundingClientRect()
      const conversation = document.querySelector('.conversation').getBoundingClientRect()
      const first = document.querySelector('.conversation .message').getBoundingClientRect()
      const lines = Math.round(half.getBoundingClientRect().height / parseFloat(getComputedStyle(half).lineHeight))
      return {
        cut: name.scrollWidth > name.clientWidth && getComputedStyle(name).textOverflow === 'ellipsis',
        model: model.querySelector('bdi').textContent.trim(),
        modelWhole: model.scrollWidth <= model.clientWidth,
        topBottom: Math.round(top.bottom),
        conversationTop: Math.round(conversation.top),
        firstTop: Math.round(first.top),
        topHeight: Math.round(top.height),
        lines,
      }
    })
    assert.equal(measured.cut, true, 'a long name is cut with an ellipsis')
    assert.equal(measured.model, LONG_MODEL)
    assert.equal(measured.modelWhole, true, 'a model of twenty characters stands whole')
    assert.ok(measured.topBottom <= measured.conversationTop + 1, `the top ends at ${measured.topBottom}, above the conversation at ${measured.conversationTop}`)
    assert.ok(measured.firstTop >= measured.topBottom, 'the top covers no message')
    await tab.screenshot({ path: path.join(SHOTS, `top-10-narrow-${theme}.png`) })
    return `320 points, ${theme}: a name of thirty characters cut, a model of twenty whole, the half-full line on ${measured.lines} line${measured.lines === 1 ? '' : 's'}, the top ${measured.topHeight} points high and covering no message; lowest contrast ${found.lowest.toFixed(2)}`
  } finally {
    await close()
    await stub.stop()
  }
}

// The memory's line on a device that has loaded no earlier message: the
// open session's messages alone, and none before them, and yet the line
// says when the memory was last updated, from its own read.
async function noEarlierMessage() {
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
  stub.state.memory = { latest: 'done', updated_at: seconds(Date.now() - 6 * HOUR - 5 * 60000), day_start_hour: 4, next_update_at: nextFour() }
  stub.state.session = 'open'
  stub.state.messages = [{ id: 'u1', sender: 'user', text: 'Good morning.', time: new Date().toISOString() }]
  await stub.start()
  const { page: tab, problems, close } = await page(PHONE, 'light', stub)
  try {
    await tab.waitForSelector('.top .memory-last')
    assert.equal(await tab.$('.earlier'), null, 'no earlier message is loaded')
    await waitText(tab, '.top .memory-last', 'Memory updated 6 h ago')
    assert.equal((await top(tab)).next, 'Next update at 04:00')
    assert.deepEqual(problems, [])
    await tab.screenshot({ path: path.join(SHOTS, 'top-11-no-earlier-phone-light.png') })
    return 'the memory’s line on a device with no earlier message: Memory updated 6 h ago, Next update at 04:00'
  } finally {
    await close()
    await stub.stop()
  }
}

// What the top says.
function top(tab) {
  return tab.evaluate(() => {
    const text = (where) => document.querySelector(where)?.textContent.replace(/\s+/g, ' ').trim() ?? null
    return {
      name: text('.who-name'),
      model: document.querySelector('.composer .facts-model bdi')?.textContent ?? null,
      context: text('.composer .context-label'),
      last: text('.memory-last'),
      next: text('.memory-next'),
      update: text('#update-now'),
    }
  })
}

// The top's one row, at every size: the portrait, the name with the
// memory's line, Update now where it is drawn, and the gear, centred on one
// line and each inside the window; and the row's one gap before the first
// control, and between Update now and the gear, whether Update now is
// drawn or not.
async function oneRow(tab) {
  const { rows, gaps } = await tab.evaluate(() => {
    const parts = ['.top .portrait', '.who-text', '#update-now', '#open-settings']
    const rows = parts.flatMap((where) => {
      const element = document.querySelector(where)
      if (!element) return []
      const box = element.getBoundingClientRect()
      return [{ where, middle: Math.round(box.top + box.height / 2), left: Math.round(box.left), right: Math.round(box.right), width: innerWidth }]
    })
    const gap = parseFloat(getComputedStyle(document.querySelector('.who')).columnGap)
    const text = document.querySelector('.who-text').getBoundingClientRect()
    const update = document.querySelector('#update-now')?.getBoundingClientRect()
    const gear = document.querySelector('#open-settings').getBoundingClientRect()
    const before = (update ?? gear).left - text.right
    const between = update ? gear.left - update.right : gap
    return { rows, gaps: { gap, before: Math.round(before * 10) / 10, between: Math.round(between * 10) / 10 } }
  })
  const middle = rows[0].middle
  assert.ok(
    rows.length >= 3 && rows.every((row) => Math.abs(row.middle - middle) <= 2 && row.left >= 0 && row.right <= row.width),
    `the top in one row: ${JSON.stringify(rows)}`,
  )
  assert.ok(Math.abs(gaps.before - gaps.gap) < 0.5 && Math.abs(gaps.between - gaps.gap) < 0.5, `the row's gaps: ${JSON.stringify(gaps)}`)
}

// The sentence of a refused update: under the top's row, the width of the
// row, and after the gear in the order a screen reader reads.
async function sentenceRow(tab) {
  const found = await tab.evaluate(() => {
    const element = document.querySelector('.memory-sentence')
    const sentence = element.getBoundingClientRect()
    const row = document.querySelector('.who').getBoundingClientRect()
    const gearElement = document.querySelector('#open-settings')
    const gear = gearElement.getBoundingClientRect()
    const after = Boolean(gearElement.compareDocumentPosition(element) & Node.DOCUMENT_POSITION_FOLLOWING)
    return { top: Math.round(sentence.top), gearBottom: Math.round(gear.bottom), left: Math.round(sentence.left), right: Math.round(sentence.right), rowLeft: Math.round(row.left), rowRight: Math.round(row.right), after }
  })
  assert.ok(found.top >= found.gearBottom && Math.abs(found.left - found.rowLeft) <= 3 && Math.abs(found.right - found.rowRight) <= 1 && found.after, `the sentence on a row of its own, after the gear: ${JSON.stringify(found)}`)
}

// A portrait in a round frame of size points, with its ring.
async function round(tab, where, size) {
  const found = await tab.$eval(where, (portrait) => {
    const box = portrait.getBoundingClientRect()
    const niche = getComputedStyle(portrait.querySelector('.portrait-niche')).borderRadius
    const ring = getComputedStyle(portrait, '::after')
    return { width: Math.round(box.width), height: Math.round(box.height), niche, ring: ring.borderRadius, ringed: ring.borderTopStyle === 'solid' && parseFloat(ring.borderTopWidth) >= 1 }
  })
  assert.deepEqual(found, { width: size, height: size, niche: '50%', ring: '50%', ringed: true }, `${where} is round`)
}

// The box to type in: its text, where the caret is, and whether it has the
// focus.
function composer(tab) {
  return tab.$eval('.composer-text', (box) => ({ value: box.value, caret: [box.selectionStart, box.selectionEnd], focus: document.activeElement?.id }))
}

// The line where the memory was updated: its words, and the time under it.
function plaque(tab) {
  return tab.$eval('.session-end', (end) => ({ says: end.querySelector('.session-says')?.textContent.trim(), stamp: end.querySelector('.stamp')?.textContent.trim() ?? null }))
}

// The amber of half the context: the bar in the box against its track,
// Update now's icon against the top, and whether the bar, the icon and
// the round face's edge are one colour.
function amberMeasure() {
  const parse = (colour) => colour.match(/[\d.]+/g).slice(0, 3).map(Number)
  const lum = ([r, g, b]) => {
    const f = (v) => {
      v /= 255
      return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4)
    }
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)
  }
  const ratio = (a, b) => {
    const [high, low] = [lum(a), lum(b)].sort((x, y) => y - x)
    return (high + 0.05) / (low + 0.05)
  }
  const fill = getComputedStyle(document.querySelector('.composer .context-fill')).backgroundColor
  const track = getComputedStyle(document.querySelector('.composer .context-track')).backgroundColor
  const update = getComputedStyle(document.querySelector('#update-now'))
  const face = getComputedStyle(document.querySelector('#update-now'), '::before')
  const ground = getComputedStyle(document.querySelector('.top')).backgroundColor
  return { bar: ratio(parse(fill), parse(track)), update: ratio(parse(update.color), parse(ground)), same: parse(fill).join() === parse(update.color).join() && parse(face.borderTopColor).join() === parse(fill).join() }
}

// The measure of a screen, as e2e/loggia.mjs takes it: its width; every
// piece of text against what is behind it, with the placeholder of an
// empty box; every control's size; and anything past the window's side.
function audit() {
  const problems = []
  const width = window.innerWidth
  if (document.documentElement.scrollWidth > width) problems.push(`the page is ${document.documentElement.scrollWidth} wide`)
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
  const seen = new Set()
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT)
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    if (!node.textContent.trim()) continue
    const element = node.parentElement
    if (!element || seen.has(element) || unseen(element)) continue
    seen.add(element)
    const box = element.getBoundingClientRect()
    if (!box.width || !box.height || box.bottom < 0 || box.top > window.innerHeight) continue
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
  for (const box of document.querySelectorAll('textarea, input')) {
    if (unseen(box) || box.value || !box.placeholder || box.type === 'file') continue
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
  return { problems, lowest, lowestWhere }
}

function sleep(milliseconds) {
  return new Promise((resolve) => setTimeout(resolve, milliseconds))
}

async function send(tab, text) {
  await tab.click('.composer-text')
  await tab.$eval('.composer-text', (box) => {
    box.value = ''
    box.dispatchEvent(new Event('input'))
  })
  await tab.type('.composer-text', text)
  await tab.click('.composer-send')
}

async function clickText(tab, selector, text) {
  const handles = await tab.$$(selector)
  for (const handle of handles) {
    if ((await handle.evaluate((element) => element.textContent.trim())) === text) return handle.click()
  }
  throw new Error(`no ${selector} says ${text}`)
}

async function waitText(tab, selector, text, timeout = 10000) {
  try {
    await tab.waitForFunction(
      (where, wanted) => [...document.querySelectorAll(where)].some((element) => element.textContent.replace(/\s+/g, ' ').includes(wanted)),
      { timeout, polling: 100 },
      selector,
      text,
    )
  } catch (error) {
    const found = await tab.$$eval(selector, (elements) => elements.map((element) => element.textContent.replace(/\s+/g, ' ').trim())).catch(() => [])
    throw new Error(`waited for “${text}” in ${selector}, and found ${JSON.stringify(found)}`, { cause: error })
  }
}
