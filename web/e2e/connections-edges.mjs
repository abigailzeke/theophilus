// Settings' Connections group at its edges, in
// headless Chrome against the real API server of e2e/connections_server.py.
//
// - At 320 points, in light and in dark, with a server of the user's own
//   whose name has 64 characters, the most the form takes, and whose
//   command has 300, with no space to break it: nothing goes past the
//   window's side, and the name and the command are each shown whole.
// - The keyboard: the account's connectors' switch, reached by Tab, turns
//   with Space and with Enter, and says so by aria-checked; the tools'
//   toggle says aria-expanded; the Remove question is a group whose first
//   control has the focus.
// - No secret anywhere the page keeps: a marker planted as a variable's
//   value and in a URL's query is in no answer the page read, nowhere in
//   the page's HTML, its attributes included, and in neither of its
//   storages.
// - The looks of Connections that a user would notice gone, read from
//   computed style against the theme's tokens, on a phone and a desktop,
//   light and dark (see looks, below).
//
// Pictures go to E2E_SHOTS, or to e2e/shots. The server is started
// with PYTHON, and with PYTHONPATH set here to the repository's src and
// tests/theophilus.

import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { mkdir, mkdtemp, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import readline from 'node:readline'
import { fileURLToPath } from 'node:url'
import puppeteer from 'puppeteer-core'
import { QUIET, listen, measure, openSections, quiet, refuse } from './drive.mjs'
import { python } from './python.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const ROOT = path.resolve(HERE, '../..')
const SHOTS = path.resolve(process.env.E2E_SHOTS ?? path.join(HERE, 'shots'))
const CHROME = process.env.CHROME_PATH ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const PYTHON = python()
const NARROW = { width: 320, height: 700, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
const MARKER = `E2E-MARKER-${Date.now().toString(36)}`
const TYPED = `E2E-TYPED-${Date.now().toString(36)}`
const LONG_NAME = 'n'.repeat(40) + '-' + 'x'.repeat(23)
const LONG_COMMAND = '/opt/' + 'c'.repeat(295)
// The looks' sizes, a phone's and a desktop's.
const LOOK_SIZES = [
  ['phone', { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true }],
  ['desktop', { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false, hasTouch: false }],
]
// What the latest run found, for the looks: the user's own two, connected
// with its tools and wanting a sign-in, and the account's connectors in
// every other state, one the App has no words for among them.
const LOOK_SEEN = [
  { name: 'personal-mail', status: 'connected', source: 'dynamic', from: 'server_list', tools: ['search_gmail_messages', 'send_gmail_message'] },
  { name: 'board', status: 'needs-auth', source: 'dynamic', from: 'server_list', tools: [] },
  { name: 'claude.ai Gmail', status: 'connected', source: 'claudeai', from: 'account', tools: ['search_threads'] },
  { name: 'claude.ai Calendar', status: 'needs-auth', source: 'claudeai', from: 'account', tools: [] },
  { name: 'claude.ai Slow Board', status: 'pending', source: 'claudeai', from: 'account', tools: [] },
  { name: 'claude.ai Drive', status: 'failed', source: 'claudeai', from: 'account', tools: null },
  { name: 'claude.ai Notes', status: 'disabled', source: 'claudeai', from: 'account', tools: null },
  { name: 'claude.ai Board', status: 'restarting', source: 'claudeai', from: 'account', tools: null },
]
const OWN = '[data-testid=connections-own] > [data-testid=connections-list]'

const scratch = await mkdtemp(path.join(tmpdir(), 'theophilus-connections-edges-'))
await mkdir(SHOTS, { recursive: true })
const browser = await puppeteer.launch({
  executablePath: CHROME,
  headless: true,
  userDataDir: path.join(scratch, 'chrome'),
  args: ['--headless=new', '--use-mock-keychain', '--password-store=basic', '--no-first-run', '--no-default-browser-check', '--disable-background-networking', '--disable-component-update', '--disable-sync', '--disable-extensions'],
})

let failures = 0
let passed = 0
async function step(what, run) {
  try {
    await run()
    passed += 1
    console.log(`passed: ${what}`)
  } catch (error) {
    failures += 1
    console.error(`FAILED: ${what}\n  ${error.message.split('\n').join('\n  ')}`)
  }
}

try {
  assert.equal(LONG_NAME.length, 64)
  assert.equal(LONG_COMMAND.length, 300)
  for (const theme of ['light', 'dark']) await edges(theme)
  for (const [name, size] of LOOK_SIZES) for (const theme of ['light', 'dark']) await looks(name, size, theme)
  await step(`the looks: ${QUIET}`, async () => {
    assert.deepEqual(quiet(), [])
  })
} finally {
  await browser.close()
  await rm(scratch, { recursive: true, force: true })
}
console.log(`${passed} passed, ${failures} failed`)
process.exit(failures ? 1 : 0)

async function serve() {
  const folder = await mkdtemp(path.join(scratch, 'server-'))
  const child = spawn(PYTHON, [path.join(HERE, 'connections_server.py'), folder, MARKER], {
    stdio: ['pipe', 'pipe', 'pipe'],
    env: { ...process.env, PYTHONPATH: [path.join(ROOT, 'src'), path.join(ROOT, 'tests', 'theophilus')].join(path.delimiter), PYTHONDONTWRITEBYTECODE: '1' },
  })
  const lines = readline.createInterface({ input: child.stdout })
  const queue = []
  let waiting = null
  lines.on('line', (line) => (waiting ? (waiting(line), (waiting = null)) : queue.push(line)))
  const next = () => new Promise((resolve) => (queue.length ? resolve(queue.shift()) : (waiting = resolve)))
  const { address } = JSON.parse(await next())
  return {
    url: `http://127.0.0.1:${address[1]}/`,
    async said(seen, connectors) {
      child.stdin.write(`${JSON.stringify({ seen, connectors })}\n`)
      return JSON.parse(await next())
    },
    async stop() {
      child.stdin.end()
      const last = JSON.parse(await next())
      await new Promise((resolve) => (child.exitCode !== null ? resolve() : child.on('exit', resolve)))
      return last
    },
  }
}

async function typed(page, selector, value) {
  await page.$eval(selector, (field) => {
    field.value = ''
    field.dispatchEvent(new Event('input'))
  })
  await page.type(selector, value, { delay: 0 })
}

async function waitText(page, selector, text) {
  await page.waitForFunction((where, wanted) => [...document.querySelectorAll(where)].some((element) => element.textContent.replace(/\s+/g, ' ').includes(wanted)), { timeout: 10000, polling: 100 }, selector, text)
}

function sleep(milliseconds) {
  return new Promise((resolve) => setTimeout(resolve, milliseconds))
}

async function edges(theme) {
  const server = await serve()
  const context = await browser.createBrowserContext()
  const page = await context.newPage()
  await listen(page)
  await measure(page)
  const answers = []
  page.on('response', async (response) => {
    if (!response.url().includes('/api/') || response.url().includes('/api/notices')) return
    try {
      answers.push(await response.text())
    } catch {
      // No body.
    }
  })
  try {
    await page.emulate({ viewport: NARROW, userAgent: await browser.userAgent() })
    await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
    await page.goto(server.url, { waitUntil: 'load' })
    await page.waitForSelector('#composer-text')
    await page.click('#open-settings')
    await page.waitForSelector('#account-connectors')
    await openSections(page, 'agent')

    await step(`${theme}: a name of 64 and a command of 300 characters are added, and shown whole within 320 points`, async () => {
      await typed(page, '#connection-new-name', LONG_NAME)
      await typed(page, '#connection-new-command', LONG_COMMAND)
      await typed(page, '#connection-new-args', `--key-file "/tmp/a b" ''`)
      await typed(page, '#connection-new-env', `LONG_KEY=${TYPED}`)
      await page.click('#connection-add')
      await waitText(page, '[data-testid=connections-own] > [data-testid=connections-list] [data-testid=connection-name]', LONG_NAME)
      const shown = await page.$$eval('[data-testid=connection-thing]', (each) => each.map((element) => element.textContent.trim()))
      // A program is shown by its command's last
      // path component and how many arguments it has, never by them.
      assert.ok(shown.some((each) => each.includes(LONG_COMMAND.split('/').pop())), `the command is not shown whole: ${JSON.stringify(shown).slice(0, 200)}`)
      assert.ok(shown.some((each) => each.endsWith(', 3 arguments')), `the arguments: ${JSON.stringify(shown)}`)
      const past = await page.evaluate(() => {
        const width = window.innerWidth
        const out = []
        if (document.documentElement.scrollWidth > width) out.push(`the page is ${document.documentElement.scrollWidth} wide`)
        for (const element of document.querySelectorAll('[data-testid=connections-group] *')) {
          const box = element.getBoundingClientRect()
          if (box.width && (box.left < -0.5 || box.right > width + 0.5)) out.push(`${element.tagName}.${element.className} ${Math.round(box.left)}..${Math.round(box.right)}`)
        }
        return out
      })
      assert.deepEqual(past, [])
      await page.$eval('[data-testid=connections-own] > [data-testid=connections-list]', (list) => list.scrollIntoView({ block: 'start' }))
      await page.screenshot({ path: path.join(SHOTS, `connections-edges-long-${theme}.png`) })
    })

    await step(`${theme}: a URL with a key in its query is added`, async () => {
      await page.click('#connection-new-kind-url')
      await page.waitForSelector('#connection-new-url')
      await typed(page, '#connection-new-name', 'weather')
      await typed(page, '#connection-new-url', `https://mcp.example.com/weather?key=${TYPED}#${TYPED}`)
      await page.click('#connection-add')
      await waitText(page, '[data-testid=connections-own] > [data-testid=connections-list] [data-testid=connection-name]', 'weather')
    })

    await step(`${theme}: Enter on the chosen type sends the form, as it did on the native radios, and the empty name is refused under it`, async () => {
      await page.focus('#connection-new-kind-url')
      await page.keyboard.press('Enter')
      await page.waitForSelector('#connection-new-name-error', { timeout: 5000 })
      assert.equal(await page.evaluate(() => document.activeElement?.id), 'connection-new-name')
    })

    await step(`${theme}: the switch is reached by Tab and turns with Space and with Enter`, async () => {
      await page.$eval('#account-connectors', (each) => each.scrollIntoView({ block: 'center' }))
      assert.equal(await page.$eval('#account-connectors', (each) => each.getAttribute('role')), 'switch')
      // Tab to it from the control before it.
      await page.evaluate(() => {
        const all = [...document.querySelectorAll('button, input, textarea, a[href]')].filter((each) => !each.disabled && each.offsetParent !== null)
        const at = all.indexOf(document.getElementById('account-connectors'))
        all[at - 1].focus()
      })
      await page.keyboard.press('Tab')
      assert.equal(await page.evaluate(() => document.activeElement?.id), 'account-connectors')
      const before = await page.$eval('#account-connectors', (each) => each.getAttribute('aria-checked'))
      await page.keyboard.press('Space')
      await page.waitForFunction((was) => document.querySelector('#account-connectors').getAttribute('aria-checked') !== was, { timeout: 5000 }, before)
      await new Promise((resolve) => setTimeout(resolve, 300))
      // The switch keeps the focus once it has turned, so that the next
      // key is still the switch's.
      assert.equal(await page.evaluate(() => document.activeElement?.id || document.activeElement?.tagName), 'account-connectors', 'the focus left the switch once it turned')
      await page.keyboard.press('Enter')
      await page.waitForFunction((was) => document.querySelector('#account-connectors').getAttribute('aria-checked') === was, { timeout: 5000 }, before)
    })

    await step(`${theme}: the tools' toggle says whether it is open, and the Remove question takes the focus`, async () => {
      await server.said([{ name: LONG_NAME, status: 'connected', source: 'dynamic', from: 'server_list', tools: ['a', 'b'] }, { name: 'claude.ai Gmail', status: 'connected', source: 'claudeai', from: 'account', tools: ['search_threads'] }], true)
      await page.waitForSelector('#connection-0-tools-toggle', { timeout: 10000 })
      assert.equal(await page.$eval('#connection-0-tools-toggle', (each) => each.getAttribute('aria-expanded')), 'false')
      await page.focus('#connection-0-tools-toggle')
      await page.keyboard.press('Enter')
      await page.waitForFunction(() => document.querySelector('#connection-0-tools-toggle').getAttribute('aria-expanded') === 'true', { timeout: 5000 })
      await page.focus('#connection-0-remove')
      await page.keyboard.press('Enter')
      await page.waitForSelector('[data-testid=connection-ask][role=group]', { timeout: 5000 })
      assert.equal(await page.evaluate(() => document.activeElement?.id), 'connection-0-confirm')
      await page.$eval('[data-testid=connection-ask]', (ask) => ask.scrollIntoView({ block: 'center' }))
      await page.screenshot({ path: path.join(SHOTS, `connections-edges-ask-${theme}.png`) })
    })

    await step(`${theme}: no secret in any answer, the page's HTML or its storage`, async () => {
      const html = await page.evaluate(() => document.documentElement.outerHTML)
      const stored = await page.evaluate(() => JSON.stringify({ ...window.localStorage }) + JSON.stringify({ ...window.sessionStorage }))
      for (const [where, said] of [['the HTML', html], ['the storage', stored], ...answers.map((each, at) => [`answer ${at}`, each])]) {
        assert.ok(!said.includes(MARKER) && !said.includes(TYPED), `${where} holds a secret`)
      }
      const last = await server.stop()
      for (const entry of last.entries) assert.ok(!JSON.stringify(entry).includes(TYPED) && !JSON.stringify(entry).includes(MARKER), 'a log entry holds a secret')
    })

    await step(`${theme}: ${QUIET}`, async () => {
      assert.deepEqual(quiet(), [])
    })
  } finally {
    await context.close()
  }
}

// The looks of Connections that a user would notice gone, on a phone and a
// desktop, light and dark, against the same real server, with a save held
// or refused where a state needs one: the room of the group's four parts
// and the hairlines between them; a row at rest and its Remove focused; a
// tool count at rest, focused and open, its words in line with the row's;
// each state's badge, and where to sign in; the account's switch on, held
// and off, and focused; each field's face at rest, focused and in error,
// its sentence under it, no alert; the type's segments, chosen and not,
// and focused; the URL's field; the textarea at rest and at its stop; Add
// connection held while it saves, and the line that says it was added; the
// question before a removal, every Remove held while one is on its way, a
// change that failed, and the connections not read.
async function looks(name, size, theme) {
  const mode = `${name} ${theme}`
  const desktop = !size.hasTouch
  const server = await serve()
  const context = await browser.createBrowserContext()
  const page = await context.newPage()
  await listen(page, { label: mode })
  await measure(page)
  // One request at a time may be held, by its method and path, until the
  // drive lets it go on or refuses it.
  let holding = null
  let held = null
  await page.setRequestInterception(true)
  page.on('request', (request) => {
    if (`${request.method()} ${new URL(request.url()).pathname}` === holding) {
      holding = null
      held = request
      return
    }
    void request.continue()
  })
  const hold = (what) => {
    holding = what
    held = null
  }
  const look = async (what, focused) => {
    if (desktop) await page.mouse.move(1, 1)
    await sleep(300)
    return page.evaluate(looksOf, what, { focused, own: OWN })
  }
  const expect = (label, what, focused = null) =>
    step(`${mode}: ${label}`, async () => {
      assert.deepEqual(await look(what, focused), [])
    })
  const into = (selector) => page.$eval(selector, (element) => element.scrollIntoView({ block: 'center' }))
  try {
    await page.emulate({ viewport: size, userAgent: await browser.userAgent() })
    await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
    await page.goto(server.url, { waitUntil: 'load' })
    await page.waitForSelector('#composer-text')
    await page.click('#open-settings')
    await page.waitForSelector('#connection-found-0')
    await openSections(page, 'agent')
    await into('[data-testid=connections-found]')
    await expect('the servers found in Claude Code, each a row with its Add an outline pill', 'found')

    // Both found servers copied, and what the latest run found of them.
    for (const wanted of ['personal-mail', 'board']) {
      await page.click('#connection-found-0')
      await waitText(page, `${OWN} [data-testid=connection-name]`, wanted)
    }
    await server.said(LOOK_SEEN, true)
    await page.waitForSelector('[data-testid=connections-account-list]')
    await page.waitForSelector('[data-testid=connection-own-sign-in]')
    await into(OWN)
    await expect('each of the four parts padded 20 by 16, 24 from md, and closed by a hairline but the last; each row a title over its grey lines, split from the next by a hairline, with Remove an outline pill at its end', 'rows')
    await tabTo(page, '#connection-0-remove')
    await expect('Remove focused by the keyboard draws the theme\'s ring', 'focused', '#connection-0-remove')
    await expect('the tool count a ghost pill whose words stand in line with the row\'s, its chevron down', 'ghost')
    await tabTo(page, '#connection-0-tools-toggle')
    await expect('the tool count focused by the keyboard draws the theme\'s ring', 'focused', '#connection-0-tools-toggle')
    await page.keyboard.press('Enter')
    await page.waitForSelector('#connection-0-tools li')
    await expect('the tool count open: its chevron up, the names 4 under it, each a subject', 'open')
    await into('[data-testid=connections-account-list]')
    await expect('each state a badge in its tone, its icon at A\'s stroke', 'badges')
    await expect('where to sign in, a link in the link\'s green, its box 44 tall in its line', 'link')

    // The account's switch: on, focused, held while it saves, and off.
    await into('#account-connectors')
    await expect('the account\'s switch on: her green track, its words and its state, its lines 4 apart', 'switch')
    await tabTo(page, '#account-connectors')
    await expect('the switch focused by the keyboard draws the theme\'s ring', 'focused', '#account-connectors')
    hold('PUT /api/account-connectors')
    await page.keyboard.press('Space')
    await page.waitForSelector('#account-connectors[aria-disabled=true]')
    await expect('the switch held while it saves: its track dashed and empty, its words grey', 'switch-held')
    await held.continue()
    await page.waitForSelector('#account-connectors[aria-checked=false]:not([aria-disabled])')
    await expect('the switch off: its track the muted fill under the control\'s edge', 'switch-off')
    await page.keyboard.press('Space')
    await page.waitForSelector('#account-connectors[aria-checked=true]:not([aria-disabled])')

    // The form: each field at rest and focused, the segments, the fields
    // in error, and the textarea at its stop.
    await into('[data-testid=connection-add-form]')
    await expect('each field at rest: the card under the control\'s edge, the field\'s corner and height, words of 16, the program\'s in monospace', 'fields')
    for (const id of ['connection-new-name', 'connection-new-command', 'connection-new-args', 'connection-new-env']) {
      await tabTo(page, `#${id}`)
      await expect(`#${id} focused by the keyboard draws the theme's ring`, 'focused', `#${id}`)
    }
    await expect('the type\'s segments: one edged pill, the chosen one her green, under a label drawn as a field\'s', 'segments')
    await step(`${mode}: the type is said once, in Chrome's tree: a radio group named Type with no group round it, each segment a radio named by its words`, async () => {
      assert.deepEqual(await typeHeard(page), { groups: [], radiogroups: ['Type'], radios: ['Local program, checked', 'URL, not checked'] })
    })
    await tabTo(page, '#connection-new-program')
    await expect('the chosen segment focused by the keyboard draws the theme\'s ring', 'focused', '#connection-new-program')
    // A URL: its segment chosen by the arrow key, its field at rest, focused
    // and in error; then the program again.
    await page.keyboard.press('ArrowRight')
    await page.waitForSelector('#connection-new-url')
    await expect('URL chosen: its segment her green, the other on nothing', 'segments')
    await expect('the URL\'s field at rest, in monospace', 'url')
    await tabTo(page, '#connection-new-url')
    await expect('the URL\'s field focused by the keyboard draws the theme\'s ring', 'focused', '#connection-new-url')
    await typed(page, '#connection-new-url', 'mcp.example.com')
    await page.click('#connection-add')
    await page.waitForSelector('#connection-new-url-error')
    await expect('the URL\'s field in error: its edge doubled in red, its sentence under it, and no alert', 'url-error')
    await page.click('#connection-new-program')
    await page.waitForSelector('#connection-new-command')
    await typed(page, '#connection-new-name', '')
    await typed(page, '#connection-new-command', 'uvx recipes-mcp')
    await typed(page, '#connection-new-env', 'RECIPES_KEY=1\nRECIPES_DIR ~/Recipes')
    await page.click('#connection-add')
    await page.waitForSelector('#connection-new-env-error')
    await expect('each field in error: its edge doubled in red, its sentence red with its icon under it, and no alert', 'errors')
    await expect('the first field in error has the focus, and draws the theme\'s ring', 'focused', '#connection-new-name')
    await typed(page, '#connection-new-env', Array.from({ length: 12 }, (_, at) => `NAME_${at}=${at}`).join('\n'))
    await expect('the textarea stopped at eight lines with its padding and its edge, the rest scrolled with the caret\'s line in view, and no grip', 'stop')

    // A program added: held while it saves, then said.
    await typed(page, '#connection-new-name', 'recipes')
    await typed(page, '#connection-new-command', 'uvx')
    await typed(page, '#connection-new-env', '')
    hold('POST /api/connections')
    await page.click('#connection-add')
    await page.waitForSelector('#connection-add[disabled]')
    await expect('Add connection held while it saves: dashed, empty, its words grey', 'held')
    await held.continue()
    await waitText(page, '[data-testid=connections-said]', 'Connection added.')
    await into('[data-testid=connections-said]')
    await expect('the line that says it was added, in the link\'s green with its tick', 'said')

    // A removal: asked first, every Remove held while it is on its way, and
    // refused on its way.
    await into(OWN)
    await page.click('#connection-1-remove')
    await page.waitForSelector('[data-testid=connection-ask]')
    await expect('the question before a removal: the sunken well the width of its row, Remove her green and Cancel an outline pill', 'ask')
    hold('DELETE /api/connections/board')
    await page.click('#connection-1-confirm')
    await page.waitForSelector('#connection-1-confirm[disabled]')
    await expect('while a removal is on its way, every Remove held', 'removing')
    refuse('net::ERR_FAILED', '/api/connections/board')
    await held.abort('failed')
    await page.waitForSelector('[data-testid=connections-own] [role=alert]')
    await expect('a change that failed: an alert, red with its icon, on no fill and no edge', 'failure')

    // The connections not read: the group's first part alone, saying so.
    hold('GET /api/connections')
    await page.reload({ waitUntil: 'load' })
    await page.waitForSelector('#composer-text')
    await page.click('#open-settings')
    await openSections(page, 'agent')
    while (!held) await sleep(50)
    refuse('net::ERR_FAILED', '/api/connections')
    await held.abort('failed')
    await page.waitForSelector('[data-testid=connections-own] [role=alert]')
    await into('#settings-connections')
    await expect('the connections not read: the heading, its line and the alert alone, red with its icon, on no fill and no edge', 'unread')
  } finally {
    await context.close()
    await server.stop()
  }
}

// What Chrome's accessibility tree says of the form's type: the names of
// any group in the form, of its radio groups, and of each radio with
// whether it is checked.
async function typeHeard(page) {
  const cdp = await page.createCDPSession()
  try {
    const { result } = await cdp.send('Runtime.evaluate', { expression: "document.querySelector('[data-testid=connection-add-form]')" })
    const named = async (role) => (await cdp.send('Accessibility.queryAXTree', { objectId: result.objectId, role })).nodes
    const checked = (node) => node.properties?.find((property) => property.name === 'checked')?.value.value === 'true'
    return {
      groups: (await named('group')).map((node) => node.name?.value ?? ''),
      radiogroups: (await named('radiogroup')).map((node) => node.name?.value ?? ''),
      radios: (await named('radio')).map((node) => `${node.name?.value}, ${checked(node) ? 'checked' : 'not checked'}`),
    }
  } finally {
    await cdp.detach()
  }
}

// Moves the keyboard's focus to a control by Tab, from whatever the keyboard
// reaches before it, and lets the kit's transition of its ring end.
async function tabTo(page, selector) {
  await page.$eval(selector, (control) => {
    // The last the keyboard reaches before it, past the group that holds it.
    const before = [...document.querySelectorAll('a[href], button, input, select, textarea, [tabindex]')].filter(
      (each) => each.tabIndex >= 0 && !each.disabled && !each.contains(control) && each.compareDocumentPosition(control) & Node.DOCUMENT_POSITION_FOLLOWING && each.checkVisibility(),
    )
    before.at(-1)?.focus()
  })
  await page.keyboard.press('Tab')
  await sleep(300)
}

// In the page: what differs from the look `what` names, read from computed
// style against the theme's tokens.
function looksOf(what, { focused, own }) {
  const { colour, themed } = window.e2e
  const problems = []
  const want = (label, found, meant) => {
    if (found !== meant) problems.push(`${label}: ${found}, where the theme gives ${meant}`)
  }
  const near = (label, found, meant) => {
    if (Math.abs(found - meant) > 0.5) problems.push(`${label}: ${found.toFixed(2)}, where A draws ${meant.toFixed(2)}`)
  }
  const one = (selector) => document.querySelector(selector)
  const all = (selector) => [...document.querySelectorAll(selector)]
  const box = (element) => element.getBoundingClientRect()
  const style = (element, pseudo) => getComputedStyle(element, pseudo)
  const edge = (drawn, side = 'Top') => `${drawn[`border${side}Style`]} ${drawn[`border${side}Width`]} ${drawn[`border${side}Color`]}`
  const clear = 'rgba(0, 0, 0, 0)'
  // An element's foot: its bottom edge, or none.
  const foot = (drawn) => (drawn.borderBottomWidth === '0px' ? 'none' : edge(drawn, 'Bottom'))
  const step = parseFloat(themed('width', '--spacing'))
  const wide = window.matchMedia('(min-width: 48rem)').matches
  // A pill's face, by its variant: her green, an outline on the card, a
  // ghost on nothing, or held, dashed and empty with grey words; its
  // corner, and its height, the target's.
  const face = (button, variant, label) => {
    const drawn = style(button)
    const faces = {
      default: [colour('primary'), `solid 1px ${colour('primary-edge')}`, colour('primary-foreground')],
      outline: [colour('card'), `solid 1px ${colour('input')}`, colour('foreground')],
      ghost: [clear, `solid 1px ${clear}`, colour('foreground')],
      held: [clear, `dashed 1px ${colour('input')}`, colour('muted-foreground')],
    }
    want(`${label}'s face`, [drawn.backgroundColor, edge(drawn), drawn.color].join(' | '), faces[variant].join(' | '))
    want(`${label}'s corner`, drawn.borderTopLeftRadius, themed('border-top-left-radius', '--radius-control'))
    want(`${label}'s height`, drawn.height, themed('height', '--spacing-target'))
  }
  const icon = (svg, tone, label) => {
    const drawn = svg && style(svg)
    want(`${label}'s icon`, drawn && `${drawn.width} ${drawn.height} ${drawn.color} ${drawn.strokeWidth}`, `${themed('width', '--spacing-icon-sm')} ${themed('width', '--spacing-icon-sm')} ${colour(tone)} 1.75px`)
  }
  const words = (element, label, size, weight, tone) => {
    const drawn = style(element)
    want(`${label}'s words`, `${drawn.fontSize} ${drawn.fontWeight} ${drawn.color}`, `${themed('font-size', size)} ${weight} ${colour(tone)}`)
  }
  // A field's face: the card under the control's edge, or doubled in red
  // in error, and the field's corner.
  const field = (control, error, label) => {
    const drawn = style(control)
    const red = colour('destructive')
    want(`${label}'s fill`, drawn.backgroundColor, colour('card'))
    want(`${label}'s edge`, edge(drawn), `solid 1px ${error ? red : colour('input')}`)
    const doubled = drawn.boxShadow.includes(`${red} 0px 0px 0px 1px`)
    if (error !== doubled || (!error && drawn.boxShadow !== 'none' && !/rgba\(0, 0, 0, 0\)/.test(drawn.boxShadow))) problems.push(`${label}'s second edge: ${drawn.boxShadow}`)
    want(`${label}'s corner`, drawn.borderTopLeftRadius, themed('border-top-left-radius', '--radius-field'))
    if (parseFloat(drawn.fontSize) < 16) problems.push(`${label}'s words: ${drawn.fontSize}, under 16`)
  }
  const sentence = (element, label, role) => {
    const drawn = style(element)
    want(`${label}'s role`, element.getAttribute('role'), role)
    words(element, label, '--text-sm', '500', 'destructive')
    want(`${label}'s fill and edge`, `${drawn.backgroundColor} ${drawn.borderTopWidth}`, `${clear} 0px`)
    icon(element.querySelector('svg'), 'destructive', label)
  }

  if (what === 'found') {
    const rows = all('[data-testid=connections-found] [data-testid=connection]')
    if (rows.length !== 2) problems.push(`${rows.length} found rows`)
    for (const row of rows) face(row.querySelector('button'), 'outline', `found ${row.querySelector('[data-testid=connection-name]').textContent}'s Add`)
  }
  if (what === 'rows') {
    const groups = [...one('[data-testid=connections-group]').children]
    groups.forEach((group, at) => {
      const drawn = style(group)
      want(`group ${at + 1}'s room`, `${drawn.paddingTop} ${drawn.paddingRight} ${drawn.paddingBottom} ${drawn.paddingLeft}`, wide ? '24px 24px 24px 24px' : `${5 * step}px ${4 * step}px ${5 * step}px ${4 * step}px`)
      want(`group ${at + 1}'s foot`, foot(drawn), at < groups.length - 1 ? `solid 1px ${colour('border-subtle')}` : 'none')
    })
    const heading = one('#settings-connections')
    words(heading, 'the heading', '--text-base', '600', 'foreground')
    words(heading.nextElementSibling, 'the line under it', '--text-sm', '400', 'muted-foreground')
    near('the line under the heading', box(heading.nextElementSibling).top - box(heading).bottom, step)
    const rows = all(`${own} > [data-testid=connection]`)
    rows.forEach((row, at) => {
      const drawn = style(row)
      const label = `row ${at + 1}`
      want(`${label}'s room`, `${drawn.paddingTop} ${drawn.paddingBottom}`, `${3 * step}px ${3 * step}px`)
      want(`${label}'s foot`, foot(drawn), at < rows.length - 1 ? `solid 1px ${colour('border-subtle')}` : 'none')
      if (drawn.backgroundColor !== clear) problems.push(`${label} filled ${drawn.backgroundColor}`)
      const title = row.querySelector('[data-testid=connection-name]')
      want(`${label}'s title`, `${style(title).fontSize}/${style(title).lineHeight} ${style(title).fontWeight} ${style(title).color}`, `${themed('font-size', '--text-base')}/20px 600 ${colour('foreground')}`)
      for (const line of row.querySelectorAll('[data-testid=connection-thing], [data-testid=connection-names], [data-testid=connection-own-sign-in]')) words(line, `${label}'s line "${line.textContent.trim().slice(0, 20)}"`, '--text-sm', '400', 'muted-foreground')
      const remove = row.querySelector('[id$=-remove]')
      face(remove, 'outline', `${label}'s Remove`)
      near(`${label}'s Remove, its end from the row's`, box(remove).right, box(row).right)
      near(`${label}'s Remove, its top from the title's`, box(remove).top, box(title).top)
    })
    if (rows.length !== 2) problems.push(`${rows.length} rows of the user's own`)
  }
  if (what === 'focused') {
    const active = document.activeElement
    if (!active.matches(focused)) problems.push(`the focus on ${active.id || active.tagName}, not ${focused}`)
    const drawn = style(active)
    want(`${focused}'s ring`, `${drawn.outlineStyle} ${drawn.outlineWidth} ${drawn.outlineColor} ${drawn.outlineOffset}`, `solid 3px ${colour('ring')} 2px`)
  }
  if (what === 'ghost' || what === 'open') {
    const toggle = one('#connection-0-tools-toggle')
    const open = what === 'open'
    face(toggle, 'ghost', 'the tool count')
    want('the tool count, said open', toggle.getAttribute('aria-expanded'), String(open))
    near('the tool count, pulled back from the title\'s line', box(toggle).left, box(one('#connection-0-name')).left - 3 * step)
    const chevron = toggle.querySelector('svg')
    icon(chevron, 'foreground', 'the tool count')
    want('the chevron turned', style(chevron).rotate, open ? '180deg' : 'none')
    if (open) {
      const list = one('#connection-0-tools')
      near('the names, under the count', box(list).top - box(toggle).bottom, step)
      for (const subject of list.querySelectorAll('[data-testid=subject]')) {
        const drawn = style(subject)
        want(`"${subject.textContent}"'s well`, `${drawn.backgroundColor} ${edge(drawn)}`, `${colour('sunken')} solid 1px ${colour('border-subtle')}`)
      }
    }
  }
  if (what === 'badges') {
    // A state the App has no words for is said in Claude Code's, its first
    // letter in capitals, in grey.
    const TONES = {
      'Connected': ['primary-subtle', 'primary-text'],
      'Needs sign-in': ['warning-subtle', 'warning'],
      'Failed': ['destructive-subtle', 'destructive'],
      'Still connecting': ['muted', 'muted-foreground'],
      'Turned off': ['muted', 'muted-foreground'],
      'Restarting': ['muted', 'muted-foreground'],
    }
    const seen = new Set()
    for (const badge of all('[data-testid=connection-state]')) {
      const said = badge.textContent.trim()
      const [fill, tone] = TONES[said] ?? []
      if (!fill) {
        problems.push(`a badge "${said}"`)
        continue
      }
      seen.add(said)
      want(`"${said}"'s fill`, style(badge).backgroundColor, colour(fill))
      words(badge, `"${said}"`, '--text-xs', '600', tone)
      near(`"${said}"'s height`, box(badge).height, 5 * step)
      icon(badge.querySelector('svg'), tone, `"${said}"`)
    }
    want('the tones seen', [...seen].sort().join(', '), Object.keys(TONES).sort().join(', '))
  }
  if (what === 'link') {
    const link = one('[data-testid=connections-account-list] a')
    const drawn = style(link)
    want('the link', `${drawn.color} ${drawn.textDecorationLine}`, `${colour('primary-text')} underline`)
    near('the link\'s box', box(link).height, parseFloat(themed('height', '--spacing-target')))
    near('the line it stands in', parseFloat(style(link.parentElement).lineHeight), 5 * step)
  }
  if (what === 'switch' || what === 'switch-held' || what === 'switch-off') {
    const control = one('#account-connectors')
    const track = control.querySelector('[data-slot=switch-track]')
    const drawn = style(track)
    // Held while it saves, it is still on: its green edge dashed.
    const tracks = {
      'switch': [colour('primary'), `solid 1px ${colour('primary-edge')}`],
      'switch-held': [clear, `dashed 1px ${colour('primary-edge')}`],
      'switch-off': [colour('muted'), `solid 1px ${colour('input')}`],
    }
    want('the switch\'s track', `${drawn.backgroundColor} | ${edge(drawn)}`, tracks[what].join(' | '))
    words(control.querySelector('[data-testid=switch-label]'), 'the switch', '--text-base', '500', what === 'switch-held' ? 'muted-foreground' : 'foreground')
    words(control.querySelector('[data-testid=switch-state]'), 'the switch\'s state', '--text-sm', '400', 'muted-foreground')
    // Its lines, the first 16 under it and each 4 under the one before.
    const lines = [...one('#account-connectors-says').parentElement.children]
    near('the account\'s first line, under the switch', box(lines[0]).top - box(control).bottom, 4 * step)
    lines.slice(1).forEach((line, at) => near(`the account's line ${at + 2}, under the one before`, box(line).top - box(lines[at]).bottom, step))
    if (box(control).height < parseFloat(themed('height', '--spacing-target'))) problems.push(`the switch ${box(control).height} tall`)
  }
  if (what === 'url' || what === 'url-error') {
    const control = one('#connection-new-url')
    const error = what === 'url-error'
    field(control, error, '#connection-new-url')
    want('#connection-new-url\'s height', style(control).height, themed('height', '--spacing-field'))
    if (!/mono/i.test(style(control).fontFamily)) problems.push(`#connection-new-url in ${style(control).fontFamily}`)
    if (error) sentence(one('#connection-new-url-error'), '#connection-new-url\'s sentence', null)
  }
  if (what === 'fields' || what === 'errors') {
    const error = what === 'errors'
    for (const id of ['name', 'command', 'args', 'env']) {
      const control = one(`#connection-new-${id}`)
      const wrong = error && id !== 'args'
      field(control, wrong, `#connection-new-${id}`)
      want(`#connection-new-${id}'s height`, style(control).height, id === 'env' ? `${22 * step}px` : themed('height', '--spacing-field'))
      if (id !== 'name' && !/mono/i.test(style(control).fontFamily)) problems.push(`#connection-new-${id} in ${style(control).fontFamily}`)
      words(one(`label[for=connection-new-${id}]`), `#connection-new-${id}'s label`, '--text-label', '500', 'foreground')
      if (wrong) {
        const said = one(`#connection-new-${id}-error`)
        sentence(said, `#connection-new-${id}'s sentence`, null)
        if (box(said).top < box(control).bottom) problems.push(`#connection-new-${id}'s sentence is not under it`)
      }
    }
  }
  if (what === 'segments') {
    const group = one('[data-testid=connection-add-form] [role=radiogroup]')
    const drawn = style(group)
    const label = document.getElementById(group.getAttribute('aria-labelledby'))
    want('the type\'s name', label?.textContent, 'Type')
    words(label, 'the type\'s label', '--text-label', '500', 'foreground')
    want('the pill', `${drawn.backgroundColor} | ${edge(drawn)} | ${drawn.borderTopLeftRadius}`, `${colour('card')} | solid 1px ${colour('input')} | ${themed('border-top-left-radius', '--radius-segments')}`)
    for (const radio of group.querySelectorAll('[role=radio]')) {
      const chosen = radio.getAttribute('aria-checked') === 'true'
      const drawn = style(radio)
      const label = `"${radio.textContent.trim()}", ${chosen ? 'chosen' : 'not chosen'}`
      want(label, `${drawn.backgroundColor} | ${drawn.color} | ${edge(drawn)}`, chosen ? `${colour('primary')} | ${colour('primary-foreground')} | solid 1px ${colour('primary-edge')}` : `${clear} | ${colour('foreground')} | solid 1px ${clear}`)
      want(`${label}, its height`, drawn.height, themed('height', '--spacing-target'))
    }
  }
  if (what === 'stop') {
    const control = one('#connection-new-env')
    const drawn = style(control)
    const stop = 8 * parseFloat(drawn.lineHeight) + parseFloat(drawn.paddingTop) + parseFloat(drawn.paddingBottom) + parseFloat(drawn.borderTopWidth) + parseFloat(drawn.borderBottomWidth)
    near('the textarea at its stop', box(control).height, stop)
    if (control.scrollHeight <= control.clientHeight) problems.push('the textarea does not scroll the rest')
    // The last line, where the caret is, scrolled into view: its words,
    // from the top of its line, inside the field's window.
    const lastLine = control.scrollHeight - parseFloat(drawn.paddingBottom) - parseFloat(drawn.lineHeight)
    if (lastLine < control.scrollTop || lastLine + parseFloat(drawn.fontSize) > control.scrollTop + control.clientHeight) problems.push(`the last line, where the caret is, at ${lastLine} out of the window ${control.scrollTop} to ${control.scrollTop + control.clientHeight}`)
    want('the textarea\'s grip', drawn.resize, 'none')
  }
  if (what === 'held') {
    const add = one('#connection-add')
    want('Add connection held', `${add.disabled} ${add.textContent.trim()}`, 'true Adding…')
    face(add, 'held', 'Add connection, held')
  }
  if (what === 'said') {
    const said = one('[data-testid=connections-said]')
    want('the line\'s role', said.getAttribute('role'), 'status')
    words(said, 'the line', '--text-sm', '500', 'primary-text')
    icon(said.querySelector('svg'), 'primary-text', 'the line')
  }
  if (what === 'ask') {
    const ask = one('[data-testid=connection-ask]')
    const drawn = style(ask)
    want('the question\'s well', `${drawn.backgroundColor} | ${edge(drawn)} | ${drawn.borderTopLeftRadius}`, `${colour('sunken')} | solid 1px ${colour('border-subtle')} | ${themed('border-top-left-radius', '--radius-md')}`)
    near('the question\'s width, its row\'s', box(ask).width, box(ask.closest('[data-testid=connection]')).width)
    want('the question\'s role', ask.getAttribute('role'), 'group')
    const [confirm, cancel] = ask.querySelectorAll('button')
    face(confirm, 'default', 'the question\'s Remove')
    face(cancel, 'outline', 'Cancel')
  }
  if (what === 'removing') {
    for (const button of all(`${own} button[id$=-remove], [data-testid=connection-ask] button`)) face(button, 'held', `"${button.textContent.trim()}", held`)
  }
  if (what === 'failure' || what === 'unread') sentence(one('[data-testid=connections-own] [role=alert]'), 'the failure', 'alert')
  if (what === 'unread') want('the parts shown', one('[data-testid=connections-group]').children.length, 1)
  return problems
}
