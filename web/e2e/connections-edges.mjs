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
import { listen } from './drive.mjs'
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

async function edges(theme) {
  const server = await serve()
  const context = await browser.createBrowserContext()
  const page = await context.newPage()
  const heard = []
  await listen(page, heard)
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

    await step(`${theme}: a name of 64 and a command of 300 characters are added, and shown whole within 320 points`, async () => {
      await typed(page, '#connection-new-name', LONG_NAME)
      await typed(page, '#connection-new-command', LONG_COMMAND)
      await typed(page, '#connection-new-args', `--key-file "/tmp/a b" ''`)
      await typed(page, '#connection-new-env', `LONG_KEY=${TYPED}`)
      await page.click('#connection-add')
      await waitText(page, '[data-testid=connections-group] > [data-testid=connections-list] [data-testid=connection-name]', LONG_NAME)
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
      await page.$eval('[data-testid=connections-group] > [data-testid=connections-list]', (list) => list.scrollIntoView({ block: 'start' }))
      await page.screenshot({ path: path.join(SHOTS, `connections-edges-long-${theme}.png`) })
    })

    await step(`${theme}: a URL with a key in its query is added`, async () => {
      await page.click('#connection-new-kind-url')
      await page.waitForSelector('#connection-new-url')
      await typed(page, '#connection-new-name', 'weather')
      await typed(page, '#connection-new-url', `https://mcp.example.com/weather?key=${TYPED}#${TYPED}`)
      await page.click('#connection-add')
      await waitText(page, '[data-testid=connections-group] > [data-testid=connections-list] [data-testid=connection-name]', 'weather')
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

    await step(`${theme}: nothing in the console, and no content security policy violation`, async () => {
      assert.deepEqual(heard, [])
    })
  } finally {
    await context.close()
  }
}
