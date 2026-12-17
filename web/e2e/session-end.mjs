// The end-to-end test of the line where a session ended, with its time, which
// says what became of the memory's update with its time under it, as a
// message's stands: the built App, served by the stub, driven in headless
// Chrome at a phone's size, 390 by 844 points at a scale of 2, in light and in
// dark, in Singapore's time zone. It opens on a conversation whose earlier
// sessions stand saved with a time, being saved with a time, saved with no
// time and not saved, and reads each line whole; it retries the session that
// was not saved and reads its line in the moment the App holds before its next
// reading of the messages, and after it, with the server giving no time; and
// it presses Update now and reads the line of the session it wrapped up,
// first while the reading after it is held, then once it comes, and again
// after a reply, when the server says it is saved and gives no time. At each
// screen it fails if anything runs past the side of the page, if a line's text
// is under 4.5 to 1 against what is behind it, and on any message in the
// browser's console. It writes a picture of each screen to SESSION_END_SHOTS,
// or to e2e/shots.
//
// Chrome is the one on this machine (CHROME_PATH), started headless with a
// profile of its own in a temporary folder; it opens no window.

import assert from 'node:assert/strict'
import { mkdir, mkdtemp, readFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import puppeteer from 'puppeteer-core'
import { listen } from './drive.mjs'
import { createStub } from './stub.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const APP = path.resolve(HERE, '../../src/theophilus/app_files')
const SHOTS = path.resolve(process.env.SESSION_END_SHOTS ?? path.join(HERE, 'shots'))
const CHROME = process.env.CHROME_PATH ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const fixtures = JSON.parse(await readFile(path.join(HERE, 'fixtures.json'), 'utf8'))

const PHONE = { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
const THEMES = ['light', 'dark']
const ZONE = 'Asia/Singapore'

// Times as the server writes them, in Singapore.
const sgt = (day, clock) => `2026-12-${day}T${clock}+08:00`
// A session's messages, newest first as the stub holds them: the user's
// and the agent's in turn, a minute apart from the time given.
function session(name, count, day, clock) {
  const [hours, minutes] = clock.split(':').map(Number)
  const said = []
  for (let index = 0; index < count; index += 1) {
    const at = new Date(Date.UTC(2026, 11, day, hours - 8, minutes + index)).toISOString()
    said.push({ session: name, sender: index % 2 ? 'agent' : 'user', text: `${index % 2 ? 'Done' : 'Plan Florence'} (${name}, ${index + 1})`, time: at, ...(index % 2 ? {} : { id: `${name}/m-${index}` }) })
  }
  return said.reverse()
}

const EARLIER = [...session('s-4', 2, 13, '09:58'), ...session('s-3', 2, 13, '08:40'), ...session('s-2', 2, 13, '07:10'), ...session('s-1', 4, 12, '21:00')]
const SESSIONS = {
  's-1': { consolidation: 'done', wrapped_up_at: sgt(13, '04:00:00') },
  's-2': { consolidation: 'pending', wrapped_up_at: sgt(13, '07:20:41') },
  // One the memory's reads no longer reach: no time.
  's-3': { consolidation: 'done', wrapped_up_at: null },
  's-4': { consolidation: 'failed', wrapped_up_at: sgt(13, '10:05:00') },
}
const TODAY = [
  { id: 'today-1', sender: 'user', text: 'Morning! Has the fare changed?', time: new Date(Date.UTC(2026, 11, 13, 3, 40)).toISOString() },
  { id: null, sender: 'agent', text: 'No: the 9:10 is still €9.90.', time: new Date(Date.UTC(2026, 11, 13, 3, 40, 5)).toISOString() },
]
const NEW_SESSION_AT = sgt(13, '11:42:07')

const browserProfile = await mkdtemp(path.join(tmpdir(), 'theophilus-session-end-e2e-'))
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
  for (const theme of THEMES) {
    const lowest = await run(theme)
    console.log(`passed: the line where a session ended, with its time, ${theme}; lowest contrast of a line ${lowest.toFixed(2)}`)
  }
} catch (error) {
  failed = true
  console.error(error)
} finally {
  await browser.close()
  await rm(browserProfile, { recursive: true, force: true })
}
process.exit(failed ? 1 : 0)

async function run(theme) {
  const problems = []
  let lowest = 99
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
  stub.state.session = 'today'
  stub.state.messages = TODAY.map((message) => ({ ...message }))
  stub.state.context = { tokens: 4000, window: 200000 }
  stub.state.earlier = EARLIER.map((message) => ({ ...message }))
  stub.state.earlierSessions = structuredClone(SESSIONS)
  stub.state.unsaved = [{ id: 's-4', wrapped_up_at: SESSIONS['s-4'].wrapped_up_at }]
  await stub.start()

  const context = await browser.createBrowserContext()
  const page = await context.newPage()
  await page.emulate({ viewport: PHONE, userAgent: await browser.userAgent() })
  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
  await page.emulateTimezone(ZONE)
  await listen(page, problems, { label: `${theme}` })

  // The App's readings of the messages, held while holding is on, so that
  // the moment between a wrap-up and the next reading can be seen.
  let holding = false
  const held = []
  await page.setRequestInterception(true)
  page.on('request', (request) => {
    const url = new URL(request.url())
    if (holding && request.method() === 'GET' && url.pathname === '/api/messages' && !url.searchParams.has('before')) held.push(request)
    else void request.continue()
  })
  const release = async () => {
    holding = false
    for (const request of held.splice(0)) await request.continue()
  }
  const reads = () => stub.log.filter((entry) => entry.path === '/api/messages').length

  // Each line where the memory was updated: its words, and its time under
  // it, when there is one.
  const plaques = () =>
    page.$$eval('[data-testid=earlier] [data-testid=session-end]', (each) =>
      each.map((end) => {
        const says = end.querySelector('[data-testid=session-says]').textContent.replace(/\s+/g, ' ').trim()
        const stamp = end.querySelector('[data-testid=stamp]')?.textContent.trim()
        return stamp ? `${says} | ${stamp}` : says
      }),
    )
  const waitPlaque = (wanted) =>
    page.waitForFunction(
      (text) =>
        [...document.querySelectorAll('[data-testid=earlier] [data-testid=session-end]')].some((end) => {
          const says = end.querySelector('[data-testid=session-says]').textContent.replace(/\s+/g, ' ').trim()
          const stamp = end.querySelector('[data-testid=stamp]')?.textContent.trim()
          return (stamp ? `${says} | ${stamp}` : says) === text
        }),
      { polling: 50, timeout: 10000 },
      wanted,
    )
  async function screen(name, step) {
    await sleep(250)
    const found = await page.evaluate(audit)
    assert.deepEqual(found.problems, [], `${theme}, ${step}`)
    assert.deepEqual(problems, [], `${theme}, ${step}: messages in the console`)
    lowest = Math.min(lowest, found.lowest)
    await page.screenshot({ path: path.join(SHOTS, `session-end-${name}-${theme}.png`) })
  }

  try {
    await page.goto(stub.url, { waitUntil: 'networkidle0' })
    await page.waitForSelector('#composer-text')
    await waitText(page, '[data-testid=session-says]', 'Memory updated')
    // Each line whole, oldest first: updated with its time under it, being
    // updated with its time, updated with none, and the line of an update
    // that failed.
    assert.deepEqual(await plaques(), ['Memory updated | 04:00', 'Updating memory… | 07:20', 'Memory updated'])
    assert.equal(await page.$eval('[data-testid=session-unsaved] [data-testid=unsaved-says]', (line) => line.textContent.trim()), 'The memory update of Sunday 13 December at 10:05 failed.')
    // One run of text, with no name and no time in it.
    const runs = await page.$$eval('[data-testid=earlier] [data-testid=session-says]', (each) => each.map((plaque) => ({ runs: [...plaque.children].map((child) => child.dataset.testid), name: plaque.querySelector('bdi')?.textContent ?? null })))
    for (const each of runs) assert.deepEqual(each, { runs: ['note-says'], name: null })
    await page.evaluate(() => document.querySelector('[data-testid=earlier] [data-testid=session-says]').scrollIntoView({ block: 'center' }))
    await screen('01-opened', 'opened')

    // Retried: in the moment before the next reading, its line says it is
    // being saved, with the time its line said; and after the reading,
    // which gives no time, still.
    stub.state.earlierSessions['s-4'] = { consolidation: 'pending', wrapped_up_at: null }
    await page.evaluate(() => document.querySelector('[data-testid=session-unsaved]').scrollIntoView({ block: 'center' }))
    holding = true
    const before = reads()
    await clickButton(page, 'Retry')
    const between = 'Updating memory… | 10:05'
    await waitPlaque(between)
    assert.equal(reads(), before, 'the reading after the retry is still held')
    await screen('02-retried-before-the-reading', 'retried, before the reading')
    await release()
    await page.waitForFunction((count) => !document.querySelector('[data-testid=session-unsaved]') && document.querySelectorAll('[data-testid=earlier] [data-testid=session-says]').length === count, { polling: 50 }, 4)
    await sleep(300)
    assert.ok(reads() > before, 'the messages were read again')
    assert.equal((await plaques()).at(-1), between)
    await screen('03-retried', 'retried, after the reading')

    // Update now: while the reading after it is held, nothing of the
    // earlier messages is shown; once it comes, the session just wrapped up
    // says when it ended.
    stub.state.afterNewSession = () => {
      stub.state.earlier = [...TODAY.map(({ id, sender, text, time }) => ({ session: 'today', sender, text, time, ...(id ? { id } : {}) })).reverse(), ...stub.state.earlier]
      stub.state.earlierSessions.today = { consolidation: 'pending', wrapped_up_at: NEW_SESSION_AT }
    }
    // "Update now", at the top.
    await page.click('#update-now')
    await page.waitForSelector('#update-go')
    holding = true
    await page.click('#update-go')
    for (let waited = 0; !held.length && waited < 50; waited += 1) await sleep(100)
    assert.ok(held.length >= 1, 'the reading after Update now is held')
    await sleep(300)
    // Until that reading comes, the conversation shows nothing of the
    // earlier messages, and no line is drawn without its time; nothing is
    // left to update, and the question has gone.
    assert.equal(await page.$$eval('[data-testid=session-says], [data-testid=earlier], [data-testid=conversation-none]', (each) => each.length), 0, 'nothing of the earlier messages before the reading')
    assert.equal(await page.$('#update-now, #update-question'), null, 'no Update now and no question while the reading is held')
    await release()
    const wrapped = 'Updating memory… | 11:42'
    await waitPlaque(wrapped)
    assert.equal((await plaques()).at(-1), wrapped)
    await inView(page, 'the line of the session just wrapped up is in view', '[data-testid=session-says]')
    await screen('04-after-new-session', 'after Update now')

    // A reply in the new session: the App reads again while the session
    // before is being saved, and the server now says it is saved, with no
    // time. The time stays.
    stub.state.earlierSessions.today = { consolidation: 'done', wrapped_up_at: null }
    await page.click('#composer-text')
    await page.type('#composer-text', 'Thanks.')
    await page.click('[data-testid=composer-send]')
    const saved = 'Memory updated | 11:42'
    await waitPlaque(saved)
    assert.equal((await plaques()).at(-1), saved)
    await screen('05-saved', 'saved, after a reply')
    return lowest
  } finally {
    await release().catch(() => undefined)
    await page.close().catch(() => undefined)
    await context.close().catch(() => undefined)
    await stub.stop()
  }
}

// Fails unless the last element that selector finds lies whole within the
// conversation's own box.
async function inView(page, what, selector) {
  await sleep(200)
  const placed = await page.evaluate((where) => {
    const view = document.querySelector('[data-testid=conversation-view]').getBoundingClientRect()
    const all = [...document.querySelectorAll(where)]
    const last = all[all.length - 1]
    if (!last) return null
    const box = last.getBoundingClientRect()
    return { top: box.top, bottom: box.bottom, viewTop: view.top, viewBottom: view.bottom }
  }, selector)
  assert.ok(placed && placed.top >= placed.viewTop - 0.5 && placed.bottom <= placed.viewBottom + 0.5, `${what}: ${JSON.stringify(placed)}`)
}

// The measure of a screen, run in the page: its width, nothing past the
// side of the page, and the contrast of each line where a session ended
// against what is behind it.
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
  let lowest = 99
  for (const line of document.querySelectorAll('[data-testid=session-says] [data-testid=note-says], [data-testid=session-says] bdi, [data-testid=unsaved-says]')) {
    const box = line.getBoundingClientRect()
    if (!box.width) continue
    if (box.left < -0.5 || box.right > width + 0.5) problems.push(`past the side: "${line.textContent.trim().slice(0, 40)}"`)
    const under = behind(line)
    const fg = parse(getComputedStyle(line).color)
    const shown = blend({ ...fg, a: fg.a * opacity(line) }, under)
    const [high, low] = [lum(shown), lum(under)].sort((x, y) => y - x)
    const ratio = (high + 0.05) / (low + 0.05)
    lowest = Math.min(lowest, ratio)
    if (ratio < 4.5) problems.push(`contrast ${ratio.toFixed(2)}: "${line.textContent.trim().slice(0, 40)}"`)
  }
  for (const element of document.querySelectorAll('body *')) {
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
  return { problems, lowest }
}

function sleep(milliseconds) {
  return new Promise((resolve) => setTimeout(resolve, milliseconds))
}

async function clickButton(page, text) {
  const button = await page.waitForSelector(`::-p-xpath(//button[normalize-space(.)="${text}"])`, { visible: true })
  await button.click()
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
    const found = await page.$$eval(selector, (elements) => elements.map((element) => element.textContent.replace(/\s+/g, ' ').trim())).catch(() => [])
    throw new Error(`waited for “${text}” in ${selector}, and found ${JSON.stringify(found)}`, { cause: error })
  }
}
