// The permission request is the browser's own modal dialog, over every screen,
// dimmed behind, with everything behind it locked until it is answered. The
// built App, against the stub, in headless Chrome, at a phone's size and a
// desktop's: nothing behind can be clicked, focused or scrolled on the
// conversation, Settings or the log; Escape, repeated, neither closes nor
// answers it, by each of the three ways it is held; a click on the dim does
// nothing; the focus is on no answer when it opens; two requests in a row keep
// one dialog open; what was typed is kept, with its caret; it is centred on a
// desktop and the sheet on a phone; at 320 points wide with the text raised by
// half nothing runs past the window; the dim is 33% in light and 50% in dark;
// reduced motion only fades; the box to type in keeps its own place, while the
// request's words stay selectable; and a request over "Update now"'s question
// leaves it there, unanswerable until the request is answered, with the focus
// given back to it after. Each check is named, and a check that fails says
// what it found. Run after `npm run build`: node e2e/modal.mjs. Screenshots go
// to E2E_SHOTS, or to e2e/shots.

import { mkdir, mkdtemp, readFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import puppeteer from 'puppeteer-core'
import { failedLoad, listen } from './drive.mjs'
import { createStub } from './stub.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const APP = path.resolve(HERE, '../../src/theophilus/app_files')
const SHOTS = path.resolve(process.env.E2E_SHOTS ?? path.join(HERE, 'shots'))
const CHROME = process.env.CHROME_PATH ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const fixtures = JSON.parse(await readFile(path.join(HERE, 'fixtures.json'), 'utf8'))
const PHONE = { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
const DESKTOP = { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false, hasTouch: false }
const NARROW = { width: 320, height: 568, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

const profile = await mkdtemp(path.join(tmpdir(), 'theophilus-modal-'))
await mkdir(SHOTS, { recursive: true })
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

async function fresh(viewport = PHONE, { scheme = 'light', motion = 'no-preference' } = {}) {
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
  const url = await stub.start()
  const context = await browser.createBrowserContext()
  const page = await context.newPage()
  const problems = []
  await listen(page, problems, { expected: failedLoad })
  await page.emulate({ viewport, userAgent: await browser.userAgent() })
  await page.emulateMediaFeatures([
    { name: 'prefers-color-scheme', value: scheme },
    { name: 'prefers-reduced-motion', value: motion },
  ])
  await page.goto(url, { waitUntil: 'networkidle0' })
  await page.waitForSelector('#composer-text')
  return { stub, page, problems, close: async () => { await context.close(); await stub.stop() } }
}

async function send(page, text) {
  await page.click('#composer-text')
  await page.type('#composer-text', text)
  await page.click('[data-testid=composer-send]')
}

// A turn whose request comes after a moment, so that the user can be
// elsewhere when it does, and that replies once it is answered.
function requestTurn(stub, { command = 'ls ~/Workspace/Florence', description = 'List the Florence folder', grants = [{ tool: 'Bash', family: 'ls' }], delay = 1500 } = {}) {
  stub.script(async (turn) => {
    turn.record()
    turn.piece('One moment. ')
    await turn.wait(delay)
    const request = turn.permission({ tool: 'Bash', input: { command, description }, grants, seconds_left: 570 })
    await turn.answered(request.id)
    turn.reply('Done.')
  })
}

const answers = (stub) => stub.log.filter((entry) => entry.method === 'POST' && entry.path.startsWith('/api/permissions/'))
const isOpen = (page) => page.evaluate(() => document.querySelector('dialog[data-testid=request-dialog]')?.open === true)
const opened = (page) => page.waitForFunction(() => document.querySelector('dialog[data-testid=request-dialog]')?.open === true, { timeout: 10000, polling: 20 })
const closedDialog = (page) => page.waitForFunction(() => document.querySelector('dialog[data-testid=request-dialog]')?.open === false, { timeout: 10000, polling: 20 })
const armed = (page) => page.waitForFunction(() => document.querySelector('[data-testid=answer-deny]')?.disabled === false, { timeout: 10000, polling: 50 })
// Where the focus is: the dialog, inside it, or the element behind.
const focusIs = (page) =>
  page.evaluate(() => {
    const active = document.activeElement
    const dialog = document.querySelector('dialog[data-testid=request-dialog]')
    if (!active || active === document.body) return 'nowhere'
    if (active === dialog) return 'the dialog'
    if (dialog?.contains(active)) return `inside: ${active.textContent.trim().slice(0, 30)}`
    return `behind: ${active.tagName}#${active.id}.${active.className}`
  })
const centre = (page, selector) => page.$eval(selector, (element) => {
  const box = element.getBoundingClientRect()
  return { x: Math.round(box.left + box.width / 2), y: Math.round(box.top + box.height / 2) }
})

try {
  // 1. Nothing behind the dialog can be clicked, tapped, scrolled or
  // focused while a request waits, over the conversation, Settings and the
  // log; and once it is answered, the screen and the focus are where they
  // were.
  for (const [where, viewport] of [['the conversation', PHONE], ['Settings', PHONE], ['the log', PHONE], ['the conversation', DESKTOP], ['Settings', DESKTOP], ['the log', DESKTOP]]) {
    const { stub, page, problems, close } = await fresh(viewport)
    const label = `${where}, ${viewport === PHONE ? 'phone' : 'desktop'}`
    try {
      // Something to scroll behind.
      stub.state.messages = Array.from({ length: 30 }, (_, i) => ({ id: `m${i}`, sender: i % 2 ? 'agent' : 'user', text: `Message ${i + 1} about Florence.`, time: new Date(Date.now() - (30 - i) * 60000).toISOString() }))
      await page.reload({ waitUntil: 'networkidle0' })
      await page.waitForSelector('#composer-text')
      requestTurn(stub)
      await send(page, 'List the folder.')
      let target = '#open-settings'
      let scroller = '[data-testid=conversation-view]'
      let wasFocused = 'composer-text'
      if (where !== 'the conversation') {
        await page.click('#open-settings')
        await page.waitForSelector('#open-log')
        target = '#back-to-conversation'
        scroller = '[data-testid=settings-page]'
        wasFocused = 'open-log'
        if (where === 'the log') {
          await page.click('#open-log')
          await page.waitForSelector('[data-testid=log-screen]')
          scroller = '[data-testid=log-screen]'
          wasFocused = 'log-title'
        }
        await page.focus(`#${wasFocused}`)
      } else {
        await page.focus('#composer-text')
      }
      const screen = () => page.evaluate(() => (document.querySelector('[data-testid=log-screen]') ? 'the log' : document.querySelector('[data-testid=settings-panel]') ? 'Settings' : 'the conversation'))
      await opened(page)
      await armed(page)
      const point = await centre(page, target)
      const before = await page.$eval(scroller, (box) => box.scrollTop)
      // A press on a control behind, a wheel over the dim, a script's
      // focus and every Tab.
      if (viewport.hasTouch) await page.touchscreen.tap(point.x, point.y)
      else await page.mouse.click(point.x, point.y)
      await sleep(200)
      await page.mouse.move(point.x, point.y)
      await page.mouse.wheel({ deltaY: where === 'the conversation' ? -400 : 400 })
      await sleep(300)
      const after = await page.$eval(scroller, (box) => box.scrollTop)
      const focusedBehind = await page.evaluate((selector) => {
        document.querySelector(selector)?.focus()
        return document.activeElement === document.querySelector(selector)
      }, target)
      const tabs = []
      for (let i = 0; i < 8; i += 1) {
        await page.keyboard.press('Tab')
        tabs.push(await focusIs(page))
      }
      const still = { screen: await screen(), open: await isOpen(page), answers: answers(stub).length }
      await page.screenshot({ path: path.join(SHOTS, `modal-01-over-${where.replace(/\W+/g, '-')}-${viewport === PHONE ? 'phone' : 'desktop'}.png`) })
      const ok = still.screen === where && still.open && still.answers === 0 && after === before && !focusedBehind && tabs.every((each) => !each.startsWith('behind'))
      record(`over ${label}, nothing behind the request can be pressed, scrolled or focused`, ok,
        `after a press on ${target}: ${JSON.stringify(still)}; scrolled ${before} to ${after}; a script's focus took: ${focusedBehind}; Tab: ${tabs.join(' / ')}`)
      // Answered: the dialog goes, the screen is the one it came over, and
      // the focus is back where it was.
      await page.click('[data-testid=answer-deny]')
      await closedDialog(page)
      await sleep(100)
      const back = { screen: await screen(), focus: await page.evaluate(() => document.activeElement?.id || document.activeElement?.tagName) }
      record(`over ${label}, once answered the screen is as it was, the focus back on #${wasFocused}`, back.screen === where && back.focus === wasFocused && !problems.length,
        `${JSON.stringify(back)} ${problems.join(' | ')}`)
    } catch (error) {
      record(`over ${label}, the walk`, false, error.message.split('\n')[0])
    } finally {
      await close()
    }
  }

  // 2. Escape, pressed again and again, neither closes the dialog nor
  // answers it, by each of the three ways it is held: closedby="none";
  // the cancel prevented, where a browser does not know closedby; and,
  // closed all the same, opened again at once.
  {
    const { stub, page, close } = await fresh(DESKTOP)
    try {
      requestTurn(stub, { delay: 300 })
      await send(page, 'List the folder.')
      await opened(page)
      await armed(page)
      await page.evaluate(() => {
        const dialog = document.querySelector('dialog[data-testid=request-dialog]')
        window.held = { cancels: 0, prevented: 0, closes: 0 }
        dialog.addEventListener('cancel', (event) => {
          window.held.cancels += 1
          queueMicrotask(() => (window.held.prevented += event.defaultPrevented ? 1 : 0))
        })
        dialog.addEventListener('close', () => (window.held.closes += 1))
      })
      for (let i = 0; i < 6; i += 1) {
        await page.keyboard.press('Escape')
        await sleep(60)
      }
      const byClosedby = { open: await isOpen(page), closedby: await page.$eval('dialog[data-testid=request-dialog]', (dialog) => [dialog.getAttribute('closedby'), dialog.closedBy]), answers: answers(stub).length, held: await page.evaluate(() => window.held) }
      record('Escape six times neither closes nor answers the request: closedby is none', byClosedby.open && byClosedby.answers === 0 && byClosedby.closedby[1] === 'none' && byClosedby.held.closes === 0, JSON.stringify(byClosedby))
      // As a browser that does not know closedby: the cancel prevented.
      await page.$eval('dialog[data-testid=request-dialog]', (dialog) => dialog.removeAttribute('closedby'))
      await page.click('#request-headline')
      await page.keyboard.press('Escape')
      await sleep(150)
      const byCancel = { open: await isOpen(page), answers: answers(stub).length, held: await page.evaluate(() => window.held) }
      record('without closedby, Escape is a cancel that is prevented, and the request stays', byCancel.open && byCancel.answers === 0 && byCancel.held.cancels >= 1 && byCancel.held.prevented >= 1 && byCancel.held.closes === 0, JSON.stringify(byCancel))
      // Escape again and again with no press between, which Chrome lets
      // close a dialog whatever its cancel does, and a close by script.
      for (let i = 0; i < 6; i += 1) {
        await page.keyboard.press('Escape')
        await sleep(60)
      }
      await page.$eval('dialog[data-testid=request-dialog]', (dialog) => dialog.close())
      await sleep(200)
      const byReopening = { open: await isOpen(page), focus: await focusIs(page), answers: answers(stub).length, headline: await page.$eval('#request-headline', (h) => h.textContent.replace(/\s+/g, ' ').trim()), held: await page.evaluate(() => window.held) }
      record('closed all the same, the request opens again at once, with the focus on it, and nothing answered', byReopening.open && byReopening.focus === 'the dialog' && byReopening.answers === 0 && byReopening.held.closes >= 1 && byReopening.headline === 'Rowan wants to run a shell command.', JSON.stringify(byReopening))
    } catch (error) {
      record('Escape, the walk', false, error.message.split('\n')[0])
    } finally {
      await close()
    }
  }

  // 3. A click or a tap on the dim does nothing.
  for (const viewport of [PHONE, DESKTOP]) {
    const { stub, page, close } = await fresh(viewport)
    const label = viewport === PHONE ? 'a tap on the dim, on a phone' : 'a click on the dim, on a desktop'
    try {
      requestTurn(stub, { delay: 300 })
      await send(page, 'List the folder.')
      await opened(page)
      await armed(page)
      const plaque = await page.$eval('[data-testid=permission-request]', (box) => box.getBoundingClientRect().top)
      const point = { x: 12, y: Math.max(12, Math.min(plaque - 20, 140)) }
      const hit = await page.evaluate(({ x, y }) => document.elementFromPoint(x, y)?.className ?? null, point)
      if (viewport.hasTouch) await page.touchscreen.tap(point.x, point.y)
      else await page.mouse.click(point.x, point.y)
      await sleep(300)
      const seen = { open: await isOpen(page), answers: answers(stub).length, focus: await focusIs(page), hit, point }
      record(`${label} neither closes nor answers the request`, seen.open && seen.answers === 0 && !seen.focus.startsWith('behind'), JSON.stringify(seen))
    } catch (error) {
      record(`${label}, the walk`, false, error.message.split('\n')[0])
    } finally {
      await close()
    }
  }

  // 4. The focus is on no answer when it opens, so that Enter or Space
  // answers nothing until the user has moved to one.
  for (const viewport of [DESKTOP, PHONE]) {
    const { stub, page, close } = await fresh(viewport)
    const label = viewport === PHONE ? 'on a phone' : 'on a desktop'
    try {
      requestTurn(stub, { delay: 300 })
      await send(page, 'List the folder.')
      await opened(page)
      const first = await focusIs(page)
      await armed(page)
      await page.keyboard.press('Enter')
      await page.keyboard.press('Space')
      await sleep(300)
      const seen = { first, then: await focusIs(page), open: await isOpen(page), answers: answers(stub).length }
      record(`${label}, the focus is on the dialog itself as it opens, and Enter and Space answer nothing`, seen.first === 'the dialog' && seen.then === 'the dialog' && seen.open && seen.answers === 0, JSON.stringify(seen))
    } catch (error) {
      record(`the focus ${label}, the walk`, false, error.message.split('\n')[0])
    } finally {
      await close()
    }
  }

  // 5. Two requests in a row keep one dialog open: its backdrop does not
  // flash between them, and the second takes the first's place.
  {
    const { stub, page, close } = await fresh(PHONE)
    try {
      stub.script(async (turn) => {
        turn.record()
        await turn.wait(300)
        const first = turn.permission({ tool: 'Bash', input: { command: 'ls ~/Workspace/Florence', description: 'List the Florence folder' }, grants: [], seconds_left: 570 })
        const second = turn.permission({ tool: 'WebFetch', input: { url: 'https://fares.example.com/florence', prompt: 'Find the cheapest fare.' }, grants: [], seconds_left: 570 })
        await turn.answered(first.id)
        await turn.answered(second.id)
        turn.reply('Done.')
      })
      await send(page, 'Two things.')
      await opened(page)
      await page.waitForFunction(() => document.querySelector('[data-testid=request-more]')?.textContent === '1 more waiting', { timeout: 10000 })
      await page.evaluate(() => {
        const dialog = document.querySelector('dialog[data-testid=request-dialog]')
        window.one = { dialog, closes: 0, shut: 0 }
        dialog.addEventListener('close', () => (window.one.closes += 1))
        new MutationObserver(() => {
          if (!dialog.open) window.one.shut += 1
        }).observe(dialog, { attributes: true, attributeFilter: ['open'] })
      })
      await armed(page)
      await page.click('[data-testid=answer-allow]')
      await page.waitForFunction(() => /fetch a page/.test(document.querySelector('#request-headline')?.textContent ?? ''), { timeout: 10000 })
      await sleep(200)
      const between = await page.evaluate(() => ({ same: document.querySelector('dialog[data-testid=request-dialog]') === window.one.dialog, open: window.one.dialog.open, closes: window.one.closes, shut: window.one.shut, more: document.querySelector('[data-testid=request-more]')?.textContent ?? null, focus: document.activeElement === window.one.dialog }))
      record('two requests in a row are one dialog, open throughout, the second in the first’s place', between.same && between.open && between.closes === 0 && between.shut === 0 && between.more === null && between.focus, JSON.stringify(between))
      await armed(page)
      await page.click('[data-testid=answer-deny]')
      await closedDialog(page)
      const end = await page.evaluate(() => ({ closes: window.one.closes, shut: window.one.shut }))
      record('the dialog closes once, when the last request is answered', end.shut === 1, JSON.stringify(end))
    } catch (error) {
      record('two requests in a row, the walk', false, error.message.split('\n')[0])
    } finally {
      await close()
    }
  }

  // 6. What was typed in the box to type in is kept, with its caret, and
  // the focus goes back to it once the request is answered.
  for (const viewport of [DESKTOP, PHONE]) {
    const { stub, page, close } = await fresh(viewport)
    const label = viewport === PHONE ? 'on a phone' : 'on a desktop'
    try {
      requestTurn(stub, { delay: 1500 })
      await send(page, 'List the folder.')
      await page.click('#composer-text')
      await page.keyboard.type('and then the trains to Pisa', { delay: 10 })
      await page.$eval('#composer-text', (box) => box.setSelectionRange(9, 9))
      await opened(page)
      await page.keyboard.type('xyz')
      await armed(page)
      if (viewport.hasTouch) await page.tap('[data-testid=answer-deny]')
      else {
        await page.keyboard.press('Tab')
        await page.keyboard.press('Enter')
      }
      await closedDialog(page)
      await sleep(100)
      const seen = await page.$eval('#composer-text', (box) => ({ value: box.value, caret: [box.selectionStart, box.selectionEnd], focused: document.activeElement === box }))
      record(`${label}, what was typed is kept with its caret, the keys typed over the request go nowhere, and the focus is back in the box`,
        seen.value === 'and then the trains to Pisa' && seen.caret[0] === 9 && seen.caret[1] === 9 && seen.focused && answers(stub).length === 1, JSON.stringify(seen))
    } catch (error) {
      record(`what was typed ${label}, the walk`, false, error.message.split('\n')[0])
    } finally {
      await close()
    }
  }

  // 7. On a desktop the plaque is centred in the window, both ways; on a
  // phone it is the sheet from the bottom edge, the window's width.
  for (const viewport of [DESKTOP, PHONE]) {
    const { stub, page, close } = await fresh(viewport)
    const label = viewport === PHONE ? 'on a phone it is the sheet from the bottom edge' : 'on a desktop the plaque is centred in the window'
    try {
      requestTurn(stub, { delay: 300 })
      await send(page, 'List the folder.')
      await opened(page)
      await armed(page)
      await page.waitForFunction(() => document.querySelector('dialog[data-testid=request-dialog]').getAnimations().length === 0)
      const box = await page.$eval('[data-testid=permission-request]', (plaque) => {
        const r = plaque.getBoundingClientRect()
        return { left: r.left, right: r.right, top: r.top, bottom: r.bottom, width: innerWidth, height: innerHeight }
      })
      const ok = viewport === PHONE
        ? Math.abs(box.left) < 0.5 && Math.abs(box.right - box.width) < 0.5 && Math.abs(box.bottom - box.height) < 0.5
        : Math.abs((box.left + box.right) / 2 - box.width / 2) <= 1 && Math.abs((box.top + box.bottom) / 2 - box.height / 2) <= 1 && box.right - box.left <= 736 + 0.5
      await page.screenshot({ path: path.join(SHOTS, `modal-07-${viewport === PHONE ? 'phone' : 'desktop'}.png`) })
      record(label, ok, JSON.stringify(box))
    } catch (error) {
      record(`${label}, the walk`, false, error.message.split('\n')[0])
    } finally {
      await close()
    }
  }

  // 8. At 320 points wide with the text raised by half, a command of 300
  // characters with two grants: nothing runs past the window, the plaque
  // is inside it, and every control is 44 by 44 at least.
  for (const scheme of ['light', 'dark']) {
    const { stub, page, close } = await fresh(NARROW, { scheme })
    try {
      await page.evaluate(() => (document.documentElement.style.fontSize = '150%'))
      const command = 'curl -fsSL "https://trains.example.it/api/v2/solutions?from=Firenze-SMN&to=Pisa-Centrale&date=2027-03-13&time=13:28&adults=1&order=departure&token=9f2c7a1e4b8d3f60a5c2e7b9d1f4a8c3e6b0d2f5a9c1e4" -H "Accept: application/json" -o ~/Workspace/Florence/trains.json && cat ~/Workspace/Florence/trains.json'
      requestTurn(stub, { command, description: 'Look up Saturday’s trains to Pisa', grants: [{ tool: 'Bash', family: 'curl' }, { tool: 'Bash', family: 'cat' }], delay: 300 })
      await send(page, 'Find the trains.')
      await opened(page)
      await armed(page)
      await page.waitForFunction(() => document.querySelector('dialog[data-testid=request-dialog]').getAnimations().length === 0)
      const seen = await page.evaluate(() => {
        const width = innerWidth
        const over = []
        const small = window.e2e.controls(document.querySelector('dialog[data-testid=request-dialog]')).problems
        for (const element of document.querySelectorAll('dialog[data-testid=request-dialog] *')) {
          if (window.e2e.unseen(element)) continue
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
          if (right > left && (left < -0.5 || right > width + 0.5)) over.push(`${element.tagName}.${element.className?.baseVal ?? element.className}`)
        }
        const plaque = document.querySelector('[data-testid=permission-request]').getBoundingClientRect()
        const allow = document.querySelector('[data-testid=answer-allow]').getBoundingClientRect()
        return { over, small, plaque: [Math.round(plaque.top), Math.round(plaque.bottom)], allowBottom: Math.round(allow.bottom), height: innerHeight, wide: document.documentElement.scrollWidth > width }
      })
      await page.screenshot({ path: path.join(SHOTS, `modal-08-320-150-${scheme}.png`) })
      record(`at 320 points wide with the text raised by half, in ${scheme}, nothing runs past the window`,
        !seen.wide && seen.over.length === 0 && seen.small.length === 0 && seen.plaque[0] >= 0 && seen.plaque[1] <= seen.height && seen.allowBottom <= seen.height, JSON.stringify(seen))
    } catch (error) {
      record(`at 320 points wide, in ${scheme}, the walk`, false, error.message.split('\n')[0])
    } finally {
      await close()
    }
  }

  // 9. The dim: stronger than drawn, 33% in light and 50% in
  // dark; and with reduced motion, the request only fades in.
  for (const [scheme, motion, dim, animation] of [
    ['light', 'no-preference', 'rgba(8, 19, 13, 0.33)', ['request-rise', '0.2s']],
    ['dark', 'reduce', 'rgba(0, 0, 0, 0.5)', ['request-fade', '0.12s']],
  ]) {
    const { stub, page, close } = await fresh(DESKTOP, { scheme, motion })
    try {
      requestTurn(stub, { delay: 300 })
      await send(page, 'List the folder.')
      await opened(page)
      const seen = await page.$eval('dialog[data-testid=request-dialog]', (dialog) => ({
        dim: getComputedStyle(dialog, '::backdrop').backgroundColor,
        animation: [getComputedStyle(dialog).animationName, getComputedStyle(dialog).animationDuration],
      }))
      record(`in ${scheme}, the dim is ${dim}, and with ${motion} motion the request comes by ${animation[0]} over ${animation[1]}`,
        seen.dim === dim && seen.animation[0] === animation[0] && seen.animation[1] === animation[1], JSON.stringify(seen))
    } catch (error) {
      record(`the dim in ${scheme}, the walk`, false, error.message.split('\n')[0])
    } finally {
      await close()
    }
  }

  // 10. The box to type in keeps its own place. The request's words stay
  // selectable, to be copied, and the caret is back once the request is
  // answered after they were selected, and after an answer pressed with
  // the mouse or a finger; and a press in the box itself still puts the
  // caret where it was pressed, not where it was kept.
  for (const viewport of [DESKTOP, PHONE]) {
    const { stub, page, close } = await fresh(viewport)
    const label = viewport === PHONE ? 'on a phone' : 'on a desktop'
    const caret = () => page.$eval('#composer-text', (box) => ({ value: box.value, caret: [box.selectionStart, box.selectionEnd], focused: document.activeElement === box }))
    try {
      requestTurn(stub, { delay: 1500 })
      await send(page, 'List the folder.')
      await page.click('#composer-text')
      await page.keyboard.type('and then the trains to Pisa', { delay: 10 })
      await page.$eval('#composer-text', (box) => box.setSelectionRange(9, 9))
      await opened(page)
      await armed(page)
      const selectable = await page.$eval('#request-thing', (command) => getComputedStyle(command).userSelect)
      let selected = null
      if (viewport.hasTouch) await page.tap('[data-testid=answer-deny]')
      else {
        await page.click('#request-thing', { count: 3 })
        selected = await page.evaluate(() => window.getSelection().toString())
        await page.click('[data-testid=answer-deny]')
      }
      await closedDialog(page)
      await sleep(100)
      const back = await caret()
      record(`${label}, the command stays selectable${selected === null ? '' : ' and was selected'}, and after an answer pressed ${viewport.hasTouch ? 'by a finger' : 'with the mouse'} the caret is back where it was`,
        selectable !== 'none' && (selected === null || selected.includes('Workspace/Florence')) && back.value === 'and then the trains to Pisa' && back.caret[0] === 9 && back.caret[1] === 9 && back.focused,
        JSON.stringify({ selectable, selected, ...back }))
      await page.evaluate(() => document.activeElement.blur())
      const end = await page.$eval('#composer-text', (box) => {
        const rect = box.getBoundingClientRect()
        return { x: Math.round(rect.right - 12), y: Math.round(rect.bottom - 10) }
      })
      if (viewport.hasTouch) await page.touchscreen.tap(end.x, end.y)
      else await page.mouse.click(end.x, end.y)
      await sleep(100)
      const pressed = await caret()
      record(`${label}, a press at the end of the box's text puts the caret there, not where it was kept`,
        pressed.caret[0] === 27 && pressed.caret[1] === 27 && pressed.focused, JSON.stringify(pressed))
    } catch (error) {
      record(`the box's own place ${label}, the walk`, false, error.message.split('\n')[0])
    } finally {
      await close()
    }
  }

  // 11. A request that comes while "Update now" asks its question leaves
  // the question where it is, under the dialog, where neither a click, the
  // focus by script nor Escape reaches it; once the request is answered,
  // the focus is back on the question's Cancel, where it was.
  {
    const { stub, page, close } = await fresh(DESKTOP)
    const updates = () => stub.log.filter((entry) => entry.method === 'POST' && entry.path === '/api/new-session').length
    try {
      const at = new Date().toISOString()
      stub.state.memory = { latest: 'consolidated', updated_at: new Date(Date.now() - 86400000).toISOString(), day_start_hour: 4, next_update_at: null }
      stub.state.session = 'abc123'
      stub.state.messages = [{ id: 'm1', sender: 'user', text: 'Plan Saturday.', time: at }, { id: 'm2', sender: 'agent', text: 'Gladly.', time: at }]
      await page.reload({ waitUntil: 'networkidle0' })
      await page.waitForSelector('#update-now')
      await page.click('#update-now')
      await page.waitForSelector('#update-cancel')
      const asked = await page.evaluate(() => document.activeElement?.id)
      // A turn of another device's, whose request this one reads by its poll.
      requestTurn(stub, { delay: 300 })
      await page.evaluate(() => fetch('/api/messages', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: crypto.randomUUID(), text: 'And Sunday.' }) }))
      await opened(page)
      await armed(page)
      const go = await centre(page, '#update-go')
      await page.mouse.click(go.x, go.y)
      await page.$eval('#update-go', (button) => button.focus())
      await page.keyboard.press('Escape')
      await sleep(200)
      const during = { asked, question: (await page.$('#update-question')) !== null, open: await isOpen(page), focus: await focusIs(page), updates: updates() }
      record('a request over "Update now"\'s question leaves the question where it is, and nothing answers it while the request waits',
        during.asked === 'update-cancel' && during.question && during.open && during.focus === 'the dialog' && during.updates === 0, JSON.stringify(during))
      await page.keyboard.press('Tab')
      await page.keyboard.press('Enter')
      await closedDialog(page)
      await sleep(150)
      const after = { question: (await page.$('#update-question')) !== null, focus: await page.evaluate(() => document.activeElement?.id), updates: updates() }
      record('once the request is answered, the question is still there, with the focus back on its Cancel',
        after.question && after.focus === 'update-cancel' && after.updates === 0, JSON.stringify(after))
    } catch (error) {
      record('a request over "Update now"\'s question, the walk', false, error.message.split('\n')[0])
    } finally {
      await close()
    }
  }
} catch (error) {
  console.error(error)
  results.push({ name: 'the run itself', ok: false, detail: String(error) })
} finally {
  await browser.close()
  await rm(profile, { recursive: true, force: true })
}
const failedCount = results.filter((result) => !result.ok).length
console.log(`${results.length - failedCount} passed, ${failedCount} failed`)
process.exit(failedCount ? 1 : 0)
