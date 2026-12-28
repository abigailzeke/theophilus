// The box to type in grows and shrinks with its text, and the conversation
// above it keeps its end in view on every frame that is drawn. The built
// App, against the stub, in headless Chrome, at a phone's size and a
// desktop's: five lines typed a key at a time and deleted again; a phrase
// held by the keyboard while it is composed, as a phone's keyboard or
// dictation holds it; with the user scrolled up to read, typing moves
// nothing; at the greatest height a further line scrolls inside the box,
// the caret in view, and the conversation does not move; ten lines pasted
// at once; and the box emptied by Send. The box's height is what its text
// needs, whatever the text, and its hidden copy is neither read nor
// reached by the keyboard. At 320 points wide with the text raised by
// half, nothing runs past the window. Each check is named, and a check
// that fails says what it found. Run after `npm run build`:
// node e2e/box-grows.mjs.
//
// A frame is read as it is drawn. A ResizeObserver made after the App's
// own watches a probe whose width changes on every animation frame, so its
// callback runs once a frame, after the App's observers and before the
// paint. A reading taken in an animation frame callback comes before the
// observers, and is not what is drawn.

import { mkdtemp, readFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import puppeteer from 'puppeteer-core'
import { QUIET, heard, listen, measure, pressSend, quiet } from './drive.mjs'
import { createStub } from './stub.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const APP = path.resolve(HERE, '../../src/theophilus/app_files')
const CHROME = process.env.CHROME_PATH ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const fixtures = JSON.parse(await readFile(path.join(HERE, 'fixtures.json'), 'utf8'))
const PHONE = { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
const DESKTOP = { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false, hasTouch: false }
const NARROW = { width: 320, height: 568, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
const WORDS = 'the trains to Pisa leave Santa Maria Novella every half hour, and the fast ones take fifty minutes, so we could be at the tower by eleven and back for a late lunch near the market. '.repeat(6)
const LONG_WORD = 'Pneumonoultramicroscopicsilicovolcanoconiosis'.repeat(4)
const LONG_URL = `https://example.com/${'itinerary-'.repeat(20)}end`
// Texts whose lines a box and a copy of it could lay out apart: new lines
// at the end, runs of spaces and tabs, words longer than the line, and
// scripts other than the Latin.
const TEXTS = [
  'One line',
  'Two\nlines',
  'A last line that is empty\n',
  '\n\n\n',
  'word '.repeat(60),
  `a${' '.repeat(150)}b`,
  LONG_WORD,
  LONG_URL,
  'tabs\t\tand\ttabs '.repeat(8),
  '🙂🍝🚆 '.repeat(24),
  '佛罗伦萨到比萨的火车每半小时一班。'.repeat(4),
  'מרחבא بك في فلورنسا שלום '.repeat(6),
]

const profile = await mkdtemp(path.join(tmpdir(), 'theophilus-box-grows-'))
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
  console.log(`${ok ? 'pass' : 'FAIL'}: ${name}${detail && !ok ? ` (${detail})` : ''}`)
}
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

// A conversation long enough to scroll, with the end in view.
async function fresh(viewport) {
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
  const t = Date.now()
  stub.state.messages = Array.from({ length: 14 }, (_, i) => ({
    id: i ? `m${i}` : 'first_words',
    sender: i % 2 ? 'user' : 'agent',
    text: `Message number ${i}, long enough to take a line or two on a phone, so that the conversation scrolls.`,
    time: new Date(t - (20 - i) * 60000).toISOString(),
  }))
  const url = await stub.start()
  const context = await browser.createBrowserContext()
  const page = await context.newPage()
  await listen(page)
  await measure(page)
  await page.emulate({ viewport, userAgent: await browser.userAgent() })
  await page.goto(url, { waitUntil: 'networkidle0' })
  await page.waitForSelector('#composer-text')
  await sleep(500)
  await watch(page)
  return { page, touch: viewport.hasTouch, close: async () => { await context.close(); await stub.stop() } }
}

// Every drawn frame: how far the conversation is from its end, where it is
// scrolled to and how much of it is shown, between the App's top and its foot;
// the box's height, how much of its text
// is out of its sight, how far it is scrolled, and whether its last line,
// where the caret is, is in view; and the top of the element the test
// marks, if any. The browser scrolls the caret into view and leaves the
// bottom padding, and a little of the line's leading, below: a quarter of
// a line is allowed for that.
function watch(page) {
  return page.evaluate(() => {
    const scroller = document.querySelector('main[data-testid=conversation-view]')
    const box = document.getElementById('composer-text')
    const probe = document.createElement('div')
    probe.style.cssText = 'position: fixed; left: -4px; top: 0; width: 1px; height: 1px; visibility: hidden; pointer-events: none'
    document.body.append(probe)
    window.__frames = []
    window.__mark = null
    const style = getComputedStyle(box)
    const allowed = parseFloat(style.paddingBottom) + parseFloat(style.lineHeight) / 4
    new ResizeObserver(() => {
      window.__frames.push({
        end: scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight,
        top: scroller.scrollTop,
        view: window.e2e.footEdge() - window.e2e.topEdge(),
        box: box.getBoundingClientRect().height,
        hidden: box.scrollHeight - box.clientHeight,
        scrolled: box.scrollTop,
        caret: box.scrollHeight - box.scrollTop - box.clientHeight <= allowed,
        mark: window.__mark ? window.__mark.getBoundingClientRect().top : null,
        length: box.value.length,
      })
    }).observe(probe)
    let wide = false
    const flip = () => {
      wide = !wide
      probe.style.width = wide ? '2px' : '1px'
      requestAnimationFrame(flip)
    }
    requestAnimationFrame(flip)
  })
}
const frames = (page) => page.evaluate(() => window.__frames.splice(0))
const greatest = (page) => page.$eval('#composer-text', (box) => parseFloat(getComputedStyle(box).maxHeight))
// The box's height once the key's change has been laid out.
const afterFrame = (page) => page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => resolve(document.getElementById('composer-text').getBoundingClientRect().height))))
const worst = (seen, key) => Math.max(0, ...seen.map((frame) => Math.abs(frame[key])))
const round = (value) => Math.round(value * 10) / 10

// A new line: the return key on a phone, Shift and Enter on a desktop,
// where Enter sends.
async function newLine(page, touch) {
  if (touch) await page.keyboard.press('Enter')
  else {
    await page.keyboard.down('Shift')
    await page.keyboard.press('Enter')
    await page.keyboard.up('Shift')
  }
}
async function empty(page) {
  await page.$eval('#composer-text', (box) => box.select())
  await page.keyboard.press('Backspace')
  await afterFrame(page)
}
// Types a key at a time, a frame between keys, until the box has grown by
// as many lines as asked; the first line is ended by a new line of its own.
async function typeLines(page, touch, growths) {
  const heights = [await afterFrame(page)]
  for (const ch of 'Ciao Rowan,') {
    await page.keyboard.type(ch)
    await afterFrame(page)
  }
  await newLine(page, touch)
  heights.push(await afterFrame(page))
  for (const ch of WORDS) {
    if (heights.filter((height, i) => i && height > heights[i - 1] + 1).length >= growths) break
    await page.keyboard.type(ch)
    heights.push(await afterFrame(page))
  }
  return heights.filter((height, i) => i && height > heights[i - 1] + 1).length
}
async function deleteAll(page) {
  for (let left = await page.$eval('#composer-text', (box) => box.value.length); left > 0; left--) {
    await page.keyboard.press('Backspace')
    await afterFrame(page)
  }
}

try {
  for (const [size, viewport] of [['a phone', PHONE], ['a desktop', DESKTOP]]) {
    // 1. Five lines typed a key at a time, and deleted again.
    {
      const { page, touch, close } = await fresh(viewport)
      try {
        await page.focus('#composer-text')
        await frames(page)
        const grew = await typeLines(page, touch, 4)
        const typed = await frames(page)
        await deleteAll(page)
        await sleep(200)
        const deleted = await frames(page)
        const all = [...typed, ...deleted]
        const lowest = Math.min(...all.map((frame) => frame.box))
        const tallest = Math.max(...all.map((frame) => frame.box))
        const views = new Set(all.map((frame) => frame.view)).size
        const seen = { grew, frames: all.length, views, furthestFromEnd: round(worst(all, 'end')), box: [round(lowest), round(tallest)], emptied: all.at(-1)?.length }
        record(`at ${size}, while five lines are typed and deleted again, the conversation is at its end on every frame`,
          grew === 4 && all.length > 100 && views >= 5 && worst(all, 'end') < 1 && seen.emptied === 0, JSON.stringify(seen))
        const below = all.filter((frame) => frame.box < tallest + 1)
        const inside = { hidden: round(worst(below, 'hidden')), scrolled: round(worst(below, 'scrolled')) }
        record(`at ${size}, below its greatest height, the box shows all of its text, with nothing scrolled inside it`,
          inside.hidden <= 1 && inside.scrolled === 0, JSON.stringify(inside))
        record(`at ${size}, typing and deleting write nothing to the console`, heard.length === 0, heard.join('; '))
      } catch (error) {
        record(`at ${size}, five lines typed and deleted, the walk`, false, error.message.split('\n')[0])
      } finally {
        await close()
      }
    }

    // 2. A phrase held by the keyboard while it is composed: the box grows
    // with it before it is committed.
    {
      const { page, close } = await fresh(viewport)
      try {
        const cdp = await page.createCDPSession()
        await page.focus('#composer-text')
        const start = await afterFrame(page)
        await frames(page)
        let held = ''
        let grown = 0
        let last = start
        for (const word of WORDS.split(' ')) {
          held = held ? `${held} ${word}` : word
          await cdp.send('Input.imeSetComposition', { text: held, selectionStart: held.length, selectionEnd: held.length })
          const height = await afterFrame(page)
          if (height > last + 1) grown++
          last = height
          if (grown >= 2) break
        }
        await sleep(150)
        const composing = await frames(page)
        await cdp.send('Input.insertText', { text: held })
        await sleep(150)
        const committed = await frames(page)
        const value = await page.$eval('#composer-text', (box) => box.value)
        const seen = { grown, furthestFromEnd: round(worst([...composing, ...committed], 'end')), hidden: round(worst(composing, 'hidden')), committed: value === held }
        record(`at ${size}, while a phrase is still being composed, the box grows with it and the conversation keeps its end`,
          grown === 2 && seen.furthestFromEnd < 1 && seen.hidden <= 1 && seen.committed, JSON.stringify(seen))
      } catch (error) {
        record(`at ${size}, a phrase being composed, the walk`, false, error.message.split('\n')[0])
      } finally {
        await close()
      }
    }

    // 3. With the user scrolled up to read, typing and deleting lines move
    // nothing on the screen.
    {
      const { page, touch, close } = await fresh(viewport)
      try {
        await page.$eval('main[data-testid=conversation-view]', (scroller) => {
          scroller.scrollTop = Math.floor((scroller.scrollHeight - scroller.clientHeight) / 3)
        })
        await sleep(200)
        await page.evaluate(() => {
          const scroller = document.querySelector('main[data-testid=conversation-view]')
          const view = scroller.getBoundingClientRect()
          window.__mark = [...scroller.querySelectorAll(':is([data-testid=user-message], [data-testid=agent-message])')].find((each) => each.getBoundingClientRect().top >= view.top)
        })
        await page.focus('#composer-text')
        await frames(page)
        const grew = await typeLines(page, touch, 2)
        await deleteAll(page)
        await sleep(200)
        const seen = await frames(page)
        const tops = new Set(seen.map((frame) => round(frame.top)))
        const marks = new Set(seen.map((frame) => round(frame.mark)))
        const views = new Set(seen.map((frame) => frame.view)).size
        const detail = { grew, frames: seen.length, views, scrolledTo: [...tops], markedTop: [...marks] }
        record(`at ${size}, with the conversation scrolled up to read, typing lines and deleting them moves nothing`,
          grew === 2 && views >= 3 && tops.size === 1 && marks.size === 1 && seen[0].mark !== null, JSON.stringify(detail))
      } catch (error) {
        record(`at ${size}, scrolled up to read, the walk`, false, error.message.split('\n')[0])
      } finally {
        await close()
      }
    }

    // 4. The greatest height; a further line; ten lines pasted; the box
    // emptied by Send.
    {
      const { page, touch, close } = await fresh(viewport)
      try {
        const most = await greatest(page)
        const shell = await page.$eval('[data-testid=app]', (element) => element.getBoundingClientRect().height)
        await page.focus('#composer-text')
        let height = await afterFrame(page)
        for (let line = 1; line <= 40 && height < most - 1; line++) {
          await page.keyboard.type(`Line ${line}`)
          await newLine(page, touch)
          height = await afterFrame(page)
        }
        await page.keyboard.type('Almost the last line')
        await sleep(200)
        await frames(page)
        const before = await page.$eval('main[data-testid=conversation-view]', (scroller) => ({ top: scroller.scrollTop, view: window.e2e.footEdge() - window.e2e.topEdge() }))
        await newLine(page, touch)
        await page.keyboard.type('One line more', { delay: 20 })
        await sleep(200)
        const further = await frames(page)
        const heights = new Set(further.map((frame) => round(frame.box)))
        const atMost = { greatest: round(most), ofTheApp: Math.round((most / shell) * 1000) / 1000, box: [...heights], scrolledInside: round(further.at(-1)?.scrolled ?? 0), caret: further.every((frame) => frame.caret),
          conversation: [...new Set(further.map((frame) => `${round(frame.top)}/${round(frame.view)}`))], before: `${round(before.top)}/${round(before.view)}`, furthestFromEnd: round(worst(further, 'end')) }
        record(`at ${size}, the box's greatest height is 35% of the App's`, Math.abs(most / shell - 0.35) < 0.002 && Math.abs(height - most) < 1, JSON.stringify(atMost))
        record(`at ${size}, a line past the greatest height scrolls inside the box, the caret in view, and the conversation does not move`,
          heights.size === 1 && Math.abs([...heights][0] - most) < 1 && atMost.scrolledInside > 0 && atMost.caret &&
            atMost.conversation.length === 1 && atMost.conversation[0] === atMost.before && atMost.furthestFromEnd < 1, JSON.stringify(atMost))

        await empty(page)
        await sleep(200)
        const emptied = await frames(page)
        const lines = Array.from({ length: 10 }, (_, i) => `Pasted line ${i + 1}, with the day's trains and their platforms`).join('\n')
        await page.keyboard.sendCharacter(lines)
        await sleep(300)
        const pasted = await frames(page)
        const paste = { emptiedFromEnd: round(worst(emptied, 'end')), furthestFromEnd: round(worst(pasted, 'end')), box: round(pasted.at(-1)?.box ?? 0), greatest: round(most), hidden: round(pasted.at(-1)?.hidden ?? 0), caret: pasted.at(-1)?.caret }
        // Ten lines are more than the greatest height on a phone, and fewer
        // on a desktop: the box is at its greatest, or holds all ten.
        const held = Math.abs(paste.box - most) < 1 || (paste.box < most && paste.hidden <= 1)
        record(`at ${size}, ten lines pasted at once leave the conversation at its end, and the box as tall as they need, up to its greatest height, with the caret in view`,
          paste.emptiedFromEnd < 1 && paste.furthestFromEnd < 1 && held && paste.caret, JSON.stringify(paste))

        const replies = await page.$$eval('[data-testid=agent-message]', (each) => each.length)
        if (touch) await pressSend(page, (send) => page.tap(send))
        else await page.keyboard.press('Enter')
        await page.waitForFunction((n) => document.querySelectorAll('[data-testid=agent-message]').length > n, { timeout: 10000 }, replies)
        await sleep(500)
        const sent = await frames(page)
        const send = { furthestFromEnd: round(worst(sent, 'end')), box: round(sent.at(-1)?.box ?? 0), value: sent.at(-1)?.length, frames: sent.length }
        record(`at ${size}, the box emptied by Send is one line again, and the conversation is at its end on every frame`,
          send.furthestFromEnd < 1 && send.box === 44 && send.value === 0 && send.frames > 10, JSON.stringify(send))
        record(`at ${size}, the greatest height, a paste and Send write nothing to the console`, heard.length === 0, heard.join('; '))
      } catch (error) {
        record(`at ${size}, the greatest height, a paste and Send, the walk`, false, error.message.split('\n')[0])
      } finally {
        await close()
      }
    }
  }

  // 5. The box's height is what its text needs, whatever the text: the
  // height a second box of the same width needs for the same text, laid
  // out from nothing, between the least height and the greatest. And the
  // copy is never read and never reached by the keyboard, which reaches the
  // box, the model's button and Send.
  for (const [size, viewport, raised] of [['a phone', PHONE, false], ['320 points wide, with the text raised by half', NARROW, true], ['a desktop', DESKTOP, false]]) {
    const { page, close } = await fresh(viewport)
    try {
      if (raised) await page.evaluate(() => (document.documentElement.style.fontSize = '150%'))
      await page.focus('#composer-text')
      const wrong = []
      const wide = []
      for (const text of TEXTS) {
        await empty(page)
        await page.keyboard.sendCharacter(text)
        await afterFrame(page)
        await afterFrame(page)
        const seen = await page.evaluate(() => {
          const box = document.getElementById('composer-text')
          const style = getComputedStyle(box)
          const borders = parseFloat(style.borderTopWidth) + parseFloat(style.borderBottomWidth)
          const fresh = document.createElement('textarea')
          fresh.className = box.className
          fresh.rows = 1
          fresh.value = box.value
          fresh.style.cssText = `position: absolute; left: 0; top: 0; visibility: hidden; width: ${box.getBoundingClientRect().width}px; height: 0; min-height: 0; max-height: none`
          document.body.append(fresh)
          const needs = fresh.scrollHeight + borders
          fresh.remove()
          const least = parseFloat(style.minHeight)
          const most = parseFloat(style.maxHeight)
          const width = innerWidth
          const over = []
          if (document.documentElement.scrollWidth > width) over.push(`the document is ${document.documentElement.scrollWidth} wide`)
          for (const element of document.querySelectorAll('[data-testid=composer], [data-testid=composer] > *, #composer-text, [data-testid=composer-send]')) {
            const rect = element.getBoundingClientRect()
            if (rect.width && (rect.right > width + 0.5 || rect.left < -0.5)) over.push(`${element.className} runs from ${Math.round(rect.left)} to ${Math.round(rect.right)}`)
          }
          if (box.scrollWidth > box.clientWidth + 1) over.push(`the box holds ${box.scrollWidth} in ${box.clientWidth}`)
          return { height: box.getBoundingClientRect().height, needs: Math.min(most, Math.max(least, needs)), over }
        })
        if (Math.abs(seen.height - seen.needs) >= 1) wrong.push(`${JSON.stringify(text.slice(0, 24))}: ${round(seen.height)} for ${round(seen.needs)}`)
        wide.push(...seen.over.map((each) => `${JSON.stringify(text.slice(0, 24))}: ${each}`))
      }
      record(`at ${size}, the box's height is what its text needs, for each of ${TEXTS.length} texts`, wrong.length === 0, wrong.join('; '))
      if (raised) record(`at ${size}, nothing of the box runs past the window`, wide.length === 0, wide.join('; '))
      await empty(page)
      await page.keyboard.type('Only the box says this')
      const tree = await page.accessibility.snapshot({ interestingOnly: false })
      const said = []
      // The box's own text is read as the box's, under the textbox; any
      // other node that says it is the copy, read.
      const walk = (node) => {
        if (node.role === 'textbox') return
        if (`${node.name ?? ''}${node.value ?? ''}`.includes('Only the box says this')) said.push(node.role)
        for (const child of node.children ?? []) walk(child)
      }
      walk(tree)
      // What the keyboard reaches in the box: the box itself, then the
      // control that attaches files, the one that opens the dashboard, the
      // model's menu and Send.
      const order = await page.evaluate(() => [...document.querySelectorAll('[data-testid=composer] *')].filter((element) => element.tabIndex >= 0 && !element.disabled).map((element) => element.tagName.toLowerCase()))
      record(`at ${size}, the copy of the box's text is neither read nor reached by the keyboard`,
        said.length === 0 && order.join(',') === 'textarea,button,button,button,button', JSON.stringify({ readAs: said, keyboard: order }))
    } catch (error) {
      record(`at ${size}, the box's height for each text, the walk`, false, error.message.split('\n')[0])
    } finally {
      await close()
    }
  }
  record(QUIET, quiet().length === 0, quiet().join(' | '))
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
