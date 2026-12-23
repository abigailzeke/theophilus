// The week's ring under the box, and its bar in Settings, through what may
// come between two looks at them: the built App against the stub, in
// headless Chrome, at a phone's size, 390 by 844 points at a scale of 3, and
// a desktop's, 1280 by 800, each in light and in dark. In each state
// Settings is opened from the conversation, and its bar says what the ring
// does.
//
// 1. A provider that reports the account's usage and has not yet: the App
//    opens with the ring already there, at its first start as the names are
//    confirmed and at any other, empty, "Week" beside it and no number, and
//    with the bar empty too, a screen reader hearing "No reading yet" of
//    it; opened with a reading, each is filled to it, and an update of the
//    memory, which begins a new session, and a reload after it leave it so.
// 2. A reading whose reset passes while the App is open empties the ring,
//    within the half minute at which the App reads its clock, and the bar,
//    and a reload draws both empty again.
// 3. A provider that reports no usage: no ring, and no bar.
// 4. A server from before it said whether the provider reports the usage:
//    the ring and the bar with its reading, and neither without one.
//
// Each state is measured by audit(), as files-view.mjs measures its own, and
// the row of the model and the rings stands on one line at each size. That a
// reply's end fills the ring with no reload is live.mjs's, on a server with
// a stream of notices, which the stub has not; how the ring looks, and how
// it is heard, are top-and-box-edges.mjs's and the kit's drive's, and how
// the bar looks, settings.mjs's and the kit's drive's.
// USAGE_SHOTS names a folder for a picture of the row in each state, and of
// the bar's card. Run after `npm run build`: node e2e/usage.mjs.

import { readFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { launchChrome } from './chrome.mjs'
import { FREE, QUIET, listen, measure, quiet } from './drive.mjs'
import { createStub } from './stub.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const APP = path.resolve(HERE, '../../src/theophilus/app_files')
const SHOTS = process.env.USAGE_SHOTS ?? null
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

// What is drawn of the week in each state: the ring, and the bar.
const FILLED = (percent) => ({ ring: `Week ${percent}%, filled to ${percent}`, bar: `Weekly usage ${percent}%, filled to ${percent}` })
const EMPTY = { ring: 'Week, empty', bar: 'Weekly usage, empty, heard as "No reading yet"' }
const NONE = { ring: 'no ring', bar: 'no bar' }

const results = []
function record(name, ok, detail) {
  results.push({ name, ok })
  console.log(`${ok ? 'pass' : 'FAIL'}: ${name}${detail && !ok ? ` (${detail})` : ''}`)
}

const { browser, close: closeChrome } = await launchChrome('theophilus-usage')

// Runs in the page: the week's ring as it is drawn, its words and how much
// of it is filled, or that there is none.
function ringDrawn() {
  const ring = document.querySelector('[data-testid=usage-ring]')
  if (!ring) return 'no ring'
  const words = [...ring.querySelectorAll('[data-testid^=meter-ring-]')].filter((part) => !window.e2e.unseen(part)).map((part) => part.textContent.trim()).join(' ')
  const [track, arc] = ring.querySelectorAll('circle')
  if (!track || window.e2e.unseen(ring)) return `${words}, not drawn`
  return `${words}, ${arc ? `filled to ${parseFloat(getComputedStyle(arc).strokeDasharray)}` : 'empty'}`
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

// Runs in the page: whether the row's parts stand on one line.
function onOneLine() {
  const parts = [...document.querySelector('[data-testid=conversation-facts]').children].map((part) => part.getBoundingClientRect())
  const middles = parts.map((box) => (box.top + box.bottom) / 2)
  return Math.max(...middles) - Math.min(...middles) <= 1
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
  const ready = () => page.waitForSelector('[data-testid=conversation-facts] [data-testid=context-ring]')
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
    // The ring once it is `meant`, or as it is when that does not come in
    // `within` ms; then the state's measures, and its picture; and then the
    // same of the bar, in Settings, which is left again.
    shows: async (what, meant, within = 5000) => {
      const drawn = async () => page.evaluate(ringDrawn)
      const until = Date.now() + within
      while ((await drawn()) !== meant.ring && Date.now() < until) await new Promise((resolve) => setTimeout(resolve, 50))
      const found = await drawn()
      const line = await page.evaluate(onOneLine)
      const audit = await page.evaluate(() => window.e2e.audit())
      const problems = [found === meant.ring ? null : `it is ${found}`, line ? null : 'the row is on more than one line', ...audit.problems].filter(Boolean)
      record(`${mode.size}, ${mode.theme}: ${what}: ${meant.ring}`, problems.length === 0, problems.join(' | '))
      if (SHOTS) await (await page.$('[data-testid=composer-card]')).screenshot({ path: path.join(SHOTS, `${what}, ${mode.size}, ${mode.theme}.png`) })

      await page.click('#open-settings')
      await page.waitForSelector('#settings-section-session [data-testid=context-bar]')
      await page.$eval('#settings-section-session', (section) => section.scrollIntoView())
      const bar = await page.evaluate(barDrawn)
      const inSettings = await page.evaluate(() => window.e2e.audit())
      const wrong = [bar === meant.bar ? null : `it is ${bar}`, ...inSettings.problems].filter(Boolean)
      record(`${mode.size}, ${mode.theme}: ${what}, in Settings: ${meant.bar}`, wrong.length === 0, wrong.join(' | '))
      if (SHOTS) await (await page.$('#settings-section-session')).screenshot({ path: path.join(SHOTS, `${what}, in Settings, ${mode.size}, ${mode.theme}.png`) })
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
  await journey(MODES[0], { usage: week(0.93, 12000) }, async ({ reload, shows }) => {
    await shows('before its reset', FILLED(93))
    await shows('once its reset has passed', EMPTY, TICK)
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
