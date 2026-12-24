// Settings at its edges, end to end: the built App, served by the stub,
// driven in headless Chrome. Each check is one a user could meet.
//
// 1. Storage refused: a browser that refuses the page its storage, as one
//    with site data blocked does, applies a choice of Dark at once; leaving
//    Settings and coming back, Settings says the look that is shown.
// 2. A second tab: Dark chosen in one tab is followed by the other, and
//    the other's Settings says Dark.
// 3. Text raised by half: at 900 points wide, at 1024 and at 320, every
//    section open, nothing goes past the window's side; and at 320 with the
//    text at twice its size, nothing goes past it either, and Settings
//    scrolls no way but down.
// 4. Back from the Log to Settings, on a laptop: the focus is on "View
//    log", and "View log" is in view.
// 5. Coming to a section never moves the App itself: back from the Log to
//    Settings, on a phone and on a laptop, the top with its way back stays
//    at the top of the window, and the App's frame is where it was and
//    cannot be scrolled; and so it does as each section is opened by the
//    keyboard in a window too short for them all.
// 6. A section closed by a press that moves no focus, as Safari's does, from
//    a field that it holds: the focus is on its head, with no ring, and
//    what was typed is kept.
// 7. Settings' looks at their edges, against the theme, in light and in
//    dark: the context's bar with no numbers, in part, grey at 49 and amber
//    from 50, past half and full; the shell's switch on, and held while the settings cannot
//    be read; a Remove held while its permission has no id; and a phone on
//    its side, which keeps a phone's room in height.
//
// Pictures go to E2E_SHOTS, or e2e/shots. Chrome opens no window.

import assert from 'node:assert/strict'
import { mkdir, mkdtemp, readFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import puppeteer from 'puppeteer-core'
import { waitBehind } from './behind.mjs'
import { QUIET, listen, measure, openSections, quiet, refuse } from './drive.mjs'
import { faceLook } from './messages-look.mjs'
import { switchLook } from './kit/controls.mjs'
import { barLook } from './kit/display.mjs'
import { settingsLook } from './settings-look.mjs'
import { createStub } from './stub.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const APP = path.resolve(HERE, '../../src/theophilus/app_files')
const SHOTS = path.resolve(process.env.E2E_SHOTS ?? path.join(HERE, 'shots'))
const CHROME = process.env.CHROME_PATH ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const fixtures = JSON.parse(await readFile(path.join(HERE, 'fixtures.json'), 'utf8'))

const PHONE = { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
const LAPTOP = { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false, hasTouch: false }

const profile = await mkdtemp(path.join(tmpdir(), 'theophilus-settings-edges-'))
await mkdir(SHOTS, { recursive: true })
const browser = await puppeteer.launch({
  executablePath: CHROME,
  headless: true,
  userDataDir: profile,
  args: ['--headless=new', '--use-mock-keychain', '--password-store=basic', '--no-first-run', '--no-default-browser-check', '--disable-background-networking', '--disable-component-update', '--disable-sync', '--disable-extensions'],
})

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))
const results = []
async function check(name, body) {
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
  stub.state.messages = [{ id: 'first_words', sender: 'agent', text: 'Good evening, Ines.', time: new Date().toISOString() }]
  stub.state.context = { tokens: 36000, window: 200000 }
  await stub.start()
  const context = await browser.createBrowserContext()
  try {
    await body(stub, context)
    results.push([name, null])
    console.log(`passed: ${name}`)
  } catch (error) {
    results.push([name, error])
    console.error(`FAILED: ${name}\n  ${error.message.split('\n').join('\n  ')}`)
  } finally {
    await context.close()
    await stub.stop?.()
  }
}


async function open(context, stub, viewport, { refuseStorage = false, fontSize = null, scheme = 'light' } = {}) {
  const page = await context.newPage()
  await listen(page)
  await measure(page)
  await page.emulate({ viewport, userAgent: await browser.userAgent() })
  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: scheme }])
  if (refuseStorage) {
    await page.evaluateOnNewDocument(() => {
      Object.defineProperty(window, 'localStorage', {
        configurable: true,
        get() {
          throw new DOMException('The page has no access to storage.', 'SecurityError')
        },
      })
    })
  }
  if (fontSize) {
    await page.evaluateOnNewDocument((size) => {
      document.addEventListener('DOMContentLoaded', () => {
        document.documentElement.style.fontSize = size
      })
    }, fontSize)
  }
  await page.goto(stub.url, { waitUntil: 'networkidle0' })
  await page.waitForSelector('#composer-text')
  return page
}

const checked = (page) => page.$eval('[data-testid=appearance] [role=radio][aria-checked=true]', (radio) => radio.getAttribute('value'))
const theme = (page) => page.evaluate(() => document.documentElement.getAttribute('data-theme'))

try {
  await check('storage refused: Settings says the look that is shown, after leaving and coming back', async (stub, context) => {
    const page = await open(context, stub, PHONE, { refuseStorage: true })
    await page.click('#open-settings')
    await openSections(page, 'you')
    await page.click('#appearance-dark')
    assert.equal(await theme(page), 'dark', 'Dark is applied at once')
    await page.click('#back-to-conversation')
    await page.waitForSelector('#composer-text')
    await page.click('#open-settings')
    await openSections(page, 'you')
    await sleep(100)
    await page.screenshot({ path: path.join(SHOTS, 'settings-edges-storage-refused-settings-again.png') })
    assert.deepEqual({ theme: await theme(page), checked: await checked(page) }, { theme: 'dark', checked: 'dark' }, 'Settings, opened again, says the look the page shows')
  })

  await check('a second tab follows Dark, and its Settings says Dark', async (stub, context) => {
    const first = await open(context, stub, PHONE)
    const second = await open(context, stub, PHONE)
    await second.click('#open-settings')
    await openSections(second, 'you')
    await first.bringToFront()
    await first.$eval('#open-settings', (button) => button.click())
    await openSections(first, 'you')
    await first.$eval('#appearance-dark', (radio) => radio.click())
    assert.equal(await theme(first), 'dark', 'Dark is applied in the first tab')
    await waitBehind(second, () => document.documentElement.getAttribute('data-theme') === 'dark', { timeout: 5000 })
    assert.equal(await checked(second), 'dark')
  })

  await check('a second tab in the conversation follows Dark chosen in the first', async (stub, context) => {
    const first = await open(context, stub, PHONE)
    const second = await open(context, stub, PHONE)
    await first.bringToFront()
    await first.$eval('#open-settings', (button) => button.click())
    await openSections(first, 'you')
    await first.$eval('#appearance-dark', (radio) => radio.click())
    await waitBehind(second, () => document.documentElement.getAttribute('data-theme') === 'dark', { timeout: 5000 })
  })

  for (const [width, viewport, fontSize, raised, photo = false] of [
    [900, { ...LAPTOP, width: 900 }, '150%', 'raised by half'],
    [1024, { ...LAPTOP, width: 1024 }, '150%', 'raised by half'],
    [320, { ...PHONE, width: 320 }, '150%', 'raised by half'],
    [320, { ...PHONE, width: 320 }, '200%', 'at twice its size'],
    [320, { ...PHONE, width: 320 }, '200%', 'at twice its size, with the agent\'s photo set', true],
  ]) {
    await check(`text ${raised} at ${width} points: nothing past the window's side, and Settings scrolls no way but down`, async (stub, context) => {
      // The photo itself is the stub's to serve, which has none: the
      // buttons beside it are what is read.
      if (photo) {
        stub.state.names.photo = 'look'
        refuse(404, '/api/agent-photo')
      }
      const page = await open(context, stub, viewport, { fontSize })
      await page.click('#open-settings')
      await page.waitForSelector('[data-testid=model-row]')
      await page.waitForSelector('[data-testid=connection-add-form]')
      await openSections(page, 'agent', 'session', 'you', 'log')
      await sleep(200)
      const past = await page.evaluate(() => {
        const width = document.documentElement.clientWidth
        const scroller = document.querySelector('[data-testid=settings-page]')
        return [...document.querySelectorAll('[data-testid=settings-panel] *')]
          .filter((element) => element.getClientRects().length && element.getBoundingClientRect().right > width + 1)
          .map((element) => `${element.tagName.toLowerCase()}.${[...element.classList].join('.')} ${Math.round(element.getBoundingClientRect().right)}`)
          .slice(0, 8)
          .concat(scroller.scrollWidth > scroller.clientWidth ? [`Settings scrolls ${scroller.scrollWidth - scroller.clientWidth} sideways`] : [])
      })
      await page.screenshot({ path: path.join(SHOTS, `settings-edges-raised-${width}-${fontSize.replace('%', '')}${photo ? '-photo' : ''}.png`), fullPage: true })
      assert.deepEqual(past, [], `past the window's side at ${width}, the text at ${fontSize}`)
    })
  }

  await check('back from the Log to Settings on a laptop: the focus on "View log", and "View log" in view', async (stub, context) => {
    const page = await open(context, stub, LAPTOP)
    await page.click('#open-settings')
    await openSections(page, 'agent', 'log')
    await page.click('#open-log')
    await page.waitForSelector('#back-to-conversation')
    await sleep(200)
    await page.click('#back-to-conversation')
    await page.waitForSelector('#open-log')
    await sleep(200)
    const seen = await page.evaluate(() => {
      const button = document.getElementById('open-log').getBoundingClientRect()
      const scroller = document.querySelector('[data-testid=settings-page]').getBoundingClientRect()
      return {
        focus: document.activeElement?.id ?? null,
        inView: button.top >= window.e2e.topEdge() && button.bottom <= scroller.bottom,
      }
    })
    await page.screenshot({ path: path.join(SHOTS, 'settings-edges-back-from-log.png') })
    assert.deepEqual(seen, { focus: 'open-log', inView: true })
  })

  // The App's frame and its top, as they stand: where the frame has
  // scrolled to, whether it can be scrolled at all, and where the top and
  // its way back are in the window.
  const frame = (page) =>
    page.evaluate(() => {
      const shell = document.querySelector('[data-testid=app]')
      const at = shell.scrollTop
      shell.scrollTop = at + 100
      const scrolls = shell.scrollTop !== at
      shell.scrollTop = at
      return {
        scrolled: at,
        scrolls,
        top: Math.round(document.querySelector('header[data-testid=top]').getBoundingClientRect().top),
        back: Math.round(document.getElementById('back-to-conversation').getBoundingClientRect().top) >= 0,
      }
    })
  const still = { scrolled: 0, scrolls: false, top: 0, back: true }
  // Windows short enough that Settings' later sections, and what a screen
  // reader alone is told in them, lie below the window's end, as they do
  // in a Settings with servers and connectors on any window.
  const SMALL_PHONE = { width: 320, height: 568, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
  const SHORT_LAPTOP = { width: 1280, height: 560, deviceScaleFactor: 1, isMobile: false, hasTouch: false }

  for (const [name, viewport] of [['a phone', PHONE], ['a small phone', SMALL_PHONE], ['a laptop', LAPTOP], ['a short laptop window', SHORT_LAPTOP]]) {
    await check(`back from the Log to Settings on ${name}: the top stays at the top of the window`, async (stub, context) => {
      // No reply yet in the open session: the context usage has no
      // numbers, and says so to a screen reader alone.
      stub.state.context = { tokens: null, window: null }
      const page = await open(context, stub, viewport)
      await page.click('#open-settings')
      await openSections(page, 'log')
      assert.deepEqual(await frame(page), still, 'in Settings, before the Log')
      await page.$eval('#open-log', (button) => button.click())
      await page.waitForSelector('#log-title')
      await sleep(200)
      await page.$eval('#back-to-conversation', (button) => button.click())
      await page.waitForSelector('#open-log')
      await sleep(400)
      const seen = await frame(page)
      const place = await page.evaluate(() => {
        const button = document.getElementById('open-log').getBoundingClientRect()
        return { focus: document.activeElement?.id ?? null, inWindow: button.top >= 0 && button.bottom <= window.innerHeight }
      })
      await page.screenshot({ path: path.join(SHOTS, `settings-edges-back-from-log-frame-${viewport.width}x${viewport.height}.png`) })
      assert.deepEqual(seen, still, 'back in Settings')
      assert.deepEqual(place, { focus: 'open-log', inWindow: true })
    })
  }

  await check('each section opened by the keyboard, in a short laptop window: the top stays at the top of the window', async (stub, context) => {
    stub.state.context = { tokens: null, window: null }
    const page = await open(context, stub, SHORT_LAPTOP)
    await page.click('#open-settings')
    await page.waitForSelector('#settings-log')
    for (const key of ['log', 'you', 'session', 'agent']) {
      await page.focus(`#settings-${key}`)
      await page.keyboard.press('Enter')
      await sleep(400)
      assert.deepEqual(await frame(page), still, `after "${key}"`)
      const head = await page.$eval(`#settings-${key}`, (h) => {
        const box = h.getBoundingClientRect()
        return { open: h.getAttribute('aria-expanded'), inWindow: box.top >= 0 && box.bottom <= window.innerHeight }
      })
      assert.deepEqual(head, { open: 'true', inWindow: true }, `the heading of "${key}"`)
    }
  })

  await check('a section closed from a field in it, by a press that moves no focus: the focus is on its head, with no ring, and what was typed is kept', async (stub, context) => {
    const page = await open(context, stub, PHONE)
    await page.click('#open-settings')
    await openSections(page, 'agent')
    await page.type('#connection-new-name', 'recipes')
    await page.$eval('#settings-agent', (head) => head.click())
    await page.waitForFunction(() => document.querySelector('#settings-section-agent [data-slot=collapsible-content]').hasAttribute('hidden'))
    const closed = await page.evaluate(() => [document.activeElement?.id, document.activeElement?.matches(':focus-visible')])
    await page.keyboard.press('Tab')
    const next = await page.evaluate(() => document.activeElement?.id)
    await openSections(page, 'agent')
    assert.deepEqual({ closed, next, typed: await page.$eval('#connection-new-name', (field) => field.value) }, { closed: ['settings-agent', false], next: 'settings-session', typed: 'recipes' })
  })

  // Settings opened, each section with it, the permissions read and the kit's
  // transitions ended.
  const settingsOpened = async (page) => {
    await page.click('#open-settings')
    await page.waitForSelector('[data-testid=every-shell-command]:not([aria-disabled])')
    await page.waitForSelector('[data-testid=model-row]')
    await openSections(page, 'agent', 'session', 'you', 'log')
    await sleep(300)
  }
  const looks = (found, what) => assert.deepEqual(found, [], what)

  for (const scheme of ['light', 'dark']) {
    await check(`the context's bar in ${scheme}: none, in part, grey at 49 and amber from 50, and full`, async (stub, context) => {
      for (const [numbers, filled, warn] of [
        [{ tokens: null, window: null }, 0, false],
        [{ tokens: 36000, window: 200000 }, 18, false],
        [{ tokens: 98000, window: 200000 }, 49, false],
        [{ tokens: 100000, window: 200000 }, 50, true],
        [{ tokens: 120000, window: 200000 }, 60, true],
        [{ tokens: 200000, window: 200000 }, 100, true],
      ]) {
        stub.state.context = numbers
        const page = await open(context, stub, PHONE, { scheme })
        await settingsOpened(page)
        looks(await page.$eval('[data-testid=context-bar]', barLook, { filled, warn, value: numbers.tokens === null ? null : filled }), `the context's bar at ${filled}`)
        await page.$eval('#settings-section-session', (section) => section.scrollIntoView())
        await page.screenshot({ path: path.join(SHOTS, `settings-edges-context-${filled}-${scheme}.png`) })
        await page.close()
      }
    })

    await check(`the switch in ${scheme}: on, and held while the settings cannot be read; a Remove held`, async (stub, context) => {
      stub.state.grants = [{ tool: 'Bash', family: 'ls' }, ...stub.state.grants]
      const page = await open(context, stub, PHONE, { scheme })
      await settingsOpened(page)
      looks(await page.evaluate(faceLook, '[data-testid=grant-remove]', 'held'), 'a Remove held, its permission with no id')
      await page.click('[data-testid=every-shell-command]')
      await page.waitForFunction(() => document.querySelector('[data-testid=every-shell-command]').getAttribute('aria-checked') === 'true')
      await sleep(300)
      looks(await page.$eval('[data-testid=every-shell-command]', switchLook, 'on'), 'the switch on')
      await page.$eval('[data-testid=every-shell-command]', (row) => row.scrollIntoView({ block: 'center' }))
      await page.screenshot({ path: path.join(SHOTS, `settings-edges-switch-on-${scheme}.png`) })
      await page.click('[data-testid=every-shell-command]')
      await page.waitForFunction(() => document.querySelector('[data-testid=every-shell-command]').getAttribute('aria-checked') === 'false')
      await page.click('#back-to-conversation')
      await page.waitForSelector('#composer-text')
      stub.state.settingsUnreadable = true
      refuse(500, '/api/grants')
      await page.click('#open-settings')
      await page.waitForSelector('[data-testid=settings-permissions] [role=alert]')
      await openSections(page, 'you')
      await sleep(300)
      looks(await page.$eval('[data-testid=every-shell-command]', switchLook, 'held'), 'the switch held')
      await page.$eval('[data-testid=every-shell-command]', (row) => row.scrollIntoView({ block: 'center' }))
      await page.screenshot({ path: path.join(SHOTS, `settings-edges-switch-held-${scheme}.png`) })
      stub.state.settingsUnreadable = false
    })
  }

  await check("a phone on its side: a phone's room in height, the title 2xl and the groups 20 above and below", async (stub, context) => {
    const page = await open(context, stub, { width: 844, height: 390, deviceScaleFactor: 2, isMobile: true, hasTouch: true })
    await settingsOpened(page)
    looks(await page.evaluate(settingsLook), 'Settings on a phone on its side')
    const room = await page.$eval('[data-testid=settings-panel]', (panel) => [getComputedStyle(panel).paddingTop, getComputedStyle(panel).paddingBottom])
    assert.deepEqual(room, ['24px', '32px'], 'the page padded as a phone is')
    await page.screenshot({ path: path.join(SHOTS, 'settings-edges-on-its-side.png') })
  })

  await check(QUIET, async () => assert.deepEqual(quiet(), []))
} finally {
  await browser.close()
  await rm(profile, { recursive: true, force: true })
}

const failed = results.filter(([, error]) => error)
console.log(`${results.length - failed.length} passed, ${failed.length} failed`)
process.exit(failed.length ? 1 : 0)
