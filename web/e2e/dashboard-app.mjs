// The App's dashboard over a server, as a drive of it has it: the built App,
// against each server of servers.mjs, in headless Chrome, at a phone's size, 390
// by 844 points at a scale of 3, by touch, and at a desktop's, 1280 by 800, each in
// light and in dark. dashboard.mjs and module-panels.mjs each have journeys of
// their own, and all that they have alike stands here: where the parts of the
// view are; the App opened over a server begun for one journey, with its presses,
// its waits, its measures and its pictures; its page arranged; a server out of the
// App's reach, and one stopped and begun again under it; and the running of the journeys, or of
// those alone that are named after the drive.
//
// appOver() begins the one browser of a drive, by a name of its own, and gives what
// opens the App in it and what runs the journeys. `readied` is what is done to
// each page before it opens the App, as a clock that is set.

import { mkdir } from 'node:fs/promises'
import path from 'node:path'
import { launchChrome } from './chrome.mjs'
import { QUIET, TAKES, listen, measure, openRefusals, pressSend, quiet } from './drive.mjs'
import { SERVERS, runJourneys, whereOf } from './servers.mjs'
import { SHOTS } from './shots.mjs'

export const PHONE = { width: 390, height: 844, deviceScaleFactor: 3, isMobile: true, hasTouch: true }
export const DESKTOP = { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false, hasTouch: false }
export const MODES = [
  { size: 'phone', viewport: PHONE, theme: 'light' },
  { size: 'phone', viewport: PHONE, theme: 'dark' },
  { size: 'desktop', viewport: DESKTOP, theme: 'light' },
  { size: 'desktop', viewport: DESKTOP, theme: 'dark' },
]
export const CONVERSATION = 'main[data-testid=conversation-view]'
export const SAID = `${CONVERSATION} [data-testid=message-text]`
export const DASHBOARD = 'main[data-testid=dashboard-view]'
export const BUTTON = '#open-dashboard'
export const BACK = '[data-testid=dashboard-back]'
export const TITLE = '[data-testid=dashboard-title]'
export const DIALOG = '[data-testid=panel-dialog]'
export const tileOf = (id) => `${DASHBOARD} [data-panel="${id}"]`
// What the page is arranged by: what begins it and ends it, the bar over the tile
// that is picked, what is said of a change that was not kept, what picks a tile, a
// control of the bar, and what shows a panel.
export const EDIT = '[data-testid=dashboard-edit]'
export const BAR = '[data-testid=arrange-bar]'
export const REFUSED = '[data-testid=dashboard-refused]'
export const pickOf = (id) => `${tileOf(id)} [data-testid=tile-pick]`
const controlOf = (name) => `[data-testid=arrange-${name}]`
export const showOf = (id) => `[data-testid=not-shown] [data-panel="${id}"]`
// Past the kit's transitions, the longest of which is the theme's base.
export const SETTLED = 350

export const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

export const PATH = '/api/dashboard'
// Every read of the dashboard and every change of it out of the App's reach, until
// the function that it gives is called: a server that does not answer.
export async function outOfReach(page) {
  const refusals = openRefusals(page, 'net::ERR_FAILED', PATH)
  const drop = (request) => (new URL(request.url()).pathname.startsWith(PATH) ? request.abort() : request.continue())
  await page.setRequestInterception(true)
  page.on('request', drop)
  return async () => {
    page.off('request', drop)
    await page.setRequestInterception(false)
    refusals.close()
  }
}

// The real server stopped and begun again under the App's `pages`, each of which
// asks for the permission requests by its clock, every three seconds. One that
// asks as the server stops has its connection reset, and one that asks before it
// is there again is refused, or is never connected: which of these, and whether
// any, is a matter of timing. Each is expected at that one address, until the page
// has an answer from the server that was begun.
const POLLED = '/api/permissions'
const CUT = ['net::ERR_CONNECTION_RESET', 'net::ERR_CONNECTION_REFUSED', 'net::ERR_SOCKET_NOT_CONNECTED']
export async function restarted(served, ...pages) {
  const spans = pages.flatMap((page) => CUT.map((what) => openRefusals(page, what, POLLED, { mayBeNone: true })))
  await served.restart()
  for (const page of pages) await page.evaluate((polled) => fetch(polled).then((answer) => answer.text()), POLLED)
  for (const span of spans) span.close()
}

// What an App's page is arranged by, and how it then stands.
export function arrangingOf(app, server, { size, viewport }) {
  const { page, served } = app
  const it = {
    // Edit or Done, once it takes a press.
    turn: async () => {
      await sleep(TAKES)
      await app.press(EDIT)
      await sleep(SETTLED)
    },
    // A tile picked, where it is not yet, brought midway in the view, clear of the
    // bar.
    pick: async (id) => {
      if ((await it.picked()) === id) return
      await it.inView(id)
      await app.press(pickOf(id))
      await sleep(SETTLED)
    },
    inView: async (id) => {
      await page.$eval(tileOf(id), (tile) => tile.scrollIntoView({ block: 'center' }))
      await sleep(SETTLED)
    },
    // A control of the bar's, by its name, and one that shows a panel.
    act: async (name) => {
      await app.press(controlOf(name))
      await sleep(SETTLED)
    },
    show: async (id) => {
      await app.press(showOf(id))
      await sleep(SETTLED)
    },
    isArranging: () => page.$eval(EDIT, (button) => button.textContent.trim() === 'Done').catch(() => null),
    isSaving: () => page.$eval(EDIT, (button) => button.querySelector('[data-slot=spinner]') !== null).catch(() => null),
    picked: () => page.$eval(BAR, (bar) => bar.closest('[data-panel]').dataset.panel).catch(() => null),
    held: () => page.$eval(`${DASHBOARD} [data-slot=wall-place]`, (place) => place.parentElement.querySelector('[data-panel]').dataset.panel).catch(() => null),
    // The tiles as they are drawn, in their order, each by its ID and its size.
    stands: () => page.$$eval(`${DASHBOARD} [data-testid=dashboard-tile]`, (tiles) => tiles.map((tile) => `${tile.dataset.panel}, ${tile.querySelector('[data-testid=panel-tile]').dataset.size}`)),
    sizeOf: async (id) => (await it.stands()).find((each) => each.startsWith(`${id}, `))?.split(', ')[1] ?? null,
    // What the server has: every panel in its order, by its ID and its size, those
    // that are not shown in brackets.
    kept: async () => (await (await fetch(`${served.url}${PATH}`)).json()).panels.map(({ id, shown, size }) => `${shown ? id : `(${id})`}, ${size}`),
    // Once every change has its answer.
    settled: () => page.waitForFunction((edit) => !document.querySelector(`${edit} [data-slot=spinner]`), { timeout: 5000 }, EDIT),
    refusal: () => app.says(`${REFUSED} [role=alert]`),
    // The App loaded anew, on its dashboard.
    reload: async () => {
      await page.reload({ waitUntil: 'load' })
      await page.waitForSelector(BUTTON, { visible: true })
      await sleep(SETTLED)
      await app.dashboard()
      await page.waitForSelector(`${DASHBOARD} [data-testid=dashboard-tile]`)
    },
    // A state measured at the phone's own width and at the narrowest there is.
    looks: async (what) => {
      await app.looks(what)
      if (size !== 'phone') return
      await page.setViewport({ ...viewport, width: 320 })
      await app.looks(`${what}, at 320`)
      await page.setViewport(viewport)
      await sleep(SETTLED)
    },
  }
  return it
}

export async function appOver(name, { readied = async () => {} } = {}) {
  for (const { pictures } of SERVERS) await mkdir(path.join(SHOTS, pictures), { recursive: true })
  const chrome = await launchChrome(name)

  const results = []
  function record(name, ok, detail) {
    results.push({ name, ok })
    console.log(`${ok ? 'pass' : 'FAIL'}: ${name}${detail && !ok ? ` (${detail})` : ''}`)
  }

  // The App over a server begun as `begun` says, once `before` has been done to
  // it; and what each journey does in it. Where anything after the server's
  // beginning throws, the server is ended.
  async function open(server, mode, begun = {}, before = async () => {}) {
    const served = await server.begin(begun)
    try {
      await before(served, server)
      const context = await chrome.browser.createBrowserContext()
      const app = await openedIn(context, served, server, mode)
      return { ...app, served, end: async () => (await context.close(), await served.end()) }
    } catch (error) {
      await served.end().catch(() => {})
      throw error
    }
  }

  async function openedIn(context, served, server, { size, viewport, theme }) {
    const page = await context.newPage()
    const where = whereOf(server, { size, theme })
    await listen(page, { label: where })
    await measure(page)
    await page.emulate({ viewport, userAgent: await chrome.browser.userAgent() })
    await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
    await page.emulateTimezone('Europe/London')
    // Every scroll position that the page's scripts set is counted, for tabBack().
    await page.evaluateOnNewDocument(() => {
      window.__scrolled = 0
      const native = Object.getOwnPropertyDescriptor(Element.prototype, 'scrollTop')
      Object.defineProperty(Element.prototype, 'scrollTop', { configurable: true, get() { return native.get.call(this) }, set(value) { window.__scrolled += 1; native.set.call(this, value) } })
    })
    await readied(page)
    let reads = 0
    page.on('request', (request) => (reads += request.method() === 'GET' && new URL(request.url()).pathname === '/api/dashboard' ? 1 : 0))
    await page.goto(served.url, { waitUntil: 'load' })
    await page.waitForSelector(BUTTON, { visible: true })
    await sleep(SETTLED)

    // A press as the mode presses: a tap, or a click and the pointer away; on what
    // the selector finds, brought into the middle of the view where it is out of it.
    const press = async (what) => {
      const element = typeof what === 'string' ? await page.waitForSelector(what) : what
      await element.evaluate((each) => {
        const box = each.getBoundingClientRect()
        if (!each.closest('[data-testid=top], [data-testid=foot]') && (box.top < window.e2e.topEdge() || box.bottom > window.e2e.footEdge())) each.scrollIntoView({ block: 'center' })
      })
      const box = await element.boundingBox()
      const at = [box.x + box.width / 2, box.y + box.height / 2]
      if (viewport.hasTouch) return page.touchscreen.tap(...at)
      await page.mouse.click(...at)
      await page.mouse.move(0, 0)
    }
    const says = (selector) => page.$eval(selector, (element) => element.textContent.replace(/[\u2068\u2069]/g, '').replace(/\s+/g, ' ').trim()).catch(() => null)
    const holds = async (what, found, meant) => record(`${where}: ${what}`, JSON.stringify(found) === JSON.stringify(meant), `${JSON.stringify(found)}, where ${JSON.stringify(meant)} is meant`)
    // Waits until `read` gives what is meant, for 5 seconds, and holds it.
    const comes = async (what, read, meant, within = 5000) => {
      let found
      for (const until = Date.now() + within; Date.now() < until; await sleep(40)) if (JSON.stringify((found = await read())) === JSON.stringify(meant)) break
      return holds(what, found, meant)
    }
    const focused = () => page.evaluate(() => { const { id, dataset } = document.activeElement; const panel = document.activeElement.closest('[data-panel]')?.dataset.panel; return panel ?? (id || dataset.testid || document.activeElement.localName) })
    const app = {
      page, where, press, says, holds, comes, focused,
      reads: () => reads,
      button: () => page.$eval(BUTTON, (button) => [button.getAttribute('aria-label'), button.querySelector('[data-slot=count-badge]')?.textContent.trim() ?? null]),
      // The state measured, and its picture. What is inert, as all that a tile holds
      // while the page is arranged, takes no press, and is no control.
      looks: async (what) => {
        await sleep(SETTLED)
        const problems = await page.evaluate(() => {
          const inert = [...document.querySelectorAll('[inert]')].flatMap((each) => window.e2e.controls(each).problems)
          return window.e2e.audit().problems.filter((problem) => !inert.includes(problem))
        })
        record(`${where}: ${what}: every word at 4.5 to 1, every control 44 by 44, nothing past the side`, problems.length === 0, problems.join(' | '))
        await page.screenshot({ path: path.join(SHOTS, server.pictures, `dashboard, ${what}, ${size}, ${theme}.png`) })
      },
      // Either view, once it takes a press.
      dashboard: async () => {
        await press(BUTTON)
        await page.waitForSelector(DASHBOARD)
        await page.waitForFunction((title) => document.activeElement === document.querySelector(title), {}, TITLE)
        await sleep(TAKES)
      },
      back: async () => {
        await press(BACK)
        await page.waitForFunction((button) => document.activeElement?.matches(button), {}, BUTTON)
        await sleep(TAKES)
      },
      // From the conversation to a question of a panel, pressed on its tile, or,
      // `opened`, in that panel, and back with it in the box.
      quote: async (id, words, opened = false) => {
        await app.dashboard()
        await page.waitForSelector(tileOf(id))
        if (opened) await app.opened(id)
        await press(await app.asked(words, opened ? DIALOG : tileOf(id)))
        await page.waitForFunction((dashboard) => !document.querySelector(dashboard), {}, DASHBOARD)
        await sleep(TAKES)
      },
      // A question on the dashboard, by its words; and how each of a panel stands
      // there, by its words and what is said of it.
      asked: (words, within) => page.evaluateHandle((where, said) => [...document.querySelectorAll(`${where} [data-slot=block-question] button`)].find((each) => each.getAttribute('aria-label').includes(said)), within, words),
      stand: (within) => page.$$eval(`${within} [data-slot=block-question]`, (rows) => rows.map((row) => [row.querySelector('bdi').textContent, row.dataset.state, row.querySelector('[data-slot=block-stands]')?.textContent.replace(/[\u2068\u2069]/g, '').trim() ?? null])),
      // What is in the box: each thing quoted, with its answer; the message's own
      // field, or null where it has given way; whether Send can be pressed; and
      // where the caret is, in the message's own field or in an answer, by its
      // place, and how far.
      box: () => page.evaluate(() => {
        const answers = [...document.querySelectorAll('[data-testid=quoted-answer]')]
        const at = document.activeElement
        return {
          quoted: [...document.querySelectorAll('[data-testid=quoted]')].map((each) => [each.getAttribute('aria-label'), each.querySelector('textarea')?.value ?? null]),
          own: document.querySelector('#composer-text')?.value ?? null,
          sends: document.querySelector('[data-testid=composer-send][data-state=send]:not([aria-disabled=true])') !== null,
          caret: at instanceof HTMLTextAreaElement ? [at.id ? 'own' : answers.indexOf(at), at.selectionStart] : at.dataset.testid ?? at.localName,
        }
      }),
      // The message in the box sent, and answered.
      send: async () => {
        const before = await page.$$eval(SAID, (all) => all.length)
        if (viewport.hasTouch) await pressSend(page, press)
        else await page.keyboard.press('Enter')
        await page.waitForFunction((said, count) => document.querySelectorAll(said).length >= count, {}, SAID, before + 2)
        await page.waitForFunction(() => !document.querySelector('[data-slot=typing-dots]'))
        await sleep(SETTLED)
      },
      // The panel of a tile opened by a press on its title, since a question of
      // it takes its own, once the panel takes a press; and closed by its control.
      opened: async (id) => {
        await press(`${tileOf(id)} [data-testid=tile-title]`)
        await page.waitForSelector(DIALOG)
        await sleep(TAKES)
      },
      closed: async () => {
        await press(`${DIALOG} [data-testid=panel-close]`)
        await page.waitForFunction((dialog) => !document.querySelector(dialog), {}, DIALOG)
      },
      // The tiles there are, in their order, and what the tile of an ID says first.
      tiles: () => page.$$eval(`${DASHBOARD} [data-testid=dashboard-tile]`, (tiles) => tiles.map((tile) => tile.dataset.panel)),
      first: (id) => page.$eval(`${tileOf(id)} :is([data-testid=tile-lead], [data-testid=tile-rows])`, (lead) => lead.innerText.trim().split('\n')[0].trim()).catch(() => null),
      age: (id) => page.$eval(`${tileOf(id)} [data-testid=tile-age]`, (age) => age.textContent.trim()).catch(() => null),
    }
    return app
  }
  // One journey's App, its server ended whatever comes of it.
  const journey = async (given, walk) => {
    const app = await open(...given)
    try {
      await walk(app)
    } finally {
      await app.end()
    }
  }

  // Runs the journeys, or those alone that are named after the drive, lets go of
  // the browser and of whatever `after` lets go of, and ends the drive by how many
  // failed.
  const run = async (journeys, after = async () => {}) => {
    const only = process.argv.slice(2)
    try {
      await runJourneys(only.length ? journeys.filter(({ run: { name } }) => only.includes(name)) : journeys, MODES, record)
      record(QUIET, quiet().length === 0, quiet().join(' | '))
    } catch (error) {
      record('the run goes on to its end', false, String(error?.stack ?? error))
    } finally {
      await chrome.close()
      await after()
    }
    const failed = results.filter(({ ok }) => !ok).length
    console.log(`${results.length - failed} passed, ${failed} failed`)
    process.exit(failed ? 1 : 0)
  }
  return { chrome, record, open, openedIn, journey, run }
}
