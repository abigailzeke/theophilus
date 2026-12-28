// The end-to-end test of the first start, the top of the conversation and
// the memory's updates: the built App, served by the stub, driven in
// headless Chrome at a phone's size, 390 by 844 points at a scale of 2, in
// light and in dark, once at a desktop's width, and at 320 points with a
// name of thirty characters and a model's of twenty. It walks the first
// start, with each field empty and its example dim; the agent's first
// message, with the answers the App suggests under it, which fill the box
// and send nothing, by a tap and by Enter and Space; the top, in one row of
// two glasses of the kit's, the round portrait, the name and the memory's
// line in the one and the controls in the other, on a device
// that has loaded no earlier message, and from half of the context, with
// Update now filled with amber, with the model in the box to type in; the memory's line at its widest in each state, at the widths of
// four phones, each half that is drawn whole, and its first half alone,
// never cut, where there is no room for both, and cut with an ellipsis, no
// word of it lost, in letters wider than the theme's; the two glasses' outer edges,
// a band's under them and the way back's from another view, in line with his
// messages' and hers, at every width of a phone's; "Update
// now", hidden until there is something to update, held while a reply is
// being written, asking first, with the model in view under its question, and then updating the memory; the lines
// where the memory was updated, by whom, with their times under them, the
// failed one and the one after a retry; an update the server refuses, its
// sentence on a row of its own under the top's; and the banner, of a server
// that does not answer, of a conversation that cannot be opened, of a memory
// that is down and of a conversation that lacks something, each until its
// cause ends. At each screen it
// measures the contrast of every piece of text against what is behind it,
// 4.5 to 1, the amber bar against its track, 3 to 1, and the size of every
// control, 44 by 44 points; it
// fails if anything runs past the window's side, and on any message in the
// browser's console. It writes a picture of each screen to E2E_SHOTS, or
// to e2e/shots, each named top-….
//
// Chrome is the one on this machine (CHROME_PATH), started headless with a
// profile of its own in a temporary folder; it opens no window.

import assert from 'node:assert/strict'
import { mkdtemp, readFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import puppeteer from 'puppeteer-core'
import { SHOTS } from './shots.mjs'
import { createStub } from './stub.mjs'
import { QUIET, goBack, heard, listen, measure, openSections, pressSend, quiet, refuse, tileSays } from './drive.mjs'
import { glassLook } from './kit/glass.mjs'
import { inSanFrancisco } from './unasked.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const APP = path.resolve(HERE, '../../src/theophilus/app_files')
const CHROME = process.env.CHROME_PATH ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const fixtures = JSON.parse(await readFile(path.join(HERE, 'fixtures.json'), 'utf8'))

const PHONE = { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
const NARROW = { ...PHONE, width: 320 }
const DESKTOP = { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false, hasTouch: false }
const ZONE = 'Asia/Singapore'
const MINUTE = 60 * 1000
const HOUR = 60 * MINUTE
const DAY = 24 * HOUR

const GREETING = 'Good evening, Ines.\n\n'
const FIRST = `${GREETING}I’m Rowan, and I’m at your service. I keep everything you tell me, so each day I begin where we left off. Hand me a task, a trip to plan, a document to draft, something to find, and I’ll see to it once you allow it. How would you like me to speak to you, and how far should I go before I check with you?`
const LONG_AGENT = 'Bartholomew Fitzwilliam-Hughes'
const LONG_MODEL = 'Claude Sonnet 5.5 1M'
// The memory's line from half the context, as it is heard, and drawn
// wherever it has room.
const HALF = 'Memory update due'

// A time as the server writes it, and the next update's, three hours and a
// half from now, which stays "in 3h" for the length of a walk.
const seconds = (at) => new Date(at).toISOString().replace(/\.\d+Z$/, 'Z')
const inThreeHours = () => seconds(Date.now() + 3.5 * HOUR)

const browserProfile = await mkdtemp(path.join(tmpdir(), 'theophilus-top-e2e-'))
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
  passed.push(await widestLine())
  passed.push(await oneHalf())
  passed.push(await widerLetters())
  passed.push(await sides())
  passed.push(await noEarlierMessage())
  passed.push(await stillSpinner())
  assert.deepEqual(quiet(), [], QUIET)
  passed.push(QUIET)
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
  await opened.emulate({ viewport, userAgent: await browser.userAgent() })
  await opened.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
  await opened.emulateTimezone(ZONE)
  await listen(opened)
  await measure(opened)
  await opened.goto(stub.url, { waitUntil: 'networkidle0' })
  return {
    page: opened,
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
  stub.state.memory = { latest: null, updated_at: null, day_start_hour: 4, next_update_at: inThreeHours() }
  await stub.start()
  let release
  const gate = new Promise((resolve) => (release = resolve))
  stub.firstWords(async (words) => {
    words.piece(GREETING)
    await gate
    words.reply(FIRST, 2000, 200000)
  })
  const { page: tab, close } = await page(viewport, theme, stub)
  const lowest = { contrast: 99, where: '' }
  async function screen(shot, step) {
    await sleep(200)
    const found = await tab.evaluate(() => window.e2e.audit())
    assert.deepEqual(found.problems, [], `${name}, ${step}`)
    assert.deepEqual(heard, [], `${name}, ${step}: messages in the console`)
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
      const muted = getComputedStyle(document.querySelector('#names-intro')).color
      return {
        intro: document.querySelector('#names-intro')?.textContent,
        labels: [...document.querySelectorAll('[data-testid=names-form] label')].map((label) => label.textContent),
        agent: field('name-agent'),
        user: field('name-user'),
        muted,
        initial: document.querySelector('[data-testid=names-form] [data-testid=portrait-initial]')?.textContent,
      }
    })
    assert.equal(start.intro, 'Choose a name for your agent, and the name it should call you. Names can’t be changed later.')
    assert.deepEqual(start.labels, ['Agent name', 'Your name'])
    assert.deepEqual([start.agent.value, start.agent.placeholder, start.agent.required], ['', 'Rowan', true])
    assert.deepEqual([start.user.value, start.user.placeholder, start.user.required], ['', 'Ines', true])
    assert.equal(start.agent.colour, start.muted, 'the example is drawn dim, in the muted ink')
    assert.equal(start.initial, '')
    await round(tab, '[data-testid=names-form] [data-testid=agent-portrait]', 112)
    await screen('01-first-start', 'the first start')
    await tab.click('[data-testid=names-form] button[type=submit]')
    await waitText(tab, '#name-agent-error', 'Enter a name for your agent.')
    await waitText(tab, '#name-user-error', 'Enter your name.')
    assert.equal(stub.log.filter((entry) => entry.method === 'PUT' && entry.path === '/api/names').length, 0, 'a placeholder is never sent')
    await screen('01b-first-start-empty', 'Continue with both names empty')
    await tab.type('#name-agent', 'Rowan')
    await tab.type('#name-user', 'Ines')
    await tab.click('[data-testid=names-form] button[type=submit]')
    await tab.waitForSelector('#composer-text')
    assert.deepEqual(stub.state.names, { confirmed: true, agent: 'Rowan', user: 'Ines' })

    // 2. The first message, with no suggestions while it is written, and
    // under it, once written, the answers the App suggests. Its first
    // paragraph, whole, is drawn while the three dots still stand for the
    // rest.
    await tab.waitForFunction(() => {
      const message = document.querySelector('[data-testid=agent-message]')
      return message?.querySelector('[data-testid=reply-tile]')?.textContent.trim() === 'Good evening, Ines.' && message.querySelector('[data-testid=typing]') !== null
    })
    assert.equal(await tab.$('[data-testid=suggested-answers]'), null, 'no suggestion while the first message is being written')
    release()
    await waitText(tab, '[data-testid=suggest-says]', 'Answer in your own words, or start from one of these.')
    const answers = await tab.$$eval('[data-testid=suggested-answers] button', (each) => each.map((answer) => answer.textContent.trim()))
    assert.deepEqual(answers, [
      'Brief and direct. Ask me before anything you can’t undo.',
      'Warm and thorough. Explain what you’re doing as you go.',
      'Plain, like a colleague. Show me a plan before you start.',
    ])
    await round(tab, '[data-testid=opening] [data-testid=agent-portrait]', 96)
    await round(tab, '[data-testid=top] [data-testid=agent-portrait]', 36)
    // The top, before any update and before any message of the user's: the
    // memory's line, and no Update now; the model is in the box to type in.
    const before = await top(tab)
    assert.equal(before.name, 'Rowan')
    assert.equal(before.model, 'Opus')
    assert.equal(before.last, 'Not updated yet')
    assert.equal(before.next, 'first in 3h')
    assert.deepEqual([before.heard, before.described], ['Agent profile: Rowan', 'Memory not updated yet · first update in 3 hours'], 'the agent\'s button is named for what it opens and by the agent alone, and described by the memory\'s line, short for the eye and long for a screen reader')
    assert.equal(before.update, null, 'nothing to update yet: Update now is not drawn')
    assert.ok(await tab.$('#open-settings'))
    await oneRow(tab)
    const messagesBefore = stub.log.filter((entry) => entry.method === 'POST' && entry.path === '/api/messages').length
    await tab.$eval('[data-testid=conversation-view]', (box) => (box.scrollTop = box.scrollHeight))
    await screen('02-first-message', 'the first message, with the suggested answers')
    // A tap fills the box, with the caret at the end, and sends nothing.
    await tab.click('[data-testid=suggested-answers] button:nth-of-type(2)')
    let box = await composer(tab)
    assert.deepEqual(box, { value: answers[1], caret: [answers[1].length, answers[1].length], focus: 'composer-text' })
    // Enter and Space on one, from the keyboard, do the same.
    await tab.focus('[data-testid=suggested-answers] button:nth-of-type(1)')
    await tab.keyboard.press('Enter')
    box = await composer(tab)
    assert.equal(box.value, answers[0])
    await tab.focus('[data-testid=suggested-answers] button:nth-of-type(3)')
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
    await tab.click('[data-testid=composer-send]')
    await waitText(tab, '[data-testid=agent-message] [data-testid=message-text]', 'I’ll show you a plan before I start anything.')
    await tab.waitForFunction(() => !document.querySelector('[data-testid=suggested-answers]'))
    await tab.waitForSelector('#update-now')
    await tileSays(tab, 'context', '18%')
    assert.equal(await tab.$('[data-testid=conversation-top][data-state=half]'), null)
    await oneRow(tab)
    await looks(tab, 'rest')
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
    await tab.waitForSelector('[data-testid=agent-message] [aria-busy=true]')
    await tab.waitForFunction(() => document.getElementById('update-now')?.getAttribute('aria-disabled') === 'true')
    await tab.click('#update-now')
    await sleep(150)
    assert.equal(await tab.$('#update-question'), null, 'Update now asks nothing while a reply is being written')
    assert.equal(stub.log.filter((entry) => entry.path === '/api/new-session').length, 0)
    await oneRow(tab)
    await looks(tab, 'held')
    await screen('03b-held', 'Update now held while a reply is being written')
    open()
    await waitText(tab, '[data-testid=agent-message] [data-testid=message-text]', 'Here is the plan')

    // From half of the context: Update now filled with amber, and the line
    // that says an update is due, with no last one to say when it was.
    await tileSays(tab, 'context', '60%')
    await tab.waitForSelector('[data-testid=conversation-top][data-state=half]')
    const half = await top(tab)
    assert.deepEqual([half.last, half.next, half.heard, half.described], [HALF, null, 'Agent profile: Rowan', HALF])
    await sleep(300)
    const amber = await tab.evaluate(amberMeasure)
    assert.ok(amber.update >= 4.5, `Update now's icon on its amber is ${amber.update.toFixed(2)} to 1`)
    assert.equal(amber.themed, true, `Update now is filled with the theme's amber: ${JSON.stringify(amber)}`)
    const bar = await amberBar(tab)
    assert.ok(bar.themed && bar.ratio >= 3, `the context's bar in Settings is in the theme's amber, at ${bar.ratio.toFixed(2)} to 1 against its track`)
    await looks(tab, 'amber')
    await screen('04-half-full', 'the context half full')
    // Pressed, by the pointer and then by the keyboard, it keeps its amber
    // and its mark on it.
    await pressed(tab)

    // 4. Update now asks first; Cancel leaves everything as it was.
    await tab.click('#update-now')
    await tab.waitForSelector('#update-question')
    const asked = await tab.evaluate(() => ({
      heading: document.querySelector('#update-question-title')?.textContent,
      says: document.querySelector('#update-question-says')?.textContent.replace(/\s+/g, ' ').trim(),
      name: document.querySelector('#update-question-says bdi')?.textContent,
      answers: [...document.querySelectorAll('#update-question button')].map((button) => button.textContent.trim()),
      focus: document.activeElement?.id,
      box: getComputedStyle(document.querySelector('[data-testid=composer]')).display,
    }))
    assert.deepEqual(asked, {
      heading: 'Update memory now?',
      says: 'Everything so far goes into Rowan’s memory, and context usage resets. The next automatic update is in 3 hours.',
      name: 'Rowan',
      answers: ['Cancel', 'Update now'],
      focus: 'update-cancel',
      box: 'none',
    })
    // The question stands in the foot alone, with nothing of the box it stands in
    // the place of, the model's control among it, and as far over the window's
    // foot as the box does.
    const foot = () => tab.evaluate(() => ({
      controls: [...document.querySelectorAll('[data-testid=foot] button')].filter((button) => !window.e2e.unseen(button)).map((button) => button.dataset.testid ?? button.id),
      over: innerHeight - ['#update-question', '[data-testid=composer-card]'].map((part) => document.querySelector(part)?.getBoundingClientRect()).find((box) => box?.height).bottom,
    }))
    const asking = await foot()
    await looks(tab, 'question')
    await screen('05-question', 'the question Update now asks')
    await tab.keyboard.press('Escape')
    await tab.waitForFunction(() => !document.querySelector('#update-question'))
    const answered = await foot()
    assert.deepEqual([asking.controls, answered.controls], [['update-cancel', 'update-go'], ['composer-attach', 'open-dashboard', 'model-menu-trigger', 'composer-send']], 'the question alone, and the box again with the question gone')
    assert.equal(asking.over, answered.over, 'the question as far over the foot as the box')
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
    await waitText(tab, '[data-testid=top] [data-testid=memory-last]', 'Updating memory…')
    // While it works, from half the context too, it says so alone, never
    // that an update is due, and there is no Update now.
    assert.deepEqual([(await top(tab)).last, (await top(tab)).next], ['Updating memory…', null])
    await oneRow(tab)
    await spinner(tab, true)
    await screen('06-updating', 'updating memory')
    await tab.waitForFunction(() => !document.querySelector('#update-now'))
    await waitText(tab, '[data-testid=session-end] [data-testid=session-says]', 'Updating memory…')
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
    await waitText(tab, '[data-testid=session-end] [data-testid=session-says]', 'Memory updated by you')
    await waitText(tab, '[data-testid=top] [data-testid=memory-last]', 'Memory updated just now')
    const done = await plaque(tab)
    assert.equal(done.stamp, pending.stamp)
    assert.equal(done.says, 'Memory updated by you')
    await tab.$eval('[data-testid=conversation-view]', (box) => (box.scrollTop = box.scrollHeight))
    await screen('07-after-update', 'after the memory was updated')

    // 6. A memory update that failed, and its retry, word for word;
    // the top says that the latest update failed, with no time.
    stub.state.unsaved = [{ id: 'gone', wrapped_up_at: '2026-12-13T04:00:00+08:00' }]
    stub.state.memory = { ...stub.state.memory, latest: 'failed' }
    await tab.reload({ waitUntil: 'networkidle0' })
    await waitText(tab, '[data-testid=unsaved-says]', 'The memory update of Sunday 13 December at 04:00 failed.')
    await waitText(tab, '[data-testid=top] [data-testid=memory-last]', 'Memory update failed')
    await screen('08-failed', 'a memory update that failed')
    await clickText(tab, ':is([data-testid=unsaved], [data-testid=session-unsaved]) button', 'Retry')
    await waitText(tab, '[data-testid=note-line]', 'Retrying the memory update of Sunday 13 December at 04:00.')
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
    await waitText(tab, '[data-testid=agent-message] [data-testid=message-text]', 'The Uffizi opens at 08:15.')
    await tab.waitForSelector('#update-now:not([aria-disabled])')
    stub.state.memoryDown = true
    await tab.click('#update-now')
    await tab.waitForSelector('#update-go')
    refuse(503, '/api/new-session')
    await tab.click('#update-go')
    await waitText(tab, '[data-testid=top] [data-testid=memory-sentence]', 'Could not update memory. The memory is unavailable.')
    await sleep(200)
    assert.deepEqual(quiet(), [], 'nothing heard, and the refusal the step provoked was logged')
    await oneRow(tab)
    await bandRow(tab, '[data-testid=memory-sentence]')
    await looks(tab, 'band', '[data-testid=memory-sentence]')
    await screen('10-refused', 'an update the server refused, with its sentence')
    stub.state.memoryDown = false

    // 8. A server that does not answer: the banner under the top's row.
    await silent(tab)
    assert.deepEqual(quiet(), [], 'nothing heard, and the read the step refused was logged')
    await oneRow(tab)
    await bandRow(tab, '[data-testid=banner]')
    await looks(tab, 'band', '[data-testid=banner]')
    await screen('11-banner', 'the banner of a server that does not answer')

    // 9. The conversation's record that cannot be opened, and a memory that
    // is down: the banner says each, the graver first, and goes with its
    // cause. A message is refused for either, by its own sentence. While
    // the conversation cannot be opened none of it is shown, and it is not
    // called empty.
    const banner = '[data-testid=top] [data-testid=banner]'
    const SHUT = 'The conversation cannot be opened. Its key does not match it, or its file is damaged. Restore the key, or move conversation.db to another folder to rebuild the conversation from the memory.'
    const DOWN = 'The memory is unavailable. You can read the conversation, but not send a message.'
    const again = () => tab.evaluate(() => document.querySelector('[data-testid=top] [data-testid=banner] button').click())
    const said = () => tab.$$eval('[data-testid=message-text]', (texts) => texts.map((text) => text.textContent.trim()))
    const shown = await said()
    stub.state.memoryDown = true
    stub.state.conversationShut = 'key_or_file'
    refuse(503, '/api/messages')
    refuse(503, '/api/memory')
    refuse(503, '/api/unsaved-sessions')
    await again()
    await waitText(tab, banner, SHUT)
    await sleep(200)
    assert.deepEqual(quiet(), [], 'nothing heard, and the refusals of the record were logged')
    assert.deepEqual([await said(), (await tab.$('[data-testid=conversation-none]')) !== null], [[], false], 'none of a conversation that cannot be opened is shown, nor is it called empty')
    await bandRow(tab, '[data-testid=banner]')
    await looks(tab, 'band', '[data-testid=banner]')
    await screen('12-banner-conversation', 'the banner of a conversation that cannot be opened')
    // The App reads it again, to say what a message was refused for.
    refuse(503, '/api/messages')
    await send(tab, 'And is it busy at Christmas?')
    await waitText(tab, '[data-testid=message-failure]', 'The conversation cannot be opened, so this message was not sent.')
    await sleep(200)
    assert.deepEqual(await said(), ['You: And is it busy at Christmas?'], 'the message that was not sent stays')
    stub.state.conversationShut = null
    refuse(503, '/api/memory')
    refuse(503, '/api/unsaved-sessions')
    await again()
    await waitText(tab, banner, DOWN)
    await sleep(200)
    assert.deepEqual(quiet(), [], 'nothing heard, and the refusals of the memory were logged')
    assert.deepEqual((await said()).slice(0, shown.length), shown, 'the conversation is shown while the memory is down')
    await bandRow(tab, '[data-testid=banner]')
    await looks(tab, 'band', '[data-testid=banner]')
    await screen('13-banner-memory', 'the banner of a memory that is down')

    // 10. A conversation that lacks something that was recorded: the banner
    // says so, over all that it has, names what the user does where only the
    // user can mend it, and goes once it lacks nothing.
    stub.state.memoryDown = false
    stub.state.conversationBehind = 'no_access'
    await again()
    await waitText(tab, banner, 'Some of the conversation is saved but not shown, because its file cannot be accessed. Check the permissions of the file and its folder.')
    await bandRow(tab, '[data-testid=banner]')
    await looks(tab, 'band', '[data-testid=banner]')
    await screen('14-banner-not-added', 'the banner of a conversation whose file cannot be accessed')
    stub.state.conversationBehind = 'pending'
    await again()
    await waitText(tab, banner, 'Some of the conversation is not shown yet. It is saved and will appear here.')
    await sleep(200)
    assert.deepEqual((await said()).slice(0, shown.length), shown, 'what it has is shown')
    await bandRow(tab, '[data-testid=banner]')
    await looks(tab, 'band', '[data-testid=banner]')
    await screen('15-banner-behind', 'the banner of a conversation that lacks something')
    stub.state.conversationBehind = null
    await again()
    await tab.waitForFunction(() => !document.querySelector('[data-testid=top] [data-testid=banner]'))
    return `${name}: the first start, the first message and its suggestions, the top, Update now, the lines of the memory; lowest contrast ${lowest.contrast.toFixed(2)} (${lowest.where})`
  } finally {
    await close()
    await stub.stop()
  }
}

// 4, at 320 points: a name of thirty characters, a model's of twenty and
// the half-full line, the name cut with an ellipsis, the line's first half
// alone and whole, nothing past the side, and the conversation reaching up
// beneath the top with no message under it.
async function narrow(theme) {
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: true, agent: LONG_AGENT, user: 'Ines' }
  stub.state.models.chosen = { conversation: LONG_MODEL }
  stub.state.memory = { latest: 'done', updated_at: seconds(Date.now() - 6 * HOUR), day_start_hour: 4, next_update_at: inThreeHours() }
  stub.state.session = 'open'
  stub.state.messages = [
    { id: 'u1', sender: 'user', text: 'Plan Saturday for me: the Uffizi, and Pisa if it fits.', time: new Date(Date.now() - 2 * 60000).toISOString() },
    { id: null, sender: 'agent', text: 'The Uffizi at 08:15, then the 13:28 train to Pisa, back by 19:00.', time: new Date(Date.now() - 60000).toISOString() },
  ]
  stub.state.context = { tokens: 61000, window: 100000 }
  await stub.start()
  const { page: tab, close } = await page(NARROW, theme, stub)
  try {
    await tab.waitForSelector('#update-now')
    await waitText(tab, '[data-testid=top] [data-testid=memory-last]', HALF)
    await sleep(200)
    await oneRow(tab)
    const found = await tab.evaluate(() => window.e2e.audit())
    assert.deepEqual(found.problems, [], `320 points, ${theme}`)
    assert.deepEqual(heard, [], `320 points, ${theme}: messages in the console`)
    const measured = await tab.evaluate(() => {
      const name = document.querySelector('[data-testid=who-name]')
      const model = document.querySelector('[data-testid=model-menu-trigger] bdi')
      const top = document.querySelector('[data-testid=top]').getBoundingClientRect()
      const conversation = document.querySelector('[data-testid=conversation-view]').getBoundingClientRect()
      const first = document.querySelector('[data-testid=conversation-view] :is([data-testid=user-message], [data-testid=agent-message])').getBoundingClientRect()
      return {
        cut: name.scrollWidth > name.clientWidth && getComputedStyle(name).textOverflow === 'ellipsis',
        model: model.textContent.trim(),
        modelCut: model.scrollWidth > model.clientWidth && getComputedStyle(model).textOverflow === 'ellipsis',
        rowLine: new Set([...document.querySelectorAll('[data-testid=composer-row] button')].map((control) => Math.round(control.getBoundingClientRect().bottom))).size,
        topTop: Math.round(top.top),
        topBottom: Math.round(top.bottom),
        conversationTop: Math.round(conversation.top),
        firstTop: Math.round(first.top),
        topHeight: Math.round(top.height),
      }
    })
    assert.equal(measured.cut, true, 'a long name is cut with an ellipsis')
    assert.equal(measured.model, LONG_MODEL)
    assert.deepEqual([measured.modelCut, measured.rowLine], [true, 1], 'a model of twenty characters is cut with an ellipsis, in one line with the controls beside it')
    assert.ok(measured.conversationTop <= measured.topTop + 1, `the conversation begins at ${measured.conversationTop}, below the top's upper edge at ${measured.topTop}, where it reaches up beneath the top`)
    assert.ok(measured.firstTop >= measured.topBottom, 'the top covers no message')
    assert.equal(measured.topHeight, 61, 'the top is as tall here as at every width')
    const said = await top(tab)
    assert.deepEqual([said.last, said.next], ['Update due', null], 'the line\'s first half alone, without the memory\'s name, for which it has no room')
    assert.deepEqual([said.heard, said.described], [`Agent profile: ${LONG_AGENT}`, `${HALF} · last updated 6 hours ago`], 'a screen reader hears both halves still, the memory named')
    await tab.screenshot({ path: path.join(SHOTS, `top-10-narrow-${theme}.png`) })
    return `320 points, ${theme}: a name of thirty characters and a model of twenty cut, the half-full line's first half alone, the top ${measured.topHeight} points high and covering no message; lowest contrast ${found.lowest.toFixed(2)}`
  } finally {
    await close()
    await stub.stop()
  }
}

// Every time the memory's line can give, in its short form: behind, as how
// long ago the last update was, with how many milliseconds that is; ahead,
// as when the next is due; and as an hour of the day, where the server
// gives that alone.
function times() {
  const counts = [['m', MINUTE, 59], ['h', HOUR, 23], ['d', DAY, 6], ['w', 7 * DAY, 4], ['mo', 30 * DAY, 12], ['y', 365 * DAY, 99]]
    .flatMap(([unit, length, most]) => Array.from({ length: most }, (_, at) => ({ said: `${at + 1}${unit}`, apart: (at + 1.5) * length })))
    // The twelfth month ends with the year.
    .map((each) => (each.said === '12mo' ? { ...each, apart: 362 * DAY } : each))
  return {
    ago: [{ said: 'just now', apart: 0 }, ...counts.map((each) => ({ ...each, said: `${each.said} ago` }))],
    // The next start of a day is never more than a day away.
    ahead: counts.filter((each) => each.apart < DAY).map((each) => ({ ...each, said: `in ${each.said}` })),
    hours: Array.from({ length: 24 }, (_, hour) => ({ said: `at ${String(hour).padStart(2, '0')}:00`, hour })),
  }
}

// Each state's line at the widest that the times can make it, at the widths
// of three phones and at 320 points, with Update now beside it and without:
// what of it is drawn stands whole in one line, never cut, inside the
// agent's glass, which stands clear of the controls'; the second half leaves
// whole where it has no room, and at 320 points, with Update now, the
// memory's name after it; the glass closes round what is left; and both are
// drawn where the table here says so, which is asked in San Francisco alone:
// in another typeface each may leave at another width. The widest time of
// each kind is found in the page, in the face its line is drawn in, so that
// it is the widest here whatever the face. It prints the table, with how much
// wider each line could be before its place would be too narrow for it.
async function widestLine() {
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
  stub.state.session = 'open'
  const hers = { id: 'u1', sender: 'user', text: 'Good morning.', time: new Date().toISOString() }
  stub.state.messages = [hers]
  stub.state.memory = { latest: 'done', updated_at: seconds(Date.now() - 6 * HOUR), day_start_hour: 4, next_update_at: inThreeHours() }
  await stub.start()
  const { page: tab, close } = await page(PHONE, 'light', stub)
  try {
    await tab.waitForSelector('#update-now')
    const widest = await tab.evaluate(({ ago, ahead, hours }) => {
      const line = document.querySelector('[data-testid=memory-line]')
      const widthOf = (said) => {
        const probe = line.cloneNode()
        probe.style.cssText = 'position: absolute; width: max-content'
        probe.textContent = said
        line.after(probe)
        const { width } = probe.getBoundingClientRect()
        probe.remove()
        return width
      }
      const most = (each) => each.reduce((wide, one) => (widthOf(one.said) > widthOf(wide.said) ? one : wide))
      return { ago: most(ago), ahead: most(ahead), hour: most(hours) }
    }, times())
    // Each state: its memory, the context's tokens of a hundred thousand,
    // its two halves as they are drawn, and where both are, by the width and
    // whether Update now is beside them.
    const { ago, ahead, hour } = widest
    const counted = { day_start_hour: 4, ahead: ahead.apart }
    const states = [
      ['updated', { latest: 'done', ago: ago.apart, ...counted }, 10000, [`Updated ${ago.said}`, `next ${ahead.said}`], { shown: [402], hidden: [375, 390, 402] }],
      ['updated in hours', { latest: 'done', ago: 23.5 * HOUR, day_start_hour: 4, ahead: 23.5 * HOUR }, 10000, ['Updated 23h ago', 'next in 23h'], { shown: [390, 402], hidden: [375, 390, 402] }],
      ['never updated', { latest: null, ago: null, ...counted }, 10000, ['Not updated yet', `first ${ahead.said}`], { shown: [402], hidden: [375, 390, 402] }],
      ['no next time', { latest: 'done', ago: ago.apart, day_start_hour: hour.hour, ahead: null }, 10000, [`Updated ${ago.said}`, `next ${hour.said}`], { shown: [], hidden: [375, 390, 402] }],
      ['no next time, in hours', { latest: 'done', ago: 23.5 * HOUR, day_start_hour: hour.hour, ahead: null }, 10000, ['Updated 23h ago', `next ${hour.said}`], { shown: [402], hidden: [375, 390, 402] }],
      ['failed', { latest: 'failed', ago: ago.apart, ...counted }, 10000, ['Memory update failed', `next ${ahead.said}`], { shown: [], hidden: [375, 390, 402] }],
      ['updating', { latest: 'pending', ago: ago.apart, ...counted }, 10000, ['Updating memory…', null], { shown: [], hidden: [] }],
      ['from half the context', { latest: 'done', ago: ago.apart, ...counted }, 60000, [HALF, `last ${ago.said}`], { shown: [], hidden: [375, 390, 402] }],
    ]
    const isKnown = await inSanFrancisco(tab, '[data-testid=memory-last]', 'each state\'s line at its widest: at which widths both its halves have room')
    const table = []
    for (const [state, memory, tokens, words, both] of states) {
      const said = words.filter(Boolean).join(' · ')
      for (const shown of ['shown', 'hidden']) {
        stub.state.messages = [shown === 'shown' ? hers : { ...hers, id: 'first_words', sender: 'agent' }]
        // The clock is read for each state, as near its reading as can be: a
        // time in minutes stands half a minute from the next.
        const now = Date.now()
        const at = (apart) => (apart === null ? null : seconds(now + apart))
        stub.state.memory = { latest: memory.latest, updated_at: at(memory.ago === null ? null : -memory.ago), day_start_hour: memory.day_start_hour, next_update_at: at(memory.ahead) }
        stub.state.context = { tokens, window: 100000 }
        await tab.reload({ waitUntil: 'networkidle0' })
        await tab.waitForSelector('[data-testid=memory-line]')
        assert.equal((await tab.$('#update-now')) !== null, shown === 'shown' && state !== 'updating', `${state}: Update now, ${shown}`)
        for (const width of [320, 375, 390, 402]) {
          await tab.setViewport({ ...PHONE, width })
          await sleep(100)
          const where = `${state}, “${said}”, at ${width} points with Update now ${shown}`
          const drawn = await tab.evaluate(lineDrawn)
          const seen = await top(tab)
          const first = width === 320 && shown === 'shown' ? words[0].replace('Memory update', 'Update') : words[0]
          const hasBoth = isKnown ? both[shown].includes(width) : seen.next !== null
          assert.deepEqual([seen.last, seen.next], [first, hasBoth ? words[1] : null], `${where}: the halves drawn`)
          assert.ok(drawn.whole && drawn.clear >= 4 && drawn.after >= 7.5, `${where}: on one line, inside the glass, clear of the controls': ${JSON.stringify(drawn)}`)
          // The glass closes round its words, but where months and an hour of
          // the day stand together, the one line wider than the theme allows.
          assert.ok(drawn.after <= 12.5 || (state === 'no next time' && shown === 'shown' && width === 402), `${where}: the glass closed round its words: ${JSON.stringify(drawn)}`)
          await oneRow(tab)
          table.push(`${where}: ${words[1] === null ? 'its one half' : seen.next ? 'both halves' : 'the first half alone'}, ${drawn.spare} to spare, ${drawn.after} from its words to the glass's end`)
          if (state === 'updated' && shown === 'shown' && width === 402) await tab.screenshot({ path: path.join(SHOTS, 'top-13-widest-line-phone-light.png') })
        }
      }
    }
    for (const line of table) console.log(`  ${line}`)
    assert.deepEqual(heard, [])
    return 'each state\'s line at its widest at 320, 375, 390 and 402 points, with Update now and without: each half that is drawn whole, and the glass closed round what is drawn'
  } finally {
    await close()
    await stub.stop()
  }
}

// Where the memory's line has no room for its second half, that half leaves
// whole, the first stands alone and whole, and the agent's glass closes
// round it; and where it has room, both stand. With Update now beside it,
// that is from 388 points on, and without it from 332.
async function oneHalf() {
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
  stub.state.session = 'open'
  stub.state.memory = { latest: 'done', updated_at: seconds(Date.now() - 6.5 * HOUR), day_start_hour: 4, next_update_at: inThreeHours() }
  const hers = { id: 'u1', sender: 'user', text: 'Good morning.', time: new Date().toISOString() }
  await stub.start()
  const { page: tab, close } = await page(PHONE, 'light', stub)
  try {
    for (const [messages, from] of [[[hers], 388], [[{ ...hers, id: 'first_words', sender: 'agent' }], 332]]) {
      stub.state.messages = messages
      await tab.reload({ waitUntil: 'networkidle0' })
      await tab.waitForSelector('[data-testid=memory-line]')
      assert.equal((await tab.$('#update-now')) !== null, from === 388)
      for (const width of [320, from - 1, from, 402, 430]) {
        await tab.setViewport({ ...PHONE, width })
        await sleep(100)
        const said = await top(tab)
        assert.deepEqual([said.last, said.next], ['Updated 6h ago', width < from ? null : 'next in 3h'], `at ${width} points`)
        assert.equal(said.described, 'Memory updated 6 hours ago · next update in 3 hours', `at ${width} points, a screen reader hears both halves`)
        const drawn = await tab.evaluate(lineDrawn)
        assert.ok(drawn.whole && drawn.clear >= 4 && Math.abs(drawn.after - 12) <= 0.5, `at ${width} points, the line whole and the glass closed round it: ${JSON.stringify(drawn)}`)
        await oneRow(tab)
      }
    }
    assert.deepEqual(heard, [])
    return 'the memory\'s line at the widths of phones: both halves from 388 points with Update now and from 332 without, and under them the first alone, whole, its glass closed round it'
  } finally {
    await close()
    await stub.stop()
  }
}

// The first half that names the memory, in letters wider than the theme
// reckons with, as another device's font may have them: it keeps to its one
// line and is cut with an ellipsis, and no word of it falls below the line,
// where it would not be seen.
async function widerLetters() {
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
  stub.state.session = 'open'
  stub.state.memory = { latest: 'failed', updated_at: seconds(Date.now() - 30 * HOUR), day_start_hour: 4, next_update_at: inThreeHours() }
  stub.state.messages = [{ id: 'u1', sender: 'user', text: 'Good morning.', time: new Date().toISOString() }]
  await stub.start()
  const { page: tab, close } = await page(PHONE, 'light', stub)
  try {
    await tab.waitForSelector('#update-now')
    const drawn = () => tab.evaluate(() => {
      const half = document.querySelector('[data-testid=memory-last]')
      const form = [...half.children].find((each) => !window.e2e.unseen(each))
      const words = document.createRange()
      words.selectNodeContents(form)
      return { words: form.textContent, lines: new Set([...words.getClientRects()].map((box) => Math.round(box.top))).size, cut: getComputedStyle(half).textOverflow === 'ellipsis' && half.scrollWidth > half.clientWidth }
    })
    assert.deepEqual(await drawn(), { words: 'Memory update failed', lines: 1, cut: false }, 'in the theme\'s letters, on one line, whole')
    await tab.$eval('[data-testid=memory-line]', (line) => (line.style.letterSpacing = '0.5em'))
    await sleep(100)
    assert.deepEqual(await drawn(), { words: 'Memory update failed', lines: 1, cut: true }, 'in wider letters, on one line, cut with an ellipsis')
    await oneRow(tab)
    await tab.screenshot({ path: path.join(SHOTS, 'top-14-wider-letters-phone-light.png') })
    assert.deepEqual(heard, [])
    return 'the memory\'s line in letters wider than the theme\'s: its first half on one line, cut with an ellipsis, no word of it lost'
  } finally {
    await close()
    await stub.stop()
  }
}

// The top's sides, at the widths of phones held upright: the agent's glass
// begins where his messages' tiles do, and the controls' ends where hers do;
// the band of a silent server reaches from the one edge to the other; and in
// Settings the way back begins at the one. At 320 points, where the memory's
// line needs the room, all of them stand 10 from each side.
async function sides() {
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
  stub.state.session = 'open'
  stub.state.memory = { latest: 'done', updated_at: seconds(Date.now() - 6.5 * HOUR), day_start_hour: 4, next_update_at: inThreeHours() }
  const said = 'As many words as it takes for a message to be as wide as a message can be, on a phone of any width.'
  stub.state.messages = ['user', 'agent'].map((sender, at) => ({ id: `m${at}`, sender, text: said, time: new Date().toISOString() }))
  await stub.start()
  const { page: tab, close } = await page(PHONE, 'light', stub)
  try {
    await tab.waitForSelector('#update-now')
    await silent(tab)
    // How far each of the parts given stands from the window's sides, the
    // first from the left and the last from the right.
    const apart = (...parts) => tab.evaluate((parts) => {
      const boxes = parts.map((where) => document.querySelector(where).getBoundingClientRect())
      return [boxes[0].left, innerWidth - boxes.at(-1).right].map((value) => Math.round(value * 10) / 10)
    }, parts)
    const widths = [320, 360, 375, 390, 393, 402, 430, 440]
    const meant = new Map()
    for (const width of widths) {
      await tab.setViewport({ ...PHONE, width })
      await sleep(100)
      const messages = await apart('[data-testid=agent-message] [data-testid=reply-tile]', '[data-testid=user-message] [data-testid=message-text]')
      meant.set(width, width === 320 ? [10, 10] : messages)
      const glasses = await apart('[data-slot=glass]:has(> #open-agent)', '[data-slot=glass]:has(> #open-settings)')
      const band = await apart('[data-testid=top] [data-testid=banner]')
      assert.deepEqual({ glasses, band }, { glasses: meant.get(width), band: meant.get(width) }, `at ${width} points, the outer edges of the glasses and of the band, against the messages', ${messages}`)
      await oneRow(tab)
    }
    await tab.click('#open-settings')
    await tab.waitForSelector('#back-to-conversation')
    for (const width of widths) {
      await tab.setViewport({ ...PHONE, width })
      await sleep(100)
      assert.equal((await apart('[data-slot=glass]:has(> #back-to-conversation)'))[0], meant.get(width)[0], `at ${width} points, the way back's outer edge, against the agent's glass`)
    }
    assert.deepEqual(heard, [])
    return 'the top\'s sides at the widths of phones: the outer edges of the glasses, of a band and of the way back in line with his messages\' and hers'
  } finally {
    await close()
    await stub.stop()
  }
}

// The next read of the messages refused, as by a server that does not
// answer: the banner under the top's row, which stays until the next read.
async function silent(tab) {
  await tab.setRequestInterception(true)
  const silence = (request) => (new URL(request.url()).pathname === '/api/messages' ? request.abort() : request.continue())
  tab.on('request', silence)
  refuse('net::ERR_FAILED', '/api/messages')
  await tab.evaluate(() => window.dispatchEvent(new Event('online')))
  await waitText(tab, '[data-testid=top] [data-testid=banner]', 'The server is not responding.')
  await sleep(200)
  tab.off('request', silence)
  await tab.setRequestInterception(false)
}

// Runs in the page: how the memory's line is drawn: whether what of it is
// seen, less a half that fell below it, stands whole on its one line; the room from the end of its words to
// the end of the agent's glass; the room from there to the controls' glass;
// and how much wider the words could be before the last of them would leave.
function lineDrawn() {
  const line = document.querySelector('[data-testid=memory-line]')
  const box = line.getBoundingClientRect()
  const halves = [...line.children].filter((half) => !window.e2e.unseen(half)).map((half) => half.getBoundingClientRect()).filter((half) => half.top < box.bottom)
  const agent = document.querySelector('#open-agent').closest('[data-slot=glass]').getBoundingClientRect()
  const controls = document.querySelector('#open-files').closest('[data-slot=glass]').getBoundingClientRect()
  const place = document.querySelector('#open-agent').closest('[data-slot=glass]').parentElement.getBoundingClientRect()
  const end = halves.at(-1).right
  const tenth = (value) => Math.round(value * 10) / 10
  return {
    whole: [...line.children].every((half) => half.scrollWidth <= half.clientWidth || window.e2e.unseen(half)) && halves.every((half) => Math.abs(half.top - box.top) < 0.5 && Math.abs(half.height - box.height) < 0.5 && half.right <= box.right + 0.01),
    after: tenth(agent.right - end),
    clear: tenth(controls.left - agent.right),
    spare: tenth(place.right - end - 8),
  }
}

// The memory being updated, with the system asking for reduced motion:
// the spinner before the words stands still.
async function stillSpinner() {
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
  stub.state.memory = { latest: 'pending', updated_at: null, day_start_hour: 4, next_update_at: inThreeHours() }
  stub.state.session = 'open'
  stub.state.messages = [{ id: 'u1', sender: 'user', text: 'Good morning.', time: new Date().toISOString() }]
  await stub.start()
  const context = await browser.createBrowserContext()
  const tab = await context.newPage()
  try {
    await tab.emulate({ viewport: PHONE, userAgent: await browser.userAgent() })
    await tab.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: 'light' }, { name: 'prefers-reduced-motion', value: 'reduce' }])
    await listen(tab)
    await measure(tab)
    await tab.goto(stub.url, { waitUntil: 'networkidle0' })
    await waitText(tab, '[data-testid=top] [data-testid=memory-last]', 'Updating memory…')
    await spinner(tab, false)
    assert.deepEqual(heard, [])
    await tab.screenshot({ path: path.join(SHOTS, 'top-12-updating-reduced-motion-phone-light.png') })
    return 'updating memory under reduced motion: the spinner before the words stands still'
  } finally {
    await tab.close().catch(() => undefined)
    await context.close().catch(() => undefined)
    await stub.stop()
  }
}

// The memory's line on a device that has loaded no earlier message: the
// open session's messages alone, and none before them, and yet the line
// says when the memory was last updated, from its own read.
async function noEarlierMessage() {
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
  stub.state.memory = { latest: 'done', updated_at: seconds(Date.now() - 6 * HOUR - 5 * 60000), day_start_hour: 4, next_update_at: inThreeHours() }
  stub.state.session = 'open'
  stub.state.messages = [{ id: 'u1', sender: 'user', text: 'Good morning.', time: new Date().toISOString() }]
  await stub.start()
  const { page: tab, close } = await page(PHONE, 'light', stub)
  try {
    await tab.waitForSelector('[data-testid=top] [data-testid=memory-last]')
    assert.equal(await tab.$('[data-testid=earlier]'), null, 'no earlier message is loaded')
    await waitText(tab, '[data-testid=top] [data-testid=memory-last]', 'Updated 6h ago')
    const said = await top(tab)
    assert.deepEqual([said.last, said.next, said.heard, said.described], ['Updated 6h ago', 'next in 3h', 'Agent profile: Rowan', 'Memory updated 6 hours ago · next update in 3 hours'])
    assert.deepEqual(heard, [])
    await tab.screenshot({ path: path.join(SHOTS, 'top-11-no-earlier-phone-light.png') })
    return 'the memory’s line on a device with no earlier message: Updated 6h ago, next in 3h, and to a screen reader Memory updated 6 hours ago, next update in 3 hours'
  } finally {
    await close()
    await stub.stop()
  }
}

// What the top says, as the eye has it, and the name a screen reader hears
// of the agent's button and its description, from Chrome's own
// accessibility tree.
async function top(tab) {
  const node = await tab.accessibility.snapshot({ root: await tab.$('#open-agent'), interestingOnly: false })
  const seen = await tab.evaluate(() => {
    const text = (where) => window.e2e.said(document.querySelector(where)).eye || null
    // A second half that has no room falls below the line, which cuts it off.
    const line = document.querySelector('[data-testid=memory-line]')
    const second = document.querySelector('[data-testid=memory-next]')
    const fell = Boolean(second) && second.getBoundingClientRect().top >= line.getBoundingClientRect().bottom
    return {
      name: text('[data-testid=who-name]'),
      model: document.querySelector('[data-testid=model-menu-trigger] bdi')?.textContent ?? null,
      last: text('[data-testid=memory-last]'),
      next: fell ? null : text('[data-testid=memory-next]'),
      update: document.querySelector('#update-now')?.textContent.trim() ?? null,
    }
  })
  const words = (said) => said?.replace(/\s+/g, ' ').trim() ?? null
  return { ...seen, heard: words(node?.name), described: words(node?.description) }
}

// The top's one row, at every size: the portrait, the name with the
// memory's line, Update now where it is drawn, the folder and the gear,
// every one of them there but Update now, centred on one line and each
// inside the window; the agent in one glass and the controls in another at
// the row's end, with the row's gap between the two at the least, whether
// Update now is drawn or not; and each control's target
// beside the next's, Update now's, the folder's and the gear's, with none
// between, as A draws their faces 8 apart.
async function oneRow(tab) {
  const { missing, rows, gaps } = await tab.evaluate(() => {
    const parts = ['[data-testid=top] [data-testid=agent-portrait]', '[data-testid=who-text]', '#update-now', '#open-files', '#open-settings']
    const missing = parts.filter((where) => !document.querySelector(where))
    if (missing.some((where) => where !== '#update-now')) return { missing }
    const rows = parts.flatMap((where) => {
      const element = document.querySelector(where)
      if (!element) return []
      const box = element.getBoundingClientRect()
      return [{ where, middle: Math.round(box.top + box.height / 2), left: Math.round(box.left), right: Math.round(box.right), width: innerWidth }]
    })
    const row = document.querySelector('[data-testid=conversation-top]')
    const gap = parseFloat(getComputedStyle(row).columnGap)
    const held = [...document.querySelectorAll('[data-testid=conversation-top] [data-slot=glass]')].map((glass) => [...glass.querySelectorAll('button')].map((button) => button.id).join())
    const [agent, last] = ['#open-agent', '#open-settings'].map((where) => document.querySelector(where).closest('[data-slot=glass]').getBoundingClientRect())
    const controls = ['#update-now', '#open-files', '#open-settings'].map((where) => document.querySelector(where)?.getBoundingClientRect()).filter(Boolean)
    const between = Math.max(0, ...controls.slice(1).map((box, at) => Math.abs(box.left - controls[at].right)))
    const tenth = (value) => Math.round(value * 10) / 10
    return { missing, rows, gaps: { gap, held: held.join(' | '), start: tenth(agent.left - row.getBoundingClientRect().left), before: tenth(last.left - agent.right), between: tenth(between), end: tenth(row.getBoundingClientRect().right - last.right) } }
  })
  assert.deepEqual(missing.filter((where) => where !== '#update-now'), [], 'the parts missing from the top')
  const middle = rows[0].middle
  assert.ok(
    rows.every((row) => Math.abs(row.middle - middle) <= 2 && row.left >= 0 && row.right <= row.width),
    `the top in one row: ${JSON.stringify(rows)}`,
  )
  assert.ok(/^open-agent \| (update-now,)?open-files,open-settings$/.test(gaps.held) && gaps.start === 0 && gaps.before >= gaps.gap && gaps.between === 0 && gaps.end === 0, `the row's two glasses and its gaps: ${JSON.stringify(gaps)}`)
}

// A band of the App's under the top's row, the refused update's or the
// silent server's: under the gear, after it in the order a screen reader
// reads: on a phone the row's own width, from the edge of the one glass to
// the edge of the other; on a wide screen centred in the row, at the
// column's width at most.
async function bandRow(tab, selector) {
  const found = await tab.evaluate((where) => {
    const element = document.querySelector(where)
    const band = element.getBoundingClientRect()
    const row = document.querySelector('[data-testid=conversation-top]').getBoundingClientRect()
    const gearElement = document.querySelector('#open-settings')
    const gear = gearElement.getBoundingClientRect()
    const after = Boolean(gearElement.compareDocumentPosition(element) & Node.DOCUMENT_POSITION_FOLLOWING)
    const wide = matchMedia('(min-width: 48rem)').matches
    const column = 46 * parseFloat(getComputedStyle(document.documentElement).fontSize)
    const width = wide ? Math.min(column, row.width) : row.width
    const left = wide ? row.left + (row.width - width) / 2 : row.left
    return { top: Math.round(band.top), gearBottom: Math.round(gear.bottom), left: Math.round(band.left), width: Math.round(band.width), meantLeft: Math.round(left), meantWidth: Math.round(width), after }
  }, selector)
  assert.ok(found.top >= found.gearBottom && Math.abs(found.left - found.meantLeft) <= 1 && Math.abs(found.width - found.meantWidth) <= 1 && found.after, `${selector} on a row of its own, after the gear: ${JSON.stringify(found)}`)
}

// A portrait in a round frame of size points, the photo and the niche
// clipped to it, with A's hairline drawn round over its edge, as the shared
// measures read it.
async function round(tab, where, size) {
  const found = await tab.$eval(where, (portrait) => {
    const box = portrait.getBoundingClientRect()
    const frame = getComputedStyle(portrait)
    return {
      width: Math.round(box.width),
      height: Math.round(box.height),
      frame: frame.borderRadius,
      clipped: frame.overflow === 'hidden',
      hairline: getComputedStyle(portrait, '::after').borderRadius === '50%' && window.e2e.hairline(portrait),
    }
  })
  assert.deepEqual(found, { width: size, height: size, frame: '50%', clipped: true, hairline: true }, `${where} is round`)
}

// The box to type in: its text, where the caret is, and whether it has the
// focus.
function composer(tab) {
  return tab.$eval('#composer-text', (box) => ({ value: box.value, caret: [box.selectionStart, box.selectionEnd], focus: document.activeElement?.id }))
}

// The line where the memory was updated: its words, and the time under it.
function plaque(tab) {
  return tab.$eval('[data-testid=session-end]', (end) => ({ says: end.querySelector('[data-testid=session-says]')?.textContent.trim(), stamp: end.querySelector('[data-testid=stamp]')?.textContent.trim() ?? null }))
}

// The context's bar in Settings, opened for it and left again: its fill against
// its track, and whether that is the theme's amber.
async function amberBar(tab) {
  await tab.click('#open-settings')
  await openSections(tab, 'session')
  const measured = await tab.$eval('[data-testid=context-bar]', (bar) => {
    const lum = (colour) => {
      const [r, g, b] = colour.match(/[\d.]+/g).slice(0, 3).map((part) => Number(part) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4))
      return 0.2126 * r + 0.7152 * g + 0.0722 * b
    }
    const [track, fill] = [...bar.querySelectorAll('rect')].map((each) => getComputedStyle(each).fill)
    const [high, low] = [lum(fill), lum(track)].sort((one, other) => other - one)
    return { ratio: (high + 0.05) / (low + 0.05), themed: fill === window.e2e.colour('warning') }
  })
  await goBack(tab)
  await tab.waitForSelector('#update-now')
  return measured
}

// The amber of half the context: Update now's icon against the amber its face
// is filled with, and whether that is the theme's.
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
  const update = getComputedStyle(document.querySelector('#update-now'))
  const face = getComputedStyle(document.querySelector('#update-now'), '::before')
  const themed = face.backgroundColor === window.e2e.colour('warning-fill')
  return { update: ratio(parse(update.color), parse(face.backgroundColor)), themed, icon: update.color, face: face.backgroundColor }
}

// Update now from half the context while it is pressed: by the pointer, and
// by Space with the keyboard's focus on it: its face filled with the
// warning's amber and its mark in the ink of that fill, as at rest. Each
// press is let go of where it presses nothing.
async function pressed(tab) {
  const read = async () => {
    const { update, face, icon } = await tab.evaluate(amberMeasure)
    return { ratio: Math.round(update * 100) / 100, face, icon, ...(await tab.$eval('#update-now', (button) => ({ active: button.matches(':active'), wanted: [window.e2e.colour('warning-fill'), window.e2e.colour('warning-fill-foreground')] }))) }
  }
  const found = {}
  const box = await (await tab.$('#update-now')).boundingBox()
  await tab.mouse.move(box.x + box.width / 2, box.y + box.height / 2)
  await tab.mouse.down()
  await sleep(300)
  found.pointer = await read()
  await tab.mouse.move(1, 1)
  await tab.mouse.up()
  await tab.focus('#update-now')
  await tab.keyboard.down('Space')
  await sleep(300)
  found.keyboard = await read()
  await tab.evaluate(() => document.activeElement.blur())
  await tab.keyboard.up('Space')
  await sleep(300)
  for (const [by, { active, ratio, face, icon, wanted }] of Object.entries(found)) {
    assert.ok(active && face === wanted[0] && icon === wanted[1] && ratio >= 4.5, `Update now from half the context, pressed by the ${by}, keeps its amber and its mark on it: ${JSON.stringify(found[by])}`)
  }
  assert.equal(await tab.$('#update-question'), null, 'a press let go of elsewhere asks nothing')
}

// The looks of the top and the foot a user would notice gone, read from
// computed style against the theme's tokens, as `what` names them: the
// top with no ground or edge of its own, its ground the kit's scroll edge,
// the page's own in a gradient, and the foot with neither ground nor edge;
// each round button's face, at rest, held, or filled with amber past half, on
// its glass; a band's fill and role; the question's card; and the spinner,
// turning or still.
async function looks(tab, what, where = '') {
  // The pointer off every control, and past the kit's transitions, the
  // longest of which is the theme's base.
  if (!tab.viewport()?.hasTouch) await tab.mouse.move(1, 1)
  await sleep(300)
  const problems = await tab.evaluate(
    (what, where) => {
      const { colour, themed: value } = window.e2e
      const elevation = (name) => value('box-shadow', `--elevation-${name}`)
      // Whether a shadow draws anything: a part of it in a colour not wholly
      // clear.
      const drawnShadow = (shadow) =>
        shadow !== 'none' &&
        shadow.split(/,(?![^(]*\))/).some((one) => {
          const found = one.match(/rgba?\(([^)]*)\)/)
          const parts = found ? found[1].split(/[ ,/]+/).filter(Boolean).map(Number) : []
          return parts.length === 3 || parts[3] > 0
        })
      const problems = []
      const want = (label, found, meant) => {
        if (found !== meant) problems.push(`${label}: ${found}, where the theme gives ${meant}`)
      }
      // A round button's face, its ::before: 36 across, and drawn as `face`.
      const face = (selector, drawn) => {
        const button = document.querySelector(selector)
        const before = getComputedStyle(button, '::before')
        want(`${selector}'s face`, `${before.width} by ${before.height}`, '36px by 36px')
        want(`${selector}'s face's corner`, before.borderTopLeftRadius === '50%' || parseFloat(before.borderTopLeftRadius) >= 18 ? 'round' : before.borderTopLeftRadius, 'round')
        want(`${selector}'s face's fill`, before.backgroundColor, drawn.fill)
        want(`${selector}'s face's edge`, `${before.borderTopStyle} ${before.borderTopWidth} ${before.borderTopColor}`, `${drawn.style} 1px ${drawn.edge}`)
        want(`${selector}'s icon`, getComputedStyle(button).color, drawn.ink)
        const shadowed = drawn.shadow ? before.boxShadow.includes(drawn.shadow) : !drawnShadow(before.boxShadow)
        if (!shadowed) problems.push(`${selector}'s face's shadow: ${before.boxShadow}, where ${drawn.shadow ? `the control's elevation ${drawn.shadow}` : 'none'} is drawn`)
      }
      // The ink let through, as a held mark on a glass is drawn.
      const faint = () => {
        const probe = document.body.appendChild(document.createElement('i'))
        probe.style.color = 'color-mix(in oklab, var(--color-foreground) 70%, transparent)'
        const found = getComputedStyle(probe).color
        probe.remove()
        return found
      }
      // A button on a glass draws nothing at rest: the glass, read below,
      // is under it.
      const rest = { fill: 'rgba(0, 0, 0, 0)', edge: 'rgba(0, 0, 0, 0)', style: 'solid', ink: colour('foreground'), shadow: null }
      if (what === 'rest') {
        // How the ground fades, and the words over it, under-the-top.mjs
        // reads from pixels.
        const top = getComputedStyle(document.querySelector('[data-testid=top]'))
        want('the top\'s own ground', `${top.backgroundColor} ${top.backgroundImage}`, 'rgba(0, 0, 0, 0) none')
        want('the top\'s edges', [top.borderTopWidth, top.borderRightWidth, top.borderBottomWidth, top.borderLeftWidth].join(' '), '0px 0px 0px 0px')
        const edge = document.querySelector('[data-testid=top] > [data-slot=scroll-edge]')
        if (!edge) problems.push('the top has no ground of its own')
        else {
          const ground = getComputedStyle(edge).backgroundImage.replace('(in oklab, ', '(')
          want('the top\'s ground', ground.startsWith(`linear-gradient(${colour('background')} `) ? 'the page\'s, in a gradient' : ground, 'the page\'s, in a gradient')
        }
        const foot = getComputedStyle(document.querySelector('[data-testid=foot]'))
        want('the foot\'s ground', foot.backgroundColor, 'rgba(0, 0, 0, 0)')
        want('the foot\'s edges', [foot.borderTopWidth, foot.borderBottomWidth, foot.borderLeftWidth, foot.borderRightWidth].join(' '), '0px 0px 0px 0px')
        face('#update-now', rest)
        face('#open-settings', rest)
      }
      if (what === 'held') face('#update-now', { ...rest, ink: faint() })
      if (what === 'amber') face('#update-now', { ...rest, fill: colour('warning-fill'), ink: colour('warning-fill-foreground') })
      if (what === 'band') {
        const band = document.querySelector(where)
        const style = getComputedStyle(band)
        want(`${where}'s role`, band.getAttribute('role'), 'alert')
        want(`${where}'s fill`, style.backgroundColor, colour('destructive-subtle'))
        want(`${where}'s edge`, style.borderTopColor, 'rgba(0, 0, 0, 0)')
        want(`${where}'s corner`, style.borderTopLeftRadius, value('border-top-left-radius', '--radius-md'))
        want(`${where}'s icon`, getComputedStyle(band.querySelector('svg')).color, colour('destructive'))
        want(`${where}'s words`, getComputedStyle(band.querySelector('[data-slot=alert-description]')).color, colour('foreground'))
        // Its action, where it has one: Retry, A's plain outline pill.
        const action = band.querySelector('button')
        if (action) {
          const drawn = getComputedStyle(action)
          want(`${where}'s Retry`, `${action.dataset.variant} ${drawn.backgroundColor} ${drawn.borderTopStyle} ${drawn.borderTopWidth} ${drawn.borderTopColor} ${drawn.color}`, `outline ${colour('card')} solid 1px ${colour('input')} ${colour('foreground')}`)
        }
      }
      if (what === 'question') {
        const card = getComputedStyle(document.querySelector('#update-question'))
        want('the question\'s fill', card.backgroundColor, colour('popover'))
        want('the question\'s edge', `${card.borderTopStyle} ${card.borderTopWidth} ${card.borderTopColor}`, `solid 1px ${colour('border')}`)
        want('the question\'s corner', card.borderTopLeftRadius, value('border-top-left-radius', '--radius-composer'))
        if (!card.boxShadow.includes(elevation('sm'))) problems.push(`the question's elevation: ${card.boxShadow}, where the box's is ${elevation('sm')}`)
        const tile = getComputedStyle(document.querySelector('#update-question [data-testid=app-seal]'))
        want('the seal\'s tile', `${tile.width} ${tile.borderTopColor} ${tile.borderTopLeftRadius}`, `40px ${colour('app-edge')} ${value('border-top-left-radius', '--radius-md')}`)
        want('the seal', getComputedStyle(document.querySelector('#update-question [data-testid=app-seal] svg')).color, colour('app-mark'))
      }
      return problems
    },
    what,
    where,
  )
  if (['rest', 'held', 'amber'].includes(what)) problems.push(...(await tab.$$eval('[data-testid=conversation-top] [data-slot=glass]', glassLook)))
  assert.deepEqual(problems, [], `the look of ${what}${where ? ` (${where})` : ''}`)
}

// The spinner before "Updating memory…" at the top: turning, or still under
// reduced motion, read by its animation and by its turn read twice.
async function spinner(tab, turning) {
  const found = await tab.$eval('[data-testid=memory-last] [data-slot=spinner]', async (svg) => {
    const first = getComputedStyle(svg).transform
    await new Promise((resolve) => setTimeout(resolve, 150))
    // Where it stands, by its middle, which its turn does not move: in the
    // line of its words, 4 before them.
    const drawn = svg.getBoundingClientRect()
    const middle = { x: drawn.left + drawn.width / 2, y: drawn.top + drawn.height / 2 }
    const range = document.createRange()
    range.setStartAfter(svg)
    range.setEndAfter(svg.parentElement.lastChild)
    const words = range.getClientRects()[0]
    return {
      name: getComputedStyle(svg).animationName,
      first,
      second: getComputedStyle(svg).transform,
      hidden: svg.getAttribute('aria-hidden'),
      inLine: middle.y > words.top && middle.y < words.bottom,
      before: Math.round((words.left - middle.x - parseFloat(getComputedStyle(svg).width) / 2) * 10) / 10,
    }
  })
  const still = found.name === 'none' && found.first === found.second
  assert.ok(found.hidden === 'true' && found.inLine && found.before === 4 && (turning ? found.name === 'spin' && found.first !== found.second : still), `the spinner ${turning ? 'turning' : 'still'}, 4 before its words in their line: ${JSON.stringify(found)}`)
}

function sleep(milliseconds) {
  return new Promise((resolve) => setTimeout(resolve, milliseconds))
}

async function send(tab, text) {
  await tab.click('#composer-text')
  await tab.$eval('#composer-text', (box) => {
    box.value = ''
    box.dispatchEvent(new Event('input'))
  })
  await tab.type('#composer-text', text)
  await pressSend(tab)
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
