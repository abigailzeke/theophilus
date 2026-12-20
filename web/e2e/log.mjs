// The end-to-end test of the log screen: the built App, served by the stub
// with its log, driven in headless Chrome at a phone's size in light and
// in dark, and at a desktop's width. It opens the log, chooses a level and
// two parts and removes them by their chips, opens a row, pages back to
// the end with the filters kept, sees a newer entry arrive while scrolled
// down, opens "What happened" from a message and from its reply, meets the
// log unavailable, and a damaged log begun again. At every step it fails
// if the page is wider than its window, and it fails on any message in the
// browser's console but a refusal it provoked on purpose. It holds the
// log's looks against the theme, by log-look.mjs, messages-look.mjs and
// the kit's own readers: its head and its rows at rest, a row opened, the
// filter of the parts with its checkboxes, the chips, the three bands
// (what was dropped, what failed, and the newest 1,000 of a message), the
// pill, and Show older entries at rest and held; and, at a desktop's
// width, the ring of the way back, the level, Components, a row's head,
// All, None, a checkbox, Done, a chip's control, Show older entries,
// Retry, View full log and the pill, each focused by the keyboard. It
// writes a
// screenshot of each moment to E2E_SHOTS, or to e2e/shots. Its clock is
// held, so that no hour of the real day moves what "Today" holds.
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
import { FREE, heard, listen, measure, quiet, refuse } from './drive.mjs'
import { HOSTILE, ODD_ID, logEntries, serverTime } from './log-entries.mjs'
import { selectLook } from './kit/controls.mjs'
import { alertLook } from './kit/display.mjs'
import { checkboxLook, chipLook } from './kit/filters.mjs'
import { headRingLook, logLook, openedLook, partsLook, pillLook, want } from './log-look.mjs'
import { faceLook, focusByKeyboard } from './messages-look.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const APP = path.resolve(HERE, '../../src/theophilus/app_files')
const SHOTS = path.resolve(process.env.E2E_SHOTS ?? path.join(HERE, 'shots'))
const CHROME = process.env.CHROME_PATH ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const fixtures = JSON.parse(await readFile(path.join(HERE, 'fixtures.json'), 'utf8'))

// The drive's clock, held at a Wednesday noon in London and running on from
// there, for the stub, its entries and its messages, and for the page,
// whose own clock is set to the same before its first script. Left to the
// real clock, the newest entries fall on yesterday for the first minutes
// after midnight in London, and nothing is "Today".
const HELD = Date.parse('2026-12-09T12:00:00Z')
const SHIFT = HELD - Date.now()
const RealDate = Date
globalThis.Date = class extends RealDate {
  constructor(...given) {
    if (given.length === 0) super(RealDate.now() + SHIFT)
    else super(...given)
  }

  static now() {
    return RealDate.now() + SHIFT
  }
}

const PHONE = { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
const VARIANTS = [
  { name: 'phone-light', scheme: 'light', viewport: PHONE },
  { name: 'phone-dark', scheme: 'dark', viewport: PHONE },
  { name: 'desktop', scheme: 'light', viewport: { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false, hasTouch: false } },
]

const browserProfile = await mkdtemp(path.join(tmpdir(), 'theophilus-log-e2e-'))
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
try {
  for (const variant of VARIANTS) {
    await run(variant)
    console.log(`passed: log, ${variant.name}`)
  }
} catch (error) {
  failed = true
  console.error(error)
} finally {
  await browser.close()
  await rm(browserProfile, { recursive: true, force: true })
}
process.exit(failed ? 1 : 0)

async function run(variant) {
  const stub = createStub({ root: APP, fixtures })
  const now = Date.now()
  stub.state.names = { confirmed: true, agent: 'Theo', user: 'Sam' }
  stub.keepEntries(logEntries(now))
  stub.state.logDropped = 3
  stub.state.session = 's-2026-12'
  stub.state.messages = [
    { id: ODD_ID, sender: 'user', text: 'Book the train to Florence.\nAnd a room near the Duomo.', time: serverTime(now - 6 * 60 * 1000) },
    { id: null, sender: 'agent', text: 'I could not book it: the command was denied.', time: serverTime(now - 6 * 60 * 1000 + 12100) },
  ]
  const url = await stub.start()
  const context = await browser.createBrowserContext()
  const page = await context.newPage()
  const label = `${variant.name}`

  try {
    await page.emulate({ viewport: variant.viewport, userAgent: await browser.userAgent() })
    await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: variant.scheme }])
    await page.emulateTimezone('Europe/London')
    await page.evaluateOnNewDocument((shift) => {
      const Real = Date
      globalThis.Date = class extends Real {
        constructor(...given) {
          if (given.length === 0) super(Real.now() + shift)
          else super(...given)
        }

        static now() {
          return Real.now() + shift
        }
      }
    }, SHIFT)
    await listen(page, { label })
    await measure(page)
    await page.goto(url, { waitUntil: 'networkidle0' })
    await page.waitForSelector('#composer-text')
    await check(page, 'the conversation')

    const shot = async (name) => {
      await sleep(150)
      await page.screenshot({ path: path.join(SHOTS, `${variant.name}-log-${name}.png`) })
    }
    // The newest reading from the top, of the whole log: no before and no
    // after.
    const lastTop = () => [...stub.logReads].reverse().find((read) => read.query && read.query.before === null && read.query.after === null)

    // The log opens on everything Theophilus did, newest first.
    await openLog(page)
    await waitText(page, '#log-title', 'Log')
    await page.waitForSelector('[data-testid=log-entry-row]')
    assert.deepEqual(lastTop().query, { level: 'info', components: [], before: null, after: null, limit: null }, 'the log opens on everything Theophilus did')
    await waitText(page, '[data-testid=log-dropped]', '3 entries were dropped since Theophilus started.')
    await waitText(page, '[data-testid=log-day-title]', 'Today')
    assert.equal(await page.$eval('#log-level', (select) => select.value), 'info')
    const firstPage = await page.$$eval('[data-testid=log-entry-row]', (rows) => rows.length)
    assert.equal(firstPage, 100, 'a page holds 100 entries')
    const order = await page.$$eval('[data-testid=log-entry-row] time', (times) => times.map((time) => Date.parse(time.getAttribute('datetime'))))
    assert.ok(order.every((time, index) => index === 0 || time <= order[index - 1]), 'the entries run newest first')
    const headings = await page.$$eval('[data-testid=log-day-title]', (titles) => titles.map((title) => title.textContent.trim()))
    assert.equal(headings[0], 'Today')
    assert.equal(new Set(headings).size, headings.length, `each day heads its entries once: ${JSON.stringify(headings)}`)
    // Hostile text: drawn as text, every hidden character marked, nothing
    // made a tag, a link or a style.
    const drawn = await page.evaluate((hostile) => {
      const log = document.querySelector('[data-testid=log]')
      const says = [...log.querySelectorAll('[data-testid=entry-says]')]
      const command = says.find((each) => each.textContent.includes('cat notes'))
      const tool = says.find((each) => each.textContent.includes('onerror'))
      const unknown = [...log.querySelectorAll('[data-testid=log-entry-row]')].find((each) => each.textContent.includes('Unknown entry'))
      // Theophilus's own marks, and the same words written by the agent.
      const masked = says.find((each) => each.textContent.includes('export TOKEN='))
      const written = says.find((each) => each.textContent.includes('echo "<hidden>"'))
      const stray = says.find((each) => each.textContent.includes('/Users/sample/odd'))
      const pathMarked = says.find((each) => each.textContent.includes('.ssh/id_ed25519'))
      const markWords = (box) => [...box.querySelectorAll('[data-testid=theo-mark]')].map((mark) => mark.lastChild.textContent)
      const face = (element) => getComputedStyle(element).fontFamily
      return {
        marks: masked ? markWords(masked) : null,
        marksAsCode: masked ? masked.querySelectorAll('code [data-testid=theo-mark]').length : null,
        markFace: masked ? face(masked.querySelector('[data-testid=theo-mark]')) !== face(masked.querySelector('[data-testid=subject]')) : null,
        written: written ? { marks: markWords(written).length, text: written.querySelector('[data-testid=subject]')?.textContent } : null,
        stray: stray ? [...stray.querySelectorAll('[data-testid=mark-hidden]')].map((mark) => mark.textContent) : null,
        pathMarks: pathMarked ? markWords(pathMarked) : null,
        made: log.querySelectorAll('img, script, a, iframe, i, [style], [onerror], [data-testid=log-entry-row] svg:not([data-testid=entry-head] > [data-slot=collapsible-chevron][aria-hidden=true])').length,
        hidden: /[\u200d\u202e\u202c\u0000-\u0008\ue000\ue001]/.test(log.textContent),
        command: command ? [...command.querySelectorAll('[data-testid=mark-hidden], [data-testid=foreign-code]')].map((mark) => mark.textContent) : null,
        tool: tool?.textContent.replace(/\s+/g, ' ') ?? null,
        unknown: unknown ? { says: unknown.querySelector('[data-testid=entry-says]').textContent, part: [...unknown.querySelectorAll('[data-testid=entry-part] [data-testid=mark-hidden]')].map((mark) => mark.textContent) } : null,
        hostileName: hostile.name,
      }
    }, HOSTILE)
    assert.deepEqual(drawn.marks, ['hidden', '55 characters', '3 lines', 'masked', '840 more characters'], 'Theophilus’s own marks in a command, in the App’s words')
    assert.equal(drawn.marksAsCode, 0, 'no mark of Theophilus’s is drawn as the command’s text')
    assert.equal(drawn.markFace, true, 'a mark of Theophilus’s is in a face of its own')
    assert.deepEqual(drawn.written, { marks: 0, text: HOSTILE.written }, 'the same words written by the agent are the agent’s text')
    assert.deepEqual(drawn.stray, ['U+E000'], 'a stray U+E000 is only a character, shown as its code point')
    assert.deepEqual(drawn.pathMarks, ['hidden'], 'a mark of Theophilus’s in a path is its own too')
    assert.equal(drawn.made, 0, 'no string of an entry becomes an element, a link or a style')
    assert.equal(drawn.hidden, false, 'no hidden character reaches the page as itself')
    assert.deepEqual(drawn.command, ['U+202E', 'U+0430'], 'the command shows its override and its Cyrillic letter as marks')
    assert.match(drawn.tool, /<img src=x onerror=alert\(1\)>/, 'an External tool’s name that holds markup is shown as text')
    assert.equal(drawn.unknown?.says, `Unknown entry: ${HOSTILE.name}.`, 'an entry the App does not know is shown by its name')
    assert.deepEqual(drawn.unknown?.part, ['U+202E'], 'and by its part, marked')
    await check(page, 'the log opened')
    looks('the log opened', [
      await page.evaluate(logLook),
      await page.$eval('#log-level', selectLook, 'rest'),
      await band(page, '[data-testid=log-dropped]', 'warning', 'status'),
      await page.evaluate(faceLook, '[data-testid=log-parts-button]', 'rest'),
    ])
    await shot('01-open')
    // With a keyboard: the theme's ring on the level, on Components, and
    // inside a row's head.
    if (!variant.viewport.hasTouch) {
      // The select is the first stop after the way back, and Components the
      // next.
      await page.focus('#log-level')
      await page.keyboard.down('Shift')
      await page.keyboard.press('Tab')
      await page.keyboard.up('Shift')
      await sleep(300)
      looks('the way back, focused by the keyboard', [await page.evaluate(faceLook, '#back-to-conversation', 'focused')])
      await page.keyboard.press('Tab')
      await sleep(300)
      looks('the level, focused by the keyboard', [await page.evaluate(faceLook, '#log-level', 'focused')])
      await page.keyboard.press('Tab')
      await sleep(300)
      looks('Components, focused by the keyboard', [await page.evaluate(faceLook, '[data-testid=log-parts-button]', 'focused')])
      await focusByKeyboard(page, '[data-testid=entry-head]')
      looks('a row\'s head, focused by the keyboard', [await page.evaluate(headRingLook)])
      await shot('01b-head-focused')
      // Enter opens the row with the focus on it, and Space closes it.
      const row = '[data-testid=log-entry-row]:has(> [data-testid=entry-head]:focus)'
      await page.keyboard.press('Enter')
      await page.waitForSelector(`${row} [data-testid=entry-fields]`)
      assert.equal(await page.$eval(`${row} [data-testid=entry-head]`, (head) => head.getAttribute('aria-expanded')), 'true', 'Enter opens a row')
      await page.keyboard.press('Space')
      await page.waitForFunction((selector) => !document.querySelector(`${selector} [data-testid=entry-fields]`), {}, row)
      assert.equal(await page.$eval(`${row} [data-testid=entry-head]`, (head) => head.getAttribute('aria-expanded')), 'false', 'Space closes it, with the focus kept')
      await page.evaluate(() => document.activeElement?.blur())
    }

    // A row opens to every field.
    const writeRow = await page.waitForSelector('::-p-xpath(//button[@data-testid="entry-head"][contains(., "Started to write")])')
    await writeRow.click()
    await page.waitForSelector('[data-testid=log-entry-row]:has([aria-expanded=true]) [data-testid=entry-fields]')
    const fields = await page.$eval('[data-testid=log-entry-row]:has([aria-expanded=true]) [data-testid=entry-fields]', (list) => {
      const pairs = {}
      const terms = [...list.querySelectorAll('dt')]
      for (const term of terms) pairs[term.textContent.trim()] = term.nextElementSibling
      const pathValue = pairs.path
      return {
        names: terms.map((term) => term.textContent.trim()),
        path: pathValue ? { hidden: [...pathValue.querySelectorAll('[data-testid=mark-hidden]')].map((mark) => mark.textContent), lines: pathValue.querySelectorAll('[data-testid=mark-newline]').length } : null,
        message: pairs['Message ID']?.textContent ?? null,
      }
    })
    for (const name of ['Entry ID', 'Time', 'Component', 'Name', 'Level', 'Message ID', 'Session ID', 'tool', 'call', 'path']) assert.ok(fields.names.includes(name), `the row opened shows ${name}: ${JSON.stringify(fields.names)}`)
    assert.deepEqual(fields.path, { hidden: ['U+200D'], lines: 1 }, 'the path shows its zero-width joiner and its line feed as marks')
    await check(page, 'a row opened')
    await sleep(300)
    looks('a row opened', [await page.evaluate(openedLook)])
    await shot('02-row-open')
    await writeRow.click()
    await page.waitForFunction(() => !document.querySelector('[data-testid=log-entry-row]:has([aria-expanded=true])'))

    // A level and two parts chosen in the sheet.
    await page.select('#log-level', 'warning')
    await page.waitForFunction(() => [...document.querySelectorAll('[data-testid=log-entry-row]')].length > 0 && [...document.querySelectorAll('[data-testid=log-entry-row]')].every((row) => row.querySelector('[data-testid=entry-level]')))
    // What Chrome's tree says at Components: closed, nothing it controls;
    // open, the group of the parts, named by its legend.
    assert.deepEqual(await heardAtComponents(page), { role: 'button', name: 'Components', expanded: false, controls: [] }, 'Components, closed')
    await clickButton(page, 'Components')
    await page.waitForSelector('#log-parts')
    assert.deepEqual(await heardAtComponents(page), { role: 'button', name: 'Components', expanded: true, controls: [{ role: 'group', name: 'Filter by component' }] }, 'Components, open')
    await clickButton(page, 'None')
    await waitText(page, '[data-testid=log-says]', 'No components selected, so no entries are shown. Select one under Components.')
    await clickLabel(page, 'Agent')
    await clickLabel(page, 'Permissions')
    await check(page, 'the parts sheet')
    await sleep(300)
    looks('the parts sheet', [
      await page.evaluate(partsLook),
      await page.evaluate(faceLook, '[data-testid=log-parts-done]', 'green'),
      await page.$eval('[data-testid=log-part]:has(> [aria-checked=true]) [role=checkbox]', checkboxLook, 'checked'),
      await page.$eval('[data-testid=log-part]:has(> [aria-checked=false]) [role=checkbox]', checkboxLook, 'unchecked'),
      await page.evaluate(faceLook, '[data-testid=log-parts-quick] button', 'rest'),
    ])
    if (!variant.viewport.hasTouch) {
      for (const control of ['[data-testid=log-parts-quick] button', '[data-testid=log-parts-quick] button:nth-child(2)', '[data-testid=log-part] [role=checkbox]', '[data-testid=log-parts-done]']) {
        await focusByKeyboard(page, control)
        looks(`${control}, focused by the keyboard`, [await page.evaluate(faceLook, control, 'focused')])
      }
      await shot('03b-parts-focused')
      await page.evaluate(() => document.activeElement?.blur())
    }
    await shot('03a-parts')
    await clickButton(page, 'Done')
    await page.waitForFunction(() => !document.querySelector('#log-parts'))
    assert.equal(await page.evaluate(() => document.activeElement?.dataset.testid), 'log-parts-button', 'after Done, the focus is on Components')
    // Escape, from inside the filter, closes it, and the focus goes back to
    // Components as it does after Done.
    await clickButton(page, 'Components')
    await page.waitForSelector('#log-parts')
    await page.focus('[data-testid=log-parts-button]')
    await page.keyboard.press('Tab')
    assert.ok(await page.evaluate(() => document.querySelector('#log-parts').contains(document.activeElement)), 'Tab from Components reaches the filter')
    await page.keyboard.press('Escape')
    await page.waitForFunction(() => !document.querySelector('#log-parts'))
    assert.equal(await page.evaluate(() => document.activeElement?.dataset.testid), 'log-parts-button', 'after Escape, the focus is on Components')
    await page.waitForFunction(() => document.querySelectorAll('[data-testid=log-entry-row]').length > 0)
    assert.deepEqual(lastTop().query, { level: 'warning', components: ['agent', 'provider', 'guardrails'], before: null, after: null, limit: null })
    assert.deepEqual(await chips(page), ['Warning', 'Agent', 'Permissions'])
    const parts = await page.$$eval('[data-testid=entry-part]', (each) => [...new Set(each.map((part) => part.textContent.trim()))].sort())
    assert.ok(parts.every((part) => ['Agent', 'Guardrails', 'Agent runtime'].includes(part)), `only the parts chosen: ${JSON.stringify(parts)}`)
    await check(page, 'a level and two parts chosen')
    const chipped = []
    for (const chip of await page.$$('[data-testid=chip]')) chipped.push(await chip.evaluate(chipLook))
    looks('a level and two parts chosen', chipped)
    if (!variant.viewport.hasTouch) {
      await focusByKeyboard(page, '[data-testid=chip] button')
      looks('a chip\'s control, focused by the keyboard', [await page.evaluate(faceLook, '[data-testid=chip] button', 'focused')])
      await page.evaluate(() => document.activeElement?.blur())
    }
    await shot('03-filtered')

    // The level removed by its chip; then paged back to the end, with the
    // filters kept.
    await page.click('[aria-label="Remove filter Warning"]')
    await page.waitForFunction(() => document.querySelectorAll('[data-testid=log-entry-row]').length === 100)
    assert.deepEqual(lastTop().query, { level: 'info', components: ['agent', 'provider', 'guardrails'], before: null, after: null, limit: null })
    let pages = 1
    // Show older entries, at rest, and held while its page is read: the
    // first read back is held until its face is read.
    looks('show older entries', [await page.evaluate(faceLook, '[data-testid=log-older]', 'rest')])
    const fetching = await page.createCDPSession()
    await fetching.send('Fetch.enable', { patterns: [{ urlPattern: '*/api/log?*before=*' }] })
    const paused = new Promise((resolve) => fetching.once('Fetch.requestPaused', resolve))
    await page.click('[data-testid=log-older]')
    const { requestId, request } = await paused
    const first = new URL(request.url).searchParams
    assert.equal(first.get('level'), 'info', 'a page back keeps the level')
    assert.deepEqual(first.getAll('component'), ['agent', 'provider', 'guardrails'], 'a page back keeps the parts')
    await page.waitForFunction(() => document.querySelector('[data-testid=log-older]')?.disabled)
    await sleep(300)
    looks('show older entries, held while its page is read', [
      await page.evaluate(faceLook, '[data-testid=log-older]', 'held'),
      (await page.$eval('[data-testid=log-older]', (button) => button.textContent.trim())) === 'Loading…' ? [] : ['it does not say Loading…'],
    ])
    await shot('04a-older-held')
    await fetching.send('Fetch.continueRequest', { requestId })
    await page.waitForFunction(() => !document.querySelector('[data-testid=log-older]')?.disabled)
    await fetching.send('Fetch.disable')
    await fetching.detach()
    pages += 1
    if (!variant.viewport.hasTouch) {
      await focusByKeyboard(page, '[data-testid=log-older]')
      looks('show older entries, focused by the keyboard', [await page.evaluate(faceLook, '[data-testid=log-older]', 'focused')])
      await page.evaluate(() => document.activeElement?.blur())
    }
    for (;;) {
      const more = await page.$('[data-testid=log-older]')
      if (!more) break
      const held = await page.$$eval('[data-testid=log-entry-row]', (rows) => rows.length)
      await more.click()
      await page.waitForFunction((count) => document.querySelectorAll('[data-testid=log-entry-row]').length > count || document.querySelector('[data-testid=log-end]'), {}, held)
      pages += 1
      const read = [...stub.logReads].reverse().find((each) => each.query && each.query.before !== null)
      assert.equal(read.query.level, 'info', 'a page back keeps the level')
      assert.deepEqual(read.query.components, ['agent', 'provider', 'guardrails'], 'a page back keeps the parts')
      assert.ok(pages < 10, 'the log ends')
    }
    assert.ok(pages >= 3, `paged back ${pages} times`)
    await waitText(page, '[data-testid=log-end]', 'No older entries. The log keeps 30 days, back to ')
    await page.$eval('[data-testid=log-screen]', (box) => {
      box.scrollTop = box.scrollHeight
    })
    await check(page, 'paged back to the end')
    await shot('04-paged-to-the-end')

    // The two parts removed by their chips: every part again.
    await page.click('[aria-label="Remove filter Agent"]')
    await page.waitForFunction(() => document.querySelectorAll('[data-testid=chip]').length === 1)
    await page.click('[aria-label="Remove filter Permissions"]')
    await page.waitForFunction(() => document.querySelectorAll('[data-testid=chip]').length === 0 && document.querySelectorAll('[data-testid=log-entry-row]').length === 100)
    assert.deepEqual(lastTop().query, { level: 'info', components: [], before: null, after: null, limit: null })

    // The "Settings" part alone: every change of a setting, said with the
    // part that made it.
    await clickButton(page, 'Components')
    await clickButton(page, 'None')
    await clickLabel(page, 'Settings')
    await clickButton(page, 'Done')
    await waitText(page, '[data-testid=entry-says]', 'Guardrails turned on “Allow all shell commands”.')
    await waitText(page, '[data-testid=entry-says]', 'Guardrails saved a permission: every command that runs git, with any arguments.')
    await waitText(page, '[data-testid=entry-says]', 'Naming saved the names to the settings.')
    assert.deepEqual(lastTop().query.components, ['user_settings', 'naming', 'agent_photo'])
    await check(page, 'the settings part')
    await shot('04b-settings-part')
    await page.click('[aria-label="Remove filter Settings"]')
    await page.waitForFunction(() => document.querySelectorAll('[data-testid=chip]').length === 0 && document.querySelectorAll('[data-testid=log-entry-row]').length === 100)

    // Everything, with details: the App's own check of the waiting
    // requests, folded.
    await page.select('#log-level', 'debug')
    const folded = await page.waitForSelector('::-p-xpath(//button[@data-testid="entry-head"][contains(., "×240")])')
    await folded.click()
    await waitText(page, '[data-testid=log-entry-row]:has([aria-expanded=true]) [data-testid=entry-fields]', '×240, until ')
    await waitText(page, '[data-testid=log-entry-row]:has([aria-expanded=true]) [data-testid=entry-says]', 'Answered the App’s request GET /api/permissions: 200.')
    await check(page, 'a folded row opened')
    await shot('05-folded')
    await page.select('#log-level', 'info')
    await page.waitForFunction(() => document.querySelectorAll('[data-testid=chip]').length === 0 && !document.querySelector('[data-testid=log-entry-row]:has([aria-expanded=true])'))

    // A newer entry while the user is scrolled down: the place is kept, and
    // a pill says it came.
    await page.waitForFunction(() => document.querySelectorAll('[data-testid=log-entry-row]').length === 100)
    const scrolled = await page.$eval('[data-testid=log-screen]', (box) => {
      box.scrollTop = 900
      const first = [...document.querySelectorAll('[data-testid=log-entry-row]')].find((row) => row.getBoundingClientRect().top >= box.getBoundingClientRect().top)
      return { top: box.scrollTop, text: first.textContent, at: Math.round(first.getBoundingClientRect().top) }
    })
    stub.addEntry({ component: 'agent', name: 'tool_called', level: 'info', fields: { tool: 'Bash', call: 'toolu_new1', command: 'echo the newest' } })
    await waitText(page, '[data-testid=log-pill]', '1 new entry', 12000)
    const kept = await page.$eval('[data-testid=log-screen]', (box, text) => {
      const row = [...document.querySelectorAll('[data-testid=log-entry-row]')].find((each) => each.textContent === text)
      return { top: box.scrollTop, at: Math.round(row.getBoundingClientRect().top) }
    }, scrolled.text)
    assert.ok(kept.top > scrolled.top, 'the list moved down by what came above')
    assert.ok(Math.abs(kept.at - scrolled.at) <= 2, `the row in view stayed where it was: ${JSON.stringify({ scrolled, kept })}`)
    assert.ok(stub.logReads.some((read) => read.query && read.query.after !== null && read.query.level === 'info'), 'newer entries are asked for after the newest held, with the filters')
    await check(page, 'a newer entry while scrolled down')
    looks('a newer entry while scrolled down', [await page.evaluate(pillLook), await page.evaluate(faceLook, '[data-testid=log-pill]', 'green')])
    if (!variant.viewport.hasTouch) {
      // Reached by Tab from Components, focused with no scroll, so that the
      // reader stays down the list, where the pill is shown.
      await page.$eval('[data-testid=log-parts-button]', (button) => button.focus({ preventScroll: true }))
      await page.keyboard.press('Tab')
      await sleep(300)
      looks('the pill, focused by the keyboard', [await page.evaluate(faceLook, '[data-testid=log-pill]', 'focused')])
      await page.evaluate(() => document.activeElement?.blur())
    }
    await shot('06-newer-entry')
    await page.click('[data-testid=log-pill]')
    await page.waitForFunction(() => document.querySelector('[data-testid=log-screen]').scrollTop === 0 && !document.querySelector('[data-testid=log-pill]'))
    await waitText(page, '[data-testid=log-entry-row]:first-child [data-testid=entry-says]', 'Started to run the shell command echo the newest.')
    // At the top, a newer entry simply comes first.
    stub.addEntry({ component: 'chat_turn', name: 'memory.record_message', level: 'info', fields: { sender: 'user', created: true } })
    await waitText(page, '[data-testid=log-day]:first-of-type [data-testid=log-entry-row]:first-child [data-testid=entry-says]', 'Recorded your message.', 12000)
    assert.equal(await page.$('[data-testid=log-pill]'), null, 'no pill when the user is at the top')
    await check(page, 'a newer entry at the top')
    await shot('06b-newer-at-the-top')

    // More than a page of newer entries while the user reads down the
    // list: what they hold and where they are stay, the pill says there are
    // more than a page, and the top is read only when it is pressed.
    const reading = await page.$eval('[data-testid=log-screen]', (box) => {
      box.scrollTop = 1200
      const row = [...document.querySelectorAll('[data-testid=log-entry-row]')].find((each) => each.getBoundingClientRect().top >= box.getBoundingClientRect().top)
      return { text: row.textContent, at: Math.round(row.getBoundingClientRect().top), rows: document.querySelectorAll('[data-testid=log-entry-row]').length }
    })
    for (let index = 0; index < 150; index += 1) {
      stub.addEntry({ component: 'agent', name: 'tool_called', level: 'info', fields: { tool: 'Read', call: `toolu_many${index}`, path: `/w/many-${index}` } })
    }
    await waitText(page, '[data-testid=log-pill]', 'More than 100 new entries', 12000)
    const stayed = await page.$eval('[data-testid=log-screen]', (box, text) => {
      const row = [...document.querySelectorAll('[data-testid=log-entry-row]')].find((each) => each.textContent === text)
      return { at: row ? Math.round(row.getBoundingClientRect().top) : null, rows: document.querySelectorAll('[data-testid=log-entry-row]').length }
    }, reading.text)
    assert.deepEqual(stayed, { at: reading.at, rows: reading.rows }, 'what the reader holds and where they are stay')
    await check(page, 'more than a page of newer entries')
    await shot('06c-more-than-a-page')
    await page.click('[data-testid=log-pill]')
    await waitText(page, '[data-testid=log-entry-row]:first-child [data-testid=entry-says]', 'Started to read /w/many-149.')
    await page.waitForFunction(() => document.querySelector('[data-testid=log-screen]').scrollTop === 0 && !document.querySelector('[data-testid=log-pill]'))
    assert.deepEqual(lastTop().query, { level: 'info', components: [], before: null, after: null, limit: null }, 'the pill reads the top')

    // The log unavailable.
    await toConversation(page)
    await page.waitForSelector('#composer-text')
    stub.state.logUnavailable = true
    refuse(503, '/api/log')
    await openLog(page)
    await waitText(page, '[data-testid=log-failure]', 'The log is unavailable.')
    await check(page, 'the log unavailable')
    looks('the log unavailable', [
      await band(page, '[data-testid=log-failure]', 'destructive', 'alert'),
      await page.evaluate(faceLook, '[data-testid=log-failure] button', 'rest'),
    ])
    if (!variant.viewport.hasTouch) {
      await focusByKeyboard(page, '[data-testid=log-failure] button')
      looks('Retry, focused by the keyboard', [await page.evaluate(faceLook, '[data-testid=log-failure] button', 'focused')])
    }
    await shot('07-unavailable')
    stub.state.logUnavailable = false
    await clickButton(page, 'Retry')
    await page.waitForFunction(() => !document.querySelector('[data-testid=log-failure]') && document.querySelectorAll('[data-testid=log-entry-row]').length > 0)
    await check(page, 'the log read again')

    // "What happened", from the user's message.
    await toConversation(page)
    await page.waitForSelector('[data-testid=user-message] [data-testid=message-more]')
    await page.click('[data-testid=user-message] [data-testid=message-text]')
    await page.waitForSelector('[data-testid=user-message] [data-testid=message-menu]')
    await check(page, 'a message’s menu')
    await shot('08a-message-menu')
    await clickButton(page, 'View log')
    await waitText(page, '#log-title', 'Log for your message at ')
    await waitText(page, '[data-testid=log-quote]', 'Book the train to Florence.')
    assert.ok(!(await page.$eval('[data-testid=log-quote]', (quote) => quote.textContent.includes('Duomo'))), 'the message’s first line alone')
    await page.waitForSelector('[data-testid=log-entry-row]')
    const read = stub.logReads[stub.logReads.length - 1]
    assert.equal(read.path, `/api/log/messages/${encodeURIComponent(ODD_ID)}`, 'the message’s ID goes into the path percent-encoded')
    assert.equal(read.id, ODD_ID)
    const story = await page.$$eval('[data-testid=log-entry-row]', (rows) => rows.map((row) => ({ at: Date.parse(row.querySelector('time').getAttribute('datetime')), says: row.querySelector('[data-testid=entry-says]').textContent })))
    assert.ok(story.every((each, index) => index === 0 || each.at >= story[index - 1].at), 'one message’s entries run oldest first')
    assert.equal(story[0].says, 'Started replying to your message.')
    assert.ok(story.some((each) => each.says === 'You denied it.'), 'the user’s answer is in the story')
    assert.equal(await page.$('#log-level'), null, 'one message’s entries have no filters')
    assert.equal(await page.$('[data-testid=log-older]'), null, 'and no paging')
    await check(page, 'what happened for a message')
    looks('what happened for a message', [
      await page.evaluate(logLook),
      await page.$eval('#log-level', selectLook, 'rest'),
      await page.evaluate(faceLook, '[data-testid=log-head] > button', 'rest'),
    ])
    if (!variant.viewport.hasTouch) {
      await focusByKeyboard(page, '[data-testid=log-head] > button')
      looks('View full log, focused by the keyboard', [await page.evaluate(faceLook, '[data-testid=log-head] > button', 'focused')])
      await page.evaluate(() => document.activeElement?.blur())
    }
    await shot('08-what-happened')

    // From the reply: the same message's entries.
    await toConversation(page)
    await page.waitForSelector('[data-testid=agent-message] [data-testid=message-more]')
    await page.click('[data-testid=agent-message] [data-testid=message-text]')
    await clickButton(page, 'View log')
    await waitText(page, '#log-title', 'Log for your message at ')
    await page.waitForSelector('[data-testid=log-entry-row]')
    assert.equal(stub.logReads[stub.logReads.length - 1].id, ODD_ID, 'a reply opens its user message’s entries')
    assert.equal(await page.$$eval('[data-testid=log-entry-row]', (rows) => rows.length), story.length)
    // More than 1,000 entries for the message: its newest 1,000 are shown,
    // and the top says that older ones are not.
    assert.equal(await page.$('[data-testid=log-older-left]'), null)
    const later = Date.now()
    stub.keepEntries(Array.from({ length: 1000 }, (_, index) => ({ at: later + index, component: 'agent', name: 'tool_returned', level: 'debug', message_id: ODD_ID, fields: { tool: 'Read', call: `toolu_late${index}`, result: 'ok' } })))
    await waitText(page, '[data-testid=log-older-left]', 'Showing the newest 1,000 entries for this message.', 12000)
    const newest = await page.$$eval('[data-testid=entry-says]', (rows) => ({ count: rows.length, first: rows[0].textContent }))
    assert.equal(newest.count, 1000)
    assert.notEqual(newest.first, 'Started replying to your message.', 'the oldest are the ones left out')
    await check(page, 'what happened, with older entries left out')
    looks('what happened, with older entries left out', [await band(page, '[data-testid=log-older-left]', 'warning', 'status')])
    await page.$eval('[data-testid=log-screen]', (box) => {
      box.scrollTop = 0
    })
    await shot('08b-older-not-shown')
    await clickButton(page, 'View full log')
    await waitText(page, '#log-title', 'Log')
    await page.waitForFunction(() => document.querySelectorAll('[data-testid=log-entry-row]').length === 100)

    // A request waiting: "Allow" stands at the same pixel over the
    // conversation, the log, "What happened" and Settings. While a request
    // waits nothing behind it can be used, so the user cannot go from one
    // screen to another under it; a request comes over each screen in turn,
    // and is answered there.
    const allowOver = async (where, go) => {
      stub.script(async (turn) => {
        turn.record()
        await turn.wait(1200)
        const request = turn.permission({ tool: 'Bash', input: { command: 'ls -la ~/Workspace' }, grants: [], seconds_left: 570 })
        await turn.answered(request.id)
        turn.reply('Listed.')
      })
      await toConversation(page).catch(() => undefined)
      await page.waitForSelector('#composer-text')
      await page.click('#composer-text')
      await page.type('#composer-text', 'List the workspace.')
      await page.click('[data-testid=composer-send]')
      await go()
      await page.waitForSelector(`[data-testid=answer-allow]${FREE}`, { timeout: 10000 })
      await page.waitForFunction(() => document.querySelector('dialog[data-testid=request-dialog]')?.getAnimations().length === 0, { polling: 50 })
      const box = await page.$eval('[data-testid=answer-allow]', (button) => {
        const rect = button.getBoundingClientRect()
        return { left: Math.round(rect.left), top: Math.round(rect.top), width: Math.round(rect.width), height: Math.round(rect.height) }
      })
      if (where === 'the log') {
        await check(page, 'a request over the log')
        await shot('11-request-over-the-log')
      }
      await page.click('[data-testid=answer-deny]')
      await page.waitForFunction(() => !document.querySelector('[data-testid=permission-request]'))
      return { where, ...box }
    }
    await toConversation(page)
    const inConversation = await allowOver('the conversation', async () => undefined)
    const overLog = await allowOver('the log', async () => {
      await openLog(page)
      await page.waitForSelector('[data-testid=log] [data-testid=log-entry-row]')
    })
    const overStory = await allowOver('What happened', async () => {
      await page.click('[data-testid=user-message] [data-testid=message-text]')
      await clickButton(page, 'View log')
      await page.waitForSelector('[data-testid=log] [data-testid=log-entry-row]')
    })
    const overSettings = await allowOver('Settings', async () => {
      await page.click('#open-settings')
      await page.waitForSelector('[data-testid=settings-panel]')
    })
    for (const over of [overLog, overStory, overSettings]) {
      assert.deepEqual({ ...over, where: 'the conversation' }, inConversation, `"Allow" over ${over.where} stands where it stands in the conversation`)
    }
    await toConversation(page)
    await waitText(page, '[data-testid=agent-message] [data-testid=message-text]', 'Listed.')
    await openLog(page)
    await page.waitForFunction(() => document.querySelectorAll('[data-testid=log-entry-row]').length === 100)

    // A damaged log begun again: its IDs start from 1. What the reader
    // holds stays, the pill says so, and pressing it reads the log again
    // from the top.
    stub.resetLog()
    stub.addEntry({ component: 'log', name: 'opened', level: 'info', fields: { kept: 0 } })
    stub.addEntry({ component: 'theophilus', name: 'started', level: 'info', fields: { port: 8765 } })
    await waitText(page, '[data-testid=log-pill]', 'The log was reset', 12000)
    assert.equal(await page.$$eval('[data-testid=log-entry-row]', (rows) => rows.length), 100, 'what the reader holds stays')
    await check(page, 'a log begun again, said on the pill')
    await shot('09a-begun-again-pill')
    await page.click('[data-testid=log-pill]')
    await page.waitForFunction(() => document.querySelectorAll('[data-testid=log-entry-row]').length === 3, { timeout: 12000 })
    await waitText(page, '[data-testid=entry-says]', 'The log was damaged, so it was reset.')
    await waitText(page, '[data-testid=log-end]', 'No older entries. The log keeps 30 days, back to ')
    await check(page, 'a damaged log begun again')
    await shot('09-begun-again')

    // With a keyboard: each "⋯" control is named by its message's time;
    // opening "What happened" puts the focus on its heading; going back
    // puts it on the control it came from.
    if (!variant.viewport.hasTouch) {
      await toConversation(page)
      await page.waitForSelector('[data-testid=user-message] [data-testid=message-more]')
      const names = await page.$$eval('[data-testid=message-more]', (buttons) => buttons.map((button) => button.getAttribute('aria-label')))
      assert.equal(new Set(names).size, names.length, `each control is named for its own message: ${JSON.stringify(names)}`)
      assert.ok(names.every((name) => /^Details of (your message|the reply to your message) from \d\d:\d\d:\d\d: (Book the train to Florence\.|List the workspace\.)$/.test(name)), `each is named by its message's time: ${JSON.stringify(names)}`)
      const control = await page.$eval('[data-testid=user-message] [data-testid=message-more]', (button) => button.id)
      await page.focus(`#${control}`)
      await page.keyboard.press('Enter')
      await page.keyboard.press('Tab')
      assert.equal(await page.evaluate(() => document.activeElement?.textContent?.trim()), 'View log')
      await page.keyboard.press('Enter')
      await waitText(page, '#log-title', 'Log for your message')
      await page.waitForFunction(() => document.activeElement?.id === 'log-title')
      await shot('12-focus-on-the-heading')
      await page.focus('#back-to-conversation')
      await page.keyboard.press('Enter')
      await page.waitForFunction((id) => document.activeElement?.id === id, {}, control)
      // The log is in Settings, opened from the portrait.
      await page.focus('#open-settings')
      await page.keyboard.press('Enter')
      await page.waitForSelector('#open-log')
      await logReads(page)
      await page.focus('#open-log')
      await page.keyboard.press('Enter')
      await page.waitForFunction(() => document.activeElement?.id === 'log-title')
      await page.focus('#back-to-conversation')
      await page.keyboard.press('Enter')
      await page.waitForFunction(() => document.activeElement?.id === 'open-log')
      await check(page, 'the focus, back where it came from')
      // A request answered with the keyboard over the log: the focus goes
      // back to where it was when the request came, the log's heading.
      stub.script(async (turn) => {
        turn.record()
        await turn.wait(1500)
        const request = turn.permission({ tool: 'Bash', input: { command: 'ls' }, grants: [], seconds_left: 570 })
        await turn.answered(request.id)
        turn.reply('Listed again.')
      })
      await toConversation(page)
      await page.click('#composer-text')
      await page.type('#composer-text', 'List it again.')
      await page.keyboard.press('Enter')
      await page.focus('#open-settings')
      await page.keyboard.press('Enter')
      await page.waitForSelector('#open-log')
      await logReads(page)
      await page.focus('#open-log')
      await page.keyboard.press('Enter')
      await page.waitForFunction(() => document.activeElement?.id === 'log-title')
      // The request is the browser's modal dialog,
      // which takes the focus itself, and gives it back as it leaves.
      await page.waitForFunction(() => document.activeElement?.matches('dialog[data-testid=request-dialog]'), { timeout: 10000 })
      await page.waitForSelector(`[data-testid=answer-deny]${FREE}`)
      await page.keyboard.press('Tab')
      assert.equal(await page.evaluate(() => document.activeElement?.textContent?.trim()), 'Deny')
      await page.keyboard.press('Enter')
      await page.waitForFunction(() => !document.querySelector('[data-testid=permission-request]'))
      await page.waitForFunction(() => document.activeElement?.id === 'log-title')
    }

    // At twice the size, as a phone's zoom gives it: "Log" and "Settings"
    // in the header, and the log's filters, stay inside the window.
    if (variant.viewport.isMobile) {
      await page.setViewport({ ...variant.viewport, width: 195, height: 422, deviceScaleFactor: 4 })
      await check(page, 'the log at twice the size')
      await shot('10a-log-twice-the-size')
      await toConversation(page)
      await page.waitForSelector('#composer-text')
      await check(page, 'the header at twice the size')
      await shot('10-header-twice-the-size')
      await page.setViewport(variant.viewport)
    }

    assert.deepEqual(quiet(), [], 'nothing heard, and every refusal the scenario provoked was logged')
  } finally {
    await context.close().catch(() => undefined)
    await stub.stop()
  }

  async function check(where, step) {
    const wide = await where.evaluate(() => {
      const width = window.innerWidth
      const found = []
      if (document.documentElement.scrollWidth > width) found.push(`the document is ${document.documentElement.scrollWidth} wide`)
      const boxes = '[data-testid=top], [data-testid=message-text], [data-testid=message-row], [data-testid=message-menu], [data-testid=log], [data-testid=log-head], [data-testid=log-filters], #log-parts, [data-testid=chip], [data-testid=log-failure], [data-testid=log-dropped], [data-testid=log-older-left], [data-testid=log-entry-row], [data-testid=entry-fields], [data-testid=log-pill]'
      for (const element of document.querySelectorAll(boxes)) {
        const box = element.getBoundingClientRect()
        if (box.width && (box.right > width + 0.5 || box.left < -0.5)) found.push(`${element.className} runs from ${Math.round(box.left)} to ${Math.round(box.right)}`)
      }
      for (const element of document.querySelectorAll('[data-testid=conversation-view], [data-testid=log-screen], [data-testid=log-list], [data-testid=log-entries], [data-testid=log-entry-row] button, [data-testid=entry-says], [data-testid=entry-fields] dd, [data-testid=log-quote], [data-testid=top]')) {
        if (element.scrollWidth > element.clientWidth + 1) found.push(`${element.className || element.tagName} holds ${element.scrollWidth} in ${element.clientWidth}`)
      }
      return found
    })
    assert.deepEqual(wide, [], `${variant.name}, ${step}: wider than the window`)
    assert.deepEqual(heard, [], `${variant.name}, ${step}: messages in the console`)
  }
}

// What Chrome's accessibility tree says of Components: its role, its name,
// whether it is expanded, and the role and name of each part of the page it
// controls.
async function heardAtComponents(page) {
  const cdp = await page.createCDPSession()
  try {
    const { result } = await cdp.send('Runtime.evaluate', { expression: "document.querySelector('[data-testid=log-parts-button]')" })
    const [button] = (await cdp.send('Accessibility.getPartialAXTree', { objectId: result.objectId, fetchRelatives: false })).nodes
    const property = (name) => button.properties?.find((each) => each.name === name)?.value
    const controls = []
    for (const { backendDOMNodeId } of property('controls')?.relatedNodes ?? []) {
      const [node] = (await cdp.send('Accessibility.getPartialAXTree', { backendNodeId: backendDOMNodeId, fetchRelatives: false })).nodes
      controls.push({ role: node.role?.value, name: node.name?.value })
    }
    return { role: button.role?.value, name: button.name?.value, expanded: property('expanded')?.value ?? false, controls }
  } finally {
    await cdp.detach()
  }
}

// Asserts that what each look read differs in nothing from A's drawing.
function looks(step, found) {
  assert.deepEqual(want(found.flat()), [], `${step}: drawn otherwise than A draws it`)
}

// A band of the App's news, as the kit's Alert draws it in a tone and a
// role: what differs from A's drawing, each line naming the band.
async function band(page, selector, tone, role) {
  const problems = await page.$eval(selector, alertLook, { role, fill: `${tone}-subtle`, edge: null, icon: tone })
  return problems.map((problem) => `${selector}: ${problem}`)
}

function sleep(milliseconds) {
  return new Promise((resolve) => setTimeout(resolve, milliseconds))
}

async function chips(page) {
  return page.$$eval('[data-testid=chip] [data-testid=chip-label]', (each) => each.map((label) => label.textContent.trim()))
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
    const found = await page.$$eval(selector, (elements) => elements.map((element) => element.textContent.replace(/\s+/g, ' ').trim()).slice(0, 8)).catch(() => [])
    throw new Error(`waited for “${text}” in ${selector}, and found ${JSON.stringify(found)}`, { cause: error })
  }
}

async function clickButton(page, text) {
  const button = await page.waitForSelector(`::-p-xpath(//button[normalize-space(.)="${text}"])`, { visible: true })
  await button.click()
}

// Settings opens from the portrait at the top of the
// conversation, and holds the log; the log goes back to where it was
// opened from.
async function openLog(page) {
  if (!(await page.$('#open-log'))) {
    await page.click('#open-settings')
    await page.waitForSelector('#open-log')
  }
  await logReads(page)
  await page.click('#open-log')
}

// The control reached by its ID says "Log".
async function logReads(page) {
  assert.equal(await page.$eval('#open-log', (button) => button.textContent.trim()), 'View log')
}

async function toConversation(page) {
  await page.click('#back-to-conversation')
  if (await page.$('[data-testid=settings-panel]')) await page.click('#back-to-conversation')
  await page.waitForSelector('[data-testid=conversation-top]')
}

async function clickLabel(page, text) {
  const label = await page.waitForSelector(`::-p-xpath(//label[normalize-space(.)="${text}"])`, { visible: true })
  await label.click()
}
