// Settings' Connections group, driven in headless Chrome against
// the real API server (e2e/connections_server.py), with the real
// Connections over real User settings and a Claude Code configuration file
// of the drive's own, a marker planted in its secrets. No model and no
// Claude Code is started; what the latest message's run named is said to
// the server on its standard input, and the server announces it as the
// composition root does.
//
// At a phone's size, 390 and 320 points wide, and at a desktop's, each in
// light and in dark, the group is measured as e2e/loggia.mjs measures, for
// 4.5 to 1, 44 by 44 points and anything past the window's side, in each
// state it is driven through, and pictured. Once, at a phone's size, the
// whole of it is driven: a server copied from Claude Code with one tap;
// the form refusing a name reserved for the account's connectors, then a
// program added with its arguments and a variable, then a URL; a server
// removed, which asks first; the account's connectors turned off and on;
// and the connectors the latest run named, arriving by the notice, each
// with its state, where to sign in, and its tools opened. Every answer of
// the server the page read, and every log entry, is searched for the
// marker, which must be in none; the Settings file holds it, written once.
//
// It is started with PYTHON, and with PYTHONPATH set here to the
// repository's src and tests/theophilus.

import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { mkdir, mkdtemp, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import readline from 'node:readline'
import { fileURLToPath } from 'node:url'
import puppeteer from 'puppeteer-core'
import { python } from './python.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const ROOT = path.resolve(HERE, '../..')
const SHOTS = path.resolve(process.env.CONNECTIONS_SHOTS ?? path.join(HERE, 'shots'))
const CHROME = process.env.CHROME_PATH ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const PYTHON = python()
const PHONE = { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
const NARROW = { ...PHONE, width: 320 }
const LAPTOP = { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false, hasTouch: false }
const MARKER = `CONNECTIONS-MARKER-${Date.now().toString(36)}`
const ADDED = `ADDED-MARKER-${Date.now().toString(36)}`

const scratch = await mkdtemp(path.join(tmpdir(), 'theophilus-connections-e2e-'))
await mkdir(SHOTS, { recursive: true })
const browser = await puppeteer.launch({
  executablePath: CHROME,
  protocolTimeout: 60000,
  headless: true,
  userDataDir: path.join(scratch, 'chrome'),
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

// The latest run's servers the drive says, each named as Claude Code names
// it, with its tools.
const SEEN = [
  { name: 'theophilus', status: 'connected', source: 'dynamic', from: 'tool_server', tools: ['search_memory'] },
  { name: 'personal-mail', status: 'connected', source: 'dynamic', from: 'server_list', tools: ['search_gmail_messages', 'send_gmail_message'] },
  { name: 'claude.ai Gmail', status: 'connected', source: 'claudeai', from: 'account', tools: ['search_threads', 'get_thread', 'create_draft'] },
  { name: 'claude.ai Google Calendar', status: 'connected', source: 'claudeai', from: 'account', tools: ['list_events', 'create_event'] },
  { name: 'claude.ai monday.com', status: 'needs-auth', source: 'claudeai', from: 'account', tools: [] },
  { name: 'claude.ai Slow Board', status: 'pending', source: 'claudeai', from: 'account', tools: [] },
  // Servers of the user's own that need a sign-in, which
  // Theophilus cannot give them.
  { name: 'recipes', status: 'needs-auth', source: 'dynamic', from: 'server_list', tools: [] },
  { name: 'board', status: 'needs-auth', source: 'dynamic', from: 'server_list', tools: [] },
]
const OWN_SIGN_IN = 'Theophilus cannot sign in to this server. Remove it, or add one that takes a key instead.'
const SPACED = 'Put the program alone in Command, and the rest in Arguments.'

try {
  await whole()
  for (const [name, viewport] of [
    ['phone', PHONE],
    ['narrow', NARROW],
    ['laptop', LAPTOP],
  ]) {
    for (const theme of ['light', 'dark']) {
      const lowest = await measured(name, viewport, theme)
      pass(`Connections, ${name} ${theme}; lowest contrast ${lowest.contrast.toFixed(2)} (${lowest.contrastWhere}); smallest control ${lowest.control}`)
    }
  }
} catch (error) {
  failed = true
  console.error(error)
} finally {
  await browser.close()
  await rm(scratch, { recursive: true, force: true })
}
console.log(`${passed} passed, ${failed ? 1 : 0} failed`)
process.exit(failed ? 1 : 0)

// The real server, in a folder of its own.
async function serve() {
  const folder = await mkdtemp(path.join(scratch, 'server-'))
  const child = spawn(PYTHON, [path.join(HERE, 'connections_server.py'), folder, MARKER], {
    stdio: ['pipe', 'pipe', 'pipe'],
    env: {
      ...process.env,
      PYTHONPATH: [path.join(ROOT, 'src'), path.join(ROOT, 'tests', 'theophilus')].join(path.delimiter),
      PYTHONDONTWRITEBYTECODE: '1',
    },
  })
  const errors = []
  readline.createInterface({ input: child.stderr }).on('line', (line) => errors.push(line))
  const lines = readline.createInterface({ input: child.stdout })
  const queue = []
  let waiting = null
  lines.on('line', (line) => {
    if (waiting) {
      const resolve = waiting
      waiting = null
      resolve(line)
    } else queue.push(line)
  })
  const next = () =>
    new Promise((resolve, reject) => {
      if (queue.length) return resolve(queue.shift())
      const timer = setTimeout(() => reject(new Error(`the server said nothing: ${errors.join('\n')}`)), 20000)
      waiting = (line) => {
        clearTimeout(timer)
        resolve(line)
      }
    })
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

async function opened(server, viewport, theme, problems, label) {
  const context = await browser.createBrowserContext()
  const page = await context.newPage()
  await page.emulate({ viewport, userAgent: await browser.userAgent() })
  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
  await page.emulateTimezone('UTC')
  page.on('console', (message) => problems.push(`${label}, console ${message.type()}: ${message.text()}`))
  page.on('pageerror', (error) => problems.push(`${label}, page error: ${error.message}`))
  const answers = []
  page.on('response', async (response) => {
    if (!response.url().includes('/api/') || response.url().includes('/api/notices')) return
    try {
      answers.push(`${response.request().method()} ${new URL(response.url()).pathname} ${response.status()} ${await response.text()}`)
    } catch {
      // A response with no body to read.
    }
  })
  await page.goto(server.url, { waitUntil: 'load' })
  await page.waitForSelector('#composer-text')
  await page.click('#open-settings')
  await page.waitForSelector('#account-connectors')
  return { context, page, answers }
}

function measurer(page, label, problems, lowest) {
  return async function screen(shot, step) {
    await sleep(150)
    const found = await page.evaluate(audit)
    assert.deepEqual(found.problems, [], `${label}, ${step}`)
    assert.deepEqual(problems, [], `${label}, ${step}: messages in the console`)
    if (found.lowest < lowest.contrast) {
      lowest.contrast = found.lowest
      lowest.contrastWhere = `${step}: ${found.lowestWhere}`
    }
    if (found.smallest && found.smallest.area < lowest.controlArea) {
      lowest.controlArea = found.smallest.area
      lowest.control = `${found.smallest.size} (${step}: ${found.smallest.what})`
    }
    if (!shot) return
    // The group whole, in a window as tall as Settings; any other state,
    // the window as the user sees it.
    const file = path.join(SHOTS, `connections-${shot}-${label.replace(/ /g, '-')}.png`)
    if (shot === 'whole') await (await page.$('.connections')).screenshot({ path: file })
    else await page.screenshot({ path: file })
  }
}

// Every window of the group, from its heading to its end, measured.
async function through(page, screen, step) {
  await page.$eval('#settings-connections', (heading) => heading.scrollIntoView({ block: 'start' }))
  for (let window = 0; window < 10; window += 1) {
    await screen(null, `${step}, window ${window + 1}`)
    const more = await page.$eval('.settings-page', (scroller) => {
      const end = document.querySelector('.connections').getBoundingClientRect().bottom
      const before = scroller.scrollTop
      if (end <= scroller.getBoundingClientRect().bottom) return false
      scroller.scrollBy(0, scroller.clientHeight - 60)
      return scroller.scrollTop > before
    })
    if (!more) break
  }
}

function text(page, selector) {
  return page.$$eval(selector, (each) => each.map((element) => element.textContent.replace(/\s+/g, ' ').trim()))
}

async function typed(page, selector, value) {
  await page.$eval(selector, (field) => {
    field.value = ''
    field.dispatchEvent(new Event('input'))
  })
  await page.type(selector, value)
}

// The whole of the group, driven once at a phone's size, in light.
async function whole() {
  const server = await serve()
  const problems = []
  const label = 'phone light'
  const lowest = { contrast: 99, contrastWhere: '', control: '', controlArea: Infinity }
  const { context, page, answers } = await opened(server, PHONE, 'light', problems, label)
  const screen = measurer(page, label, problems, lowest)
  try {
    // At first: no server of the user's own, the two Claude Code offers
    // that it can take, the switch on, and the connectors listed after the
    // next reply.
    assert.deepEqual(await text(page, '#settings-connections'), ['Connections'])
    assert.deepEqual(await text(page, '.connections-none'), ['No connections added.'])
    assert.deepEqual(await text(page, '.connections-found .connection-name'), ['personal-mail', 'board'])
    assert.equal(await page.$eval('#account-connectors', (each) => each.getAttribute('aria-checked')), 'true')
    assert.deepEqual(await text(page, '.connections-account-line'), ['The connectors are listed after the agent’s next reply.'])
    await through(page, screen, 'at first')
    await screen('first', 'at first')
    pass('at first: none of the user’s own, two offered by Claude Code, the switch on, and the connectors listed after the next reply')

    // One tap copies a server Claude Code holds, its variables by name.
    await page.click('#connection-found-0')
    await waitText(page, '.connections > .connections-list .connection-name', 'personal-mail')
    assert.deepEqual(await text(page, '.connections > .connections-list .connection-names'), ['Environment variables: GOOGLE_OAUTH_CLIENT_ID, GOOGLE_OAUTH_CLIENT_SECRET'])
    assert.deepEqual(await text(page, '.connections-found .connection-name'), ['board'])
    pass('a server copied from Claude Code with one tap, shown with its variables’ names alone')

    // The form refuses a name reserved for the account's connectors, under
    // the field, and the focus goes to it.
    await typed(page, '#connection-new-name', 'claude.ai Gmail')
    await typed(page, '#connection-new-command', 'uvx')
    await page.click('#connection-add')
    await waitText(page, '#connection-new-name-error', 'reserved for your Claude account’s connectors')
    assert.equal(await page.evaluate(() => document.activeElement?.id), 'connection-new-name')
    await page.$eval('#connection-new-name', (field) => field.scrollIntoView({ block: 'center' }))
    await screen('refused', 'a name refused')
    pass('a name reserved for the account’s connectors refused under the field, with the focus on it')

    // A command that is more than one program, refused
    // under its field.
    await typed(page, '#connection-new-name', 'recipes')
    await typed(page, '#connection-new-command', 'npx -y recipes-mcp')
    await page.click('#connection-add')
    await waitText(page, '#connection-new-command-error', SPACED)
    assert.equal(await page.evaluate(() => document.activeElement?.id), 'connection-new-command')
    await page.$eval('#connection-new-command', (field) => field.scrollIntoView({ block: 'center' }))
    await screen('spaced', 'a command with a space refused')
    pass('a command with a space in it refused under the field, with the focus on it')

    // A program, with its arguments and a variable, its value typed with
    // spaces round it; shown by its program and how many arguments it has,
    // never by them, since an argument can hold a key.
    await typed(page, '#connection-new-command', 'uvx')
    await typed(page, '#connection-new-args', `recipes-mcp --dir "~/My Recipes" --token=${ADDED}`)
    await typed(page, '#connection-new-env', `RECIPES_KEY = ${ADDED} `)
    await page.click('#connection-add')
    await waitText(page, '.connections > .connections-list .connection-name', 'recipes')
    assert.deepEqual(await text(page, '.connections > .connections-list .connection-thing'), ['Local program · uvx, 3 arguments', 'Local program · uvx, 4 arguments'])
    assert.deepEqual(await text(page, '.connections-found .connection-thing'), ['URL · board.example'])
    assert.deepEqual(await text(page, '.connections-said'), ['Connection added.'])
    pass('a program added with its arguments and a variable, shown by its program and their count, the form emptied')

    // A URL.
    await page.click('#connection-new-kind-url')
    await page.waitForSelector('#connection-new-url')
    await typed(page, '#connection-new-name', 'weather')
    await typed(page, '#connection-new-url', `https://mcp.example.com/weather?key=${ADDED}`)
    await page.$eval('#connection-new-url', (field) => field.scrollIntoView({ block: 'center' }))
    await screen('url', 'the form, a URL')
    await page.click('#connection-add')
    await waitText(page, '.connections > .connections-list .connection-name', 'weather')
    assert.deepEqual((await text(page, '.connections > .connections-list .connection-thing'))[2], 'URL · mcp.example.com')
    pass('a URL added, shown by its host alone')

    // Removing asks first.
    const names = await text(page, '.connections > .connections-list .connection-name')
    const weather = names.indexOf('weather')
    await page.click(`#connection-${weather}-remove`)
    await waitText(page, '.connection-ask-words', 'Remove weather?')
    assert.equal(await page.evaluate(() => document.activeElement?.id), `connection-${weather}-confirm`)
    await page.$eval('.connection-ask', (ask) => ask.scrollIntoView({ block: 'center' }))
    await screen('ask', 'removing asks first')
    await page.click(`#connection-${weather}-confirm`)
    await page.waitForFunction(() => ![...document.querySelectorAll('.connections > .connections-list .connection-name')].some((each) => each.textContent.trim() === 'weather'))
    pass('a server removed, once the question is answered')

    // The account's connectors off: nothing stale is said; then on again.
    await page.click('#account-connectors')
    await page.waitForFunction(() => document.querySelector('#account-connectors').getAttribute('aria-checked') === 'false')
    assert.deepEqual(await text(page, '.connections-account-line'), ['Off. The agent uses none of your account’s connectors.'])
    await page.$eval('#account-connectors', (each) => each.scrollIntoView({ block: 'center' }))
    await screen('off', 'the connectors off')
    await page.click('#account-connectors')
    await page.waitForFunction(() => document.querySelector('#account-connectors').getAttribute('aria-checked') === 'true')
    pass('the account’s connectors turned off, saying nothing stale, and on again')

    // The latest run's servers arrive by the notice, once every read the
    // switch's own changes brought is over.
    await sleep(1000)
    await server.said(SEEN, true)
    await waitText(page, '.connections-account-list .connection-name', 'claude.ai Gmail')
    assert.deepEqual(await text(page, '.connections-account-list .connection-name'), ['claude.ai Gmail', 'claude.ai Google Calendar', 'claude.ai monday.com', 'claude.ai Slow Board'])
    assert.deepEqual(await text(page, '.connections-account-list .connection-state'), ['Connected', 'Connected', 'Needs sign-in', 'Still connecting'])
    assert.ok((await text(page, '.connections-account-list .settings-says')).includes('Sign in at claude.ai/customize/connectors. The agent cannot do this.'))
    await page.click('#connector-0-tools-toggle')
    await waitText(page, '#connector-0-tools li', 'create_draft')
    assert.deepEqual(await text(page, '#connector-0-tools li'), ['search_threads', 'get_thread', 'create_draft'])
    const mail = (await text(page, '.connections > .connections-list .connection-name')).indexOf('personal-mail')
    assert.deepEqual(await text(page, `#connection-${mail}-tools-toggle`), ['2 tools'])
    // The user's own server that needs a sign-in says that
    // Theophilus cannot give it one.
    assert.deepEqual(await text(page, '.connections > .connections-list .connection-own-sign-in'), [OWN_SIGN_IN])
    await page.$eval('.connections-account-list', (list) => list.scrollIntoView({ block: 'center' }))
    await screen('seen', 'the connectors the latest run named')
    await through(page, screen, 'with every part')
    pass('the connectors the latest run named, arriving by the notice, each with its state, where to sign in, and its tools')

    // No secret came back.
    const last = await server.stop()
    assert.ok(answers.length > 8, `${answers.length} answers read`)
    for (const answer of answers) {
      assert.ok(!answer.includes(MARKER) && !answer.includes(ADDED), `an answer holds a secret: ${answer.slice(0, 120)}`)
    }
    assert.ok(last.entries.length > 0)
    for (const entry of last.entries) {
      const said = JSON.stringify(entry)
      assert.ok(!said.includes(MARKER) && !said.includes(ADDED), `a log entry holds a secret: ${said}`)
    }
    assert.ok(last.settings.includes(MARKER) && last.settings.includes(`RECIPES_KEY": "${ADDED}"`))
    const page_text = await page.evaluate(() => document.body.innerText)
    assert.ok(!page_text.includes(MARKER) && !page_text.includes(ADDED))
    pass(`no secret in any of the ${answers.length} answers read, the ${last.entries.length} log entries or the page; the Settings file holds them, written once`)
  } finally {
    await context.close()
  }
}

// The group at a size and in a theme, with every part shown, measured and
// pictured.
async function measured(name, viewport, theme) {
  const server = await serve()
  const problems = []
  const label = `${name} ${theme}`
  const lowest = { contrast: 99, contrastWhere: '', control: '', controlArea: Infinity }
  const { context, page } = await opened(server, viewport, theme, problems, label)
  const screen = measurer(page, label, problems, lowest)
  try {
    await page.click('#connection-found-0')
    await waitText(page, '.connections > .connections-list .connection-name', 'personal-mail')
    await page.click('#connection-found-0')
    await waitText(page, '.connections > .connections-list .connection-name', 'board')
    await server.said(SEEN, true)
    await waitText(page, '.connection-own-sign-in', OWN_SIGN_IN)
    await waitText(page, '.connections-account-list .connection-name', 'claude.ai Gmail')
    await page.click('#connector-0-tools-toggle')
    await typed(page, '#connection-new-name', 'theophilus')
    await page.click('#connection-add')
    await waitText(page, '#connection-new-name-error', 'reserved for Theophilus’s own tools')
    await through(page, screen, 'every part')
    // The group whole, in a window as tall as it.
    const tall = await page.evaluate(() => document.querySelector('.top').getBoundingClientRect().height + document.querySelector('.settings-page').scrollHeight)
    await page.setViewport({ ...viewport, height: Math.ceil(tall) })
    await sleep(250)
    await screen('whole', 'whole')
    await page.setViewport(viewport)
    await server.stop()
    return lowest
  } finally {
    await context.close()
  }
}

// The measure of a screen, run in the page, as e2e/settings.mjs measures.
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
