// Six tabs of the App in one browser, on the real
// server of e2e/live_server.py, over HTTP/1, as the Mac's browser reaches
// http://127.0.0.1:8642. Chrome keeps at most six connections to one host
// for a whole profile, and each tab now holds one of them open for its
// stream of notices, so a seventh request of any tab waits for one to end.
// Run after `npm run build`,
// with PYTHON and PYTHONPATH as for e2e/live.mjs.

import { spawn } from 'node:child_process'
import { mkdtemp } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import readline from 'node:readline'
import { fileURLToPath } from 'node:url'
import puppeteer from 'puppeteer-core'
import { listen } from './drive.mjs'
import { python } from './python.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const ROOT = path.resolve(HERE, '..', '..')
const CHROME = process.env.CHROME_PATH ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const PYTHON = python()
const TABS = Number(process.env.LIVE_TABS ?? 6)

const folder = await mkdtemp(path.join(tmpdir(), 'theophilus-live-six-tabs-'))
const server = spawn(PYTHON, [path.join(HERE, 'live_server.py'), folder], {
  stdio: ['pipe', 'pipe', 'pipe'],
  env: {
    ...process.env,
    PYTHONPATH: [path.join(ROOT, 'src'), path.join(ROOT, 'tests', 'theophilus')].join(path.delimiter),
    PYTHONDONTWRITEBYTECODE: '1',
  },
})
const first = await new Promise((resolve, reject) => {
  readline.createInterface({ input: server.stdout }).once('line', resolve)
  server.once('exit', (code) => reject(new Error(`the server ended with ${code}`)))
})
const [host, port] = JSON.parse(first).address
const url = `http://${host}:${port}`

const profile = await mkdtemp(path.join(tmpdir(), 'theophilus-live-six-tabs-chrome-'))
const browser = await puppeteer.launch({
  executablePath: CHROME,
  headless: true,
  userDataDir: profile,
  args: ['--headless=new', '--use-mock-keychain', '--password-store=basic', '--no-first-run', '--no-default-browser-check',
    '--disable-background-networking', '--disable-component-update', '--disable-sync', '--disable-extensions'],
})

let failed = 0
// What every tab heard.
const heard = []
function record(name, ok, detail) {
  if (!ok) failed += 1
  console.log(`${ok ? 'pass' : 'FAIL'}: ${name}${detail ? ` (${detail})` : ''}`)
}

try {
  // Names confirmed once, so every tab opens on the conversation.
  const setup = await fetch(`${url}/api/names`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ agent: 'Lark', user: 'Ana Lima' }) })
  if (!setup.ok) throw new Error(`names: ${setup.status}`)
  const tabs = []
  for (let n = 0; n < TABS; n += 1) {
    const page = await browser.newPage()
    tabs.push(page)
    await listen(page, heard, { label: `tab ${n + 1}` })
    await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 15000 }).catch(() => {})
  }
  await new Promise((resolve) => setTimeout(resolve, 3000))
  // A read made in the first tab, as a notice or a wake would make it.
  const answered = await tabs[0].evaluate(async () => {
    const stop = new AbortController()
    const timer = setTimeout(() => stop.abort(), 5000)
    try {
      const response = await fetch('/api/names', { signal: stop.signal, cache: 'no-store' })
      return response.status
    } catch {
      return 'no answer in five seconds'
    } finally {
      clearTimeout(timer)
    }
  })
  record(`with ${TABS} tabs of the App open in one browser, a read in one of them is answered`, answered === 200, String(answered))
  const composer = await tabs[TABS - 1].$('#composer-text')
  record(`the ${TABS}th tab opened on the conversation`, composer !== null)
  record('no tab wrote to the console or broke the content security policy', heard.length === 0, heard.join(' | '))
} catch (error) {
  record('the drive ran', false, error.message)
} finally {
  await browser.close()
  server.stdin.end()
}
console.log(failed === 0 ? 'all passed' : `${failed} failed`)
process.exit(failed === 0 ? 0 : 1)
