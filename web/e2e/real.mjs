// A drive of the built App against the real API server
// (e2e/real_server.py), in headless Chrome at a phone's size. Each step is
// named, and a step that fails is a place where the App and the server
// disagree. Run after `npm run build`, with PYTHON set to a Python with
// Theophilus's dependencies and PYTHONPATH to the repository's src and
// tests/theophilus: node e2e/real.mjs. `npm run e2e` sets PYTHONPATH, and
// takes PYTHON from the environment. Screenshots go to E2E_SHOTS, or to
// e2e/shots.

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
const SHOTS = path.resolve(process.env.E2E_SHOTS ?? path.join(HERE, 'shots'))
const CHROME = process.env.CHROME_PATH ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const PYTHON = python()
const PHONE = { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

const folder = await mkdtemp(path.join(tmpdir(), 'theophilus-real-'))
await mkdir(SHOTS, { recursive: true })
const server = spawn(PYTHON, [path.join(HERE, 'real_server.py'), folder], { stdio: ['pipe', 'pipe', 'pipe'] })
const log = []
readline.createInterface({ input: server.stderr }).on('line', (line) => log.push(line))
const first = await new Promise((resolve, reject) => {
  readline.createInterface({ input: server.stdout }).once('line', resolve)
  server.once('exit', (code) => reject(new Error(`the server ended with ${code}: ${log.join('\n')}`)))
})
const [host, port] = JSON.parse(first).address
const url = `http://${host}:${port}`

const profile = await mkdtemp(path.join(tmpdir(), 'theophilus-real-chrome-'))
const browser = await puppeteer.launch({
  executablePath: CHROME,
  headless: true,
  userDataDir: profile,
  args: ['--headless=new', '--use-mock-keychain', '--password-store=basic', '--no-first-run', '--no-default-browser-check',
    '--disable-background-networking', '--disable-component-update', '--disable-sync', '--disable-extensions'],
})

const results = []
function record(name, ok, detail) {
  results.push({ name, ok, detail })
  console.log(`${ok ? 'pass' : 'FAIL'}: ${name}${detail ? ` (${detail})` : ''}`)
}
async function step(name, run) {
  try {
    const detail = await run()
    record(name, true, detail)
  } catch (error) {
    record(name, false, error.message.split('\n')[0])
  }
}
async function waitText(page, selector, text, timeout = 15000) {
  try {
    await page.waitForFunction((where, wanted) => [...document.querySelectorAll(where)].some((element) => element.textContent.replace(/\s+/g, ' ').includes(wanted)),
      { timeout, polling: 100 }, selector, text)
  } catch {
    const found = await page.$$eval(selector, (elements) => elements.map((element) => element.textContent.replace(/\s+/g, ' ').trim())).catch(() => [])
    throw new Error(`waited for “${text}” in ${selector}, and found ${JSON.stringify(found).slice(0, 400)}`)
  }
}
async function api(method, route, body) {
  const response = await fetch(`${url}${route}`, { method, headers: body ? { 'Content-Type': 'application/json' } : {}, body: body ? JSON.stringify(body) : undefined })
  return { status: response.status, body: await response.json() }
}
async function send(page, text) {
  await page.click('#composer-text')
  await page.type('#composer-text', text)
  await page.click('[data-testid=composer-send]')
}
async function clickButton(page, text) {
  const button = await page.waitForSelector(`::-p-xpath(//button[normalize-space(.)="${text}"])`, { visible: true, timeout: 10000 })
  await button.click()
}

const consoleLines = []
try {
  const page = await browser.newPage()
  await page.emulate({ viewport: PHONE, userAgent: await browser.userAgent() })
  await listen(page, consoleLines)

  await step('the page loads under the server\'s own headers, with nothing in the console', async () => {
    // The stream of notices is held open, so the network is never idle.
    const response = await page.goto(url, { waitUntil: 'load' })
    const headers = response.headers()
    await page.waitForSelector('#name-user')
    if (!headers['content-security-policy']?.includes("script-src 'self'")) throw new Error(`no policy: ${JSON.stringify(headers)}`)
    if (consoleLines.length) throw new Error(consoleLines.join(' | '))
    return `status ${response.status()}, ${headers['content-security-policy']}`
  })

  await step('a refused name is said beside its field', async () => {
    const before = consoleLines.length
    await page.click('[data-testid=names-form] button[type=submit]')
    await waitText(page, '#name-user-error', 'name')
    const said = await page.$eval('#name-user-error', (element) => element.textContent.trim())
    // Chrome logs the 400 the step provokes; anything else is a fault.
    const other = consoleLines.slice(before).filter((line) => !/status of 400/.test(line))
    consoleLines.splice(before)
    if (other.length) throw new Error(other.join(' | '))
    return `beside "Your name": "${said}"`
  })

  await step('the two names are confirmed', async () => {
    await page.type('#name-agent', 'Theo')
    await page.type('#name-user', 'Sam')
    await page.click('[data-testid=names-form] button[type=submit]')
    await page.waitForSelector('#composer-text')
    // The agent's first words open the conversation; Send is held until
    // they are written.
    await waitText(page, '[data-testid=agent-message] [data-testid=message-text]', 'Good evening.')
    const names = await api('GET', '/api/names')
    if (!names.body.confirmed || names.body.user !== 'Sam') throw new Error(JSON.stringify(names.body))
    return JSON.stringify(names.body)
  })

  await step('a message is sent, and its reply streams in, in the server\'s own framing', async () => {
    await send(page, 'Make me a plan.')
    await page.waitForSelector('[data-testid=replying]', { timeout: 10000 })
    // The last agent's bubble: the first is the agent's first words.
    const partial = await page.$$eval('[data-testid=agent-message] [data-testid=message-text]', (bubbles) => bubbles[bubbles.length - 1].textContent.length)
    await waitText(page, '[data-testid=agent-message] [data-testid=message-text]', 'a few more words to end it.')
    await page.waitForFunction(() => !document.querySelector('[data-testid=replying]'))
    await waitText(page, '[data-testid=context-ring] [data-testid=meter-ring-says]', '18%')
    return `${partial} characters shown while it streamed`
  })

  await step('a request raised through the real Guardrails appears, and "Allow" settles it', async () => {
    await send(page, 'Run the tests, please.')
    await page.waitForSelector('[data-testid=permission-request]', { timeout: 10000 })
    await waitText(page, '#request-thing', 'git add . && npm test')
    await waitText(page, '[data-testid=always-says]', 'Every command that runs git, with any arguments.')
    await page.waitForSelector('[data-testid=answer-allow]:not([disabled])', { timeout: 5000 })
    await page.screenshot({ path: path.join(SHOTS, 'real-01-request.png') })
    await page.click('[data-testid=answer-allow]')
    await waitText(page, '[data-testid=note-line]', 'You allowed it once: running a shell command.')
    await waitText(page, '[data-testid=agent-message] [data-testid=message-text]', 'The tests call was answered: allow.')
    const grants = await api('GET', '/api/grants')
    if (grants.body.grants.length) throw new Error(`Allow saved ${JSON.stringify(grants.body.grants)}`)
  })

  await step('"Always allow" saves a grant, and Settings lists it and removes it', async () => {
    await send(page, 'Check the train fare.')
    await page.waitForSelector('[data-testid=permission-request]', { timeout: 10000 })
    await waitText(page, '[data-testid=permission-request] [data-testid=host]', 'fares.example.com')
    await page.waitForSelector('[data-testid=answer-always]:not([disabled])', { timeout: 5000 })
    await page.click('[data-testid=answer-always]')
    await waitText(page, '[data-testid=note-line]', 'You always allowed it: fetching a page.')
    await waitText(page, '[data-testid=note-line]', 'Saved: fetching any page from fares.example.com.')
    await waitText(page, '[data-testid=agent-message] [data-testid=message-text]', 'The fare call was answered: allow.')
    const saved = (await api('GET', '/api/grants')).body.grants
    if (!saved.some((grant) => grant.host === 'fares.example.com')) throw new Error(JSON.stringify(saved))
    await page.click('#open-settings')
    await waitText(page, '[data-testid=grants]', 'Fetching any page from fares.example.com.')
    await page.screenshot({ path: path.join(SHOTS, 'real-02-settings.png') })
    const remove = await page.waitForSelector('::-p-xpath(//li[contains(., "fares.example.com")]//button)')
    await remove.click()
    await page.waitForFunction(() => document.querySelectorAll('[data-testid=grant]').length === 0)
    const after = (await api('GET', '/api/grants')).body.grants
    if (after.length) throw new Error(`the server still holds ${JSON.stringify(after)}`)
  })

  await step('the setting for every shell command turns on and off', async () => {
    await page.click('[data-testid=every-shell-command]')
    await page.waitForFunction(() => document.querySelector('[data-testid=every-shell-command]')?.getAttribute('aria-checked') === 'true')
    const on = (await api('GET', '/api/grants')).body.every_shell_command
    await page.click('[data-testid=every-shell-command]')
    await page.waitForFunction(() => document.querySelector('[data-testid=every-shell-command]')?.getAttribute('aria-checked') === 'false')
    const off = (await api('GET', '/api/grants')).body.every_shell_command
    if (on !== true || off !== false) throw new Error(`the server held ${on}, then ${off}`)
    await waitText(page, '[data-testid=shell-risk]', 'A command can read, change or send any data your account can access')
    await page.click('#back-to-conversation')
    await page.waitForSelector('#composer-text')
  })

  await step('the context bar shows after a reload', async () => {
    const before = await page.$eval('[data-testid=context-ring] [data-testid=meter-ring-says]', (element) => element.textContent.trim())
    await page.reload({ waitUntil: 'load' })
    await page.waitForSelector('#composer-text')
    await waitText(page, '[data-testid=context-ring] [data-testid=meter-ring-says]', before)
    if (!/^\d+%$/.test(before)) throw new Error(`before the reload it said "${before}"`)
    return `"${before}" before and after; the last reply gave 185,000 of 1,000,000`
  })

  await step('"Update now" wraps up: its messages stay above, the session that could not be saved says so under them, once, and is tried again', async () => {
    // "Update now" is at the top of the conversation, and asks first; the
    // wrapped session's messages then stand among the earlier ones, with
    // what became of it under them.
    await waitText(page, '#update-now', 'Update now')
    await page.click('#update-now')
    await page.waitForSelector('#update-go')
    await page.click('#update-go')
    await waitText(page, '[data-testid=session-unsaved] [data-testid=unsaved-says]', 'failed.')
    const earlier = await page.$$eval('[data-testid=earlier] [data-testid=message-text]', (each) => each.length)
    if (!earlier) throw new Error('no earlier message is shown')
    if (await page.$('[data-testid=conversation-none]')) throw new Error('the line for an empty session is shown under the earlier messages')
    const said = await page.$$eval('[data-testid=unsaved-says]', (each) => each.length)
    if (said !== 1) throw new Error(`the session is said to be unsaved ${said} times`)
    const line = await page.$eval('[data-testid=session-unsaved] [data-testid=unsaved-says]', (element) => element.textContent.trim())
    await page.screenshot({ path: path.join(SHOTS, 'real-03-unsaved.png') })
    await clickButton(page, 'Retry')
    // Tried again, its plaque says that the memory is being updated, or
    // was, by the user, and the time its line said stands under it.
    const when = /^The memory update of (.+) failed\.$/.exec(line)?.[1]
    if (!when) throw new Error(`the line says "${line}"`)
    const clock = when.replace(/^.* at /, '')
    await page.waitForFunction(
      (time) => [...document.querySelectorAll('[data-testid=session-end]')].some((end) => /^(Updating memory…|Memory updated by you)$/.test(end.querySelector('[data-testid=session-says]')?.textContent.trim() ?? '') && end.querySelector('[data-testid=stamp]')?.textContent.trim() === time),
      { timeout: 10000 },
      clock,
    )
    await page.waitForFunction(() => !document.querySelector(':is([data-testid=unsaved], [data-testid=session-unsaved])'), { timeout: 10000 })
    const listed = (await api('GET', '/api/unsaved-sessions')).body.sessions
    if (listed.length) throw new Error(`still listed: ${JSON.stringify(listed)}`)
    const plaque = await page.$eval('[data-testid=session-says]', (element) => element.textContent.replace(/\s+/g, ' ').trim())
    return `${line} Under ${earlier} earlier messages. Tried again: "${plaque}"`
  })

  await step('nothing in the console through the whole drive, but the one refusal it provoked', async () => {
    if (consoleLines.length) throw new Error(consoleLines.join(' | '))
  })
} catch (error) {
  record('the drive itself', false, String(error))
} finally {
  await browser.close()
  server.stdin.end()
  await new Promise((resolve) => server.once('exit', resolve))
  await rm(profile, { recursive: true, force: true })
  await rm(folder, { recursive: true, force: true })
}
const errors = log.filter((line) => !/^theophilus: (GET|PUT|POST|DELETE|HEAD) \S+ \d+$/.test(line))
if (errors.length) console.log(`the server's log, besides its request lines:\n${errors.join('\n')}`)
const failedCount = results.filter((result) => !result.ok).length
console.log(`${results.length - failedCount} passed, ${failedCount} failed`)
process.exit(failedCount ? 1 : 0)
