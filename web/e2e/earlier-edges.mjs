// The whole conversation readable from the App, at its edges: the built
// App, served by the stub, in headless Chrome with a profile of its own, at
// phone widths of 320, 390 and 430 points in light and dark:
//
// 1. "Earlier messages" pressed by keyboard, with pages still older: the
//    focus stays on the control, so that the next press is one key away.
// 2. A message sent while a page of earlier messages is arriving: the
//    user’s own message stays on the page when the page arrives; and
//    "Earlier messages" is held while the page is on its way, as the kit
//    draws a held control: no fill, a dashed edge and grey words.
//
// And it passes where earlier.mjs stops: Update now, after which the
// App returns to the conversation by itself.
//
// It also measures, and fails on, what earlier.mjs measures at
// 390 alone: nothing past the side of the page and the earlier messages'
// contrast of at least 4.5 to 1, at each width.

import assert from 'node:assert/strict'
import { mkdtemp, readFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import puppeteer from 'puppeteer-core'
import { QUIET, listen, measure, quiet } from './drive.mjs'
import { faceLook, noteLook } from './messages-look.mjs'
import { createStub } from './stub.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const APP = path.resolve(HERE, '../../src/theophilus/app_files')
const CHROME = process.env.CHROME_PATH ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const fixtures = JSON.parse(await readFile(path.join(HERE, 'fixtures.json'), 'utf8'))
const MINUTE = 60 * 1000
const midnight = new Date()
midnight.setUTCHours(0, 0, 0, 0)
const at = (minutes) => new Date(midnight.getTime() + minutes * MINUTE).toISOString()

// Ninety earlier messages over three days, newest first, and today's two.
const EARLIER = []
for (let index = 0; index < 90; index += 1) {
  const session = `s-${Math.floor(index / 30)}`
  EARLIER.push({ session, sender: index % 2 ? 'agent' : 'user', text: `Earlier message ${index + 1} of the trip to Florence, in ${session}.`, time: at(-3 * 24 * 60 + index * 30) })
}
EARLIER.reverse()
const SESSIONS = { 's-0': { consolidation: 'done', wrapped_up_at: null }, 's-1': { consolidation: 'done', wrapped_up_at: null }, 's-2': { consolidation: 'pending', wrapped_up_at: null } }
const TODAY = [
  { id: 'd4-1', sender: 'user', text: 'Morning! Has the fare changed?', time: at(472) },
  { id: null, sender: 'agent', text: 'No: still €9.90.', time: at(472.1) },
]

const profile = await mkdtemp(path.join(tmpdir(), 'theophilus-earlier-edges-'))
const browser = await puppeteer.launch({
  executablePath: CHROME,
  headless: true,
  userDataDir: profile,
  args: ['--headless=new', '--use-mock-keychain', '--password-store=basic', '--no-first-run', '--no-default-browser-check', '--disable-background-networking', '--disable-component-update', '--disable-sync', '--disable-extensions'],
})

const results = []
async function check(name, body) {
  try {
    await body()
    results.push(`pass: ${name}`)
  } catch (error) {
    results.push(`FAIL: ${name}: ${error.message.split('\n')[0]}`)
  }
}


async function opened({ width, theme, delayPages = 0, messages = TODAY }) {
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
  stub.state.session = 'today'
  stub.state.messages = messages.map((message) => ({ ...message }))
  stub.state.earlier = structuredClone(EARLIER)
  stub.state.earlierSessions = structuredClone(SESSIONS)
  await stub.start()
  const context = await browser.createBrowserContext()
  const page = await context.newPage()
  await listen(page)
  await measure(page)
  await page.emulate({ viewport: { width, height: 760, deviceScaleFactor: 2, isMobile: true, hasTouch: true }, userAgent: await browser.userAgent() })
  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
  await page.emulateTimezone('UTC')
  if (delayPages) {
    await page.setRequestInterception(true)
    page.on('request', (request) => {
      if (request.url().includes('before=')) setTimeout(() => request.continue().catch(() => undefined), delayPages)
      else request.continue().catch(() => undefined)
    })
  }
  await page.goto(stub.url, { waitUntil: 'networkidle0' })
  await page.waitForSelector('#earlier-messages')
  const close = async () => {
    await page.close().catch(() => undefined)
    await context.close().catch(() => undefined)
    await stub.stop()
  }
  return { page, stub, close }
}

const bubbles = (page) => page.$$eval('[data-testid=earlier] [data-testid=message-text]', (each) => each.length)

try {
  await check('the focus stays on "Earlier messages" after a keyboard press, while older pages remain', async () => {
    const { page, close } = await opened({ width: 390, theme: 'light' })
    try {
      await page.$eval('[data-testid=conversation-view]', (view) => (view.scrollTop = 0))
      await page.focus('#earlier-messages')
      await page.keyboard.press('Enter')
      await page.waitForFunction(() => document.querySelectorAll('[data-testid=earlier] [data-testid=message-text]').length === 60, { polling: 50 })
      await new Promise((resolve) => setTimeout(resolve, 200))
      const focused = await page.evaluate(() => (document.activeElement === document.body ? 'body' : document.activeElement?.id || document.activeElement?.className || document.activeElement?.tagName))
      assert.equal(focused, 'earlier-messages', `the focus went to ${focused}`)
    } finally {
      await close()
    }
  })

  await check('the user’s own message stays on the page when a page of earlier messages arrives after it was sent, and "Earlier messages" is held while it is on its way', async () => {
    const { page, close } = await opened({ width: 390, theme: "light", delayPages: 2500 })
    try {
      await page.$eval('[data-testid=conversation-view]', (view) => (view.scrollTop = 0))
      await page.click('#earlier-messages')
      await page.waitForSelector('#earlier-messages[aria-disabled=true]')
      // The kit's transition of its fill and edge, over.
      await new Promise((resolve) => setTimeout(resolve, 300))
      assert.deepEqual(await page.evaluate(faceLook, '#earlier-messages', 'held'), [], 'held while the page is on its way')
      await page.type('#composer-text', 'Book the 9:10, please.')
      await page.click('[data-testid=composer-send]')
      await page.waitForFunction(() => [...document.querySelectorAll('[data-testid=agent-message] [data-testid=message-text]')].some((bubble) => bubble.textContent.includes('That is all.')), { polling: 50 })
      await page.waitForFunction(() => document.querySelectorAll('[data-testid=earlier] [data-testid=message-text]').length === 60, { polling: 50, timeout: 10000 })
      await new Promise((resolve) => setTimeout(resolve, 400))
      const placed = await page.evaluate(() => {
        const view = document.querySelector('[data-testid=conversation-view]').getBoundingClientRect()
        const mine = [...document.querySelectorAll('[data-testid=user-message] [data-testid=message-text]')].filter((bubble) => !bubble.closest('[data-testid=earlier]')).at(-1)
        const box = mine.getBoundingClientRect()
        return { top: Math.round(box.top), bottom: Math.round(box.bottom), viewTop: Math.round(document.querySelector('[data-testid=top]').getBoundingClientRect().bottom), viewBottom: Math.round(view.bottom) }
      })
      assert.ok(placed.bottom > placed.viewTop && placed.top < placed.viewBottom, `the user’s message is off the page: ${JSON.stringify(placed)}`)    } finally {
      await close()
    }
  })

  await check('after Update now, back in the conversation by itself, today’s messages are earlier, under "being taken into", with no empty line', async () => {
    const { page, stub, close } = await opened({ width: 390, theme: 'light' })
    try {
      stub.state.afterNewSession = () => {
        stub.state.earlier = [...TODAY.map(({ sender, text, time }) => ({ session: 'today', sender, text, time })).reverse(), ...stub.state.earlier]
        stub.state.earlierSessions.today = { consolidation: 'pending', wrapped_up_at: null }
      }
      // "Update now", at the top.
      await page.click('#update-now')
      await page.waitForSelector('#update-go')
      await page.click('#update-go')
      // Update now is hidden from the moment it is confirmed, so the
      // update is over once the open session is empty too, where New
      // session's Settings closed only then.
      await page.waitForFunction(() => !document.querySelector('#update-now') && ![...document.querySelectorAll('[data-testid=message-text]')].some((bubble) => !bubble.closest('[data-testid=earlier]')) && [...document.querySelectorAll('[data-testid=session-says]')].at(-1)?.textContent.includes('Updating memory'), { polling: 50, timeout: 10000 })
      const seen = await page.evaluate(() => ({
        last: [...document.querySelectorAll('[data-testid=earlier] [data-testid=message-text]')].slice(-2).map((bubble) => bubble.textContent.replace(/\s+/g, ' ').trim()),
        open: [...document.querySelectorAll('[data-testid=message-text]')].filter((bubble) => !bubble.closest('[data-testid=earlier]')).length,
        none: Boolean(document.querySelector('[data-testid=conversation-none]')),
      }))
      assert.deepEqual(seen, { last: ['You: Morning! Has the fare changed?', 'Rowan: No: still €9.90.'], open: 0, none: false })
    } finally {
      await close()
    }
  })

  await check('with the newest thousand messages of the open session shown, the App says so in its note, as A draws it', async () => {
    const thousand = Array.from({ length: 1000 }, (_, index) => ({ id: index % 2 ? null : `m-${index}`, sender: index % 2 ? 'agent' : 'user', text: `Message ${index + 1} of the day.`, time: at(index * 0.01) }))
    const { page, close } = await opened({ width: 390, theme: 'light', messages: thousand })
    try {
      await page.waitForSelector('[data-testid=newest-note]')
      assert.deepEqual(await page.evaluate(noteLook, '[data-testid=newest-note]', 'muted-foreground'), [])
    } finally {
      await close()
    }
  })

  for (const width of [320, 390, 430]) {
    for (const theme of ['light', 'dark']) {
      await check(`at ${width} in ${theme}: nothing past the side, the reader kept in place, and the earlier messages at 4.5 to 1 or more`, async () => {
        const { page, close } = await opened({ width, theme })
        try {
          for (const count of [60, 90]) {
            await page.$eval('[data-testid=conversation-view]', (view) => (view.scrollTop = 0))
            const before = await page.evaluate(() => {
              const view = document.querySelector('[data-testid=conversation-view]').getBoundingClientRect()
              const seen = [...document.querySelectorAll('[data-testid=earlier] [data-testid=message-text]')].find((bubble) => bubble.getBoundingClientRect().top >= view.top)
              seen.dataset.watched = 'yes'
              return seen.getBoundingClientRect().top
            })
            await page.click('#earlier-messages')
            await page.waitForFunction((wanted) => document.querySelectorAll('[data-testid=earlier] [data-testid=message-text]').length === wanted, { polling: 50 }, count)
            await new Promise((resolve) => setTimeout(resolve, 150))
            const after = await page.$eval('[data-watched="yes"]', (seen) => {
              delete seen.dataset.watched
              return seen.getBoundingClientRect().top
            })
            assert.ok(Math.abs(after - before) <= 1, `moved from ${before} to ${after}`)
          }
          assert.equal(await bubbles(page), 90)
          const found = await page.evaluate(() => {
            const wide = document.documentElement.scrollWidth > window.innerWidth
            const parse = (colour) => colour.match(/[\d.]+/g).map(Number)
            const lum = ([r, g, b]) => [r, g, b].map((v) => (v /= 255) <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4).reduce((sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i], 0)
            const ground = (element) => {
              for (let at = element; at; at = at.parentElement) {
                const colour = parse(getComputedStyle(at).backgroundColor)
                if (colour.length < 4 || colour[3] === 1) return colour
              }
              return parse(getComputedStyle(document.body).backgroundColor)
            }
            let lowest = 99
            for (const element of document.querySelectorAll('[data-testid=earlier] [data-testid=reply-tile], [data-testid=earlier] [data-testid=reply-tile] *, [data-testid=earlier] [data-testid=user-message] [data-testid=message-text], [data-testid=earlier] [data-testid=stamp], [data-testid=earlier] [data-testid=session-says], [data-testid=earlier] [data-testid=day]')) {
              if (!element.textContent.trim()) continue
              const ink = parse(getComputedStyle(element).color)
              const under = ground(element)
              const [high, low] = [lum(ink), lum(under)].sort((a, b) => b - a)
              lowest = Math.min(lowest, (high + 0.05) / (low + 0.05))
            }
            return { wide, lowest }
          })
          assert.equal(found.wide, false, 'the page runs past its side')
          assert.ok(found.lowest >= 4.5, `lowest contrast ${found.lowest.toFixed(2)}`)
          results.push(`  measured at ${width} ${theme}: lowest earlier contrast ${found.lowest.toFixed(2)}`)
        } finally {
          await close()
        }
      })
    }
  }
  await check(QUIET, async () => assert.deepEqual(quiet(), []))
} finally {
  await browser.close()
  await rm(profile, { recursive: true, force: true })
}
for (const line of results) console.log(line)
process.exit(results.some((line) => line.startsWith('FAIL')) ? 1 : 0)
