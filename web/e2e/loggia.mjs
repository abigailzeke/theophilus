// The end-to-end test of Loggia, the App's look: the built App,
// served by the stub, driven in headless Chrome at a phone's size, 390 by
// 844 points at a scale of 2, in light and in dark. It walks a new user
// through every screen the look changes: the first start, the agent's
// first words as they are written and once written, a conversation that
// crosses midnight, a permission request, the same request in a run under
// the setting that allows every shell command, Settings, Update now's
// question and the log. At each it measures the contrast of every
// piece of text against what is behind it, the placeholder and every
// control that cannot be pressed among them, and the size of every
// control, and fails below 4.5 to 1 or 44 by 44 points; it fails if the
// page is wider than its window, and on any message in the browser's
// console. On the way it checks what is new: the arc's value, a tap that
// shows a message's time and "What happened", the confirmation, and the
// day's labels. It writes a picture of each screen, named by the screen
// and the theme, and an overview sheet for each theme, to LOGGIA_SHOTS, or
// to e2e/shots.
//
// Chrome is the one on this machine (CHROME_PATH), started headless with a
// profile of its own in a temporary folder; it opens no window.

import assert from 'node:assert/strict'
import { mkdir, mkdtemp, readFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import puppeteer from 'puppeteer-core'
import { listen } from './drive.mjs'
import { createStub } from './stub.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const APP = path.resolve(HERE, '../../src/theophilus/app_files')
const SHOTS = path.resolve(process.env.LOGGIA_SHOTS ?? path.join(HERE, 'shots'))
const CHROME = process.env.CHROME_PATH ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const fixtures = JSON.parse(await readFile(path.join(HERE, 'fixtures.json'), 'utf8'))

const PHONE = { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
const THEMES = ['light', 'dark']

// A sample use case, the trip to Florence, with its user and agent, Ines
// and Rowan.
const FIRST = 'Hello Ines, I’m Rowan. I remember what you tell me, since every message is kept. How would you like me to be?'
const FARE = 'curl -s "https://fares.example.com/v1/fares?from=Firenze+SMN&to=Siena&date=2027-05-15"'
const MINUTE = 60 * 1000

const browserProfile = await mkdtemp(path.join(tmpdir(), 'theophilus-loggia-e2e-'))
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
const measured = {}
try {
  for (const theme of THEMES) {
    measured[theme] = await run(theme)
    console.log(`passed: Loggia, ${theme}; lowest contrast ${measured[theme].contrast.toFixed(2)} (${measured[theme].contrastWhere}); smallest control ${measured[theme].control}; the agent's tile's edge on the request's plaque ${measured[theme].agentEdge.toFixed(2)}`)
  }
  await longName()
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
  const lowest = { contrast: 99, contrastWhere: '', control: '', controlArea: Infinity, agentEdge: 0 }
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: false, agent: 'Rowan', user: null }
  stub.state.grants = [
    { id: '1d2c3b4a5f6e7d8c9b0a1f2e3d4c5b6a', tool: 'WebFetch', host: 'fares.example.com' },
    { id: '2e3d4c5b6a7f8e9d0c1b2a3f4e5d6c7b', tool: 'Read', path: '/Users/sample/Workspace/booking.pdf' },
    { id: '3f4e5d6c7b8a9f0e1d2c3b4a5f6e7d8c', tool: 'Bash', family: 'git' },
  ]
  await stub.start()
  let release
  const gate = new Promise((resolve) => (release = resolve))
  stub.firstWords(async (words) => {
    words.piece('Hello Ines, I’m Rowan. ')
    await gate
    words.piece('I remember what you tell me, since every message is kept. How would you like me to be?')
    words.reply(FIRST, 2000, 200000)
  })

  const context = await browser.createBrowserContext()
  const page = await context.newPage()
  await page.emulate({ viewport: PHONE, userAgent: await browser.userAgent() })
  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
  await page.emulateTimezone('UTC')
  await listen(page, problems, { label: `${theme}` })

  // Measures the screen as it stands, and keeps a picture of it, or with
  // no name, keeps none.
  async function screen(name, step) {
    if (name) await sleep(250)
    const found = await page.evaluate(audit)
    assert.deepEqual(found.problems, [], `${theme}, ${step}`)
    assert.deepEqual(problems, [], `${theme}, ${step}: messages in the console`)
    if (found.lowest < lowest.contrast) {
      lowest.contrast = found.lowest
      lowest.contrastWhere = `${step}: ${found.lowestWhere}`
    }
    if (found.smallest && found.smallest.area < lowest.controlArea) {
      lowest.controlArea = found.smallest.area
      lowest.control = `${found.smallest.size} (${step}: ${found.smallest.what})`
    }
    if (name) await page.screenshot({ path: path.join(SHOTS, `loggia-${name}-${theme}.png`) })
  }

  try {
    await page.goto(stub.url, { waitUntil: 'networkidle0' })

    // The first start: the frame holds the initial of the agent's name,
    // and follows the name as it is typed; with the field empty, as it
    // starts, it holds none.
    await page.waitForSelector('#name-user')
    assert.equal(await page.$eval('[data-testid=names-form] [data-testid=portrait-initial]', (initial) => initial.textContent), '')
    await screen('01-first-start', 'the first start')
    await page.$eval('#name-agent', (input) => {
      input.value = ''
    })
    await page.type('#name-agent', 'lark')
    assert.equal(await page.$eval('[data-testid=names-form] [data-testid=portrait-initial]', (initial) => initial.textContent), 'L', 'the initial follows the name, as a capital')
    await page.$eval('#name-agent', (input) => {
      input.value = ''
    })
    await page.type('#name-agent', 'Rowan')
    await page.type('#name-user', 'Ines')

    // The first words, as they are written.
    await page.click('[data-testid=names-form] button[type=submit]')
    await page.waitForSelector('#composer-text')
    await waitText(page, '[data-testid=agent-message] [data-testid=message-text]', 'Hello Ines, I’m Rowan.')
    assert.ok(await page.$('[data-testid=replying]'), 'the first words are shown as being written')
    assert.equal(await page.$eval('#composer-text', (box) => box.placeholder), 'Message Rowan')
    assert.equal(await page.$eval('#open-settings', (button) => button.getAttribute('aria-label')), 'Settings')
    assert.equal(await page.$eval('[data-testid=top] [data-testid=who-name]', (name) => name.textContent.trim()), 'Rowan')
    // The top holds the portrait and the name alone.
    assert.deepEqual(await page.$$eval('[data-testid=top] button', (buttons) => buttons.map((button) => button.id)), ['open-settings'])
    // Before any reply the context's ring, in the box to type in, has no
    // numbers: nothing of it filled, and no measure that could say a
    // percentage, only the sentence.
    assert.equal(await page.$('[data-testid=context-ring] circle[stroke-dasharray]'), null, 'nothing of the ring is filled without numbers')
    assert.equal(await page.$('[data-testid=context-ring] [role=meter]'), null)
    assert.equal(await page.$eval('[data-testid=context-ring] [data-testid=meter-ring-says]', (says) => says.textContent), 'No data yet')
    await screen('02-first-words-writing', 'the first words being written')
    release()
    await waitText(page, '[data-testid=agent-message] [data-testid=message-text]', 'How would you like me to be?')
    await page.waitForFunction(() => !document.querySelector('[data-testid=replying]'))
    // The ring's value: 2,000 of 200,000 tokens is 1%. The context's ring
    // in the box to type in carries what the arc carried.
    await page.waitForFunction(() => document.querySelector('[data-testid=context-ring] [role=meter]')?.getAttribute('aria-valuenow') === '1')
    assert.equal(await page.$eval('[data-testid=context-ring] [role=meter]', (meter) => meter.getAttribute('aria-valuetext')), '1%')
    assert.equal(await page.$eval('[data-testid=context-ring] circle[stroke-dasharray]', (fill) => fill.getAttribute('stroke-dasharray')), '1 100')
    await waitText(page, '[data-testid=day]', 'Today')
    await screen('03-first-words', 'the first words written')

    // A conversation that crosses midnight: yesterday's first words and
    // two messages, then two of today's, kept by the server; then a
    // message sent now, which asks for a permission.
    const midnight = new Date()
    midnight.setUTCHours(0, 0, 0, 0)
    const at = (minutes) => new Date(midnight.getTime() + minutes * MINUTE).toISOString()
    stub.state.messages = [
      { id: 'first_words', sender: 'agent', text: FIRST, time: at(-14) },
      { id: 'a1', sender: 'user', text: 'Calm and brief, please. I’m in Florence from the 14th of May, for five days. Can you plan my mornings?', time: at(-13) },
      {
        id: null,
        sender: 'agent',
        text: 'Gladly. You like places with history, so oldest first:\n\n1. **Friday**, the Baptistery, at 8:15\n2. **Saturday**, the Duomo, before the queues\n3. **Sunday**, the Uffizi, booked for 8:30',
        time: at(-12.6),
      },
      { id: 'a2', sender: 'user', text: 'Is the Uffizi open early on a Sunday?', time: at(3) },
      { id: null, sender: 'agent', text: 'Yes, from 8:15. Yours is booked for 8:30.', time: at(3.2) },
    ]
    stub.state.context = { tokens: 34000, window: 200000 }
    await page.reload({ waitUntil: 'networkidle0' })
    await waitText(page, '[data-testid=agent-message] [data-testid=message-text]', 'Yours is booked for 8:30.')
    // The user's own tile: bottle green with white words in the light; in
    // the dark, the system's and the one chosen in Settings alike, a deep
    // bottle green with light words, while the green of Send and every
    // other control stays pale.
    const tile = () =>
      page.evaluate(() => {
        const bubble = [...document.querySelectorAll('[data-testid=user-message] [data-testid=message-text]')].find((each) => !each.closest('[data-testid=earlier]'))
        const style = getComputedStyle(bubble)
        return { tile: style.backgroundColor, words: style.color, green: getComputedStyle(document.documentElement).getPropertyValue('--green').trim() }
      })
    const DEEP = { tile: 'rgb(29, 61, 48)', words: 'rgb(233, 242, 237)', green: '#a6cdb8' }
    if (theme === 'light') {
      assert.deepEqual(await tile(), { tile: 'rgb(29, 61, 48)', words: 'rgb(255, 255, 255)', green: '#1d3d30' }, 'the user’s tile in the light')
      await page.evaluate(() => document.documentElement.setAttribute('data-theme', 'dark'))
      assert.deepEqual(await tile(), DEEP, 'the user’s tile in the dark chosen in Settings')
      await page.evaluate(() => document.documentElement.removeAttribute('data-theme'))
    } else {
      assert.deepEqual(await tile(), DEEP, 'the user’s tile in the system’s dark')
    }
    const days = await page.$$eval('[data-testid=day]', (labels) => labels.map((label) => label.textContent.replace(/\s+/g, ' ').trim()))
    assert.deepEqual(days, ['Yesterday 23:46', 'Today 00:03'], 'a day’s label where the day changes, with its first message’s time')
    const stamps = await page.$$eval('[data-testid=stamp]', (each) => each.map((stamp) => stamp.textContent.trim()))
    assert.deepEqual(stamps, ['23:46', '23:47', '23:47', '00:03', '00:03'], 'a time under every message, those of the same minute too')
    await page.waitForFunction(() => document.querySelector('[data-testid=context-ring] [role=meter]')?.getAttribute('aria-valuenow') === '17')

    stub.script(async (turn) => {
      turn.record()
      turn.piece('I’ll look it up now. ')
      const request = turn.permission({
        tool: 'Bash',
        input: { command: FARE, description: 'Look up today’s train fare from Florence to Siena' },
        grants: [{ tool: 'Bash', family: 'curl' }],
        seconds_left: 570,
      })
      await turn.answered(request.id)
      turn.reply('Today the 9:10 from Santa Maria Novella is €9.90, and it reaches Siena in an hour and a half. I’ll look again each morning and tell you when it changes.', 36000, 200000)
    })
    await send(page, 'Could you check the train fare to Siena each morning until I’ve booked?')
    await page.waitForSelector('[data-testid=permission-request]')
    // The request fades in as it rises, over 200 ms, and is
    // measured once it has.
    await page.waitForFunction(() => document.querySelector('dialog[data-testid=request-dialog]')?.getAnimations().length === 0, { polling: 20 })
    // Its answers, inert for a moment, and looking it, as readable as any.
    assert.deepEqual(await page.$$eval('[data-testid=permission-request] button', (buttons) => buttons.map((button) => button.disabled)), [true, true, true])
    await screen(null, 'a permission request, its answers inert')
    await page.waitForFunction(() => !document.querySelector('[data-testid=answer-deny]').disabled, { polling: 50 })
    assert.deepEqual(await page.$$eval('[data-testid=request-answers] button', (buttons) => buttons.map((button) => button.textContent.trim())), ['Deny', 'Allow'])
    assert.equal(await page.$eval('[data-testid=permission-request] [data-testid=agent-words]', (words) => words.textContent), 'Agent’s description: Look up today’s train fare from Florence to Siena')
    const line = await page.$eval('[data-testid=permission-request] [data-testid=time-indicator]', (fill) => fill.getBoundingClientRect().width / fill.parentElement.getBoundingClientRect().width)
    assert.ok(line > 0.9 && line <= 1, `the line beside the time starts full: ${line}`)
    // The edge of the agent's tile against the request's plaque: at least
    // 3 to 1 in the dark, where the tile's own colour is about the plaque's.
    lowest.agentEdge = await page.evaluate(edgeOnPlaque)
    if (theme === 'dark') assert.ok(lowest.agentEdge >= 3, `the agent's tile has an edge of ${lowest.agentEdge.toFixed(2)} to 1 on the plaque`)
    await screen('04-request', 'a permission request')
    // Whose words they are is said to a screen reader, and kept from the eye.
    assert.equal(await page.$eval('[data-testid=agent-words-label]', (label) => window.e2e.unseen(label)), true, 'the label of the agent’s words is kept from the eye')
    await page.click('[data-testid=answer-allow]')
    await waitText(page, '[data-testid=note-line]', 'You allowed it once: running a shell command.')
    await waitText(page, '[data-testid=agent-message] [data-testid=message-text]', 'Today the 9:10 from Santa Maria Novella is €9.90')
    await page.waitForFunction(() => document.querySelector('[data-testid=context-ring] [role=meter]')?.getAttribute('aria-valuenow') === '18')

    // A tap on a message shows its time and "What happened".
    assert.equal(await page.$('[data-testid=message-menu]'), null)
    const last = await page.$$('[data-testid=agent-message] [data-testid=message-text]')
    await last[last.length - 1].click()
    await page.waitForSelector('[data-testid=agent-message] [data-testid=message-menu]')
    const menu = await page.$eval('[data-testid=agent-message] [data-testid=message-menu]', (row) => ({ time: row.querySelector('time')?.textContent, action: row.querySelector('button')?.textContent.trim() }))
    assert.match(menu.time ?? '', /^\d\d:\d\d$/)
    assert.equal(menu.action, 'View log')
    await screen('05-conversation', 'a conversation with a day’s label')

    // The same tap again hides them.
    await last[last.length - 1].click()
    await page.waitForFunction(() => !document.querySelector('[data-testid=message-menu]'))

    // The same request, in a run under the setting for every shell
    // command: Allow and Deny alone.
    stub.script(async (turn) => {
      turn.record()
      const request = turn.permission({
        tool: 'Bash',
        input: { command: FARE, description: 'Look up today’s train fare from Florence to Siena' },
        grants: [],
        run_under_setting: true,
        seconds_left: 570,
      })
      await turn.answered(request.id)
      turn.reply('I left the fare as it was.', 38000, 200000)
    })
    await send(page, 'Check it again, please.')
    await page.waitForSelector('[data-testid=request-under-setting]')
    await page.waitForFunction(() => !document.querySelector('[data-testid=answer-allow]').disabled, { polling: 50 })
    assert.equal(await page.$('[data-testid=answer-always]'), null)
    await screen('06-request-under-setting', 'a request under the setting')
    await page.click('[data-testid=answer-deny]')
    await waitText(page, '[data-testid=agent-message] [data-testid=message-text]', 'I left the fare as it was.')

    // Settings, from the portrait, with the focus on its title.
    await page.click('#open-settings')
    await page.waitForSelector('[data-testid=settings-panel] [data-testid=grant]')
    await page.waitForFunction(() => document.activeElement?.id === 'settings-title')
    assert.equal(await page.$eval('#back-to-conversation', (button) => [button.textContent.trim(), button.getAttribute('aria-label')].join(' | ')), 'Conversation | Back to the conversation')
    assert.equal(await page.$eval('[data-testid=profile-name]', (name) => name.textContent.trim()), 'Rowan')
    assert.deepEqual(await page.$$eval('[data-testid=settings-user] dt, [data-testid=settings-user] dd', (each) => each.map((part) => part.textContent.trim())), ['Your name', 'Ines'])
    assert.equal(await page.$eval('#settings-title', (title) => title.textContent), 'Settings')
    // Four sections, with Models and Permissions under their own
    // headings inside Agent and You, and Connections under Models.
    const headings = await page.$$eval('[data-testid=settings-section-title], [data-testid=settings-sub]', (each) => each.map((heading) => heading.textContent.trim()))
    assert.deepEqual(headings, ['Agent', 'Models', 'Connections', 'Session', 'You', 'Permissions', 'Log'])
    assert.deepEqual(await page.$$eval('[data-testid=every-shell-command] > span', (spans) => spans.map((span) => span.dataset.testid)), ['switch-label', 'switch-state', 'switch-track'], 'the switch reads label, state, switch')
    await waitText(page, '[data-testid=settings-panel] [data-testid=context-says]', '19%')
    await screen('07-settings', 'Settings')
    await page.$eval('[data-testid=settings-page]', (box) => {
      box.scrollTop = box.scrollHeight
    })
    await screen('07b-settings-end', 'the end of Settings')
    await page.$eval('[data-testid=settings-page]', (box) => {
      box.scrollTop = 0
    })

    // Settings holds no control that updates the memory: "Update now" is
    // at the top of the conversation.
    assert.equal(await page.$('#new-session, #update-now'), null, 'no New session in Settings, and no Update now')

    // The log, from Settings, and back to Settings.
    stub.keepEntries(logEntries())
    assert.equal(await page.$eval('#open-log', (button) => button.textContent.trim()), 'View log')
    await page.click('#open-log')
    await page.waitForSelector('[data-testid=log] [data-testid=log-entry-row]')
    assert.equal(await page.$eval('#back-to-conversation', (button) => button.textContent.trim()), 'Settings')
    await screen('09-log', 'the log')
    await page.click('#back-to-conversation')
    await page.waitForSelector('[data-testid=settings-panel]')
    assert.equal(await page.evaluate(() => document.activeElement?.id), 'open-log', 'back from the log, the focus is where it was')

    // Back from Settings, the focus is on the portrait.
    await page.click('#back-to-conversation')
    await page.waitForFunction(() => document.activeElement?.id === 'open-settings')

    // "Update now" asks first; Cancel leaves the conversation as it is.
    // Its answers are drawn at one size, Cancel first and with the focus,
    // and "Update now" as the primary one, since updating loses nothing.
    assert.equal(await page.$eval('#update-now', (button) => button.textContent.trim()), 'Update now')
    await page.click('#update-now')
    await page.waitForSelector('#update-question')
    assert.equal(await page.evaluate(() => document.activeElement?.id), 'update-cancel', 'the focus goes to Cancel')
    assert.deepEqual(await page.$$eval('#update-question button', (buttons) => buttons.map((button) => button.textContent.trim())), ['Cancel', 'Update now'])
    const [cancel, go] = await page.$$eval('#update-question button', (buttons) =>
      buttons.map((button) => {
        const box = button.getBoundingClientRect()
        return { width: Math.round(box.width), height: Math.round(box.height), primary: button.dataset.variant === 'default' }
      }),
    )
    assert.deepEqual([go.width, go.height], [cancel.width, cancel.height], 'the two answers are drawn at one size')
    assert.deepEqual([cancel.primary, go.primary], [false, true], 'Update now is the primary answer')
    await screen('08-update-question', 'the question Update now asks')
    await page.click('#update-cancel')
    await page.waitForFunction(() => !document.querySelector('#update-question'))
    assert.equal(await page.evaluate(() => document.activeElement?.id), 'update-now', 'Cancel puts the focus back on Update now')
    assert.equal(stub.log.filter((entry) => entry.path === '/api/new-session').length, 0, 'Cancel starts nothing')

    // "Update now" confirmed: while the session is wrapped up, the top says
    // so; once it is, the conversation is empty, with the box to type in
    // ready: focused with a keyboard, and on a touch device, as here, left
    // unfocused, so that no keyboard opens unasked, where New
    // session put the focus in the box on every device.
    stub.state.newSessionDelay = 1200
    await page.click('#update-now')
    await page.waitForSelector('#update-go')
    await page.click('#update-go')
    await waitText(page, '[data-testid=top] [data-testid=memory-last]', 'Updating memory…')
    assert.equal(stub.log.filter((entry) => entry.path === '/api/new-session').length, 1)
    await screen(null, 'the top, updating the memory')
    await waitText(page, '[data-testid=conversation-none]', 'No messages yet.')
    await page.waitForFunction(() => !document.querySelector('#update-now') && !document.querySelector('#update-question'))
    await page.waitForFunction(() => (matchMedia('(pointer: coarse)').matches ? document.activeElement?.id !== 'composer-text' : document.activeElement?.id === 'composer-text'))
    await new Promise((resolve) => setTimeout(resolve, 300))
    assert.equal(
      await page.evaluate(() => (matchMedia('(pointer: coarse)').matches ? document.activeElement?.id !== 'composer-text' : document.activeElement?.id === 'composer-text')),
      true,
      'the box is ready, and focused only where no keyboard opens unasked',
    )
    await screen('10-new-session', 'after an update')
    return lowest
  } finally {
    await page.close().catch(() => undefined)
    await context.close().catch(() => undefined)
    await stub.stop()
  }
}

// An agent's name of eighty characters, at 320 points: the box's
// placeholder stays on one line, the name cut with an ellipsis.
async function longName() {
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: true, agent: 'Rowan'.repeat(16), user: 'Ines' }
  await stub.start()
  const context = await browser.createBrowserContext()
  const page = await context.newPage()
  try {
    await page.emulate({ viewport: { ...PHONE, width: 320 }, userAgent: await browser.userAgent() })
    await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: 'light' }])
    await page.goto(stub.url, { waitUntil: 'networkidle0' })
    await page.waitForSelector('#composer-text')
    // Its words stay whole, and the empty box draws them on one line, cut
    // with an ellipsis; once something is typed, the box wraps again.
    const style = () =>
      page.$eval('#composer-text', (box) => {
        const own = getComputedStyle(box)
        const words = getComputedStyle(box, '::placeholder')
        return { placeholder: box.placeholder, box: [own.whiteSpace, own.textOverflow], words: [words.whiteSpace, words.textOverflow] }
      })
    const empty = await style()
    assert.deepEqual(empty, { placeholder: `Message ${'Rowan'.repeat(16)}`, box: ['nowrap', 'ellipsis'], words: ['nowrap', 'ellipsis'] })
    await page.type('#composer-text', 'A')
    assert.equal((await style()).box[0], 'pre-wrap', 'once something is typed, the box wraps')
    // Chrome draws the ellipsis while the box has no focus, and only cuts
    // the line while it has.
    await page.$eval('#composer-text', (box) => {
      box.value = ''
      box.dispatchEvent(new Event('input'))
      box.blur()
    })
    const seen = empty
    await page.screenshot({ path: path.join(SHOTS, 'loggia-11-long-name-light.png') })
    console.log(`passed: Loggia, a name of eighty characters: the placeholder whole, on one line (${seen.box.join(', ')})`)
  } finally {
    await page.close().catch(() => undefined)
    await context.close().catch(() => undefined)
    await stub.stop()
  }
}

// Every picture of a theme, side by side on one sheet.
async function overview(theme) {
  const names = [
    ['01-first-start', 'The first start'],
    ['02-first-words-writing', 'The first words, being written'],
    ['03-first-words', 'The first words'],
    ['05-conversation', 'A conversation, a message tapped'],
    ['04-request', 'A permission request'],
    ['06-request-under-setting', 'Under the setting'],
    ['07-settings', 'Settings'],
    ['07b-settings-end', 'Settings, its end'],
    ['08-update-question', 'Update now, asked'],
    ['09-log', 'The log'],
  ]
  const figures = []
  for (const [name, caption] of names) {
    const data = await readFile(path.join(SHOTS, `loggia-${name}-${theme}.png`))
    figures.push(`<figure><img src="data:image/png;base64,${data.toString('base64')}"><figcaption>${caption}</figcaption></figure>`)
  }
  const ground = theme === 'dark' ? '#0b0f10' : '#dfe4e3'
  const ink = theme === 'dark' ? '#e4ebe9' : '#1b2223'
  const html = `<!doctype html><meta charset="utf-8"><style>
    body { margin: 0; padding: 40px; background: ${ground}; color: ${ink}; font-family: Optima, sans-serif; }
    h1 { margin: 0 0 24px; font-weight: 500; font-size: 34px; }
    main { display: grid; grid-template-columns: repeat(5, 390px); gap: 32px 28px; }
    figure { margin: 0; } img { width: 390px; display: block; border-radius: 10px; box-shadow: 0 6px 24px rgba(0,0,0,.25); }
    figcaption { margin-top: 10px; font-size: 17px; }
  </style><h1>Loggia, in the App · ${theme}</h1><main>${figures.join('')}</main>`
  const page = await browser.newPage()
  try {
    await page.setViewport({ width: 40 * 2 + 5 * 390 + 4 * 28, height: 400, deviceScaleFactor: 1 })
    await page.setContent(html, { waitUntil: 'load' })
    await page.screenshot({ path: path.join(SHOTS, `loggia-overview-${theme}.png`), fullPage: true })
  } finally {
    await page.close()
  }
}

// A few entries of the log, of the turn just answered.
function logEntries() {
  const now = Date.now()
  return [
    { at: now - 9000, component: 'chat_turn', name: 'began', level: 'info' },
    { at: now - 8800, component: 'chat_turn', name: 'memory.record_message', level: 'info', fields: { sender: 'user', created: true } },
    { at: now - 8000, component: 'agent', name: 'tool_called', level: 'info', fields: { tool: 'Bash', call: 'toolu_1', command: FARE } },
    { at: now - 7900, component: 'guardrails', name: 'waiting', level: 'info', fields: { tool: 'Bash', command: FARE } },
    { at: now - 5000, component: 'guardrails', name: 'settled', level: 'info', fields: { by: 'user', answer: 'allow' } },
    { at: now - 4000, component: 'agent', name: 'tool_returned', level: 'warning', fields: { tool: 'Bash', call: 'toolu_1', result: 'error' } },
    { at: now - 2000, component: 'chat_turn', name: 'memory.record_message', level: 'info', fields: { sender: 'agent', created: true } },
    { at: now - 1000, component: 'chat_turn', name: 'ended', level: 'info' },
  ]
}

// The contrast of the agent's tile's edge in a request against the
// request's plaque, run in the page.
function edgeOnPlaque() {
  const parse = (colour) => colour.match(/[\d.]+/g).slice(0, 3).map(Number)
  const lum = ([r, g, b]) => {
    const f = (v) => {
      v /= 255
      return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4)
    }
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)
  }
  const edge = lum(parse(getComputedStyle(document.querySelector('[data-testid=permission-request] [data-testid=agent-words]')).borderTopColor))
  const plaque = lum(parse(getComputedStyle(document.querySelector('[data-testid=permission-request]')).backgroundColor))
  return (Math.max(edge, plaque) + 0.05) / (Math.min(edge, plaque) + 0.05)
}

// The measure of a screen, run in the page: its width; every piece of text
// against what is behind it, with the placeholder of an empty box; and
// every control's size, a box whose control is in a label measured by its
// label, and the control of a message, which is not drawn, left out.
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
  const { unseen } = window.e2e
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
    if (unseen(box) || box.value || !box.placeholder) continue
    const under = behind(box)
    const found = ratio(blend(parse(getComputedStyle(box, '::placeholder').color), under), under)
    if (found < lowest) {
      lowest = found
      lowestWhere = `the placeholder "${box.placeholder}"`
    }
    if (found < 4.5) problems.push(`contrast ${found.toFixed(2)}: the placeholder "${box.placeholder}"`)
  }
  const { problems: small, smallest } = window.e2e.controls()
  problems.push(...small)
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
  return { problems, lowest, lowestWhere, smallest }
}

function sleep(milliseconds) {
  return new Promise((resolve) => setTimeout(resolve, milliseconds))
}

async function send(page, text) {
  await page.click('#composer-text')
  await page.type('#composer-text', text)
  await page.click('[data-testid=composer-send]')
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
