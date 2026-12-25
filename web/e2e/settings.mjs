// The end-to-end test of Settings in four sections, the choice of
// appearance, Models' two roles, and the words of the memory. The built
// App, served by the stub, driven in headless Chrome at a phone's size, 390
// by 844 points at a scale of 2, at 320 points with a long agent's name,
// and at a laptop's, 1280 by 800, in light and in dark.
//
// In Settings it checks the four sections, Agent, Session, You and Log, in
// order, each with its heading and its line, all closed as Settings opens
// and all of it then on one screen; that each opens and closes in place,
// by the pointer and by the keyboard, with no other moved; and what each
// holds; that "New session" is nowhere in it, and the account's usage is
// the week's, under the context, an empty track while there is no reading;
// "Pause between messages", turned off and on, held while the server is
// slow to answer, and refused; Models' two roles; Settings' looks against
// the theme, at rest and each control focused by the keyboard. It chooses
// Dark on a light system and Light on a dark one, and measures Settings in
// each. It reloads the App under each choice, with the system in light and
// in dark, and checks that the choice was applied before the first paint:
// on the root and the page's color-scheme when the body began, and in the
// background of the first frame; that System follows the system while the
// page is open; that the choice holds on the first start and in the Log;
// and, in a browser that refuses the page its storage, that a line under
// Appearance says the choice lasts until the page is closed, and Settings
// shows the look the page has. Back from the Log, Settings has its Log
// section open, and it alone, with the focus on "View log"; and opened anew
// after that, it has every section closed once more. It searches the
// built App's own text, and the Log's sentences of the memory's calls as
// drawn, for save, saved or saving beside memory or session.
//
// At each screen it measures the contrast of every piece of text against
// what is behind it, and fails below 4.5 to 1, the size of every control,
// and fails below 44 by 44 points, and anything past the window's side,
// and it fails on any message in the browser's console. It writes a
// picture of each screen, named by the screen, the size and the theme, to
// SETTINGS_SHOTS, or to e2e/shots.
//
// Chrome is the one on this machine (CHROME_PATH), started headless with a
// profile of its own in a temporary folder; it opens no window.

import assert from 'node:assert/strict'
import { mkdir, mkdtemp, readdir, readFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import puppeteer from 'puppeteer-core'
import { QUIET, heard, listen, measure, openSections, quiet, refuse } from './drive.mjs'
import { faceLook, focusByKeyboard } from './messages-look.mjs'
import { selectLook, switchLook } from './kit/controls.mjs'
import { alertLook, barLook } from './kit/display.mjs'
import { settingsLook } from './settings-look.mjs'
import ts from 'typescript'
import { createStub } from './stub.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const APP = path.resolve(HERE, '../../src/theophilus/app_files')
const SHOTS = path.resolve(process.env.SETTINGS_SHOTS ?? path.join(HERE, 'shots'))
const CHROME = process.env.CHROME_PATH ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const fixtures = JSON.parse(await readFile(path.join(HERE, 'fixtures.json'), 'utf8'))

const PHONE = { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
const NARROW = { ...PHONE, width: 320 }
const LAPTOP = { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false, hasTouch: false }
const VARIANTS = [
  { name: 'phone', viewport: PHONE, theme: 'light' },
  { name: 'phone', viewport: PHONE, theme: 'dark' },
  { name: 'narrow', viewport: NARROW, theme: 'light', agent: 'Bartholomew Fitzwilliam-Hughes' },
  { name: 'narrow', viewport: NARROW, theme: 'dark', agent: 'Bartholomew Fitzwilliam-Hughes' },
  { name: 'laptop', viewport: LAPTOP, theme: 'light' },
  { name: 'laptop', viewport: LAPTOP, theme: 'dark' },
]

// The ground of each theme, as the theme gives the page:
// --color-background.
const GROUND = { light: 'rgb(243, 245, 244)', dark: 'rgb(14, 19, 17)' }
const KEY = 'theophilus.appearance'
const MINUTE = 60 * 1000

const SECTIONS = [
  { key: 'agent', heading: 'Agent', says: 'Who the agent is, how it replies, its models and its connections.' },
  { key: 'session', heading: 'Session', says: 'How full this session’s context is, and your weekly usage.' },
  { key: 'you', heading: 'You', says: 'Your name, how the App looks, and what the agent may do without asking.' },
  { key: 'log', heading: 'Log', says: (agent) => `Everything ${agent} and Theophilus did, kept for 30 days.` },
]

// A save of the memory or of a session, in a sentence: a full stop, a
// question mark or an ellipsis ends one.
const SAVE = /\bsav(e|ed|es|ing)\b/i
const MEMORY = /\b(memory|memories|session|sessions)\b/i
const savesMemory = (text) =>
  text
    .split(/(?<=[.!?…])\s*/)
    .map((sentence) => sentence.trim())
    .filter((sentence) => SAVE.test(sentence) && MEMORY.test(sentence))

// The sentences excepted from the search of the built App, each of which
// must still be found, so that its exception goes the moment it is no
// longer needed.
const EXCEPTED = []

const browserProfile = await mkdtemp(path.join(tmpdir(), 'theophilus-settings-e2e-'))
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
const pass = (what) => {
  passed += 1
  console.log(`passed: ${what}`)
}
try {
  const found = await builtText()
  pass(`the built App’s own text says no save beside memory or session (${found.literals} strings read, ${found.excepted} sentences excepted)`)
  for (const variant of VARIANTS) {
    const lowest = await run(variant)
    pass(`Settings, ${variant.name} ${variant.theme}; lowest contrast ${lowest.contrast.toFixed(2)} (${lowest.contrastWhere}); smallest control ${lowest.control}`)
  }
  for (const system of ['light', 'dark']) {
    for (const choice of ['system', 'light', 'dark']) {
      const seen = await firstPaint(system, choice)
      pass(`the appearance before the first paint, ${choice} on a system in ${system}: ${JSON.stringify(seen)}`)
    }
  }
  for (const theme of ['light', 'dark']) {
    const lowest = await elsewhere(theme)
    pass(`the choice of ${theme} on a system in the other, on the first start and in the Log; lowest contrast ${lowest.contrast.toFixed(2)} (${lowest.contrastWhere})`)
  }
  for (const theme of ['light', 'dark']) {
    const lowest = await unkept(theme)
    pass(`a choice the browser will not keep, ${theme}: said under Appearance, until a choice is kept; lowest contrast ${lowest.contrast.toFixed(2)} (${lowest.contrastWhere})`)
  }
  assert.deepEqual(quiet(), [], QUIET)
  passed += 1
  console.log(`passed: ${QUIET}`)
} catch (error) {
  failed = true
  console.error(error)
} finally {
  await browser.close()
  await rm(browserProfile, { recursive: true, force: true })
}
console.log(`${passed} passed, ${failed ? 1 : 0} failed`)
process.exit(failed ? 1 : 0)

// The built App's own text: the page, the script before the first paint,
// the manifest, and every string of the bundle, each read with the string
// after it, so that the words on either side of a name are read as one.
async function builtText() {
  const assets = (await readdir(path.join(APP, 'assets'))).filter((name) => name.endsWith('.js')).map((name) => path.join('assets', name))
  const texts = []
  for (const name of ['index.html', 'appearance.js', 'manifest.webmanifest', ...assets]) texts.push(...stringsOf(await readFile(path.join(APP, name), 'utf8'), name.endsWith('.js')))
  const flagged = new Set()
  for (let at = 0; at < texts.length; at += 1) {
    for (const sentence of savesMemory(texts[at])) flagged.add(sentence)
    if (at + 1 < texts.length) for (const sentence of savesMemory(texts[at] + texts[at + 1])) if (SAVE.test(texts[at])) flagged.add(sentence)
  }
  const left = [...flagged].filter((sentence) => !EXCEPTED.some((pattern) => pattern.test(sentence)))
  assert.deepEqual(left, [], 'the built App says no save beside memory or session')
  const stale = EXCEPTED.filter((pattern) => ![...flagged].some((sentence) => pattern.test(sentence)))
  assert.deepEqual(stale, [], 'these sentences no longer say save: take them out of EXCEPTED')
  // The search finds what it is for: the words that say
  // "update" are there, in their new words.
  const all = texts.join('\n')
  for (const words of ['Started updating memory from the session', 'Memory updates', 'Takes effect from the next reply or memory update.', 'Updating memory resets the context.']) {
    assert.ok(all.includes(words), `the built App holds "${words}"`)
  }
  return { literals: texts.length, excepted: EXCEPTED.length }
}

// The strings of a script, in the order they stand, read by TypeScript's
// own parser, each template with its ${…} written as ${}; or the whole of
// any other file.
function stringsOf(source, script) {
  if (!script) return [source]
  const found = []
  const visit = (node) => {
    if (ts.isStringLiteral(node) || ts.isNoSubstitutionTemplateLiteral(node)) found.push(node.text)
    else if (ts.isTemplateExpression(node)) found.push(node.head.text + node.templateSpans.map((span) => `\${}${span.literal.text}`).join(''))
    ts.forEachChild(node, visit)
  }
  visit(ts.createSourceFile('bundle.js', source, ts.ScriptTarget.Latest, false, ts.ScriptKind.JS))
  return found.filter((text) => text)
}

function newPage(context, viewport, theme, label) {
  return (async () => {
    const page = await context.newPage()
    await page.emulate({ viewport, userAgent: await browser.userAgent() })
    await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
    await page.emulateTimezone('UTC')
    await listen(page, { label })
    await measure(page)
    return page
  })()
}

function measurer(page, label, lowest) {
  // Measures the screen as it stands, and keeps a picture of it, or of an
  // element, or none.
  return async function screen(shot, step, element = null) {
    if (shot) await sleep(200)
    const found = await page.evaluate(() => window.e2e.audit())
    assert.deepEqual(found.problems, [], `${label}, ${step}`)
    assert.deepEqual(heard, [], `${label}, ${step}: messages in the console`)
    if (found.lowest < lowest.contrast) {
      lowest.contrast = found.lowest
      lowest.contrastWhere = `${step}: ${found.lowestWhere}`
    }
    if (found.smallest && found.smallest.area < lowest.controlArea) {
      lowest.controlArea = found.smallest.area
      lowest.control = `${found.smallest.size} (${step}: ${found.smallest.what})`
    }
    if (!shot) return
    const file = path.join(SHOTS, `settings-${shot}-${label.replace(/ /g, '-')}.png`)
    if (element) await (await page.$(element)).screenshot({ path: file })
    else await page.screenshot({ path: file })
  }
}

// Settings measured from its top to its end, a window at a time, and one
// picture of it whole, drawn in a window as tall as Settings.
async function throughSettings(page, screen, shot, step, viewport) {
  await page.$eval('[data-testid=settings-page]', (scroller) => scroller.scrollTo(0, 0))
  for (let window = 0; window < 12; window += 1) {
    await screen(null, `${step}, window ${window + 1}`)
    const more = await page.$eval('[data-testid=settings-page]', (scroller) => {
      const before = scroller.scrollTop
      scroller.scrollBy(0, scroller.clientHeight - 40)
      return scroller.scrollTop > before
    })
    if (!more) break
    await sleep(60)
  }
  const tall = await page.evaluate(() => document.querySelector('[data-testid=top]').getBoundingClientRect().height + document.querySelector('[data-testid=settings-page]').scrollHeight)
  await page.setViewport({ ...viewport, height: Math.ceil(tall) })
  await sleep(250)
  await screen(shot, `${step}, whole`)
  await page.setViewport(viewport)
  await page.$eval('[data-testid=settings-page]', (scroller) => scroller.scrollTo(0, 0))
  await sleep(100)
}

async function run({ name, viewport, theme, agent = 'Rowan' }) {
  const label = `${name} ${theme}`
  const lowest = { contrast: 99, contrastWhere: '', control: '', controlArea: Infinity }
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: true, agent, user: 'Ines' }
  const start = Date.now() - 20 * MINUTE
  const at = (minutes) => new Date(start + minutes * MINUTE).toISOString()
  stub.state.messages = [
    { id: 'first_words', sender: 'agent', text: `Good evening, Ines. I’m ${agent}.`, time: at(0) },
    { id: 'a1', sender: 'user', text: 'Brief and direct, please.', time: at(1) },
    { id: null, sender: 'agent', text: 'Noted.', time: at(1.2) },
  ]
  stub.state.context = { tokens: 36000, window: 200000 }
  stub.state.grants = [
    { id: '1d2c3b4a5f6e7d8c9b0a1f2e3d4c5b6a', tool: 'Bash', family: 'ls' },
    { id: '2e3d4c5b6a7f8e9d0c1b2a3f4e5d6c7b', tool: 'Write', path: '/Users/ines/Workspace/Florence.md' },
    { id: '3f4e5d6c7b8a9f0e1d2c3b4a5f6e7d8c', tool: 'WebFetch', host: 'trenitalia.com' },
  ]
  // The pause between a reply's messages on, as on a new install.
  stub.state.paced.on = true
  stub.state.models.defaults = { conversation: 'opus', memory: 'opus' }
  // The week's usage, as Claude Code reports it, three days from its reset.
  stub.state.usage = { window: 604800, used: 0.24, resets_at: new Date(Date.now() + 3 * 24 * 60 * MINUTE).toISOString() }
  await stub.start()
  const context = await browser.createBrowserContext()
  const page = await newPage(context, viewport, theme, label)
  const screen = measurer(page, label, lowest)
  const other = theme === 'light' ? 'dark' : 'light'
  try {
    await page.goto(stub.url, { waitUntil: 'networkidle0' })
    await page.waitForSelector('#composer-text')
    await page.click('#open-settings')
    await page.waitForSelector('#settings-title')

    // As it opens: every section closed, all of it on one screen, and the
    // keyboard going from head to head.
    const all = SECTIONS.map(({ key }) => key)
    await page.waitForFunction(() => document.activeElement?.id === 'settings-title')
    assert.deepEqual(await opened(page), [], 'every section is closed as Settings opens')
    assert.deepEqual(await page.$eval('[data-testid=settings-page]', (scroller) => scroller.scrollHeight <= scroller.clientHeight), true, 'Settings, closed, is seen whole with no scroll')
    await screen('00-closed', 'Settings, as it opens')
    for (const key of all) {
      await page.keyboard.press('Tab')
      assert.equal(await page.evaluate(() => document.activeElement.id), `settings-${key}`, 'Tab goes from head to head, past what is closed')
    }
    // One opened and closed by each way there is, where it stands: by the
    // pointer on its line, by Enter and by Space, the focus kept.
    for (const [key, press] of [['session', 'pointer'], ['you', 'Enter'], ['log', 'Space']]) {
      for (const now of [[key], []]) {
        const before = await page.$eval(`#settings-section-${key}`, (section) => section.getBoundingClientRect().top)
        if (press === 'pointer') {
          // On the line under the heading, which the heading's button covers.
          const line = await page.$eval(`#settings-section-${key} [data-slot=collapsible-section-says]`, (says) => {
            const box = says.getBoundingClientRect()
            return { x: box.left + box.width / 2, y: box.top + box.height / 2 }
          })
          if (viewport.hasTouch) await page.touchscreen.tap(line.x, line.y)
          else await page.mouse.click(line.x, line.y)
        } else {
          await page.focus(`#settings-${key}`)
          await page.keyboard.press(press)
        }
        await settled(page)
        assert.deepEqual(await opened(page), now, `${key} by ${press}`)
        assert.deepEqual(await page.evaluate((key) => [document.activeElement.id, document.getElementById(`settings-section-${key}`).getBoundingClientRect().top], key), [`settings-${key}`, before], `${key} by ${press}: the focus is on its head, which has not moved`)
      }
    }
    // Every one open: one opened closes no other.
    await openSections(page, ...all)
    assert.deepEqual(await opened(page), all, 'one opened closes no other')
    await page.waitForSelector('[data-testid=model-row]')
    await waitText(page, '#settings-section-session [data-testid=context-bar] [data-testid=meter-bar-says]', '18%')
    assert.equal(await page.$eval('#settings-section-session [data-testid=context-bar] [data-testid=meter-bar-says]', (says) => window.e2e.unseen(says)), false, 'the context’s percentage is drawn')

    // The four sections, in order, each with its heading and its line.
    const sections = await page.$$eval('[data-testid=settings-sections] > section', (each) =>
      each.map((section) => ({ id: section.id, heading: section.querySelector('h2')?.textContent.trim(), says: section.querySelector('[data-slot=collapsible-section-says]')?.textContent.replace(/\s+/g, ' ').trim() })),
    )
    assert.deepEqual(
      sections,
      SECTIONS.map(({ key, heading, says }) => ({ id: `settings-section-${key}`, heading, says: typeof says === 'function' ? says(agent) : says })),
    )
    // What each holds.
    const holds = await page.evaluate(() => {
      const of = (key) => document.getElementById(`settings-section-${key}`)
      const text = (element) => element?.textContent.replace(/\s+/g, ' ').trim() ?? null
      return {
        agent: [!!of('agent').querySelector('[data-testid=agent-portrait]'), text(of('agent').querySelector('[data-testid=profile-name]')), text(of('agent').querySelector('#settings-models')), [...of('agent').querySelectorAll('[data-testid=model-row] label')].map(text)],
        session: [text(of('session').querySelector('[data-testid=context-bar] [data-testid=meter-bar-label]')), text(of('session').querySelector('[data-testid=context-bar] [data-testid=meter-bar-says]')), !!of('session').querySelector('[data-testid=context-bar] [role=meter]')],
        you: [text(of('you').querySelector('[data-testid=settings-user] dd')), text(of('you').querySelector('#appearance-label')), text(of('you').querySelector('#settings-permissions')), of('you').querySelectorAll('[data-testid=grant]').length, text(of('you').querySelector('[data-testid=every-shell-command] [data-slot=switch-label]'))],
        log: text(of('log').querySelector('#open-log')),
        sessions: document.querySelectorAll('[data-testid=settings-sections] > section').length,
      }
    })
    assert.deepEqual(holds, {
      agent: [true, agent, 'Models', ['Conversation', 'Memory updates']],
      session: ['Context usage', '18%', true],
      you: ['Ines', 'Appearance', 'Permissions', 3, 'Allow all shell commands'],
      log: 'View log',
      sessions: 4,
    })
    // Models' lines, word for word.
    assert.deepEqual(
      await page.$$eval('[data-testid=model-row]', (rows) => rows.map((row) => row.querySelector('[data-testid=settings-says]')?.textContent)),
      ['The agent’s replies.', 'The model that updates memory. A more capable model writes more accurate memories.'],
    )
    assert.equal(await page.$eval('[data-testid=models-takes-effect]', (line) => line.textContent), 'Takes effect from the next reply or memory update.')
    // No New session and no question before it; and of the account's
    // usage, the week's alone, under the context's line, as the server
    // reports it.
    const settingsText = await page.$eval('[data-testid=settings-panel]', (settings) => settings.textContent.replace(/\s+/g, ' '))
    assert.ok(!settingsText.includes('New session'), 'the words "New session" are nowhere in Settings')
    assert.deepEqual(settingsText.match(/[Ww]eekly|5-hour|[Ff]ive-hour|Fable usage|Your account|Resets/g), ['weekly', 'Weekly'], 'the account’s usage is the week’s alone')
    assert.deepEqual(
      await page.$eval('#settings-section-session [data-testid=usage-bar]', (bar) => [
        bar.querySelector('[data-testid=meter-bar-label]').textContent,
        bar.querySelector('[data-testid=meter-bar-says]').textContent,
        bar.querySelector('[role=meter]')?.getAttribute('aria-valuenow'),
        bar.previousElementSibling?.textContent,
      ]),
      ['Weekly usage', '24%', '24', 'Updating memory resets the context.'],
      'the week’s usage, under the context’s line',
    )
    assert.deepEqual(savesMemory(settingsText), [], 'Settings says no save beside memory or session')

    await pause(page, stub, screen)

    // Settings' looks at rest, against the theme: the title, each section,
    // its card and its groups, the headings, Appearance's segments, the
    // models' selects, the context's bar and the week's, the pills, the
    // switches, one on and one off, and the shell's warning; read once the
    // permissions are read and the kit's transitions have ended.
    await page.waitForSelector('[data-testid=every-shell-command]:not([aria-disabled])')
    await sleep(300)
    assert.deepEqual(await page.evaluate(settingsLook), [], `${label}: Settings at rest`)
    assert.deepEqual(await page.$eval('[data-testid=context-bar]', barLook, { filled: 18 }), [], `${label}: the context's bar`)
    assert.deepEqual(await page.$eval('[data-testid=usage-bar]', barLook, { filled: 24 }), [], `${label}: the week's bar`)
    for (const select of ['#model-conversation', '#model-memory']) assert.deepEqual(await page.$eval(select, selectLook, 'rest'), [], `${label}: ${select} at rest`)
    assert.deepEqual(await page.$eval('[data-testid=shell-risk]', alertLook, { role: 'note', fill: 'destructive-subtle', edge: null, icon: 'destructive' }), [], `${label}: the shell's warning, a soft red band`)
    for (const pill of ['[data-testid=grant-remove]', '#open-log']) assert.deepEqual(await page.evaluate(faceLook, pill, 'rest'), [], `${label}: ${pill} at rest`)
    assert.deepEqual(await page.$eval('[data-testid=every-shell-command]', switchLook, 'off'), [], `${label}: the switch off`)
    assert.deepEqual(await page.$eval('#paced-bubbles', switchLook, 'on'), [], `${label}: the pause's switch on`)
    // Each control focused by the keyboard, ringed by the theme's ring.
    await page.focus('#settings-agent')
    await page.keyboard.press('Tab')
    await sleep(300)
    assert.equal(await page.evaluate(() => document.activeElement.id), 'paced-bubbles', 'Tab goes from the agent\'s heading, past the portrait and the name, to the pause between messages')
    await page.keyboard.press('Tab')
    await sleep(300)
    assert.equal(await page.evaluate(() => document.activeElement.id), 'model-conversation', 'and then to the first model')
    assert.deepEqual(await page.$eval('#model-conversation', selectLook, 'focused'), [], `${label}: the model's select, focused`)
    for (const control of ['[data-testid=grant-remove]', '#open-log']) {
      await focusByKeyboard(page, control)
      assert.deepEqual(await page.evaluate(faceLook, control, 'focused'), [], `${label}: ${control}, focused`)
    }
    await focusByKeyboard(page, '[data-testid=every-shell-command]')
    assert.deepEqual(await page.$eval('[data-testid=every-shell-command]', switchLook, 'focused'), [], `${label}: the switch, focused`)
    await page.evaluate(() => document.activeElement?.blur())

    await screen('01-top', 'Settings, at its top')
    await throughSettings(page, screen, '02-whole', 'Settings', viewport)

    // Appearance: the other theme, on a system in this one, applied at
    // once, kept, and measured.
    assert.deepEqual(await appearance(page), { checked: 'system', theme: null, kept: null, ground: GROUND[theme] })
    await page.click(`#appearance-${other}`)
    await page.waitForFunction((chosen) => document.documentElement.getAttribute('data-theme') === chosen, {}, other)
    assert.deepEqual(await appearance(page), { checked: other, theme: other, kept: other, ground: GROUND[other] })
    await page.$eval('#settings-section-you', (section) => section.scrollIntoView({ block: 'start' }))
    await screen(`06-appearance-${other}`, `Settings in ${other}, chosen on a system in ${theme}`)
    await throughSettings(page, screen, `07-whole-${other}`, `Settings in ${other}`, viewport)
    // The same theme as the system: the same ground.
    await page.click(`#appearance-${theme}`)
    await page.waitForFunction((chosen) => document.documentElement.getAttribute('data-theme') === chosen, {}, theme)
    assert.deepEqual(await appearance(page), { checked: theme, theme, kept: theme, ground: GROUND[theme] })
    // System: forgotten, and the system followed, now and as it changes.
    await page.click('#appearance-system')
    await page.waitForFunction(() => !document.documentElement.hasAttribute('data-theme'))
    assert.deepEqual(await appearance(page), { checked: 'system', theme: null, kept: null, ground: GROUND[theme] })
    await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: other }])
    await page.waitForFunction((ground) => getComputedStyle(document.body).backgroundColor === ground, { polling: 50 }, GROUND[other])
    await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
    await page.waitForFunction((ground) => getComputedStyle(document.body).backgroundColor === ground, { polling: 50 }, GROUND[theme])
    // A choice holds while the system changes.
    await page.click(`#appearance-${other}`)
    await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: other }])
    await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
    await sleep(100)
    assert.equal(await page.evaluate(() => getComputedStyle(document.body).backgroundColor), GROUND[other], 'a choice holds whatever the system says')
    // By the keyboard: the arrow keys move along the three.
    await page.focus(`#appearance-${other}`)
    await page.keyboard.press(other === 'dark' ? 'ArrowLeft' : 'ArrowRight')
    await page.waitForFunction((chosen) => document.documentElement.getAttribute('data-theme') === chosen, {}, other === 'dark' ? 'light' : 'dark')
    await sleep(300)
    assert.ok(await page.evaluate(() => getComputedStyle(document.activeElement).outlineStyle === 'solid' && document.activeElement.getAttribute('role') === 'radio'), 'the choice with the keyboard’s focus is ringed')
    await screen('06b-appearance-by-keyboard', 'Appearance, by the keyboard', '[data-testid=appearance]')
    await page.click('#appearance-system')
    await page.waitForFunction(() => !document.documentElement.hasAttribute('data-theme'))

    // The Log: the sentences of the memory's calls, in their words, with
    // no save beside memory or session.
    stub.keepEntries([
      { component: 'wrap_up', name: 'ran', level: 'info', fields: { caller: 'api_server' } },
      { component: 'wrap_up', name: 'memory.begin_consolidation', level: 'info' },
      { component: 'api_server', name: 'memory.failed_consolidations', level: 'info', fields: { count: 1 } },
      { component: 'api_server', name: 'memory.consolidation_state', level: 'info', fields: { wrapped: true, result: 'pending' } },
      { component: 'api_server', name: 'memory.retry_consolidation', level: 'info', fields: { retried: true } },
    ])
    await page.$eval('[data-testid=settings-page]', (scroller) => scroller.scrollTo(0, scroller.scrollHeight))
    await page.click('#open-log')
    await page.waitForSelector('[data-testid=log] [data-testid=log-entry-row]')
    await page.select('#log-level', 'debug')
    for (const said of [
      'Closed the session at your request.',
      'Started updating memory from the session.',
      'Read the sessions whose memory update failed: 1.',
      'Checked the memory update of a session: in progress.',
      'Retried the memory update of a session.',
    ]) {
      await waitText(page, '[data-testid=entry-says]', said)
    }
    const logText = await page.$$eval('[data-testid=entry-says]', (each) => each.map((says) => says.textContent).join(' '))
    assert.deepEqual(savesMemory(logText), [], 'the Log says no save beside memory or session')
    await screen('08-log', 'the Log of the memory’s calls')
    // Back from the Log: its section open, and it alone, and "View log" in
    // view with the focus on it.
    await page.click('#back-to-conversation')
    await page.waitForSelector('#open-log')
    await sleep(150)
    assert.deepEqual(
      await page.evaluate(() => {
        const button = document.getElementById('open-log').getBoundingClientRect()
        const box = document.querySelector('[data-testid=settings-page]').getBoundingClientRect()
        return { focus: document.activeElement?.id, inView: button.top >= window.e2e.topEdge() && button.bottom <= box.bottom }
      }),
      { focus: 'open-log', inView: true },
      'back from the Log, Settings is where the user was',
    )
    assert.deepEqual(await opened(page), ['log'], 'back from the Log, the Log alone is open')
    await screen('08b-back-from-log', 'Settings, back from the Log')
    // Settings opened anew, once the user has left it from there.
    await page.click('#back-to-conversation')
    await page.waitForSelector('#open-settings')
    await page.click('#open-settings')
    await page.waitForFunction(() => document.activeElement?.id === 'settings-title')
    assert.deepEqual(await opened(page), [], 'opened anew after a visit to the Log, Settings has every section closed')
    return lowest
  } finally {
    await page.close().catch(() => undefined)
    await context.close().catch(() => undefined)
    await stub.stop()
  }
}

// Which sections are open, by their keys, as their buttons say and as what
// they hold is drawn.
function opened(page) {
  return page.$$eval('[data-testid=settings-section]', (sections) =>
    sections
      .filter((section) => {
        const says = section.querySelector('h2 > button').getAttribute('aria-expanded') === 'true'
        const drawn = section.querySelector('[data-slot=collapsible-content]').getBoundingClientRect().height > 0
        if (says !== drawn) throw new Error(`${section.id} says ${says}, and is drawn ${drawn}`)
        return drawn
      })
      .map((section) => section.id.replace('settings-section-', '')),
  )
}

// Until nothing in Settings is moving.
function settled(page) {
  return page.waitForFunction(() => document.querySelector('[data-testid=settings-panel]').getAnimations({ subtree: true }).every((each) => each.playState === 'finished'))
}

// "Pause between messages", directly under the agent's name and on: turned
// off, held at the choice while the server is slow, and the server told;
// refused, back to what the server holds, with the reason under it; and on
// again.
async function pause(page, stub, screen) {
  const seen = () =>
    page.$eval('#paced-bubbles', (row) => ({
      on: row.getAttribute('aria-checked'),
      state: row.querySelector('[data-slot=switch-state]').textContent.trim(),
      held: row.getAttribute('aria-disabled'),
      focused: document.activeElement === row,
      says: document.querySelector('[data-testid=pause] [role=alert]')?.textContent.trim() ?? null,
    }))
  const under = await page.$eval('[data-testid=profile]', (profile) => [...profile.nextElementSibling.querySelectorAll('[data-slot=switch-label], [data-testid=settings-says]')].map((words) => words.textContent.trim()))
  assert.deepEqual(under, ['Pause between messages', 'Replies arrive one message at a time, as a person would send them.'], 'the pause stands directly under the agent’s name')
  const ON = { on: 'true', state: 'On', held: null, focused: true, says: null }
  const OFF = { ...ON, on: 'false', state: 'Off' }
  stub.state.paced.delay = 600
  await page.focus('#paced-bubbles')
  await page.click('#paced-bubbles')
  await page.waitForSelector('#paced-bubbles[aria-busy=true]')
  assert.deepEqual(await seen(), { ...OFF, held: 'true' }, 'at the choice, and held, while the server has not answered')
  await screen('02a-pause-held', 'the pause, held', '[data-testid=pause]')
  await page.waitForSelector('#paced-bubbles:not([aria-busy])')
  assert.deepEqual([await seen(), stub.state.paced.on], [OFF, false], 'off, here and on the server')
  await screen('02b-pause-off', 'the pause, off', '[data-testid=pause]')
  stub.state.paced.delay = 0
  stub.state.paced.refused = { status: 500, error: 'settings_unreadable', message: 'The settings file cannot be read.' }
  refuse(500, '/api/paced-bubbles')
  await page.click('#paced-bubbles')
  await page.waitForSelector('[data-testid=pause] [role=alert]')
  const refused = await seen()
  assert.deepEqual({ ...refused, says: null }, OFF, 'refused, it is as the server holds it')
  assert.ok(refused.says, 'and says why')
  await screen('02c-pause-refused', 'the pause, refused', '[data-testid=pause]')
  stub.state.paced.refused = null
  await page.click('#paced-bubbles')
  await page.waitForFunction(() => !document.querySelector('#paced-bubbles[aria-busy], [data-testid=pause] [role=alert]'))
  assert.deepEqual([await seen(), stub.state.paced.on], [ON, true], 'on again, here and on the server')
  await page.evaluate(() => document.activeElement?.blur())
}

function appearance(page) {
  return page.evaluate((key) => ({
    checked: document.querySelector('[data-testid=appearance] [role=radio][aria-checked=true]')?.getAttribute('value') ?? null,
    theme: document.documentElement.getAttribute('data-theme'),
    kept: localStorage.getItem(key),
    ground: getComputedStyle(document.body).backgroundColor,
  }), KEY)
}

// The App loaded with a choice kept and the system in a theme: what the
// root and the page's color-scheme said when the body began, which is
// before anything of the page could be drawn, and the background of the
// first frame.
async function firstPaint(system, choice) {
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
  await stub.start()
  const context = await browser.createBrowserContext()
  const page = await newPage(context, PHONE, system, `first paint ${choice} on ${system}`)
  try {
    await page.goto(stub.url, { waitUntil: 'networkidle0' })
    await page.evaluate((key, choice) => (choice === 'system' ? localStorage.removeItem(key) : localStorage.setItem(key, choice)), KEY, choice)
    await page.evaluateOnNewDocument(() => {
      const seen = {}
      window.__seen = seen
      const look = () => ({
        theme: document.documentElement?.getAttribute('data-theme') ?? null,
        scheme: document.querySelector('meta[name="color-scheme"]')?.getAttribute('content') ?? null,
      })
      new MutationObserver((changes, observer) => {
        for (const change of changes) {
          for (const node of change.addedNodes) {
            if (node.nodeName === 'BODY' && !seen.body) {
              seen.body = look()
              observer.disconnect()
            }
          }
        }
      }).observe(document, { childList: true, subtree: true })
      requestAnimationFrame(() => {
        seen.frame = { ...look(), ground: getComputedStyle(document.body ?? document.documentElement).backgroundColor }
      })
    })
    await page.reload({ waitUntil: 'networkidle0' })
    await page.waitForFunction(() => window.__seen?.frame, { polling: 50 })
    const seen = await page.evaluate(() => window.__seen)
    const shown = choice === 'system' ? system : choice
    assert.deepEqual(
      seen,
      {
        body: { theme: choice === 'system' ? null : choice, scheme: choice === 'system' ? 'light dark' : choice },
        frame: { theme: choice === 'system' ? null : choice, scheme: choice === 'system' ? 'light dark' : choice, ground: GROUND[shown] },
      },
      `${choice} on a system in ${system}`,
    )
    // The browser's colour for its own bar: the chosen theme's alone holds.
    const colours = await page.$$eval('meta[name="theme-color"]', (metas) => metas.map((meta) => meta.getAttribute('media')))
    assert.deepEqual(colours, choice === 'system' ? ['(prefers-color-scheme: light)', '(prefers-color-scheme: dark)'] : choice === 'light' ? ['all', 'not all'] : ['not all', 'all'])
    await page.waitForSelector('#composer-text')
    assert.equal(await page.evaluate(() => getComputedStyle(document.body).backgroundColor), GROUND[shown])
    assert.deepEqual(heard, [])
    return { body: seen.body.theme ?? 'none', ground: seen.frame.ground }
  } finally {
    await page.close().catch(() => undefined)
    await context.close().catch(() => undefined)
    await stub.stop()
  }
}

// A theme chosen on a system in the other: the first start's screen and the
// Log, each in the chosen theme, measured.
async function elsewhere(chosen) {
  const system = chosen === 'light' ? 'dark' : 'light'
  const label = `${chosen} chosen on ${system}`
  const lowest = { contrast: 99, contrastWhere: '', control: '', controlArea: Infinity }
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = structuredClone(fixtures.names_unconfirmed)
  await stub.start()
  const context = await browser.createBrowserContext()
  const page = await newPage(context, PHONE, system, label)
  const screen = measurer(page, label, lowest)
  try {
    await page.goto(stub.url, { waitUntil: 'networkidle0' })
    await page.evaluate((key, choice) => localStorage.setItem(key, choice), KEY, chosen)
    await page.reload({ waitUntil: 'networkidle0' })
    await page.waitForSelector('[data-testid=names-form] form')
    assert.equal(await page.evaluate(() => getComputedStyle(document.body).backgroundColor), GROUND[chosen], 'the first start holds the choice')
    await screen('09-first-start', 'the first start')
    stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
    stub.state.messages = [{ id: 'first_words', sender: 'agent', text: 'Good evening, Ines. I’m Rowan.', time: new Date().toISOString() }]
    stub.keepEntries([{ component: 'wrap_up', name: 'memory.begin_consolidation', level: 'info' }])
    await page.reload({ waitUntil: 'networkidle0' })
    await page.waitForSelector('#composer-text')
    await page.click('#open-settings')
    await openSections(page, 'session', 'log')
    // With no reading of the account's usage yet, the week's bar is an
    // empty track; its sentence, and the context's with no numbers yet, are
    // for a screen reader alone.
    assert.deepEqual(await page.$eval('#settings-section-session [data-testid=usage-bar]', barLook, { value: null, filled: 0 }), [], 'with no reading, the week’s bar is an empty track')
    assert.deepEqual(
      await page.$eval('#settings-section-session [data-testid=usage-bar]', (bar) => [...bar.querySelectorAll('span')].map((words) => [words.textContent, window.e2e.unseen(words)])),
      [['Weekly usage', false], ['No reading yet', true]],
      'with no reading, the week’s sentence is kept from the eye',
    )
    assert.equal(await page.$eval('#settings-section-session [data-testid=context-bar] [data-testid=meter-bar-says]', (says) => window.e2e.unseen(says)), true, 'with no numbers, the context’s sentence is kept from the eye')
    await page.$eval('[data-testid=settings-page]', (scroller) => scroller.scrollTo(0, scroller.scrollHeight))
    await page.click('#open-log')
    await page.waitForSelector('[data-testid=log] [data-testid=log-entry-row]')
    assert.equal(await page.evaluate(() => getComputedStyle(document.body).backgroundColor), GROUND[chosen], 'the Log holds the choice')
    await screen('10-log', 'the Log')
    return lowest
  } finally {
    await page.close().catch(() => undefined)
    await context.close().catch(() => undefined)
    await stub.stop()
  }
}

// A browser that refuses the page its storage, as one with site data
// blocked does: a choice applies at once, and a line under Appearance says
// that it lasts until the page is closed; Settings opened again shows the
// look the page has, with the line; System, which such a storage keeps,
// takes the line away.
async function unkept(theme) {
  const label = `unkept ${theme}`
  const lowest = { contrast: 99, contrastWhere: '', control: '', controlArea: Infinity }
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
  stub.state.messages = [{ id: 'first_words', sender: 'agent', text: 'Good evening, Ines. I’m Rowan.', time: new Date().toISOString() }]
  await stub.start()
  const context = await browser.createBrowserContext()
  const page = await newPage(context, PHONE, theme, label)
  const screen = measurer(page, label, lowest)
  const other = theme === 'light' ? 'dark' : 'light'
  const LINE = 'This device could not keep the choice. It lasts until this page is closed.'
  const seen = () =>
    page.evaluate(() => ({
      theme: document.documentElement.getAttribute('data-theme'),
      checked: document.querySelector('[data-testid=appearance] [role=radio][aria-checked=true]')?.getAttribute('value') ?? null,
      line: document.getElementById('appearance-unkept')?.textContent ?? null,
    }))
  try {
    await page.evaluateOnNewDocument(() => {
      Object.defineProperty(window, 'localStorage', {
        configurable: true,
        get() {
          throw new DOMException('The page has no access to storage.', 'SecurityError')
        },
      })
    })
    await page.goto(stub.url, { waitUntil: 'networkidle0' })
    await page.waitForSelector('#composer-text')
    await page.click('#open-settings')
    await openSections(page, 'you')
    assert.deepEqual(await seen(), { theme: null, checked: 'system', line: null })
    const toAppearance = () => page.$eval('#settings-section-you', (section) => section.scrollIntoView({ block: 'start' }))
    await toAppearance()
    await page.click(`#appearance-${other}`)
    await page.waitForSelector('#appearance-unkept')
    assert.deepEqual(await seen(), { theme: other, checked: other, line: LINE })
    await screen('11-unkept', 'a choice not kept')
    await page.click('#back-to-conversation')
    await page.waitForSelector('#composer-text')
    await page.click('#open-settings')
    await openSections(page, 'you')
    assert.deepEqual(await seen(), { theme: other, checked: other, line: LINE }, 'Settings opened again shows the look the page has, and the line')
    await toAppearance()
    await page.click('#appearance-system')
    await page.waitForFunction(() => !document.getElementById('appearance-unkept'))
    assert.deepEqual(await seen(), { theme: null, checked: 'system', line: null })
    return lowest
  } finally {
    await page.close().catch(() => undefined)
    await context.close().catch(() => undefined)
    await stub.stop()
  }
}


function sleep(milliseconds) {
  return new Promise((resolve) => setTimeout(resolve, milliseconds))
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
