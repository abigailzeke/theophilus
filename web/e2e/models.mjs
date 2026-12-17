// The end-to-end test of the Models group: the
// built App, served by the stub with the models' two routes, driven in
// headless Chrome at a phone's size, 390 by 844 points at a scale of 2,
// and at a laptop's, 1280 by 800, in light and in dark. In Settings it
// checks the group's two rows, the conversation and the memory, with
// Default, with Default and what it means on this deployment, with a
// choice and the model each last ran on; a change saved at once, saying
// so; the line under a row on Fable; and the group read again each time
// Settings is shown. In the conversation it checks a message refused for
// its model, and the same message sent again; and in the Log, the new
// calls' sentences. At each screen it measures the contrast of every piece
// of text against what is behind it, and fails below 4.5 to 1, the size of
// every control, and fails below 44 by 44 points, and the page's width,
// and it fails on any message in the browser's console. It writes a
// picture of the group and of the refused message, named by the moment,
// the size and the theme, to MODELS_SHOTS, or to e2e/shots.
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
const SHOTS = path.resolve(process.env.MODELS_SHOTS ?? path.join(HERE, 'shots'))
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

const OPTIONS = ['Default', 'Fable', 'Sonnet', 'Opus', 'Haiku']
const FABLE = 'Fable may be billed to usage credits, depending on your plan.'
const REFUSED = 'The model opus is not available. Choose another model in Settings, then resend.'
const MINUTE = 60 * 1000

const browserProfile = await mkdtemp(path.join(tmpdir(), 'theophilus-models-e2e-'))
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
    console.log(`passed: the models, ${variant.name} ${variant.theme}; lowest contrast ${lowest.contrast.toFixed(2)} (${lowest.contrastWhere}); smallest control ${lowest.control}`)
  }
} catch (error) {
  failed = true
  console.error(error)
} finally {
  await browser.close()
  await rm(browserProfile, { recursive: true, force: true })
}
console.log(`${passed} passed, ${failed ? 1 : 0} failed`)
process.exit(failed ? 1 : 0)

async function run({ name, viewport, theme }) {
  const problems = []
  const lowest = { contrast: 99, contrastWhere: '', control: '', controlArea: Infinity }
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
  const start = Date.now() - 20 * MINUTE
  const at = (minutes) => new Date(start + minutes * MINUTE).toISOString()
  stub.state.messages = [
    { id: 'first_words', sender: 'agent', text: 'Hello Ines, I’m Rowan. How would you like me to be?', time: at(0) },
    { id: 'a1', sender: 'user', text: 'Calm and brief, please.', time: at(1) },
    { id: null, sender: 'agent', text: 'Noted.', time: at(1.2) },
  ]
  await stub.start()

  const context = await browser.createBrowserContext()
  const page = await context.newPage()
  await page.emulate({ viewport, userAgent: await browser.userAgent() })
  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
  await page.evaluateOnNewDocument(() => {
    document.addEventListener('securitypolicyviolation', (event) => {
      console.error(`Content Security Policy refused ${event.blockedURI || 'inline'} under ${event.violatedDirective}`)
    })
  })
  page.on('console', (message) => problems.push(`${name} ${theme}, console ${message.type()}: ${message.text()}`))
  page.on('pageerror', (error) => problems.push(`${name} ${theme}, page error: ${error.message}`))

  // Measures the screen as it stands, and keeps a picture of the element
  // given, or of the window, or none.
  async function screen(shot, step, element = null) {
    if (shot) await sleep(250)
    const found = await page.evaluate(audit)
    assert.deepEqual(found.problems, [], `${name} ${theme}, ${step}`)
    assert.deepEqual(problems, [], `${name} ${theme}, ${step}: messages in the console`)
    if (found.lowest < lowest.contrast) {
      lowest.contrast = found.lowest
      lowest.contrastWhere = `${step}: ${found.lowestWhere}`
    }
    if (found.smallest && found.smallest.area < lowest.controlArea) {
      lowest.controlArea = found.smallest.area
      lowest.control = `${found.smallest.size} (${step}: ${found.smallest.what})`
    }
    if (!shot) return
    const file = path.join(SHOTS, `${shot}-${name}-${theme}.png`)
    if (element) await (await page.$(element)).screenshot({ path: file })
    else await page.screenshot({ path: file })
  }

  // The group as it stands: each row's label, line, options, the option
  // selected, the model last used, the line on Fable and its state.
  const group = () =>
    page.evaluate(() => ({
      heading: document.querySelector('#settings-models')?.textContent,
      rows: [...document.querySelectorAll('.model-row')].map((row) => {
        const select = row.querySelector('select')
        return {
          label: row.querySelector('label')?.textContent,
          says: row.querySelector('.settings-says')?.textContent,
          options: [...select.options].map((option) => option.textContent.trim()),
          selected: select.selectedOptions[0]?.textContent.trim(),
          last: row.querySelector('.model-last')?.textContent ?? null,
          fable: row.querySelector('.model-fable')?.textContent ?? null,
          state: row.querySelector('.model-state')?.textContent ?? null,
        }
      }),
      under: document.querySelector('.models-takes-effect')?.textContent ?? null,
      soon: document.body.textContent.includes('Coming in the next update.'),
    }))
  const reads = () => stub.log.filter((entry) => entry.method === 'GET' && entry.path === '/api/models').length
  async function openSettings() {
    await page.click('#open-settings')
    await page.waitForSelector('.model-row')
  }
  async function back() {
    await page.click('#back-to-conversation')
    await page.waitForSelector('#composer-text')
  }

  try {
    await page.goto(stub.url, { waitUntil: 'networkidle0' })
    await page.waitForSelector('#composer-text')
    // The conversation reads the models once as it opens,
    // for the model's name at its top.
    assert.equal(reads(), 1, 'the conversation reads the models once, for its top')

    // With Default: the two rows, each with its line, and the line under
    // the group.
    await openSettings()
    assert.equal(reads(), 2, 'Settings reads the models as it is shown')
    assert.deepEqual(await group(), {
      heading: 'Models',
      rows: [
        { label: 'Conversation', says: 'The agent’s replies.', options: OPTIONS, selected: 'Default', last: null, fable: null, state: null },
        { label: 'Memory updates', says: 'The model that updates memory. A more capable model writes more accurate memories.', options: OPTIONS, selected: 'Default', last: null, fable: null, state: null },
      ],
      under: 'Takes effect from the next reply or memory update.',
      soon: false,
    })
    await screen('01-models-default', 'the Models group with Default', 'section.models')

    // A choice and the model each last ran on, with Default saying what it
    // means on this deployment: read again as Settings is shown again.
    stub.state.models.chosen = { conversation: 'opus' }
    stub.state.models.defaults = { memory: 'haiku' }
    stub.state.models.used = { conversation: 'claude-opus-5-5', memory: 'claude-haiku-5-5' }
    await back()
    await openSettings()
    assert.equal(reads(), 3, 'Settings reads the models each time it is shown')
    const chosen = await group()
    assert.deepEqual(
      chosen.rows.map(({ options, selected, last, fable }) => ({ first: options[0], selected, last, fable })),
      [
        { first: 'Default', selected: 'Opus', last: 'Last used: claude-opus-5-5', fable: null },
        { first: 'Default (haiku)', selected: 'Default (haiku)', last: 'Last used: claude-haiku-5-5', fable: null },
      ],
    )
    await screen('02-models-choice-last-used', 'the Models group with a choice and the models last used', 'section.models')

    // A change, saved at once: saving, then saved.
    stub.state.models.delay = 800
    await page.select('#model-conversation', 'sonnet')
    await waitText(page, '#model-conversation ~ .model-state', 'Saving…')
    await waitText(page, '#model-conversation ~ .model-state', 'Saved.')
    assert.equal(stub.state.models.chosen.conversation, 'sonnet')
    const write = stub.log.filter((entry) => entry.method === 'PUT' && entry.path === '/api/models').at(-1)
    assert.deepEqual(write.body, { role: 'conversation', model: 'sonnet' })
    await screen(null, 'a model saved')
    await page.select('#model-memory', '')
    await waitText(page, '#model-memory ~ .model-state', 'Saved.')
    assert.equal(Object.hasOwn(stub.state.models.chosen, 'memory'), false, 'Default is saved as no model')
    stub.state.models.delay = 0

    // Fable: the line under its row, by its choice, and under the memory's
    // by the Fable model it last ran on.
    await page.select('#model-conversation', 'fable')
    await waitText(page, '#model-conversation ~ .model-state', 'Saved.')
    stub.state.models.used = { conversation: 'claude-opus-5-5', memory: 'claude-fable-5-2' }
    await back()
    await openSettings()
    const fable = await group()
    assert.deepEqual(fable.rows.map(({ selected, fable: line }) => [selected, line]), [
      ['Fable', FABLE],
      ['Default (haiku)', FABLE],
    ])
    await screen('03-models-fable', 'the Models group on Fable', 'section.models')
    await screen(null, 'Settings with the Models group')

    // A message refused for its model, and the same message sent again.
    await back()
    let firstId = null
    stub.script(async (turn) => {
      firstId = turn.id
      turn.record()
      turn.error('model_unavailable', 'The model opus is not available.')
    })
    stub.script(async (turn) => {
      assert.equal(turn.id, firstId, 'the message is sent again with the same ID')
      turn.record()
      turn.reply('The Uffizi opens at 8:15.', 2000, 200000)
    })
    await send(page, 'When does the Uffizi open?')
    await waitText(page, '.message-failure', REFUSED)
    assert.deepEqual(await page.$$eval('.message-failure button', (buttons) => buttons.map((button) => button.textContent.trim())), ['Resend'])
    await screen('04-message-refused-for-its-model', 'a message refused for its model')
    await clickButton(page, 'Resend')
    await waitText(page, '.bubble-agent', 'The Uffizi opens at 8:15.')
    assert.equal(await page.$('.message-failure'), null)

    // The log's sentences for the models' calls.
    stub.keepEntries([
      { component: 'api_server', name: 'provider.models', level: 'debug', fields: { count: 5 } },
      { component: 'user_settings', name: 'user_settings.set_model', level: 'info', fields: { caller: 'api_server', field: 'conversation', model: 'opus' } },
      { component: 'chat_turn', name: 'provider.submit', level: 'warning', outcome: 'ModelUnavailable', fields: { reason: 'model_unavailable' } },
    ])
    await openSettings()
    await page.click('#open-log')
    await page.waitForSelector('.log .entry')
    await page.select('#log-level', 'debug')
    await waitText(page, '.entry-says', 'Read the model choices: 5 choices.')
    await waitText(page, '.entry-says', 'The API server set the conversation model to opus.')
    await waitText(page, '.entry-says', 'Sending your message to the agent failed: the model is not available.')
    await screen(null, 'the log of the models')
    return lowest
  } finally {
    await page.close().catch(() => undefined)
    await context.close().catch(() => undefined)
    await stub.stop()
  }
}

// The measure of a screen, run in the page: its width; every piece of text
// against what is behind it; and every control's size, a box whose control
// is in a label measured by its label, and the control of a message, which
// is not drawn, left out.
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
  let smallest = null
  for (const control of document.querySelectorAll('button, input, textarea, summary, select')) {
    if (unseen(control)) continue
    const measuredBy = control.matches('input[type=checkbox], input[type=radio]') && control.closest('label') ? control.closest('label') : control
    const box = measuredBy.getBoundingClientRect()
    if (!box.width) continue
    const what = (control.getAttribute('aria-label') || control.textContent || control.placeholder || control.value || control.tagName).trim().slice(0, 30)
    if (!smallest || box.width * box.height < smallest.area) smallest = { area: box.width * box.height, size: `${Math.round(box.width)} by ${Math.round(box.height)}`, what }
    if (box.width < 44 - 0.5 || box.height < 44 - 0.5) problems.push(`a control of ${Math.round(box.width)} by ${Math.round(box.height)}: "${what}"`)
  }
  return { problems, lowest, lowestWhere, smallest }
}

function sleep(milliseconds) {
  return new Promise((resolve) => setTimeout(resolve, milliseconds))
}

async function send(page, text) {
  await page.click('#composer-text')
  await page.type('#composer-text', text)
  await page.click('[data-slot=composer-send]')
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

async function clickButton(page, text) {
  const button = await page.waitForSelector(`::-p-xpath(//button[normalize-space(.)="${text}"])`, { visible: true })
  await button.click()
}
