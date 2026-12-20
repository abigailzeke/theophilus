// The permission request over Settings and over the log, as the boards of
// group 7 draw it: the same sheet, or dialog, over whatever is shown, with
// what lies beneath it dimmed and out of reach until it is answered. The
// built App, against the stub, in headless Chrome, at a phone's size and a
// desktop's, in light and in dark. A request comes from another device
// while the user is there, and over each screen:
// - nothing beneath it takes a press, the top, Settings' index and the
//   log's pill among it: a hit test there finds the request, and a press
//   there changes nothing;
// - Tab reaches nothing beneath it: it goes round the request, by way of
//   the browser's own controls, which the drive sees as the focus nowhere;
// - a screen reader's tree holds the request and nothing beneath it;
// - once it is answered, the focus is back where it was;
// - over Settings, words being typed in a field of Connections are still
//   there when it is answered, with their caret, and the keys typed over
//   the request went nowhere;
// - Tab onto a control of a tall request that its panel brings up above the
//   top's lower edge moves no view of the App's: the frame's way of keeping
//   a control clear of the top leaves the request alone.
// It leaves a picture of the request over each screen, beside the boards'
// request-over-settings and request-over-log, in E2E_SHOTS, or e2e/shots.
// Each check is named, and a check that fails says what it found. Run
// after `npm run build`: node e2e/request-over.mjs.

import { mkdir, readFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { launchChrome } from './chrome.mjs'
import { FREE, QUIET, listen, measure, quiet } from './drive.mjs'
import { logEntries } from './log-entries.mjs'
import { createStub } from './stub.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const APP = path.resolve(HERE, '../../src/theophilus/app_files')
const SHOTS = path.resolve(process.env.E2E_SHOTS ?? path.join(HERE, 'shots'))
const fixtures = JSON.parse(await readFile(path.join(HERE, 'fixtures.json'), 'utf8'))
// The boards' own sizes: a phone, and a desktop's window of 1440 by 900.
const PHONE = { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
const DESKTOP = { width: 1440, height: 900, deviceScaleFactor: 2, isMobile: false, hasTouch: false }
const MODES = [
  { size: 'phone', viewport: PHONE, theme: 'light' },
  { size: 'phone', viewport: PHONE, theme: 'dark' },
  { size: 'desktop', viewport: DESKTOP, theme: 'light' },
  { size: 'desktop', viewport: DESKTOP, theme: 'dark' },
]
// Past the kit's transitions, the longest of which is the theme's base.
const SETTLED = 350

const FARE = 'curl -s "https://fares.example.com/v1/fares?from=Firenze+SMN&to=Siena&date=2027-05-15"'
const FARE_REQUEST = { tool: 'Bash', input: { command: FARE, description: 'Look up today’s train fare from Florence to Siena' }, grants: [{ tool: 'Bash', family: 'curl' }], seconds_left: 570 }
// A write of ten lines, whose first lines and "Show all" stand before forty
// fields of its input that the request lists after them, so that its panel
// scrolls on a phone and a desktop alike.
const WRITE_REQUEST = {
  tool: 'Write',
  input: {
    file_path: '/Users/sample/Workspace/florence.md',
    content: Array.from({ length: 10 }, (_, i) => `- Day ${i + 1}: a morning in Florence.`).join('\n'),
    ...Object.fromEntries(Array.from({ length: 40 }, (_, i) => [`note_${i + 1}`, `a field the request lists after the content, number ${i + 1}`])),
  },
  grants: [],
  seconds_left: 570,
}

await mkdir(SHOTS, { recursive: true })
const { browser, close: closeChrome } = await launchChrome('theophilus-request-over')

const results = []
function record(name, ok, detail) {
  results.push({ name, ok, detail })
  console.log(`${ok ? 'pass' : 'FAIL'}: ${name}${detail && !ok ? ` (${detail})` : ''}`)
}
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

async function open({ viewport, theme }) {
  const stub = createStub({ root: APP, fixtures })
  const at = (minutes) => new Date(Date.now() + minutes * 60000).toISOString()
  Object.assign(stub.state, {
    names: { confirmed: true, agent: 'Rowan', user: 'Ines' },
    messages: [
      { id: 'a1', sender: 'user', text: 'Can you plan my mornings in Florence?', time: at(-30) },
      { id: null, sender: 'agent', text: 'Gladly: the Baptistery on Friday, the Duomo on Saturday, the Uffizi on Sunday.', time: at(-29) },
    ],
    grants: [
      { id: '1d2c3b4a5f6e7d8c9b0a1f2e3d4c5b6a', tool: 'WebFetch', host: 'fares.example.com' },
      { id: '2e3d4c5b6a7f8e9d0c1b2a3f4e5d6c7b', tool: 'Read', path: '/Users/sample/Workspace/booking.pdf' },
      { id: '3f4e5d6c7b8a9f0e1d2c3b4a5f6e7d8c', tool: 'Bash', family: 'git' },
    ],
    logDropped: 3,
  })
  stub.keepEntries(logEntries(Date.now()))
  const url = await stub.start()
  const context = await browser.createBrowserContext()
  const page = await context.newPage()
  await listen(page)
  await measure(page)
  await page.emulate({ viewport, userAgent: await browser.userAgent() })
  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
  // Every scroll position the page's scripts set is counted, so that a Tab
  // walk inside the request can say whether the App moved a view.
  await page.evaluateOnNewDocument(() => {
    window.__scrolled = 0
    const native = Object.getOwnPropertyDescriptor(Element.prototype, 'scrollTop')
    Object.defineProperty(Element.prototype, 'scrollTop', {
      configurable: true,
      get() {
        return native.get.call(this)
      },
      set(value) {
        window.__scrolled += 1
        native.set.call(this, value)
      },
    })
  })
  await page.goto(url, { waitUntil: 'networkidle0' })
  await page.waitForSelector('#composer-text')
  return { page, stub, close: async () => { await context.close(); await stub.stop() } }
}

// A request from another device: a message sent there, whose turn asks.
// The App learns of it as it learns of any waiting request.
async function askedElsewhere(page, stub, request) {
  stub.script(async (turn) => {
    turn.record()
    turn.piece('One moment. ')
    const asked = turn.permission(structuredClone(request))
    await turn.answered(asked.id)
    turn.reply('Done.')
  })
  const sent = await fetch(`${stub.url}/api/messages`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ id: `elsewhere-${Date.now()}`, text: 'Check the fare to Siena, please.' }),
  })
  void sent.body?.cancel()
  await page.waitForFunction(() => document.querySelector('dialog[data-testid=request-dialog]')?.open === true, { timeout: 15000, polling: 20 })
  await page.waitForSelector(`[data-testid=answer-deny]${FREE}`, { timeout: 10000 })
  await page.waitForFunction(() => document.querySelector('dialog[data-testid=request-dialog]').getAnimations().length === 0, { polling: 20 })
  await sleep(SETTLED)
}

// Answers the request with Deny, and waits until it is gone.
async function deny(page) {
  await page.click('[data-testid=answer-deny]')
  await page.waitForFunction(() => document.querySelector('dialog[data-testid=request-dialog]')?.open === false, { timeout: 10000, polling: 20 })
  await sleep(100)
}

// Runs in the page: for each of `selectors` drawn beneath the request,
// what a press at its middle would land on: the request, or the part.
function hits(selectors) {
  const dialog = document.querySelector('dialog[data-testid=request-dialog]')
  return selectors.map((selector) => {
    const box = document.querySelector(selector).getBoundingClientRect()
    const hit = document.elementFromPoint(box.left + box.width / 2, box.top + box.height / 2)
    return { selector, request: Boolean(hit && dialog.contains(hit)), hit: hit?.dataset.testid || hit?.id || hit?.localName }
  })
}

// Where the focus is: the request, the element beneath it, or nowhere in
// the page, as when Tab passes the request's last control to the
// browser's own.
const focusIs = (page) =>
  page.evaluate(() => {
    const active = document.activeElement
    const dialog = document.querySelector('dialog[data-testid=request-dialog]')
    if (!active || active === document.body) return 'nowhere'
    if (dialog.contains(active)) return 'the request'
    return `beneath: ${active.dataset.testid || active.id || active.localName}`
  })

// Each Tab of `count`, where the focus is after it.
async function tabs(page, count) {
  const stops = []
  for (let press = 0; press < count; press += 1) {
    await page.keyboard.press('Tab')
    stops.push(await focusIs(page))
  }
  return stops
}

// What a screen reader is given: every node of the page's tree, as its
// role and name, and those of the tree under the request alone. Each node
// of the page's that is not the page itself must be one of the request's.
async function heardBeyond(page) {
  const flat = (node, into = []) => {
    if (!node) return into
    into.push(`${node.role}: ${node.name ?? ''}`)
    for (const child of node.children ?? []) flat(child, into)
    return into
  }
  const dialog = await page.$('dialog[data-testid=request-dialog]')
  const whole = flat(await page.accessibility.snapshot()).slice(1)
  const request = new Set(flat(await page.accessibility.snapshot({ root: dialog })))
  return { nodes: whole.length, beyond: whole.filter((node) => !request.has(node)), headline: [...request].some((node) => node.includes('wants to run a shell command')) }
}

// Two frames, so that what follows a move of the focus by a frame has run.
const frames = (page) => page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))

try {
  for (const mode of MODES) {
    const { size, viewport, theme } = mode
    const label = `${size}, ${theme}`
    const { page, stub, close } = await open(mode)
    const desktop = size === 'desktop'
    try {
      // 1. Over Settings, at You, as the board draws it, with the focus on
      // the shell setting's switch.
      await page.click('#open-settings')
      await page.waitForFunction(() => document.activeElement?.id === 'settings-title')
      await page.waitForSelector('[data-testid=settings-panel] [data-testid=grant]')
      await page.$eval('#settings-section-you', (section) => section.scrollIntoView({ block: 'start' }))
      await sleep(SETTLED)
      await page.$eval('[data-testid=every-shell-command]', (control) => control.focus({ preventScroll: true }))
      const beneath = ['#back-to-conversation', '[data-testid=every-shell-command]', ...(desktop ? ['#settings-index-you'] : [])]
      const before = await page.evaluate(() => ({
        scrolled: document.querySelector('[data-testid=settings-page]').scrollTop,
        marked: document.querySelector('[data-testid=settings-index] [aria-current]')?.id ?? null,
      }))
      await askedElsewhere(page, stub, FARE_REQUEST)
      await page.screenshot({ path: path.join(SHOTS, `request-over-settings-${size}-${theme}.png`) })
      const settingsHits = await page.evaluate(hits, beneath)
      record(`${label}: over Settings, a press on the top, on the shell setting${desktop ? ' and on the index' : ''} lands on the request`, settingsHits.every((hit) => hit.request), JSON.stringify(settingsHits))
      for (const selector of ['#back-to-conversation', ...(desktop ? ['#settings-index-agent'] : [])]) {
        const point = await page.$eval(selector, (element) => {
          const box = element.getBoundingClientRect()
          return { x: box.left + box.width / 2, y: box.top + box.height / 2 }
        })
        if (viewport.hasTouch) await page.touchscreen.tap(point.x, point.y)
        else await page.mouse.click(point.x, point.y)
      }
      await sleep(SETTLED)
      const pressed = await page.evaluate(() => ({
        settings: Boolean(document.querySelector('[data-testid=settings-panel]')),
        open: document.querySelector('dialog[data-testid=request-dialog]').open,
        scrolled: document.querySelector('[data-testid=settings-page]').scrollTop,
        marked: document.querySelector('[data-testid=settings-index] [aria-current]')?.id ?? null,
      }))
      const settingsTabs = await tabs(page, 10)
      record(`${label}: over Settings, a press beneath changes nothing, Settings stays where it was${desktop ? ' with its index marked as it was' : ''}, and Tab reaches nothing beneath the request`,
        pressed.settings && pressed.open && pressed.scrolled === before.scrolled && pressed.marked === before.marked && settingsTabs.includes('the request') && !settingsTabs.some((stop) => stop.startsWith('beneath')),
        JSON.stringify({ before, pressed, tabs: settingsTabs }))
      const settingsHeard = await heardBeyond(page)
      record(`${label}: over Settings, a screen reader is given the request and nothing beneath it`, settingsHeard.headline && settingsHeard.nodes > 3 && settingsHeard.beyond.length === 0, JSON.stringify({ ...settingsHeard, beyond: settingsHeard.beyond.slice(0, 6) }))
      await deny(page)
      const settingsBack = await page.evaluate(() => document.activeElement?.dataset.testid ?? document.activeElement?.id)
      record(`${label}: over Settings, once it is answered, the focus is back on the shell setting`, settingsBack === 'every-shell-command', settingsBack)

      // 2. A name being typed in Connections' form, its caret inside it.
      await page.$eval('[data-testid=connection-add-form]', (form) => form.scrollIntoView({ block: 'center' }))
      await page.focus('#connection-new-name')
      await page.keyboard.type('Florence fares')
      await page.$eval('#connection-new-name', (field) => field.setSelectionRange(8, 8))
      await askedElsewhere(page, stub, FARE_REQUEST)
      await page.keyboard.type('xyz')
      const typedOver = await page.$eval('#connection-new-name', (field) => field.value)
      await deny(page)
      const field = await page.evaluate(() => {
        const field = document.getElementById('connection-new-name')
        return { focus: document.activeElement === field, value: field.value, caret: [field.selectionStart, field.selectionEnd] }
      })
      record(`${label}: over Settings, a name being typed in Connections is still there once it is answered, with its caret and the focus, and the keys typed over the request went nowhere`,
        typedOver === 'Florence fares' && field.focus && field.value === 'Florence fares' && field.caret[0] === 8 && field.caret[1] === 8, JSON.stringify({ typedOver, ...field }))

      // 3. A tall request in a window 700 high, where its panel reaches
      // above the top's lower edge on a desktop too, scrolled so that its
      // "Show all" lies across the panel's upper edge; then Shift+Tab onto
      // it from Deny, which the browser brings just into view, at the
      // panel's own top, above the top's lower edge.
      await page.setViewport({ ...viewport, height: 700 })
      await askedElsewhere(page, stub, WRITE_REQUEST)
      await page.$eval('[data-testid=permission-request]', (panel) => {
        const box = panel.querySelector('[data-testid=thing-more] summary').getBoundingClientRect()
        panel.scrollTop += box.top - (panel.getBoundingClientRect().top - box.height / 2)
      })
      await page.$eval('[data-testid=answer-deny]', (button) => button.focus())
      await frames(page)
      const counted = await page.evaluate(() => window.__scrolled)
      await page.keyboard.down('Shift')
      await page.keyboard.press('Tab')
      await page.keyboard.up('Shift')
      await frames(page)
      const walked = await page.evaluate(() => {
        const focused = document.activeElement
        return {
          summary: focused?.matches('[data-testid=thing-more] summary') ?? false,
          below: Math.round((focused.getBoundingClientRect().top - window.e2e.topEdge()) * 10) / 10,
          moved: window.__scrolled,
        }
      })
      walked.moved -= counted
      record(`${label}: Shift+Tab onto a control of a tall request, brought up above the top's lower edge, moves no view of the App's`,
        walked.summary && walked.below < -0.5 && walked.moved === 0, JSON.stringify(walked))
      await deny(page)
      await page.setViewport(viewport)
      await sleep(SETTLED)

      // 4. Over the log at its start, as the board draws it, with the focus
      // on its title.
      await page.$eval('#open-log', (button) => button.scrollIntoView({ block: 'center' }))
      await page.click('#open-log')
      await page.waitForSelector('[data-testid=log] [data-testid=log-entry-row]')
      await page.waitForFunction(() => document.activeElement?.id === 'log-title')
      await sleep(SETTLED)
      await askedElsewhere(page, stub, FARE_REQUEST)
      await page.screenshot({ path: path.join(SHOTS, `request-over-log-${size}-${theme}.png`) })
      const logHits = await page.evaluate(hits, ['#back-to-conversation', '#log-level', '[data-testid=log-parts-button]'])
      record(`${label}: over the log, a press on the top, on the level and on Components lands on the request`, logHits.every((hit) => hit.request), JSON.stringify(logHits))
      const logHeard = await heardBeyond(page)
      record(`${label}: over the log, a screen reader is given the request and nothing beneath it`, logHeard.headline && logHeard.nodes > 3 && logHeard.beyond.length === 0, JSON.stringify({ ...logHeard, beyond: logHeard.beyond.slice(0, 6) }))
      await deny(page)

      // 5. Down the log, the pill of newer entries shown and focused.
      await page.$eval('[data-testid=log-screen]', (scroller) => (scroller.scrollTop = 1200))
      stub.addEntry({ component: 'agent', name: 'tool_called', level: 'info', fields: { tool: 'Bash', command: 'newer' } })
      await page.waitForSelector('[data-testid=log-pill]', { timeout: 12000 })
      await sleep(SETTLED)
      await page.focus('[data-testid=log-pill]')
      const down = await page.$eval('[data-testid=log-screen]', (scroller) => scroller.scrollTop)
      await askedElsewhere(page, stub, FARE_REQUEST)
      const pillHits = await page.evaluate(hits, ['[data-testid=log-pill]'])
      const pill = await page.$eval('[data-testid=log-pill]', (button) => {
        const box = button.getBoundingClientRect()
        return { x: box.left + box.width / 2, y: box.top + box.height / 2 }
      })
      if (viewport.hasTouch) await page.touchscreen.tap(pill.x, pill.y)
      else await page.mouse.click(pill.x, pill.y)
      await sleep(SETTLED)
      const afterPill = await page.evaluate(() => ({
        pill: Boolean(document.querySelector('[data-testid=log-pill]')),
        scrolled: document.querySelector('[data-testid=log-screen]').scrollTop,
        open: document.querySelector('dialog[data-testid=request-dialog]').open,
      }))
      const logTabs = await tabs(page, 10)
      const pillHeard = await heardBeyond(page)
      record(`${label}: over the log, a press on its pill lands on the request and changes nothing, Tab reaches nothing beneath the request, and a screen reader is given nothing beneath it`,
        pillHits.every((hit) => hit.request) && afterPill.pill && afterPill.open && afterPill.scrolled === down && logTabs.includes('the request') && !logTabs.some((stop) => stop.startsWith('beneath')) && pillHeard.beyond.length === 0,
        JSON.stringify({ pillHits, down, afterPill, tabs: logTabs, beyond: pillHeard.beyond.slice(0, 6) }))
      await deny(page)
      const logBack = await page.evaluate(() => document.activeElement?.dataset.testid ?? document.activeElement?.id)
      record(`${label}: over the log, once it is answered, the focus is back on the pill`, logBack === 'log-pill', logBack)
    } catch (error) {
      record(`${label}: the walk`, false, error.message.split('\n')[0])
    } finally {
      await close()
    }
  }
  record(QUIET, quiet().length === 0, quiet().join(' | '))
} catch (error) {
  console.error(error)
  results.push({ name: 'the run itself', ok: false, detail: String(error) })
} finally {
  await closeChrome()
}
const failedCount = results.filter((result) => !result.ok).length
console.log(`${results.length - failedCount} passed, ${failedCount} failed`)
process.exit(failedCount ? 1 : 0)
