// The end-to-end test of the App's words: the built App, served
// by the stub, driven in headless Chrome at a phone's size, 390 by 844
// points at a scale of 2, and at a laptop's, 1280 by 800, in light and in
// dark. It checks the gear named Settings; the context's ring in the box
// to type in, empty and at 1% and 60%, in view at all times and at 320
// points wide; the three dots in the agent's place, and what is said of them,
// moving and still when less motion is asked for, at the first start too;
// Settings under its title, below the top, in its four sections; the shell
// setting's warning and the line under it; a permission request; the
// Log's labels with its filters open; a message of the user's written with
// marks, drawn formatted in its one tile, in the open session and in an
// earlier one; where each link leads, drawn next to it whatever turns the
// words round it, in a message of the user's, a reply and a document; and
// the icons a phone asks for at the site's root. At each screen it measures the
// contrast of every piece of text against what is behind it, and fails
// below 4.5 to 1, the size of every control, and fails below 44 by 44
// points, and the page's width, and it fails on any message in the
// browser's console. It writes a picture of each screen, named by the
// screen, the size and the theme, to WORDS_SHOTS, or to e2e/shots.
//
// Chrome is the one on this machine (CHROME_PATH), started headless with a
// profile of its own in a temporary folder; it opens no window.

import assert from 'node:assert/strict'
import { mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import puppeteer from 'puppeteer-core'
import { FREE, QUIET, heard, listen, measure, openSections, quiet } from './drive.mjs'
import { TOO_LONG, TURNED, TYPED, codeLinesLook, herWidthLook, hostsLook, typedLook } from './messages-look.mjs'
import { fileObject } from './servers.mjs'
import { createStub } from './stub.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const APP = path.resolve(HERE, '../../src/theophilus/app_files')
const SHOTS = path.resolve(process.env.WORDS_SHOTS ?? path.join(HERE, 'shots'))
const CHROME = process.env.CHROME_PATH ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const fixtures = JSON.parse(await readFile(path.join(HERE, 'fixtures.json'), 'utf8'))

const PHONE = { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
const LAPTOP = { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false, hasTouch: false }
const VARIANTS = [
  { name: 'phone', viewport: PHONE, theme: 'light' },
  { name: 'phone', viewport: PHONE, theme: 'dark' },
  { name: 'laptop', viewport: LAPTOP, theme: 'light' },
  { name: 'laptop', viewport: LAPTOP, theme: 'dark' },
]

// The words, word for word.
const WARNING =
  'The agent runs shell commands without asking. A command can read, change or send any data your account can access, and content the agent reads, such as a web page, can instruct it to run one. Built-in checks still ask before a few destructive commands, but do not catch every case.'
const TAKES_EFFECT = 'Takes effect from the next reply.'
const MINUTE = 60 * 1000

const browserProfile = await mkdtemp(path.join(tmpdir(), 'theophilus-words-e2e-'))
const scratch = await mkdtemp(path.join(tmpdir(), 'theophilus-words-files-'))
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
let passed = 0
try {
  for (const variant of VARIANTS) {
    const lowest = await run(variant)
    passed += 1
    console.log(`passed: the words, ${variant.name} ${variant.theme}; lowest contrast ${lowest.contrast.toFixed(2)} (${lowest.contrastWhere}); smallest control ${lowest.control}`)
  }
  for (const variant of VARIANTS) {
    const lowest = await typed(variant)
    passed += 1
    console.log(`passed: a message of the user's written with marks, ${variant.name} ${variant.theme}; lowest contrast ${lowest.toFixed(2)}`)
  }
  for (const variant of VARIANTS.filter(({ theme }) => theme === 'light')) {
    await turned(variant)
    passed += 1
    console.log(`passed: where each link leads, among words that are turned, in a message of the user's, a reply and a document, ${variant.name}`)
  }
  await firstStart()
  passed += 1
  console.log('passed: the three dots at the first start, while the first words are on their way')
  await icons()
  passed += 1
  console.log('passed: the icons iOS Safari and a browser ask for at the root, served, opaque where iOS needs it')
  assert.deepEqual(quiet(), [], QUIET)
  passed += 1
  console.log(`passed: ${QUIET}`)
} catch (error) {
  failed = true
  console.error(error)
} finally {
  await browser.close()
  for (const folder of [browserProfile, scratch]) await rm(folder, { recursive: true, force: true })
}
console.log(`${passed} passed, ${failed ? 1 : 0} failed`)
process.exit(failed ? 1 : 0)

async function run({ name, viewport, theme }) {
  const lowest = { contrast: 99, contrastWhere: '', control: '', controlArea: Infinity }
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
  const start = Date.now() - 20 * MINUTE
  const at = (minutes) => new Date(start + minutes * MINUTE).toISOString()
  stub.state.messages = [
    { id: 'first_words', sender: 'agent', text: 'Hello Ines, I’m Rowan. How would you like me to be?', time: at(0) },
    { id: 'a1', sender: 'user', text: 'Calm and brief, please. I’m in Florence from the 14th of May.', time: at(1) },
    { id: null, sender: 'agent', text: 'Noted. I’ll keep it short.', time: at(1.2) },
  ]
  stub.state.grants = [
    { id: '1d2c3b4a5f6e7d8c9b0a1f2e3d4c5b6a', tool: 'WebFetch', host: 'fares.example.com' },
    { id: '3f4e5d6c7b8a9f0e1d2c3b4a5f6e7d8c', tool: 'Bash', family: 'git' },
  ]
  await stub.start()

  const context = await browser.createBrowserContext()
  const page = await context.newPage()
  await page.emulate({ viewport, userAgent: await browser.userAgent() })
  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
  await listen(page, { label: `${name} ${theme}` })
  await measure(page)

  // Measures the screen as it stands, and keeps a picture of it, or with no
  // name, keeps none.
  async function screen(shot, step) {
    if (shot) await sleep(250)
    const found = await page.evaluate(() => window.e2e.audit())
    assert.deepEqual(found.problems, [], `${name} ${theme}, ${step}`)
    assert.deepEqual(heard, [], `${name} ${theme}, ${step}: messages in the console`)
    if (found.lowest < lowest.contrast) {
      lowest.contrast = found.lowest
      lowest.contrastWhere = `${step}: ${found.lowestWhere}`
    }
    if (found.smallest && found.smallest.area < lowest.controlArea) {
      lowest.controlArea = found.smallest.area
      lowest.control = `${found.smallest.size} (${step}: ${found.smallest.what})`
    }
    if (shot) await page.screenshot({ path: path.join(SHOTS, `${shot}-${name}-${theme}.png`) })
  }

  // The context's ring in the box to type in: its label, how much of it is
  // filled, whether it is a meter, what it says, whether all of it is
  // inside the window, and whether it stands under the text.
  const contextInBox = () =>
    page.evaluate(() => {
      const box = document.querySelector('[data-testid=composer] [data-testid=context-ring]')
      const rect = box?.getBoundingClientRect()
      const text = document.querySelector('#composer-text')?.getBoundingClientRect()
      const says = box?.querySelector('[data-testid=meter-ring-says]')
      const meter = box?.querySelector('[role=meter]')
      const filled = box?.querySelector('circle[stroke-dasharray]')
      return {
        label: box?.querySelector('[data-testid=meter-ring-label]')?.textContent,
        percent: filled ? filled.getAttribute('stroke-dasharray').split(' ')[0] : '0',
        meter: meter?.getAttribute('aria-valuetext') ?? null,
        named: meter ? document.getElementById(meter.getAttribute('aria-labelledby'))?.textContent : null,
        says: says?.textContent,
        saysHidden: says ? window.e2e.unseen(says) : undefined,
        track: Boolean(box?.querySelector('svg circle')),
        inView: Boolean(rect && rect.width > 0 && rect.top >= 0 && rect.left >= 0 && rect.bottom <= window.innerHeight && rect.right <= window.innerWidth),
        underText: Boolean(rect && text && rect.top >= text.bottom - 1),
      }
    })

  try {
    await page.goto(stub.url, { waitUntil: 'networkidle0' })
    await page.waitForSelector('#composer-text')

    // The gear, named Settings, is the top's last control, and the portrait,
    // inside the agent's own control, keeps A's hairline over its edge, as
    // the shared measures read it, with no arc.
    const top = await page.evaluate(() => {
      const gear = document.querySelector('#open-settings')
      const rect = gear?.getBoundingClientRect()
      return {
        buttons: [...document.querySelectorAll('[data-testid=top] button')].map((button) => button.id),
        name: gear?.getAttribute('aria-label'),
        icon: Boolean(gear?.querySelector('svg[aria-hidden="true"]')),
        size: rect ? [Math.round(rect.width), Math.round(rect.height)] : null,
        arc: Boolean(document.querySelector('[data-testid=top] [data-testid=agent-portrait] svg')),
        hairline: window.e2e.hairline(document.querySelector('[data-testid=top] [data-testid=agent-portrait]')),
      }
    })
    // With a message of the user's to update the memory
    // from, Update now stands before the folder, and the folder before the
    // gear; and before them all stands the agent, one button of the
    // portrait, the name and the memory's line, which opens its dialog.
    assert.deepEqual(top, { buttons: ['open-agent', 'update-now', 'open-files', 'open-settings'], name: 'Settings', icon: true, size: [44, 44], arc: false, hairline: true })

    // Send and Update now: a round face of 36 points in a target of 44,
    // named by their words as a screen reader hears them, with the words as
    // their tooltip, and an icon a screen reader does not read.
    const rounds = {}
    for (const [where, words] of [['[data-testid=composer-send]', 'Send'], ['#update-now', 'Update now']]) {
      const handle = await page.$(where)
      const spoken = await page.accessibility.snapshot({ root: handle })
      const drawn = await handle.evaluate((button) => {
        const box = button.getBoundingClientRect()
        const face = getComputedStyle(button, '::before')
        // The face as drawn, at its own used size, or nothing when no face
        // is drawn at all. It is placed inside the button's edge.
        const shown = face.content !== 'none' && face.content !== 'normal'
        const side = [parseFloat(face.width), parseFloat(face.height)]
        const corner = face.borderTopLeftRadius.endsWith('%') ? (parseFloat(face.borderTopLeftRadius) / 100) * side[0] : parseFloat(face.borderTopLeftRadius)
        const icon = button.querySelector('svg').getBoundingClientRect()
        return {
          title: button.title,
          icon: Boolean(button.querySelector('svg[aria-hidden="true"]')),
          target: [Math.round(box.width), Math.round(box.height)],
          face: shown ? side.map(Math.round) : null,
          // A circle: a corner of half or more of the face's side.
          round: shown && corner >= side[0] / 2,
          // How far the icon's centre is from the face's, in half points.
          off: [
            Math.round((icon.left + icon.width / 2 - (box.left + button.clientLeft + parseFloat(face.left) + side[0] / 2)) * 2) / 2,
            Math.round((icon.top + icon.height / 2 - (box.top + button.clientTop + parseFloat(face.top) + side[1] / 2)) * 2) / 2,
          ],
        }
      })
      rounds[words] = { role: spoken?.role, name: spoken?.name, ...drawn }
      assert.deepEqual(rounds[words], { role: 'button', name: words, title: words, icon: true, target: [44, 44], face: [36, 36], round: true, off: [0, 0] }, `${words}, round and named`)
    }

    // With no numbers: the label and an empty ring, and no sentence shown.
    assert.deepEqual(await contextInBox(), {
      label: 'Context',
      percent: '0',
      meter: null,
      named: null,
      says: 'No data yet',
      saysHidden: true,
      track: true,
      inView: true,
      underText: true,
    })
    await screen('01-conversation-no-numbers', 'the conversation, with no numbers')

    // A reply on its way: the three dots in the agent's place, moving, each
    // rising in turn by the kit's animation, enter, and still when less
    // motion is asked; and one status, unseen, that says who is replying.
    // The stream says that the message is recorded, before any text.
    let release
    const gate = new Promise((resolve) => (release = resolve))
    stub.script(async (turn) => {
      turn.record()
      await gate
      turn.piece('The Uffizi opens at 8:15.')
      turn.reply('The Uffizi opens at 8:15.', 2000, 200000)
    })
    await send(page, 'When does the Uffizi open?')
    await page.waitForSelector('[data-testid=agent-message] [aria-busy=true]')
    const typing = await page.evaluate(() => {
      const said = [...document.querySelectorAll('[data-testid=conversation-status]')]
      const typing = document.querySelector('[data-testid=agent-message] [data-testid=typing]')
      const dots = [...typing.querySelectorAll('[data-slot=typing-dot]')]
      return {
        said: said.map((each) => each.textContent),
        saidUnseen: said.every(window.e2e.unseen),
        dots: dots.length,
        dotsUnheard: typing.getAttribute('aria-hidden') === 'true',
        moving: dots.map((dot) => getComputedStyle(dot).animationName),
        alone: typing.closest('[data-testid=message-text]')?.textContent.replace(/\s+/g, ' ').trim(),
        sentence: document.body.textContent.includes('The reply is being written.'),
      }
    })
    assert.deepEqual(typing, {
      said: ['Rowan is replying'],
      saidUnseen: true,
      dots: 3,
      dotsUnheard: true,
      moving: ['enter', 'enter', 'enter'],
      alone: 'Rowan:',
      sentence: false,
    })
    await screen('02-typing', 'a reply on its way')
    await page.emulateMediaFeatures([
      { name: 'prefers-color-scheme', value: theme },
      { name: 'prefers-reduced-motion', value: 'reduce' },
    ])
    assert.deepEqual(
      await page.$$eval('[data-testid=agent-message] [data-slot=typing-dot]', (dots) => dots.map((dot) => getComputedStyle(dot).animationName)),
      ['none', 'none', 'none'],
      'the dots stay still when the system asks for less motion',
    )
    await page.emulateMediaFeatures([
      { name: 'prefers-color-scheme', value: theme },
      { name: 'prefers-reduced-motion', value: 'no-preference' },
    ])
    release()
    await waitText(page, '[data-testid=agent-message] [data-testid=message-text]', 'The Uffizi opens at 8:15.')
    await page.waitForFunction(() => !document.querySelector('[data-testid=agent-message] [aria-busy=true]'))

    // 2,000 of 200,000 tokens is 1%.
    await page.waitForFunction(() => document.querySelector('[data-testid=context-ring] [role=meter]')?.getAttribute('aria-valuenow') === '1')
    assert.deepEqual(await contextInBox(), {
      label: 'Context',
      percent: '1',
      meter: '1%',
      named: 'Context',
      says: '1%',
      saysHidden: false,
      track: true,
      inView: true,
      underText: true,
    })
    await screen('03-conversation-1-percent', 'the conversation at 1%')

    // 120,000 of 200,000 tokens is 60%, still in view with the
    // conversation scrolled to its start.
    stub.script(async (turn) => {
      turn.record()
      turn.reply('Booked for 8:30 on Sunday.', 120000, 200000)
    })
    await send(page, 'Book it for Sunday.')
    await page.waitForFunction(() => document.querySelector('[data-testid=context-ring] [role=meter]')?.getAttribute('aria-valuenow') === '60')
    await page.$eval('[data-testid=conversation-view]', (box) => {
      box.scrollTop = 0
    })
    const sixty = await contextInBox()
    assert.deepEqual([sixty.percent, sixty.meter, sixty.says, sixty.inView, sixty.underText], ['60', '60%', '60%', true, true])
    assert.equal(await page.$eval('[data-testid=context-ring] circle[stroke-dasharray]', (fill) => fill.getAttribute('stroke-dasharray')), '60 100')
    await page.$eval('[data-testid=conversation-view]', (box) => {
      box.scrollTop = box.scrollHeight
    })
    await screen('04-conversation-60-percent', 'the conversation at 60%')

    // At 320 points wide, the context usage stays in view, inside the
    // window.
    if (name === 'phone') {
      await page.setViewport({ ...viewport, width: 320 })
      const narrow = await contextInBox()
      assert.deepEqual([narrow.label, narrow.says, narrow.inView], ['Context', '60%', true], 'at 320 points wide')
      await screen(null, 'the conversation at 320 points wide')
      await page.setViewport(viewport)
    }

    // A permission request, in its words.
    stub.script(async (turn) => {
      turn.record()
      const request = turn.permission({
        tool: 'Bash',
        input: { command: 'curl -s "https://fares.example.com/v1/fares?from=Firenze&to=Siena"', description: 'Look up the train fare to Siena' },
        grants: [{ tool: 'Bash', family: 'curl' }],
        seconds_left: 570,
      })
      await turn.answered(request.id)
      turn.reply('The 9:10 is €9.90.', 121000, 200000)
    })
    await send(page, 'Check the fare to Siena.')
    await page.waitForSelector('[data-testid=permission-request]')
    await page.waitForSelector(`[data-testid=answer-deny]${FREE}`)
    const request = await page.evaluate(() => ({
      headline: document.querySelector('#request-headline')?.textContent.replace(/\s+/g, ' ').trim(),
      labels: [...document.querySelectorAll('[data-testid=permission-request] [data-testid=field-label]')].map((label) => label.textContent.trim()),
      answers: [...document.querySelectorAll('[data-testid=permission-request] button')].map((button) => button.textContent.trim()),
      saves: document.querySelector('[data-testid=always-says] p')?.textContent,
    }))
    assert.deepEqual(request, {
      headline: 'Rowan wants to run a shell command.',
      // The agent's own words are marked by its portrait beside
      // them, and a screen reader hears the label.
      labels: ['Command'],
      answers: ['Deny', 'Allow', 'Always allow'],
      saves: 'Always allow also saves permission for:',
    })
    await screen('05-permission-request', 'a permission request')
    await page.click('[data-testid=answer-deny]')
    await waitText(page, '[data-testid=note-line]', 'You denied it: running a shell command.')
    await waitText(page, '[data-testid=agent-message] [data-testid=message-text]', 'The 9:10 is €9.90.')

    // Settings, under its title, in its four sections, each opened. Its title is in view
    // below the top, which Settings passes under.
    await page.click('#open-settings')
    await page.waitForSelector('[data-testid=settings-panel] [data-testid=grant]')
    await page.waitForSelector('[data-testid=model-row]')
    await page.waitForFunction(() => document.activeElement?.id === 'settings-title')
    await openSections(page, 'agent', 'session', 'you', 'log')
    const settings = await page.evaluate(() => {
      const title = document.querySelector('#settings-title')
      const rect = title.getBoundingClientRect()
      return {
        title: [title.textContent, window.e2e.unseen(title), rect.height > 0 && rect.top >= window.e2e.topEdge() && rect.bottom <= window.innerHeight],
        headings: [...document.querySelectorAll('[data-testid=settings-section] h2, [data-testid=settings-sub]')].map((heading) => heading.textContent.trim()),
        // The Connections group's own lines and headings are read by
        // e2e/connections.mjs.
        sub: [...document.querySelectorAll('[data-testid=settings-subheading]:not([data-testid=connections-group] *)')].map((heading) => heading.textContent.trim()),
        agent: [document.querySelector('[data-testid=profile-label]')?.textContent, document.querySelector('[data-testid=settings-user] dt')?.textContent],
        session: document.querySelector('#settings-section-session [data-testid=context-bar] [data-testid=meter-bar-label]')?.textContent,
        models: document.querySelector('#settings-models')?.nextElementSibling?.textContent,
        log: document.querySelector('#open-log')?.textContent.trim(),
        says: [...document.querySelectorAll(':is([data-testid=settings-says], [data-testid=models-takes-effect]):not([data-testid=connections-group] *)')].map((line) => line.textContent.trim()),
        shell: document.querySelector('[data-testid=settings-permissions] [data-slot=switch-label]')?.textContent,
        warning: document.querySelector('#shell-warning')?.textContent,
        under: document.querySelector('#shell-change')?.textContent,
        below: document.querySelector('#shell-change').getBoundingClientRect().top >= document.querySelector('#shell-warning').getBoundingClientRect().bottom,
        described: document.querySelector('[data-testid=every-shell-command]')?.getAttribute('aria-describedby'),
      }
    })
    assert.deepEqual(settings, {
      title: ['Settings', false, true],
      headings: ['Agent', 'Models', 'Connections', 'Session', 'You', 'Permissions', 'Log'],
      sub: ['Saved permissions'],
      agent: ['Agent name', 'Your name'],
      session: 'Context usage',
      models: 'ConversationThe agent’s replies.DefaultFableSonnetOpusHaiku',
      log: 'View log',
      says: [
        'Replies arrive one message at a time, as a person would send them.',
        'The agent’s replies.',
        'The model that updates memory. A more capable model writes more accurate memories.',
        'Takes effect from the next reply or memory update.',
        'Updating memory resets the context.',
        'Requests you chose to always allow. Remove one and the agent asks again.',
      ],
      shell: 'Allow all shell commands',
      warning: WARNING,
      under: TAKES_EFFECT,
      below: true,
      described: 'shell-warning shell-change',
    })
    await screen(null, 'Settings')
    // The whole page in one picture: the window as tall as Settings.
    const tall = await page.evaluate(() => {
      const box = document.querySelector('[data-testid=settings-page]')
      return Math.ceil(box.scrollHeight + box.getBoundingClientRect().top + 8)
    })
    await page.setViewport({ ...viewport, height: Math.max(viewport.height, tall) })
    await sleep(250)
    await page.screenshot({ path: path.join(SHOTS, `06-settings-whole-${name}-${theme}.png`) })
    await page.setViewport(viewport)

    // The shell setting, off and on, its warning in view beside it at all
    // times.
    const permissions = await page.$('[aria-labelledby="settings-permissions"]')
    await permissions.scrollIntoView()
    await sleep(250)
    await permissions.screenshot({ path: path.join(SHOTS, `07-shell-off-${name}-${theme}.png`) })
    await page.click('[data-testid=every-shell-command]')
    await page.waitForFunction(() => document.querySelector('[data-testid=every-shell-command]')?.getAttribute('aria-checked') === 'true')
    assert.equal(await page.$eval('[data-testid=settings-permissions] [data-slot=switch-state]', (state) => state.textContent), 'On')
    assert.deepEqual(
      await page.$$eval('#shell-warning, #shell-change', (lines) => lines.map((line) => line.textContent)),
      [WARNING, TAKES_EFFECT],
      'the warning is the same with the setting on',
    )
    await screen(null, 'Settings, the shell setting on')
    await sleep(250)
    await permissions.screenshot({ path: path.join(SHOTS, `08-shell-on-${name}-${theme}.png`) })
    await page.click('[data-testid=every-shell-command]')
    await page.waitForFunction(() => document.querySelector('[data-testid=every-shell-command]')?.getAttribute('aria-checked') === 'false')

    // The Log, with its filters open.
    stub.keepEntries(logEntries())
    await page.click('#open-log')
    await page.waitForSelector('[data-testid=log] [data-testid=log-entry-row]')
    const filters = await page.evaluate(() => ({
      level: [document.querySelector('label[for="log-level"]')?.textContent, window.e2e.unseen(document.querySelector('label[for="log-level"]'))],
      options: [...document.querySelectorAll('#log-level option')].map((option) => option.textContent),
      button: document.querySelector('[data-testid=log-parts-button]')?.textContent.trim(),
    }))
    assert.deepEqual(filters, { level: ['Level', false], options: ['Error', 'Warning', 'Info', 'Debug'], button: 'Components' })
    await page.click('[data-testid=log-parts-button]')
    await page.waitForSelector('#log-parts')
    const sheet = await page.evaluate(() => ({
      legend: document.querySelector('#log-parts legend')?.textContent,
      quick: [...document.querySelectorAll('[data-testid=log-parts-quick] button')].map((button) => button.textContent.trim()),
      parts: [...document.querySelectorAll('[data-testid=log-part-words]')].map((part) => part.textContent),
      done: document.querySelector('[data-testid=log-parts-done]')?.textContent.trim(),
    }))
    assert.deepEqual(sheet, {
      legend: 'Filter by component',
      quick: ['All', 'None'],
      parts: ['Conversation', 'Agent', 'Permissions', 'Memory', 'Scheduler', 'Tool server', 'App requests', 'Dashboard', 'Work queue', 'Settings', 'Theophilus', 'Log'],
      done: 'Done',
    })
    await screen('09-log-filters-open', 'the Log, with its filters open')
    return lowest
  } finally {
    await page.close().catch(() => undefined)
    await context.close().catch(() => undefined)
    await stub.stop()
  }
}

// Messages of the user's written with every mark a tile draws, in the open
// session and in an earlier one, each brought into view and measured.
async function typed({ name, viewport, theme }) {
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
  const at = (minutes) => new Date(Date.now() + minutes * MINUTE).toISOString()
  stub.state.messages = [
    { id: 'a1', sender: 'user', text: TYPED, time: at(-4) },
    { id: null, sender: 'agent', text: 'Noted.', time: at(-3) },
    ...TOO_LONG.map((text, index) => ({ id: `long${index}`, sender: 'user', text, time: at(index - 2) })),
  ]
  stub.state.earlier = [{ session: 's-1', id: 'e1', sender: 'user', text: TYPED, time: at(-24 * 60) }]
  stub.state.earlierSessions = { 's-1': { consolidation: 'done', wrapped_up_at: at(-23 * 60), wrapped_up_by: 'user' } }
  await stub.start()
  const context = await browser.createBrowserContext()
  const page = await context.newPage()
  let lowest = 99
  try {
    await page.emulate({ viewport, userAgent: await browser.userAgent() })
    await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
    await listen(page, { label: `${name} ${theme}` })
    await measure(page)
    await page.goto(stub.url, { waitUntil: 'networkidle0' })
    await page.waitForFunction(() => document.querySelectorAll('[data-testid=user-message] blockquote').length === 4)
    assert.deepEqual(await page.evaluate(typedLook), [], `${name} ${theme}, a message of hers written with marks`)
    assert.deepEqual(await page.evaluate(codeLinesLook), [], `${name} ${theme}, the lines of her code`)
    assert.deepEqual(await page.evaluate(herWidthLook), [], `${name} ${theme}, the width of her bubbles`)
    for (const [shot, selector] of [['10-typed-earlier', '[data-testid=earlier] [data-testid=user-message]'], ['11-typed', '[data-testid=user-message]:not([data-testid=earlier] *)']]) {
      await page.$eval(selector, (message) => message.scrollIntoView({ block: 'center' }))
      await sleep(250)
      const found = await page.evaluate(() => window.e2e.audit())
      assert.deepEqual(found.problems, [], `${name} ${theme}, ${shot}`)
      assert.deepEqual(heard, [], `${name} ${theme}, ${shot}: messages in the console`)
      lowest = Math.min(lowest, found.lowest)
      await page.screenshot({ path: path.join(SHOTS, `${shot}-${name}-${theme}.png`) })
    }
    return lowest
  } finally {
    await page.close().catch(() => undefined)
    await context.close().catch(() => undefined)
    await stub.stop()
  }
}

// Links among words that are turned, in a message of the user's, in a reply
// and in a document the reply presents, each read as it is drawn.
async function turned({ name, viewport, theme }) {
  const file = fileObject('7'.repeat(16), 'turned.md', 'text/markdown', Buffer.byteLength(TURNED))
  await writeFile(path.join(scratch, file.name), TURNED)
  const stub = createStub({ root: APP, fixtures: { ...fixtures, files: { [`/api/files/${file.id}`]: { type: file.media_type, path: path.join(scratch, file.name), direction: file.direction, name: file.name } } } })
  stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
  const at = (minutes) => new Date(Date.now() + minutes * MINUTE).toISOString()
  stub.state.messages = [
    { id: 'a1', sender: 'user', text: TURNED, time: at(-2) },
    { id: null, sender: 'agent', text: TURNED, time: at(-1), files: [file] },
  ]
  await stub.start()
  const context = await browser.createBrowserContext()
  const page = await context.newPage()
  try {
    await page.emulate({ viewport, userAgent: await browser.userAgent() })
    await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
    await listen(page, { label: `${name} ${theme}` })
    await measure(page)
    await page.goto(stub.url, { waitUntil: 'networkidle0' })
    const links = TURNED.match(/\]\(/g).length
    const drawn = (where) => page.waitForFunction((within, count) => document.querySelectorAll(`${within} [data-testid=link-to]`).length === count, {}, where, links)
    for (const where of ['[data-testid=user-text]', '[data-testid=reply-text]']) await drawn(where)
    assert.deepEqual(await page.evaluate(hostsLook), [], `${name}, where the links of a message of hers and of a reply lead`)
    await page.click('[data-testid=file-document]')
    await drawn('[data-testid=reader-document]')
    assert.deepEqual(await page.evaluate(hostsLook), [], `${name}, where a document's links lead`)
    assert.deepEqual(heard, [], `${name}, the turned words: messages in the console`)
  } finally {
    await page.close().catch(() => undefined)
    await context.close().catch(() => undefined)
    await stub.stop()
  }
}

// The first start: the names confirmed, and the agent's first words on
// their way, shown as the three dots in the agent's place.
async function firstStart() {
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: false, agent: 'Rowan', user: null }
  await stub.start()
  let release
  const gate = new Promise((resolve) => (release = resolve))
  stub.firstWords(async (words) => {
    await gate
    words.piece('Hello Ines, I’m Rowan.')
    words.reply('Hello Ines, I’m Rowan.', 2000, 200000)
  })
  const context = await browser.createBrowserContext()
  const page = await context.newPage()
  await listen(page)
  await measure(page)
  try {
    await page.emulate({ viewport: PHONE, userAgent: await browser.userAgent() })
    await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: 'light' }])
    await page.goto(stub.url, { waitUntil: 'networkidle0' })
    await page.waitForSelector('#name-user')
    const start = await page.evaluate(() => ({
      title: document.querySelector('[data-testid=names-title]')?.textContent,
      intro: document.querySelector('#names-intro')?.textContent,
      labels: [...document.querySelectorAll('[data-testid=names-form] label')].map((label) => label.textContent),
      submit: document.querySelector('[data-testid=names-form] button[type=submit]')?.textContent.trim(),
      photo: document.querySelector('[data-testid=photo-choose]')?.textContent.trim(),
    }))
    assert.deepEqual(start, { title: 'Names', intro: 'Choose a name for your agent, and the name it should call you. Names can’t be changed later.', labels: ['Agent name', 'Your name'], submit: 'Continue', photo: 'Add photo' })
    await page.screenshot({ path: path.join(SHOTS, '00-first-start-phone-light.png') })
    await page.type('#name-agent', 'Rowan')
    await page.type('#name-user', 'Ines')
    await page.click('[data-testid=names-form] button[type=submit]')
    await page.waitForSelector('[data-testid=agent-message] [aria-busy=true]')
    // The status stands empty for a moment as the view comes.
    await waitText(page, '[data-testid=conversation-status]', 'Rowan is replying')
    const typing = await page.evaluate(() => ({
      name: document.querySelector('[data-testid=conversation-status]')?.textContent,
      dots: document.querySelectorAll('[data-testid=agent-message] [data-slot=typing-dot]').length,
      sentence: document.body.textContent.includes('The reply is being written.'),
    }))
    assert.deepEqual(typing, { name: 'Rowan is replying', dots: 3, sentence: false })
    await sleep(250)
    await page.screenshot({ path: path.join(SHOTS, '02b-typing-first-words-phone-light.png') })
    release()
    await waitText(page, '[data-testid=agent-message] [data-testid=message-text]', 'Hello Ines, I’m Rowan.')
    await page.waitForFunction(() => !document.querySelector('[data-testid=agent-message] [aria-busy=true]'))
    assert.deepEqual(heard, [], 'messages in the console')
  } finally {
    await page.close().catch(() => undefined)
    await context.close().catch(() => undefined)
    await stub.stop()
  }
}

// The icons a phone asks for at the site's root: the Apple touch icon
// under both names iOS Safari asks for, square, 180 pixels and opaque, in
// bottle green at its corner; favicon.ico, with a 16 and a 32 pixel PNG;
// and the manifest's, as the manifest names them. The page names the
// touch icon and favicon.ico.
async function icons() {
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
  await stub.start()
  const context = await browser.createBrowserContext()
  const page = await context.newPage()
  await listen(page, { label: 'the icons' })
  await measure(page)
  try {
    await page.goto(stub.url, { waitUntil: 'networkidle0' })
    const links = await page.$$eval('link[rel~="icon"], link[rel="apple-touch-icon"]', (each) => each.map((link) => `${link.rel} ${link.getAttribute('href')}`))
    assert.deepEqual(links, ['icon /favicon.ico', 'icon /icon.svg', 'apple-touch-icon /apple-touch-icon.png'])
    const fetched = async (name) => {
      const response = await fetch(`${stub.url}/${name}`)
      return { status: response.status, bytes: Buffer.from(await response.arrayBuffer()) }
    }
    const pngSize = (bytes) => [bytes.readUInt32BE(16), bytes.readUInt32BE(20)]
    for (const name of ['apple-touch-icon.png', 'apple-touch-icon-precomposed.png']) {
      const { status, bytes } = await fetched(name)
      assert.equal(status, 200, name)
      assert.equal(bytes.subarray(1, 4).toString('ascii'), 'PNG', name)
      assert.deepEqual(pngSize(bytes), [180, 180], name)
      // Drawn by the browser: a corner and the middle of the seal's ground
      // line, each opaque, the corner in bottle green and the line in the
      // seal's light.
      const pixels = await page.evaluate(async (src) => {
        const image = new Image()
        image.src = src
        await image.decode()
        const canvas = document.createElement('canvas')
        canvas.width = image.width
        canvas.height = image.height
        const g = canvas.getContext('2d', { willReadFrequently: true })
        g.drawImage(image, 0, 0)
        return { corner: [...g.getImageData(0, 0, 1, 1).data], middle: [...g.getImageData(90, 121, 1, 1).data] }
      }, `/${name}`)
      assert.deepEqual(pixels.corner, [0x1d, 0x3d, 0x30, 255], `${name}: its corner is bottle green and opaque`)
      assert.equal(pixels.middle[3], 255, `${name}: opaque`)
      assert.ok(pixels.middle[0] > 200, `${name}: the seal's ground line is light`)
    }
    const favicon = await fetched('favicon.ico')
    assert.equal(favicon.status, 200)
    assert.deepEqual([favicon.bytes.readUInt16LE(0), favicon.bytes.readUInt16LE(2), favicon.bytes.readUInt16LE(4)], [0, 1, 2], 'an icon file of two images')
    const images = [0, 1].map((index) => {
      const entry = 6 + 16 * index
      const offset = favicon.bytes.readUInt32LE(entry + 12)
      const data = favicon.bytes.subarray(offset, offset + favicon.bytes.readUInt32LE(entry + 8))
      return [favicon.bytes[entry], data.subarray(1, 4).toString('ascii'), ...pngSize(data)]
    })
    assert.deepEqual(images, [[16, 'PNG', 16, 16], [32, 'PNG', 32, 32]])
    const manifest = JSON.parse((await fetched('manifest.webmanifest')).bytes.toString('utf8'))
    for (const icon of manifest.icons) {
      const { status, bytes } = await fetched(icon.src.slice(1))
      const [width] = icon.sizes.split('x').map(Number)
      assert.equal(status, 200, icon.src)
      assert.deepEqual(pngSize(bytes), [width, width], icon.src)
    }
    assert.equal((await fetched('icon.svg')).status, 200)
    await page.goto(`${stub.url}/apple-touch-icon.png`)
    await page.screenshot({ path: path.join(SHOTS, '10-apple-touch-icon.png') })
  } finally {
    await page.close().catch(() => undefined)
    await context.close().catch(() => undefined)
    await stub.stop()
  }
}

// A few entries of the log, of the turn just answered.
function logEntries() {
  const now = Date.now()
  return [
    { at: now - 9000, component: 'chat_turn', name: 'began', level: 'info' },
    { at: now - 8800, component: 'chat_turn', name: 'memory.record_message', level: 'info', fields: { sender: 'user', created: true } },
    { at: now - 8000, component: 'agent', name: 'tool_called', level: 'info', fields: { tool: 'Bash', call: 'toolu_1', command: 'curl -s https://fares.example.com' } },
    { at: now - 7900, component: 'guardrails', name: 'waiting', level: 'info', fields: { tool: 'Bash', command: 'curl -s https://fares.example.com' } },
    { at: now - 5000, component: 'guardrails', name: 'settled', level: 'info', fields: { by: 'user', answer: 'deny' } },
    { at: now - 4000, component: 'agent', name: 'tool_returned', level: 'warning', fields: { tool: 'Bash', call: 'toolu_1', result: 'error', decision: 'user_reject' } },
    { at: now - 2000, component: 'chat_turn', name: 'memory.record_message', level: 'info', fields: { sender: 'agent', created: true } },
    { at: now - 1000, component: 'chat_turn', name: 'ended', level: 'info' },
  ]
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
    const seen = await page.$$eval(selector, (each) => each.map((element) => element.textContent.trim()))
    throw new Error(`waited for "${text}" in ${selector}; saw ${JSON.stringify(seen)}: ${error.message}`)
  }
}
