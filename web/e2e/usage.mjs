// The week's tile on the dashboard, and its bar in Settings, through what may
// come between two looks at them: the built App against the stub, in
// headless Chrome, at a phone's size, 390 by 844 points at a scale of 3, and
// a desktop's, 1280 by 800, each in light and in dark. In each state the
// dashboard is opened from the conversation, and then Settings, and its bar
// says what the tile does.
//
// 1. A provider that reports the account's usage and has not yet: at the
//    App's first start as the names are confirmed and at any other, the tile
//    says that there is no reading and the bar is empty, a screen reader
//    hearing "No reading yet" of it; opened with a reading, each is filled to
//    it, and an update of the memory, which begins a new session, and a reload
//    after it leave it so.
// 2. A reading whose reset passes while the dashboard is open is read again,
//    within the half minute at which the App reads its clock, and is then
//    none, on the tile and in Settings; and so after a reload.
// 3. A provider that reports no usage: no reading on the tile, and no bar.
// 4. A server from before it said whether the provider reports the usage:
//    the tile and the bar with its reading, and no bar without one.
//
// Each state is measured by audit(), as files-view.mjs measures its own. That a
// reply's end changes the tile with no reload is live.mjs's, on a server with
// a stream of notices, which the stub has not; and how the tile looks, and how
// it is heard, are the kit's drive's, and how the bar looks, settings.mjs's and
// the kit's drive's.
// A picture of the tile in each state, and of the bar's card, goes to
// E2E_SHOTS, or to e2e/shots. Run after `npm run build`: node e2e/usage.mjs.

import { readFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { launchChrome } from './chrome.mjs'
import { FREE, QUIET, TAKES, listen, measure, openSections, quiet } from './drive.mjs'
import { SHOTS } from './shots.mjs'
import { createStub } from './stub.mjs'
import { frames } from './top-look.mjs'

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

const HERE = path.dirname(fileURLToPath(import.meta.url))
const APP = path.resolve(HERE, '../../src/theophilus/app_files')
const fixtures = JSON.parse(await readFile(path.join(HERE, 'fixtures.json'), 'utf8'))
const PHONE = { width: 390, height: 844, deviceScaleFactor: 3, isMobile: true, hasTouch: true }
const DESKTOP = { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false, hasTouch: false }
const MODES = [
  { size: 'phone', viewport: PHONE, theme: 'light' },
  { size: 'phone', viewport: PHONE, theme: 'dark' },
  { size: 'desktop', viewport: DESKTOP, theme: 'light' },
  { size: 'desktop', viewport: DESKTOP, theme: 'dark' },
]
const DAY = 24 * 60 * 60 * 1000
// The App reads its clock every 30 seconds, and a little more is allowed.
const TICK = 35000

const at = (ms) => new Date(Date.now() + ms).toISOString().replace(/\.\d+Z$/, 'Z')
const week = (used, left = 3 * DAY) => ({ window: 604800, used, resets_at: at(left) })

// What is drawn of the week in each state: the tile, and the bar.
const FILLED = (percent) => ({ tile: `${percent}%, filled to ${percent}`, bar: `Weekly usage ${percent}%, filled to ${percent}` })
const EMPTY = { tile: 'No reading yet.', bar: 'Weekly usage, empty, heard as "No reading yet"' }
const NONE = { tile: 'No reading yet.', bar: 'no bar' }

const results = []
function record(name, ok, detail) {
  results.push({ name, ok })
  console.log(`${ok ? 'pass' : 'FAIL'}: ${name}${detail && !ok ? ` (${detail})` : ''}`)
}

const { browser, close: closeChrome } = await launchChrome('theophilus-usage')

// Runs in the page: the week's tile as it is drawn, what it says first and how
// much of its share is filled, or that there is none.
function tileDrawn() {
  const lead = document.querySelector('[data-testid=dashboard-view] [data-panel=usage] [data-testid=tile-lead]')
  if (!lead) return 'no tile'
  const words = lead.innerText.trim().split('\n')[0].trim()
  const share = lead.querySelector('[data-slot=progress]')
  if (!share) return words
  const filled = share.querySelector('[data-slot=progress-indicator]')
  return `${words}, ${filled ? `filled to ${parseFloat(getComputedStyle(filled).strokeDasharray)}` : 'empty'}`
}

// The tile once it is drawn as `meant`, or as it is when that does not come in
// `within` ms.
async function tileOnce(page, meant, within) {
  for (const until = Date.now() + within; ; await sleep(50)) {
    const drawn = await page.evaluate(tileDrawn)
    if (drawn === meant || Date.now() > until) return drawn
  }
}

// Runs in the page: the week's bar in Settings as it is drawn, its words,
// how much of it is filled, and what of it is heard alone; or that there is
// none.
function barDrawn() {
  const bar = document.querySelector('#settings-section-session [data-testid=usage-bar]')
  if (!bar) return 'no bar'
  const words = [...bar.querySelectorAll('[data-testid^=meter-bar-]:not(rect)')]
  const said = (seen) => words.filter((part) => window.e2e.unseen(part) !== seen).map((part) => part.textContent.trim()).join(' ')
  const [track, fill] = bar.querySelectorAll('rect')
  if (!track || window.e2e.unseen(bar)) return `${said(true)}, not drawn`
  return `${said(true)}, ${fill ? `filled to ${fill.getAttribute('width')}` : 'empty'}${said(false) && `, heard as "${said(false)}"`}`
}

// The App opened on a stub whose conversation has begun, `state` over it,
// and, by `reached`, brought to its conversation where it opens elsewhere.
async function opened(mode, state, reached) {
  const stub = createStub({ root: APP, fixtures })
  Object.assign(stub.state, {
    names: { confirmed: true, agent: 'Rowan', user: 'Ines' },
    session: 'usage-session',
    messages: [
      { id: 'm1', sender: 'user', text: 'When does the market open?', time: at(-20 * 60000) },
      { id: 'm1', sender: 'agent', text: 'At seven, every day but Sunday.', time: at(-19 * 60000) },
    ],
    context: { tokens: 34000, window: 200000 },
    memory: { latest: 'done', updated_at: at(-8 * 60 * 60000), day_start_hour: 4, next_update_at: null },
    ...state,
  })
  stub.state.models.chosen = { conversation: 'opus' }
  const url = await stub.start()
  const context = await browser.createBrowserContext()
  const page = await context.newPage()
  await listen(page, { label: `${mode.size}, ${mode.theme}` })
  await measure(page)
  await page.emulate({ viewport: mode.viewport, userAgent: await browser.userAgent() })
  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: mode.theme }])
  // Its button there, and what the App opened with drawn, before which nobody
  // presses it.
  const ready = async () => {
    await page.waitForSelector('#open-dashboard')
    await frames(page)
  }
  await page.goto(url, { waitUntil: 'load' })
  await reached(page)
  await ready()

  return {
    page,
    stub,
    reload: async () => {
      await page.reload({ waitUntil: 'load' })
      await ready()
    },
    // The tile once it is `meant`, or as it is when that does not come in
    // `within` ms, on the dashboard, which is opened for it where it is not
    // open; then the state's measures, and its picture; and then the same of
    // the bar, in Settings. Each is left again.
    shows: async (what, meant, within = 5000) => {
      await page.$eval('#open-dashboard', (button) => document.querySelector('[data-testid=dashboard-view]') || button.click())
      const found = await tileOnce(page, meant.tile, within)
      const audit = await page.evaluate(() => window.e2e.audit())
      const problems = [found === meant.tile ? null : `it is ${found}`, ...audit.problems].filter(Boolean)
      record(`${mode.size}, ${mode.theme}: ${what}: ${meant.tile}`, problems.length === 0, problems.join(' | '))
      await (await page.$('[data-testid=dashboard-view] [data-panel=usage]')).screenshot({ path: path.join(SHOTS, `${what}, ${mode.size}, ${mode.theme}.png`) })
      // Neither view takes a press as it has only just come.
      await sleep(TAKES)
      await page.click('[data-testid=dashboard-back]')
      await page.waitForFunction(() => document.activeElement?.id === 'open-dashboard')
      await sleep(TAKES)

      await page.click('#open-settings')
      await openSections(page, 'session')
      await page.$eval('#settings-section-session', (section) => section.scrollIntoView())
      const bar = await page.evaluate(barDrawn)
      const inSettings = await page.evaluate(() => window.e2e.audit())
      const wrong = [bar === meant.bar ? null : `it is ${bar}`, ...inSettings.problems].filter(Boolean)
      record(`${mode.size}, ${mode.theme}: ${what}, in Settings: ${meant.bar}`, wrong.length === 0, wrong.join(' | '))
      await (await page.$('#settings-section-session')).screenshot({ path: path.join(SHOTS, `${what}, in Settings, ${mode.size}, ${mode.theme}.png`) })
      await page.click('#back-to-conversation')
      await ready()
    },
    close: async () => {
      await context.close()
      await stub.stop()
    },
  }
}

// One journey, its App closed whatever comes of it.
async function journey(mode, state, walk, reached = async () => {}) {
  const app = await opened(mode, state, reached)
  try {
    await walk(app)
  } catch (error) {
    record(`${mode.size}, ${mode.theme}: the journey ran to its end`, false, String(error?.stack ?? error))
  } finally {
    await app.close()
  }
}

try {
  for (const mode of MODES) {
    // 1. Not yet reported, then reported, and through an update.
    await journey(mode, {}, async ({ page, stub, reload, shows }) => {
      await shows('before any run has reported it', EMPTY)
      stub.state.usage = week(0.37)
      await reload()
      await shows('once a run has reported it', FILLED(37))
      await page.click(`#update-now${FREE}`)
      await page.waitForSelector('#update-question')
      await page.click(`#update-go${FREE}`)
      await page.waitForFunction(() => !document.querySelector('#update-question'), { timeout: 5000 })
      record(`${mode.size}, ${mode.theme}: the update began a new session`, stub.state.session === null, String(stub.state.session))
      await shows('after an update of the memory', FILLED(37))
      await reload()
      await shows('after the update and a reload', FILLED(37))
    })

    // 3. A provider that reports none.
    await journey(mode, { reportsUsage: false }, async ({ shows }) => {
      await shows('with a provider that reports no usage', NONE)
    })

    // 4. A server from before the word.
    await journey(mode, { reportsUsage: undefined, usage: week(0.24) }, async ({ stub, reload, shows }) => {
      await shows('an older server with a reading', FILLED(24))
      stub.state.usage = null
      await reload()
      await shows('an older server with none', NONE)
    })
  }

  // 1. At the first start, on a phone.
  await journey(MODES[0], { names: { confirmed: false, agent: 'Theo', user: null }, session: null, messages: [], context: { tokens: null, window: null } }, async ({ shows }) => {
    await shows('at the first start, the names just confirmed', EMPTY)
  }, async (page) => {
    await page.waitForSelector('#name-agent')
    await page.type('#name-agent', 'Rowan')
    await page.type('#name-user', 'Ines')
    await page.click('[data-testid=names-form] button[type=submit]')
  })

  // 2. The reset passes while the App is open: one wait, on a phone.
  await journey(MODES[0], { usage: week(0.93, 20000) }, async ({ page, stub, reload, shows }) => {
    await shows('before its reset', FILLED(93))
    await page.click('#open-dashboard')
    const found = await tileOnce(page, FILLED(93).tile, 5000)
    record('phone, light: the dashboard is open, and the week filled, before its reset', found === FILLED(93).tile && Date.now() < new Date(stub.state.usage.resets_at).getTime(), found)
    await shows('once its reset has passed', EMPTY, 20000 + TICK)
    await reload()
    await shows('after its reset and a reload', EMPTY)
  })
  record(QUIET, quiet().length === 0, quiet().join(' | '))
} catch (error) {
  record('the drive ran to its end', false, String(error?.stack ?? error))
} finally {
  await closeChrome()
}

const failed = results.filter((result) => !result.ok)
console.log(`${results.length - failed.length} passed, ${failed.length} failed`)
process.exit(failed.length ? 1 : 0)
