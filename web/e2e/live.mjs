// Two Apps at once on one real server (e2e/live_server.py), each in a browser
// context of its own, as two devices are, in headless Chrome: for each kind of
// notice, the second App changes with no reload and no click. Each check is
// named, and fails when the second App shows what it would have shown before
// it was kept live. The Mac's clock is behind the server's, so that a time
// it told by its own could not be the server's. Run after `npm run build`,
// as part of `npm run e2e`, or alone, node e2e/live.mjs: the server is
// started with PYTHON, and with PYTHONPATH set here to the repository's src
// and tests/theophilus.
//
// The App's tick every three seconds, which reads the waiting requests and
// stops a stream silent for 45 seconds, runs as it does in the App, but
// for two checks, which hold it off with holdTick: the check of a message
// and its reply, whose requests are counted, and the check of a permission
// request, which is shown to come to the second App by the notices and not
// by its reading of the waiting requests. The requests each page makes are
// counted, and a check that counts them begins once both pages have
// settled, so that no read an earlier step set going is counted in it.
// Pictures go to E2E_SHOTS, or to e2e/shots.

import { spawn } from 'node:child_process'
import { mkdtemp } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import readline from 'node:readline'
import { fileURLToPath } from 'node:url'
import puppeteer from 'puppeteer-core'
import { FREE, listen, measure, openRefusals, openSections, quiet } from './drive.mjs'
import { python } from './python.mjs'
import { SHOTS } from './shots.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const ROOT = path.resolve(HERE, '..', '..')
const CHROME = process.env.CHROME_PATH ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const PYTHON = python()
const PHONE = { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
const MAC = { width: 1100, height: 800, deviceScaleFactor: 1 }
const REPLY_END = 'a few more words to end it.'
// How long, in milliseconds, a page whose stream of notices is open loads
// nothing else under /api/ before it counts as settled: well past the 50 ms
// the App gathers notices for before it reads.
const SETTLED = 300
// How far, in milliseconds, the Mac's clock is behind the server's: more
// than the minute a time is shown to.
const BEHIND = 5 * 60000
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

const folder = await mkdtemp(path.join(tmpdir(), 'theophilus-live-'))
const server = spawn(PYTHON, [path.join(HERE, 'live_server.py'), folder], {
  stdio: ['pipe', 'pipe', 'pipe'],
  env: {
    ...process.env,
    LIVE_STREAMS: '3',
    PYTHONPATH: [path.join(ROOT, 'src'), path.join(ROOT, 'tests', 'theophilus')].join(path.delimiter),
    PYTHONDONTWRITEBYTECODE: '1',
  },
})
const serverLog = []
readline.createInterface({ input: server.stderr }).on('line', (line) => serverLog.push(line))
const first = await new Promise((resolve, reject) => {
  readline.createInterface({ input: server.stdout }).once('line', resolve)
  server.once('exit', (code) => reject(new Error(`the server ended with ${code}: ${serverLog.join('\n')}`)))
})
const [host, port] = JSON.parse(first).address
const url = `http://${host}:${port}`
const go = () => server.stdin.write('go\n')

const profile = await mkdtemp(path.join(tmpdir(), 'theophilus-live-chrome-'))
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
async function step(name, run, after) {
  try {
    record(name, true, await run())
  } catch (error) {
    record(name, false, error.message.split('\n')[0])
  } finally {
    await after?.()
  }
}

// A device: a page in a browser context of its own, its requests counted,
// its loads under /api/ in flight but its stream of notices, that stream
// while it is open, and when one last began or ended; its clock, `behind`
// the server's by that many milliseconds; its tick every three seconds to be
// held off while a check needs it, and a mark that a reload would wipe.
async function device(name, viewport, behind = 0) {
  const context = await browser.createBrowserContext()
  const page = await context.newPage()
  await page.emulate({ viewport, userAgent: await browser.userAgent() })
  const requests = []
  const loading = new Set()
  const one = { name, page, context, requests, loading, stream: null, lastLoad: Date.now() }
  page.on('request', (request) => {
    const where = new URL(request.url())
    if (!where.pathname.startsWith('/api/')) return
    requests.push(`${request.method()} ${where.pathname}${where.search}`)
    if (where.pathname !== '/api/notices') loading.add(request)
    one.lastLoad = Date.now()
  })
  page.on('response', (response) => {
    if (new URL(response.url()).pathname !== '/api/notices') return
    one.stream = response.request()
    one.lastLoad = Date.now()
  })
  const ended = (request) => {
    if (one.stream === request) one.stream = null
    if (loading.delete(request)) one.lastLoad = Date.now()
  }
  page.on('requestfinished', ended)
  page.on('requestfailed', ended)
  await listen(page, { label: name })
  await measure(page)
  await page.evaluateOnNewDocument((behind) => {
    const Real = Date
    window.Date = class extends Real {
      constructor(...given) {
        super(...(given.length ? given : [Real.now() - behind]))
      }
      static now() {
        return Real.now() - behind
      }
    }
  }, behind)
  await page.evaluateOnNewDocument(() => {
    const every = window.setInterval
    window.setInterval = (call, milliseconds, ...rest) =>
      every(milliseconds === 3000 ? () => (window.__tickHeld ? undefined : call(...rest)) : call, milliseconds, ...rest)
  })
  // The stream of notices is held open, so the network is never idle.
  await page.goto(url, { waitUntil: 'load' })
  await page.waitForSelector('#name-user, #composer-text')
  await page.evaluate(() => {
    window.__notReloaded = true
  })
  return one
}

// Waits until a device has settled: what an earlier step set going has
// ended, and so has any read a notice it heard asked for. One whose stream
// of notices is closed is not: the App reads again as it opens another. The
// server closes the oldest stream past the most it keeps, which can be the
// phone's when the Mac's is opened again.
async function settled(one, timeout = 5000) {
  const until = Date.now() + timeout
  while (one.stream === null || one.loading.size || Date.now() - one.lastLoad < SETTLED) {
    if (Date.now() > until) throw new Error(`${one.name} ${one.stream ? 'was' : 'had no stream of notices, and was'} still loading ${[...one.loading].map((request) => new URL(request.url()).pathname).join(', ')}`)
    await sleep(25)
  }
}

// A page loaded again, by the drive, once a check has failed.
async function reloaded(one) {
  await one.page.reload({ waitUntil: 'load' })
  await one.page.waitForSelector('#name-user, #composer-text')
  await one.page.evaluate(() => {
    window.__notReloaded = true
  })
}

// Holds off, or lets run again, the App's tick every three seconds on both
// pages.
async function holdTick(held) {
  for (const one of [a, b]) await one.page.evaluate((on) => (window.__tickHeld = on), held)
}

async function notReloaded(one) {
  if ((await one.page.evaluate(() => window.__notReloaded)) !== true) throw new Error(`${one.name} was reloaded`)
}

// How much of the week is spent, in percent, as its bar in Settings says it,
// opened for it and left again.
async function weekSpent(page) {
  await page.$eval('#open-settings', (button) => button.click())
  await openSections(page, 'session')
  const says = await page.$eval('[data-testid=usage-bar] [data-testid=meter-bar-says]', (words) => words.textContent)
  await page.$eval('#back-to-conversation', (button) => button.click())
  await page.waitForSelector('#composer-text', { visible: true })
  return parseInt(says)
}

async function waitText(page, selector, text, timeout = 8000) {
  try {
    await page.waitForFunction((where, wanted) => [...document.querySelectorAll(where)].some((element) => element.textContent.replace(/\s+/g, ' ').includes(wanted)),
      { timeout, polling: 50 }, selector, text)
  } catch {
    const found = await page.$$eval(selector, (elements) => elements.map((element) => element.textContent.replace(/\s+/g, ' ').trim())).catch(() => [])
    throw new Error(`waited for “${text}” in ${selector}, and found ${JSON.stringify(found).slice(-300)}`)
  }
}

// The open session's messages a page shows, as "user: …" and "agent: …".
async function shown(page) {
  return page.$$eval(':is([data-testid=user-message], [data-testid=agent-message])', (messages) => messages.filter((message) => !message.closest('[data-testid=earlier]')).map((message) =>
    `${message.dataset.testid === 'user-message' ? 'user' : 'agent'}: ${message.textContent.replace(/\s+/g, ' ').trim()}`))
}

// Waits until the open session's last two messages a page shows are the
// user's text and its whole reply, with no reply being written.
async function answered(page, text, timeout = 6000) {
  try {
    await page.waitForFunction((said, end) => {
      const shown = [...document.querySelectorAll(':is([data-testid=user-message], [data-testid=agent-message])')].filter((message) => !message.closest('[data-testid=earlier]'))
      const [user, agent] = shown.slice(-2).map((message) => message.textContent.replace(/\s+/g, ' '))
      return !document.querySelector('[data-testid=agent-message] [aria-busy=true]') && user?.includes(said) && agent?.includes(end)
    }, { timeout, polling: 50 }, text, REPLY_END)
  } catch {
    throw new Error(`waited for “${text}” and its reply, and found ${JSON.stringify((await shown(page)).slice(-2))}`)
  }
}

async function send(page, text) {
  await page.click('#composer-text')
  await page.type('#composer-text', text)
  await page.click('[data-testid=composer-send]')
}

let a
let b
try {
  a = await device('the Mac', MAC, BEHIND)
  b = await device('the phone', PHONE)

  await step('names confirmed on one App take the other on from its first start, with no reload', async () => {
    await b.page.waitForSelector('#name-user')
    await a.page.type('#name-agent', 'Theo')
    await a.page.type('#name-user', 'Ana Lima')
    await a.page.click('[data-testid=names-form] button[type=submit]')
    await a.page.waitForSelector('#composer-text')
    await b.page.waitForSelector('#composer-text', { timeout: 5000 })
    await notReloaded(b)
    return 'the phone left its first start by itself'
  }, async () => {
    // So that each check after it stands on its own when it failed.
    if (!(await b.page.$('#composer-text'))) await reloaded(b)
  })

  let counted = ''
  let sentReads = []
  await step('a message sent on one App appears on the other, which shows its reply on its way and then the whole of it', async () => {
    await holdTick(true)
    // The Mac still reads its names, and the conversation once its first
    // words are in, for a few milliseconds after the phone has left its
    // first start.
    await Promise.all([settled(a), settled(b)])
    const fromA = a.requests.length
    const fromB = b.requests.length
    await send(a.page, 'Plan five days in Florence, slowly.')
    await waitText(b.page, '[data-testid=user-message] [data-testid=message-text]', 'Plan five days in Florence, slowly.', 3000)
    // The dots, as the Mac shows them before the reply's first word, and
    // what a screen reader hears of them.
    await waitText(b.page, '[data-testid=conversation-status]', 'Theo is replying', 3000)
    await b.page.waitForSelector('[data-testid=agent-message] [data-slot=typing-dots]', { timeout: 3000 })
    await b.page.screenshot({ path: path.join(SHOTS, 'live-01-reply-on-its-way.png') })
    // While the reply streams on the Mac, the phone shows none of its words.
    const partial = []
    let watching = true
    const sampling = (async () => {
      while (watching) {
        partial.push(await b.page.$$eval('[data-testid=agent-message] [data-testid=message-text]', (bubbles) => bubbles.map((bubble) => bubble.textContent).join('|')))
        await sleep(20)
      }
    })()
    go()
    await a.page.waitForSelector('[data-testid=agent-message] [aria-busy=true]', { timeout: 5000 })
    // The last agent's tile: the first is the agent's first words.
    const streamedOnA = await a.page.$$eval('[data-testid=agent-message] [data-testid=message-text]', (bubbles) => bubbles[bubbles.length - 1].textContent.length)
    await answered(a.page, 'Plan five days in Florence, slowly.')
    await answered(b.page, 'Plan five days in Florence, slowly.', 3000)
    watching = false
    await sampling
    await b.page.waitForFunction(() => !document.querySelector('[data-testid=agent-message] [aria-busy=true]'), { timeout: 3000 })
    const midway = partial.filter((text) => /Markdown|streamed|Florence/.test(text) && !text.includes('end it.'))
    if (midway.length) throw new Error(`the phone showed the reply part way: ${midway[0].slice(0, 80)}`)
    await notReloaded(b)
    await sleep(600)
    const onA = a.requests.slice(fromA)
    const onB = b.requests.slice(fromB)
    sentReads = onA
    counted = `the Mac made ${onA.length}: ${onA.join(', ')}; the phone made ${onB.length}: ${onB.join(', ')}`
    return `${streamedOnA} characters on the Mac while it streamed; ${counted}`
  }, async () => {
    go()
    await answered(a.page, 'Plan five days in Florence, slowly.').catch(() => undefined)
    await holdTick(false)
  })

  // The requests the device that sent a message made for the conversation
  // from the moment it sent it, settled, to the reply's end, in any order,
  // but for the usage, which is read once. The dashboard is read as the reply
  // ends, whatever view is shown, for the number on its button.
  const SENT_READS = ['GET /api/dashboard', 'GET /api/permissions', 'GET /api/unsaved-sessions', 'POST /api/messages']
  await step('the device that sent it is as it was: the reply streamed there, the same reads of the conversation as before, and the usage read once', async () => {
    const reads = counted.split(';')[0]
    const conversation = sentReads.filter((line) => line !== 'GET /api/usage').sort()
    const usage = sentReads.length - conversation.length
    if (conversation.join(', ') !== SENT_READS.join(', ') || usage !== 1) throw new Error(reads)
    const [onA, onB] = [await shown(a.page), await shown(b.page)]
    if (onA.join('\n') !== onB.join('\n')) throw new Error(`the two Apps disagree: ${JSON.stringify(onA)} and ${JSON.stringify(onB)}`)
    return reads
  })

  await step('a permission request raised by one App appears on the other, and leaves both once one answers', async () => {
    await holdTick(true)
    await send(a.page, 'Run the tests, please.')
    await a.page.waitForSelector('[data-testid=permission-request]', { timeout: 5000 })
    const raised = Date.now()
    await b.page.waitForSelector('[data-testid=permission-request]', { timeout: 2500 })
    const late = Date.now() - raised
    await waitText(b.page, '#request-thing', 'git add . && npm test')
    await b.page.screenshot({ path: path.join(SHOTS, 'live-02-request-on-the-phone.png') })
    await b.page.waitForSelector(`[data-testid=answer-allow]${FREE}`, { timeout: 5000 })
    await b.page.click('[data-testid=answer-allow]')
    await a.page.waitForFunction(() => !document.querySelector('[data-testid=permission-request]'), { timeout: 3000 })
    await b.page.waitForFunction(() => !document.querySelector('[data-testid=permission-request]'), { timeout: 3000 })
    await waitText(a.page, '[data-testid=agent-message] [data-testid=message-text]', 'The tests call was answered: allow.')
    await waitText(b.page, '[data-testid=agent-message] [data-testid=message-text]', 'The tests call was answered: allow.', 3000)
    await waitText(a.page, '[data-testid=note-line]', 'Allowed once on another device')
    // And the other way: answered on the Mac, it leaves the phone.
    await send(a.page, 'Run the tests again.')
    await b.page.waitForSelector('[data-testid=permission-request]', { timeout: 3000 })
    await a.page.waitForSelector(`[data-testid=answer-allow]${FREE}`, { timeout: 5000 })
    await a.page.click('[data-testid=answer-allow]')
    await b.page.waitForFunction(() => !document.querySelector('[data-testid=permission-request]'), { timeout: 3000 })
    await waitText(b.page, '[data-testid=agent-message] [data-testid=message-text]', 'The tests call was answered: allow.', 3000)
    await notReloaded(b)
    return `on the phone ${late} ms after the Mac`
  }, async () => {
    for (let tries = 0; tries < 2 && (await a.page.$('[data-testid=answer-allow]')); tries += 1) {
      await a.page.click('[data-testid=answer-allow]').catch(() => undefined)
      await sleep(500)
    }
    await a.page.waitForFunction(() => !document.querySelector('[data-testid=agent-message] [aria-busy=true]'), { timeout: 5000 }).catch(() => undefined)
    await holdTick(false)
  })

  await step('Update now on one App moves the other, and its plaque follows the memory', async () => {
    // Once the Mac has its own reply's end, "Update now", at the top, can
    // be pressed.
    await a.page.waitForFunction(() => !document.querySelector('[data-testid=agent-message] [aria-busy=true]'), { timeout: 5000 })
    await a.page.waitForSelector('#update-now:not([aria-disabled])', { timeout: 5000 })
    await a.page.click('#update-now')
    await a.page.waitForSelector('#update-go')
    await a.page.click('#update-go')
    await b.page.waitForFunction(() => [...document.querySelectorAll(':is([data-testid=user-message], [data-testid=agent-message])')].every((message) => message.closest('[data-testid=earlier]')) &&
      document.querySelectorAll('[data-testid=earlier] :is([data-testid=user-message], [data-testid=agent-message])').length >= 4, { timeout: 3000 })
    // Saved, and when it ended, on the phone by the memory's
    // notice, and on the Mac that pressed Update now, the same time.
    await waitText(b.page, '[data-testid=session-says]', 'Memory updated', 4000)
    await waitText(a.page, '[data-testid=session-says]', 'Memory updated', 4000)
    // The plaque says who updated the memory, and its time
    // stands under it.
    const plaques = await Promise.all([a, b].map((one) => one.page.$eval('[data-testid=session-end]', (end) => `${end.querySelector('[data-testid=session-says]').textContent.trim()} | ${end.querySelector('[data-testid=stamp]')?.textContent.trim()}`)))
    if (!/^Memory updated by you \| \d\d:\d\d$/.test(plaques[1]) || plaques[0] !== plaques[1]) throw new Error(`the plaques say ${JSON.stringify(plaques)}`)
    await b.page.screenshot({ path: path.join(SHOTS, 'live-03-after-new-session.png') })
    await notReloaded(b)
    return `the phone shows the session among the earlier messages: "${plaques[1]}"`
  }, async () => {
    if (await a.page.$('#back-to-conversation')) await a.page.click('#back-to-conversation')
  })

  // While the phone is offline, its stream of notices stays open, and the
  // reads they ask for are refused, as may be its tick's and those it
  // makes again as it comes back online, which can begin before Chrome lets
  // them through. Which are refused is a matter of timing.
  const away = openRefusals(b.page, 'net::ERR_INTERNET_DISCONNECTED', '/api/')
  await step('a page taken offline and brought back catches up, and then follows again', async () => {
    await b.page.setOfflineMode(true)
    await sleep(300)
    await send(a.page, 'While the phone was away.')
    await answered(a.page, 'While the phone was away.')
    await b.page.setOfflineMode(false)
    await answered(b.page, 'While the phone was away.', 4000)
    away.close()
    await sleep(1500)
    await send(a.page, 'Once the phone is back.')
    await answered(a.page, 'Once the phone is back.')
    await answered(b.page, 'Once the phone is back.', 4000)
    await notReloaded(b)
    return 'caught up as it came back online, and followed the next message'
  }, async () => {
    await b.page.setOfflineMode(false)
    away.close()
  })

  // Hidden behind another tab, as a phone's browser hides a page it has
  // put in the background, and stopped there, as it then stops it.
  const cdp = await b.page.createCDPSession()
  let other = null
  await step('a page stopped in the background and shown again catches up, and then follows again', async () => {
    other = await b.context.newPage()
    await other.goto('data:text/html,<p>another tab</p>')
    await other.bringToFront()
    if ((await b.page.evaluate(() => document.visibilityState)) !== 'hidden') throw new Error('the phone was not hidden')
    await cdp.send('Page.setWebLifecycleState', { state: 'frozen' })
    await send(a.page, 'While the phone was hidden.')
    await answered(a.page, 'While the phone was hidden.')
    await sleep(300)
    await cdp.send('Page.setWebLifecycleState', { state: 'active' })
    const mark = b.requests.length
    await b.page.bringToFront()
    await answered(b.page, 'While the phone was hidden.', 4000)
    if (!b.requests.slice(mark).includes('GET /api/messages')) throw new Error('the phone did not read the conversation again')
    await sleep(1500)
    await send(a.page, 'Once the phone is shown.')
    await answered(a.page, 'Once the phone is shown.')
    await answered(b.page, 'Once the phone is shown.', 4000)
    await notReloaded(b)
    return 'caught up as it was shown, and followed the next message'
  }, async () => {
    await cdp.send('Page.setWebLifecycleState', { state: 'active' }).catch(() => undefined)
    await b.page.bringToFront()
    await other?.close()
  })

  await step('a page whose stream the server ended opens it again and catches up', async () => {
    // Two streams more than the server keeps: the oldest, the Mac's, is
    // closed; then they go, and the phone sends while the Mac is away.
    const extra = []
    for (let index = 0; index < 2; index += 1) {
      const controller = new AbortController()
      const response = await fetch(`${url}/api/notices`, { signal: controller.signal })
      const reader = response.body.getReader()
      await reader.read()
      extra.push(controller)
    }
    for (const controller of extra) controller.abort()
    await send(b.page, 'Sent from the phone while the Mac was cut off.')
    await answered(b.page, 'Sent from the phone while the Mac was cut off.')
    await answered(a.page, 'Sent from the phone while the Mac was cut off.', 6000)
    await notReloaded(a)
    if ((await shown(a.page)).join('\n') !== (await shown(b.page)).join('\n')) throw new Error('the two Apps disagree')
    await a.page.screenshot({ path: path.join(SHOTS, 'live-04-mac-caught-up.png') })
    return 'the Mac opened its stream again by itself and shows the phone’s message'
  })

  // The account's usage, which each run may change: read again when a
  // reply ends, by the App that sent the message, at its own turn's end,
  // and by the other, on the notice; once on each, and no more; and the
  // week's bar in Settings on each says the share that reply's run reported,
  // a hundredth more than the one before.
  await step('the usage is read again exactly once on each App when a reply ends, the one that sent the message and the other, and the week’s bar in Settings on each follows it', async () => {
    // The Mac catches up, the usage among what it reads, when its stream
    // opens again.
    await Promise.all([settled(a), settled(b)])
    const [before] = await Promise.all([weekSpent(a.page), weekSpent(b.page)])
    const [fromA, fromB] = [a.requests.length, b.requests.length]
    await send(a.page, 'How much of the week is spent?')
    await answered(a.page, 'How much of the week is spent?')
    await answered(b.page, 'How much of the week is spent?', 4000)
    const reads = () => [a.requests.slice(fromA), b.requests.slice(fromB)].map((asked) => asked.filter((line) => line === 'GET /api/usage').length)
    for (let waited = 0; reads().some((times) => times < 1) && waited < 4000; waited += 100) await sleep(100)
    // Time for a second read, had one been asked for.
    await sleep(600)
    const [onA, onB] = reads()
    if (onA !== 1 || onB !== 1) throw new Error(`GET /api/usage was read ${onA} times on the Mac and ${onB} on the phone after the reply`)
    const after = await Promise.all([weekSpent(a.page), weekSpent(b.page)])
    if (after.some((spent) => spent !== before + 1)) throw new Error(`the week's bar says ${after.join('% on the Mac and ')}% on the phone, from ${before}%`)
    return `read once on the Mac and once on the phone, each bar from ${before}% to ${after[0]}%`
  })

  await step('nothing went wrong in either page', async () => {
    const loud = quiet()
    if (loud.length) throw new Error(loud.join(' | '))
    return 'no page error and no console error'
  })
} finally {
  await browser.close()
  server.stdin.end()
  await new Promise((resolve) => server.once('exit', resolve))
}

const failed = results.filter((result) => !result.ok)
console.log(`${results.length - failed.length} of ${results.length} passed`)
process.exit(failed.length ? 1 : 0)
