// The end-to-end test of the Models group: the
// built App, served by the stub with the models' two routes, driven in
// headless Chrome at a phone's size, 390 by 844 points at a scale of 2,
// and at a laptop's, 1280 by 800, in light and in dark. In Settings it
// checks the group's three rows, the conversation, the memory and the
// subagents, with Default, with Default and what it means on this
// deployment, with a choice and the model each last ran on; a change saved
// at once, saying so; the line under a row on Fable; a save that fails; and
// the group read again each time Settings is shown. The subagents' row is
// chosen, saved, refused, and read again after another device's change, and
// the menu under the message box stays the conversation's alone. Each
// model's field is held to A's
// look against the theme: at rest, focused by the keyboard, saved, and in
// error. In the conversation it checks a message refused for
// its model, and the same message sent again; and in the Log, the new
// calls' sentences. At each screen it measures the contrast of every piece
// of text against what is behind it, and fails below 4.5 to 1, the size of
// every control, and fails below 44 by 44 points, and the page's width,
// and it fails on any message in the browser's console. It writes a
// picture of the group and of the refused message, named by the moment,
// the size and the theme, to E2E_SHOTS, or to e2e/shots.
//
// Chrome is the one on this machine (CHROME_PATH), started headless with a
// profile of its own in a temporary folder; it opens no window.

import assert from 'node:assert/strict'
import { mkdtemp, readFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import puppeteer from 'puppeteer-core'
import { QUIET, heard, listen, measure, openSections, quiet, refuse } from './drive.mjs'
import { fieldErrorLook, selectLook } from './kit/controls.mjs'
import { SHOTS } from './shots.mjs'
import { createStub } from './stub.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const APP = path.resolve(HERE, '../../src/theophilus/app_files')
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
const REFUSED = 'Opus is not available. Choose another model, then resend.'
const MINUTE = 60 * 1000

const browserProfile = await mkdtemp(path.join(tmpdir(), 'theophilus-models-e2e-'))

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

async function run({ name, viewport, theme }) {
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
  await listen(page, { label: `${name} ${theme}` })
  await measure(page)

  // Measures the screen as it stands, and keeps a picture of the element
  // given, or of the window, or none.
  async function screen(shot, step, element = null) {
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
      rows: [...document.querySelectorAll('[data-testid=model-row]')].map((row) => {
        const select = row.querySelector('select')
        return {
          label: row.querySelector('label')?.textContent,
          says: row.querySelector('[data-testid=settings-says]')?.textContent,
          options: [...select.options].map((option) => option.textContent.trim()),
          selected: select.selectedOptions[0]?.textContent.trim(),
          last: row.querySelector('[data-testid=model-last]')?.textContent ?? null,
          fable: row.querySelector('[data-testid=model-fable]')?.textContent ?? null,
          state: row.querySelector('[data-testid=model-state]')?.textContent ?? null,
        }
      }),
      under: document.querySelector('[data-testid=models-takes-effect]')?.textContent ?? null,
      soon: document.body.textContent.includes('Coming in the next update.'),
    }))
  const reads = () => stub.log.filter((entry) => entry.method === 'GET' && entry.path === '/api/models').length
  async function openSettings() {
    await page.click('#open-settings')
    await page.waitForSelector('[data-testid=model-row]')
    await openSections(page, 'agent')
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

    // With Default: the three rows, each with its line, and the line under
    // the group.
    await openSettings()
    assert.equal(reads(), 2, 'Settings reads the models as it is shown')
    assert.deepEqual(await group(), {
      heading: 'Models',
      rows: [
        { label: 'Conversation', says: 'The agent’s replies.', options: OPTIONS, selected: 'Default', last: null, fable: null, state: null },
        { label: 'Memory updates', says: 'The model that updates memory. A more capable model writes more accurate memories.', options: OPTIONS, selected: 'Default', last: null, fable: null, state: null },
        { label: 'Subagents', says: 'Agents that the agent starts for parts of its work.', options: OPTIONS, selected: 'Default', last: null, fable: null, state: null },
      ],
      under: 'Takes effect from the next reply or memory update.',
      soon: false,
    })
    await screen('01-models-default', 'the Models group with Default', 'section[data-testid=models-group]')
    // The field at rest, and focused by the keyboard.
    await sleep(300)
    assert.deepEqual(await page.$eval('#model-conversation', selectLook, 'rest'), [], 'the field at rest')
    assert.equal(await page.$('[data-testid=model-row] [data-slot=field-error]'), null, 'no sentence in error at rest')
    await page.focus('#paced-bubbles')
    await page.keyboard.press('Tab')
    await sleep(300)
    assert.deepEqual(await page.$eval('#model-conversation', selectLook, 'focused'), [], 'the field focused by the keyboard')
    await screen('01b-models-focused', 'the Models group, a select focused', 'section[data-testid=models-group]')
    await page.evaluate(() => document.activeElement?.blur())

    // A choice and the model each last ran on, with Default saying what it
    // means on this deployment: read again as Settings is shown again.
    stub.state.models.chosen = { conversation: 'opus' }
    stub.state.models.defaults = { memory: 'haiku' }
    stub.state.models.used = { conversation: 'claude-opus-5-5', memory: 'claude-haiku-5-5', subagents: 'claude-sonnet-5-5' }
    await back()
    await openSettings()
    assert.equal(reads(), 3, 'Settings reads the models each time it is shown')
    const chosen = await group()
    assert.deepEqual(
      chosen.rows.map(({ options, selected, last, fable }) => ({ first: options[0], selected, last, fable })),
      [
        { first: 'Default', selected: 'Opus', last: 'Last used: claude-opus-5-5', fable: null },
        { first: 'Default (haiku)', selected: 'Default (haiku)', last: 'Last used: claude-haiku-5-5', fable: null },
        { first: 'Default', selected: 'Default', last: 'Last used: claude-sonnet-5-5', fable: null },
      ],
    )
    await screen('02-models-choice-last-used', 'the Models group with a choice and the models last used', 'section[data-testid=models-group]')

    // A change, saved at once: saving, then saved.
    stub.state.models.delay = 800
    await page.select('#model-conversation', 'sonnet')
    await waitText(page, '[data-testid=model-row]:has(#model-conversation) [data-testid=model-state]', 'Saving…')
    await waitText(page, '[data-testid=model-row]:has(#model-conversation) [data-testid=model-state]', 'Saved.')
    assert.equal(stub.state.models.chosen.conversation, 'sonnet')
    assert.deepEqual(await page.$eval('[data-testid=model-row]:has(#model-conversation) [data-testid=model-state]', savedLook), [], 'saved, with its check in the green')
    await screen('02b-models-saved', 'the Models group, a model saved', 'section[data-testid=models-group]')
    const write = stub.log.filter((entry) => entry.method === 'PUT' && entry.path === '/api/models').at(-1)
    assert.deepEqual(write.body, { role: 'conversation', model: 'sonnet' })
    await screen(null, 'a model saved')
    await page.select('#model-memory', '')
    await waitText(page, '[data-testid=model-row]:has(#model-memory) [data-testid=model-state]', 'Saved.')
    assert.equal(Object.hasOwn(stub.state.models.chosen, 'memory'), false, 'Default is saved as no model')
    stub.state.models.delay = 0

    // Fable: the line under its row, by its choice, and under the memory's
    // by the Fable model it last ran on.
    await page.select('#model-conversation', 'fable')
    await waitText(page, '[data-testid=model-row]:has(#model-conversation) [data-testid=model-state]', 'Saved.')
    stub.state.models.used = { conversation: 'claude-opus-5-5', memory: 'claude-fable-5-2' }
    await back()
    await openSettings()
    const fable = await group()
    assert.deepEqual(fable.rows.map(({ selected, fable: line }) => [selected, line]), [
      ['Fable', FABLE],
      ['Default (haiku)', FABLE],
      ['Default', null],
    ])
    await screen('03-models-fable', 'the Models group on Fable', 'section[data-testid=models-group]')
    await screen(null, 'Settings with the Models group')

    // A save the server refuses: the App's sentence under the select, red
    // with its icon, and the select showing again what the server holds,
    // its edge plain.
    const refuseSave = (request) => {
      if (request.isInterceptResolutionHandled()) return
      if (request.method() === 'PUT' && new URL(request.url()).pathname === '/api/models') request.respond({ status: 500, contentType: 'application/json', body: JSON.stringify({ error: 'failed', message: 'Something went wrong.' }) })
      else request.continue()
    }
    await page.setRequestInterception(true)
    page.on('request', refuseSave)
    refuse(500, '/api/models')
    await page.select('#model-conversation', 'haiku')
    await page.waitForSelector('[data-testid=model-row]:has(#model-conversation) [role=alert]')
    await sleep(300)
    assert.deepEqual(
      await page.$eval('[data-testid=model-row]:has(#model-conversation)', (row) => [row.querySelector('[role=alert]').textContent.trim(), row.querySelector('select').value]),
      ['Could not save the model.', 'fable'],
      'a save refused, said under the select, which shows what the server holds',
    )
    // In error: the App's sentence under the select, red with its icon,
    // and the select's edge plain, since it shows what the server holds.
    const row = '[data-testid=model-row]:has(#model-conversation)'
    assert.deepEqual(await page.$eval(`${row} [data-slot=field-error]`, fieldErrorLook), [], 'the field in error: its sentence')
    assert.deepEqual(await page.$eval('#model-conversation', selectLook, 'rest'), [], 'the field in error: its select plain')
    assert.ok(await page.$eval(row, (field) => field.querySelector('[data-slot=field-error]').getBoundingClientRect().top >= field.querySelector('select').getBoundingClientRect().bottom), 'the field in error: its sentence under the select')
    await screen('03b-models-not-saved', 'the Models group, a model not saved', 'section[data-testid=models-group]')

    // The subagents' row, refused as the other was; then chosen and saved,
    // with the line on Fable; and, chosen on another device meanwhile, read
    // again as the App and then Settings are shown again.
    const ofSubagents = '[data-testid=model-row]:has(#model-subagents)'
    refuse(500, '/api/models')
    await page.select('#model-subagents', 'opus')
    await page.waitForSelector(`${ofSubagents} [role=alert]`)
    assert.deepEqual(
      await page.$eval(ofSubagents, (row) => [row.querySelector('[role=alert]').textContent.trim(), row.querySelector('select').value]),
      ['Could not save the model.', ''],
      'the subagents’ model not saved, said under its own select',
    )
    page.off('request', refuseSave)
    await page.setRequestInterception(false)
    await page.select('#model-subagents', 'fable')
    await waitText(page, `${ofSubagents} [data-testid=model-state]`, 'Saved.')
    assert.deepEqual(stub.log.filter((entry) => entry.method === 'PUT' && entry.path === '/api/models').at(-1).body, { role: 'subagents', model: 'fable' })
    assert.equal((await group()).rows[2].fable, FABLE, 'the subagents on Fable')
    await screen('03c-models-subagents', 'the Models group, the subagents’ model saved', 'section[data-testid=models-group]')
    stub.state.models.chosen.subagents = 'haiku'
    await page.reload({ waitUntil: 'networkidle0' })
    await page.waitForSelector('#composer-text')
    assert.equal(await page.$eval('[data-testid=model-menu-trigger] bdi', (name) => name.textContent.trim()), 'Fable', 'the message box shows the conversation’s model')
    await openSettings()
    assert.equal((await group()).rows[2].selected, 'Haiku', 'another device’s choice of the subagents’ model')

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
    await waitText(page, '[data-testid=message-failure]', REFUSED)
    assert.deepEqual(await page.$$eval('[data-testid=message-failure] button', (buttons) => buttons.map((button) => button.textContent.trim())), ['Resend'])
    await screen('04-message-refused-for-its-model', 'a message refused for its model')
    await clickButton(page, 'Resend')
    await waitText(page, '[data-testid=agent-message] [data-testid=message-text]', 'The Uffizi opens at 8:15.')
    assert.equal(await page.$('[data-testid=message-failure]'), null)

    // The log's sentences for the models' calls.
    stub.keepEntries([
      { component: 'api_server', name: 'provider.models', level: 'debug', fields: { count: 5 } },
      { component: 'user_settings', name: 'user_settings.set_model', level: 'info', fields: { caller: 'api_server', field: 'conversation', model: 'opus' } },
      { component: 'chat_turn', name: 'provider.submit', level: 'warning', outcome: 'ModelUnavailable', fields: { reason: 'model_unavailable' } },
    ])
    await openSettings()
    await openSections(page, 'log')
    await page.click('#open-log')
    await page.waitForSelector('[data-testid=log] [data-testid=log-entry-row]')
    await page.select('#log-level', 'debug')
    await waitText(page, '[data-testid=entry-says]', 'Read the model choices: 5 choices.')
    await waitText(page, '[data-testid=entry-says]', 'The API server set the conversation model to opus.')
    await waitText(page, '[data-testid=entry-says]', 'Sending your message to the agent failed: the model is not available.')
    await screen(null, 'the log of the models')
    return lowest
  } finally {
    await page.close().catch(() => undefined)
    await context.close().catch(() => undefined)
    await stub.stop()
  }
}


// Runs in the page, on "Saved." under a model's select: medium, in the
// green of chosen marks, after its check, in the green too at A's stroke.
function savedLook(said) {
  const { colour } = window.e2e
  const style = getComputedStyle(said)
  const icon = said.querySelector('svg')
  const found = [said.textContent.trim(), style.color, style.fontWeight, icon ? getComputedStyle(icon).color : null, icon ? getComputedStyle(icon).strokeWidth : null]
  const green = colour('primary-text')
  return JSON.stringify(found) === JSON.stringify(['Saved.', green, '500', green, '1.75px']) ? [] : [`"Saved.": ${JSON.stringify(found)}`]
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

async function clickButton(page, text) {
  const button = await page.waitForSelector(`::-p-xpath(//button[normalize-space(.)="${text}"])`, { visible: true })
  await button.click()
}
