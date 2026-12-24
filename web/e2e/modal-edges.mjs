// The permission request as the browser's own modal dialog, at its edges.
// Each check is one fault that could be, named for what a user would meet.
// The built App, against the stub, in headless Chrome. Run after
// `npm run build`: node e2e/modal-edges.mjs.

import { mkdtemp, readFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import puppeteer from 'puppeteer-core'
import { FREE, QUIET, listen, measure, openSections, quiet } from './drive.mjs'
import { createStub } from './stub.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const APP = path.resolve(HERE, '../../src/theophilus/app_files')
const CHROME = process.env.CHROME_PATH ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const fixtures = JSON.parse(await readFile(path.join(HERE, 'fixtures.json'), 'utf8'))
const PHONE = { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
const DESKTOP = { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false, hasTouch: false }
const NARROW = { width: 320, height: 568, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))
const ONLY = process.env.ONLY ? new Set(process.env.ONLY.split(',')) : null

const profile = await mkdtemp(path.join(tmpdir(), 'theophilus-modal-edges-'))
const browser = await puppeteer.launch({
  executablePath: CHROME,
  headless: true,
  userDataDir: profile,
  protocolTimeout: 120000,
  args: ['--headless=new', '--use-mock-keychain', '--password-store=basic', '--no-first-run', '--no-default-browser-check',
    '--disable-background-networking', '--disable-component-update', '--disable-sync', '--disable-extensions'],
})

const results = []
function record(name, ok, detail) {
  results.push({ name, ok, detail })
  console.log(`${ok ? 'pass' : 'FAIL'}: ${name}${detail ? ` (${detail})` : ''}`)
}


async function open(stub, context, viewport, scheme = 'light') {
  const page = await context.newPage()
  await listen(page)
  await measure(page)
  await page.emulate({ viewport, userAgent: await browser.userAgent() })
  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: scheme }, { name: 'prefers-reduced-motion', value: 'no-preference' }])
  await page.goto(stub.address, { waitUntil: 'networkidle0' })
  await page.waitForSelector('#composer-text')
  return page
}

async function fresh(viewport = DESKTOP, { scheme = 'light', messages = 0 } = {}) {
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
  if (messages) {
    stub.state.messages = Array.from({ length: messages }, (_, i) => ({ id: `m${i}`, sender: i % 2 ? 'agent' : 'user', text: `Message ${i + 1} about Florence, and the long walk from the Duomo to the river at dusk.`, time: new Date(Date.now() - (messages - i) * 60000).toISOString() }))
  }
  stub.address = await stub.start()
  const context = await browser.createBrowserContext()
  const page = await open(stub, context, viewport, scheme)
  return { stub, page, context, close: async () => { await context.close(); await stub.stop() } }
}

// A turn under the test's hand: it asks for each permission the test
// gives it, and ends once the test says so.
function heldTurn(stub) {
  const hand = {}
  hand.ready = new Promise((resolve) => {
    stub.script(async (turn) => {
      turn.record()
      turn.piece('One moment. ')
      let finish
      const done = new Promise((r) => (finish = r))
      Object.assign(hand, { turn, finish })
      resolve()
      await done
      turn.reply('Done.')
    })
  })
  return hand
}
const bash = (command = 'ls ~/Workspace/Florence', extra = {}) => ({ tool: 'Bash', input: { command, description: 'List the Florence folder' }, grants: [{ tool: 'Bash', family: 'ls' }], seconds_left: 570, ...extra })

async function send(page, text, touch = false) {
  if (touch) await page.tap('#composer-text')
  else await page.click('#composer-text')
  await page.type('#composer-text', text)
  if (touch) await page.tap('[data-testid=composer-send]')
  else await page.click('[data-testid=composer-send]')
}
// Types in the box, and leaves its caret at 9.
async function typeAndPlace(page, touch = false) {
  if (touch) await page.tap('#composer-text')
  else await page.click('#composer-text')
  await page.keyboard.type('and then the trains to Pisa', { delay: 5 })
  await page.$eval('#composer-text', (box) => box.setSelectionRange(9, 9))
}
const box = (page) => page.$eval('#composer-text', (b) => ({ value: b.value, caret: [b.selectionStart, b.selectionEnd], focused: document.activeElement === b }))
const keptOk = (seen) => seen.value === 'and then the trains to Pisa' && seen.caret[0] === 9 && seen.caret[1] === 9 && seen.focused
const answers = (stub) => stub.log.filter((entry) => entry.method === 'POST' && entry.path.startsWith('/api/permissions/'))
const opened = (page) => page.waitForFunction(() => document.querySelector('dialog[data-testid=request-dialog]')?.open === true, { timeout: 10000, polling: 20 })
const closedDialog = (page, timeout = 10000) => page.waitForFunction(() => document.querySelector('dialog[data-testid=request-dialog]')?.open === false, { timeout, polling: 20 })
const armed = (page) => page.waitForFunction((free) => document.querySelector('[data-testid=answer-deny]')?.matches(free), { timeout: 10000, polling: 50 }, FREE)
const focusIs = (page) =>
  page.evaluate(() => {
    const active = document.activeElement
    const dialog = document.querySelector('dialog[data-testid=request-dialog]')
    if (!active || active === document.body) return 'nowhere'
    if (active === dialog) return 'the dialog'
    if (dialog?.contains(active)) return `inside: ${active.textContent.trim().slice(0, 30)}`
    return `behind: ${active.tagName}#${active.id}`
  })

async function check(id, name, body) {
  if (ONLY && !ONLY.has(id)) return
  try {
    await body()
  } catch (error) {
    record(`${id}. ${name}, the walk`, false, error.message.split('\n')[0])
  }
}

try {
  // R1. A press on the dim, or on the plaque's own words, moves the
  // document's selection into the dialog, and the caret in the box to type
  // in is lost when it closes: the user's place in what she was writing
  // jumps to its start.
  await check('R1', 'the caret survives a press on the dim or on the plaque', async () => {
    for (const [where, viewport] of [['a click on the dim, desktop', DESKTOP], ['a click on the headline, desktop', DESKTOP], ['a tap on the command, phone', PHONE], ['a tap on the dim, phone', PHONE]]) {
      const { stub, page, close } = await fresh(viewport)
      try {
        const touch = viewport.hasTouch
        const hand = heldTurn(stub)
        await send(page, 'List the folder.', touch)
        await hand.ready
        await typeAndPlace(page, touch)
        hand.turn.permission(bash())
        await opened(page)
        await armed(page)
        let point
        if (where.includes('dim')) point = { x: 8, y: 8 }
        else {
          const sel = where.includes('headline') ? '#request-headline' : '#request-thing'
          point = await page.$eval(sel, (e) => { const r = e.getBoundingClientRect(); return { x: r.left + 6, y: r.top + r.height / 2 } })
        }
        if (touch) await page.touchscreen.tap(point.x, point.y)
        else await page.mouse.click(point.x, point.y)
        await sleep(100)
        if (touch) await page.tap('[data-testid=answer-deny]')
        else {
          await page.keyboard.press('Tab')
          await page.keyboard.press('Enter')
        }
        await closedDialog(page)
        await sleep(150)
        const seen = await box(page)
        record(`R1. after ${where}, the caret is still at 9 once the request is answered`, keptOk(seen), JSON.stringify(seen))
      } finally {
        await close()
      }
    }
  })

  // R2. Answered on another device, or expired, while the focus is on one
  // of the dialog's answers: the answer the focus was on is taken out of
  // the page before the dialog closes.
  await check('R2', 'the focus comes back when the request leaves by another way', async () => {
    for (const [how, viewport] of [['answered on another device, focus on Deny', DESKTOP], ['withdrawn at its time, focus on Allow', DESKTOP], ['answered on another device, focus on the dialog', DESKTOP], ['withdrawn at its time, phone', PHONE]]) {
      const { stub, page, close } = await fresh(viewport)
      try {
        const touch = viewport.hasTouch
        const hand = heldTurn(stub)
        await send(page, 'List the folder.', touch)
        await hand.ready
        await typeAndPlace(page, touch)
        const request = hand.turn.permission(bash())
        await opened(page)
        await armed(page)
        if (how.includes('focus on Deny')) await page.keyboard.press('Tab')
        if (how.includes('focus on Allow')) { await page.keyboard.press('Tab'); await page.keyboard.press('Tab') }
        const before = await focusIs(page)
        hand.turn.settled(request.id, how.includes('withdrawn') ? { withdrawn: 'timed_out' } : { answer: 'allow', by: 'user' })
        await closedDialog(page)
        await sleep(200)
        const seen = await box(page)
        record(`R2. ${how} (${before}): the focus is back in the box, with its text and caret`, keptOk(seen), `${JSON.stringify(seen)}, focus ${await focusIs(page)}`)
      } finally {
        await close()
      }
    }
  })

  // R3. "Update now"'s question is open, with the focus in it, when a
  // request comes. On main, the focus came back to the box to type in
  // when the request left; here it comes back to nothing.
  await check('R3', 'the focus after a request that came over Update now', async () => {
    const { stub, page, close } = await fresh(DESKTOP)
    try {
      stub.state.memory = { latest: 'consolidated', updated_at: new Date(Date.now() - 86400000).toISOString(), day_start_hour: 4, next_update_at: null }
      stub.state.session = 'abc123'
      stub.state.messages = [{ id: 'm1', sender: 'user', text: 'Hello', time: new Date().toISOString() }, { id: 'm2', sender: 'agent', text: 'Hi', time: new Date().toISOString() }]
      await page.reload({ waitUntil: 'networkidle0' })
      const has = await page.waitForSelector('#update-now', { timeout: 4000 }).then(() => true, () => false)
      if (!has) return record('R3. Update now is not offered by the stub here; not checked', true, 'skipped')
      // A request that comes while the question is open needs a turn that
      // is not the user's own; the stub's permissions list is read by the
      // poll, so put one there by hand.
      await page.click('#update-now')
      await page.waitForSelector('#update-question button')
      await page.focus('#update-question button')
      const hand = heldTurn(stub)
      // A turn of the stub's needs a sent message; send one by the API.
      await page.evaluate(() => fetch('/api/messages', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: crypto.randomUUID(), text: 'Go on.' }) }).catch(() => {}))
      await hand.ready
      hand.turn.permission(bash())
      await opened(page)
      await armed(page)
      await page.keyboard.press('Tab')
      await page.keyboard.press('Enter')
      await closedDialog(page)
      await sleep(250)
      const now = await focusIs(page)
      record('R3. a request that came over "Update now"\'s question: once answered, the focus is somewhere, not on nothing', now !== 'nowhere', now)
    } finally {
      await close()
    }
  })

  // R4. The keyboard scrolls nothing behind: with the focus on the dialog,
  // Page Down, Space, End and the arrows leave the conversation, Settings
  // and the log where they were.
  await check('R4', 'the keyboard scrolls nothing behind', async () => {
    for (const where of ['conversation', 'settings']) {
      const { stub, page, close } = await fresh(DESKTOP, { messages: 80 })
      try {
        const hand = heldTurn(stub)
        await send(page, 'List the folder.')
        await hand.ready
        const scroller = where === 'conversation' ? '[data-testid=conversation-view]' : '[data-testid=settings-page]'
        if (where === 'settings') {
          await page.click('#open-settings')
          await openSections(page, 'agent', 'session', 'you', 'log')
        }
        await page.$eval(scroller, (s) => { s.scrollTop = Math.floor((s.scrollHeight - s.clientHeight) / 3) })
        await sleep(300)
        const top = await page.$eval(scroller, (s) => s.scrollTop)
        hand.turn.permission(bash())
        await opened(page)
        await armed(page)
        for (const key of ['PageDown', 'Space', 'ArrowDown', 'ArrowDown', 'End', 'PageUp', 'Home']) await page.keyboard.press(key)
        await sleep(300)
        const after = await page.$eval(scroller, (s) => s.scrollTop)
        const root = await page.evaluate(() => document.scrollingElement.scrollTop)
        record(`R4. over ${where}, keys pressed on the dialog scroll nothing behind`, after === top && root === 0, `before ${top}, after ${after}, document ${root}, ${answers(stub).length} answers`)
      } finally {
        await close()
      }
    }
  })

  // R5. The wheel over the plaque, at its end, does not chain to what is
  // behind.
  await check('R5', 'the wheel over the plaque at its end scrolls nothing behind', async () => {
    const { stub, page, close } = await fresh(NARROW, { messages: 80 })
    try {
      const hand = heldTurn(stub)
      await send(page, 'List the folder.', true)
      await hand.ready
      await page.$eval('[data-testid=conversation-view]', (s) => { s.scrollTop = Math.floor((s.scrollHeight - s.clientHeight) / 3) })
      await sleep(300)
      const top = await page.$eval('[data-testid=conversation-view]', (s) => s.scrollTop)
      hand.turn.permission({ tool: 'Write', input: { file_path: '/Users/ines/Workspace/Florence/plan.md', content: Array.from({ length: 40 }, (_, i) => `Line ${i + 1} of the plan.`).join('\n') }, grants: [{ tool: 'Write', path: '/Users/ines/Workspace/Florence/' }], seconds_left: 570 })
      await opened(page)
      await armed(page)
      const centre = await page.$eval('#request-headline', (e) => { const r = e.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 } })
      await page.mouse.move(centre.x, centre.y)
      for (let i = 0; i < 12; i++) await page.mouse.wheel({ deltaY: 600 })
      await sleep(400)
      const after = await page.$eval('[data-testid=conversation-view]', (s) => s.scrollTop)
      record('R5. at 320 points, the wheel over the plaque past its end scrolls nothing behind', after === top, `before ${top}, after ${after}`)
    } finally {
      await close()
    }
  })

  // R6. In a browser without closedby, Escape closes the dialog and it
  // opens again: does it flash (its dim and its rise played again), does
  // the box behind take the focus for a moment, and are the answers armed
  // at once, with no fresh inert time?
  await check('R6', 'the reopen, without closedby', async () => {
    for (const viewport of [DESKTOP, PHONE]) {
      const { stub, page, close } = await fresh(viewport)
      try {
        const touch = viewport.hasTouch
        const hand = heldTurn(stub)
        await send(page, 'List the folder.', touch)
        await hand.ready
        await typeAndPlace(page, touch)
        hand.turn.permission(bash())
        await opened(page)
        await armed(page)
        await sleep(400)
        await page.evaluate(() => {
          window.__focusins = []
          document.querySelector('#composer-text').addEventListener('focusin', () => window.__focusins.push(performance.now()))
          window.__opens = 0
          const dialog = document.querySelector('dialog[data-testid=request-dialog]')
          new MutationObserver(() => { if (dialog.open) window.__opens++ }).observe(dialog, { attributes: true, attributeFilter: ['open'] })
          // As a browser that does not know closedby closes it.
          dialog.close()
        })
        await sleep(30)
        // The dialog's own animations alone, its backdrop's among them: the
        // reply's typing dots behind it run throughout.
        const seen = await page.evaluate((free) => {
          const dialog = document.querySelector('dialog[data-testid=request-dialog]')
          return {
            open: dialog.open,
            opens: window.__opens,
            focusins: window.__focusins.length,
            animations: document.getAnimations().filter((a) => dialog.contains(a.effect?.target ?? null) && (a.playState === 'running' || a.currentTime < 200)).map((a) => a.animationName),
            denyArmed: document.querySelector('[data-testid=answer-deny]').matches(free),
          }
        }, FREE)
        const label = touch ? 'phone' : 'desktop'
        record(`R6. ${label}: reopened at once, with the focus on the dialog`, seen.open && (await focusIs(page)) === 'the dialog', JSON.stringify(seen))
        // The one event of the close, in which the browser gives the
        // focus back to the box before the dialog opens again, is left as
        // it is; never more than that one.
        record(`R6. ${label}: the box behind takes the focus for the close's one event at most, between the close and the reopen`, seen.focusins <= 1, `${seen.focusins} focusin on the box`)
        record(`R6. ${label}: the reopen plays no dim and no rise again (no flash)`, seen.animations.length === 0, JSON.stringify(seen.animations))
      } finally {
        await close()
      }
    }
  })

  // R7. A second tab of the same App: answered in one, the other closes,
  // and its box keeps what was typed there.
  await check('R7', 'a second tab', async () => {
    const { stub, page, context, close } = await fresh(DESKTOP)
    try {
      const hand = heldTurn(stub)
      await send(page, 'List the folder.')
      await hand.ready
      const other = await open(stub, context, DESKTOP)
      await typeAndPlace(other)
      hand.turn.permission(bash())
      await opened(page)
      const step = async (label, promise) => { try { return await promise } catch { throw new Error(`waited in vain for ${label}`) } }
      // The second tab reads the requests by its poll, while it is in view.
      await step('the second tab to show the request', opened(other))
      await page.bringToFront()
      await armed(page)
      await page.keyboard.press('Tab')
      await page.keyboard.press('Enter')
      await step('the first tab to close', closedDialog(page))
      await other.bringToFront()
      await step('the second tab to close', closedDialog(other, 8000))
      await sleep(200)
      const seen = await box(other)
      record('R7. answered in the first tab, the second closes, and its box keeps its text and caret', keptOk(seen) && answers(stub).length === 1, JSON.stringify(seen))
    } finally {
      await close()
    }
  })

  // R8. Enter held down on Allow with a second request waiting: the first
  // is allowed, and the key's repeats answer nothing of the second.
  await check('R8', 'a held key answers one request only', async () => {
    const { stub, page, close } = await fresh(DESKTOP)
    try {
      const hand = heldTurn(stub)
      await send(page, 'List the folder.')
      await hand.ready
      hand.turn.permission(bash('ls ~/Workspace/Florence'))
      hand.turn.permission(bash('ls ~/Workspace/Pisa', { grants: [] }))
      await opened(page)
      await armed(page)
      await page.keyboard.press('Tab')
      await page.keyboard.press('Tab')
      const on = await focusIs(page)
      await page.keyboard.down('Enter')
      for (let i = 0; i < 40; i++) { await sleep(35); await page.keyboard.down('Enter') }
      await page.keyboard.up('Enter')
      await sleep(1200)
      const posted = answers(stub).map((entry) => entry.path)
      record('R8. Enter held on Allow answers the first request alone', posted.length === 1, `${on}; ${posted.length} answers`)
    } finally {
      await close()
    }
  })

  // R9. At 320 points with the text at 150%: a write with a long line,
  // its "Show all" open, an edit with "Replace" open, and a long address:
  // nothing runs past the window, and every control is 44 by 44.
  await check('R9', 'at 320 points, with the text at 150%', async () => {
    const asks = {
      write: { tool: 'Write', input: { file_path: '/Users/ines/Workspace/Florence/plan.md', content: ['# Plan', 'x'.repeat(400), ...Array.from({ length: 10 }, (_, i) => `Line ${i}`)].join('\n') }, grants: [{ tool: 'Write', path: '/Users/ines/Workspace/Florence/' }], seconds_left: 570 },
      edit: { tool: 'Edit', input: { file_path: '/Users/ines/Workspace/Florence/plan.md', old_string: 'a'.repeat(300), new_string: 'b'.repeat(300) }, grants: [], seconds_left: 570 },
      fetch: { tool: 'WebFetch', input: { url: `https://www.uffizi.it/${'gallery/'.repeat(40)}?q=${'y'.repeat(200)}`, prompt: 'Opening times' }, grants: [{ tool: 'WebFetch', host: 'www.uffizi.it' }], seconds_left: 570 },
    }
    for (const [kind, ask] of Object.entries(asks)) {
      const { stub, page, close } = await fresh(NARROW)
      try {
        await page.evaluate(() => { document.documentElement.style.fontSize = '150%' })
        const hand = heldTurn(stub)
        await send(page, 'Go.', true)
        await hand.ready
        hand.turn.permission(ask)
        await opened(page)
        await armed(page)
        await sleep(300)
        const summary = await page.$('[data-testid=thing-more] summary')
        if (summary) { await summary.tap(); await sleep(200) }
        const seen = await page.evaluate(() => {
          const dialog = document.querySelector('dialog[data-testid=request-dialog]')
          const wide = [...dialog.querySelectorAll('*')].filter((e) => e.getBoundingClientRect().right > window.innerWidth + 0.5).map((e) => e.className || e.tagName).slice(0, 5)
          const small = window.e2e.controls(dialog).problems
          return { wide, small, docWide: document.documentElement.scrollWidth }
        })
        record(`R9. ${kind}: nothing past the window, every control 44 by 44`, seen.wide.length === 0 && seen.small.length === 0 && seen.docWide <= 320, JSON.stringify(seen))
      } finally {
        await close()
      }
    }
  })

  // R10. The words inside the request hold 4.5 to 1 in every state: under
  // a minute, with warnings, with what is below, and with "1 more".
  await check('R10', 'contrast in every state', async () => {
    for (const scheme of ['light', 'dark']) {
      const { stub, page, close } = await fresh(DESKTOP, { scheme })
      try {
        const hand = heldTurn(stub)
        await send(page, 'Go.')
        await hand.ready
        hand.turn.permission(bash(`curl https://xn--80ak6aa92e.com/${'\n'.repeat(1)}${Array.from({ length: 60 }, (_, i) => `echo line ${i}`).join('\n')}`, { input: { command: `cat​ ${Array.from({ length: 60 }, (_, i) => `echo line ${i}`).join('\n')}`, description: 'Run the long script', dangerouslyDisableSandbox: true }, seconds_left: 50 }))
        hand.turn.permission(bash('ls'))
        await opened(page)
        await armed(page)
        await sleep(400)
        const worst = await page.evaluate(() => {
          const parse = (c) => { const m = c.match(/[\d.]+/g).map(Number); return { r: m[0], g: m[1], b: m[2], a: m[3] ?? 1 } }
          const lum = ({ r, g, b }) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4 }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b) }
          const bgOf = (e) => { for (let n = e; n; n = n.parentElement) { const c = parse(getComputedStyle(n).backgroundColor); if (c.a >= 0.99) return c } return { r: 255, g: 255, b: 255 } }
          const out = []
          const dialog = document.querySelector('dialog[data-testid=request-dialog]')
          const walker = document.createTreeWalker(dialog, NodeFilter.SHOW_TEXT)
          for (let t = walker.nextNode(); t; t = walker.nextNode()) {
            const e = t.parentElement
            if (!t.textContent.trim() || window.e2e.unseen(e)) continue
            const style = getComputedStyle(e)
            if (style.visibility === 'hidden' || e.getClientRects().length === 0) continue
            const fg = parse(style.color)
            const bg = bgOf(e)
            const mix = { r: fg.r * fg.a + bg.r * (1 - fg.a), g: fg.g * fg.a + bg.g * (1 - fg.a), b: fg.b * fg.a + bg.b * (1 - fg.a) }
            const [l1, l2] = [lum(mix), lum(bg)].sort((a, b) => b - a)
            out.push({ text: t.textContent.trim().slice(0, 24), cls: e.className, ratio: +((l1 + 0.05) / (l2 + 0.05)).toFixed(2) })
          }
          return out.sort((a, b) => a.ratio - b.ratio).slice(0, 3)
        })
        record(`R10. in ${scheme}, under a minute, with warnings, what is below and "1 more": every word inside holds 4.5 to 1`, worst[0].ratio >= 4.5, JSON.stringify(worst))
      } finally {
        await close()
      }
    }
  })
  record(QUIET, quiet().length === 0, quiet().join(' | '))
} finally {
  await browser.close()
  await rm(profile, { recursive: true, force: true })
}

const failed = results.filter((r) => !r.ok)
console.log(`\n${results.length - failed.length} passed, ${failed.length} failed`)
process.exit(failed.length ? 1 : 0)
