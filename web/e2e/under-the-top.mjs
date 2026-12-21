// What scrolls under the top: the conversation, the log and Settings each
// pass beneath the App's translucent top, and nothing is hidden by it at
// rest or by the focus. The built App, against the stub, in headless
// Chrome, at a phone's size and a desktop's, in light and in dark, over a
// long conversation with earlier messages above it, a long log and
// Settings.
//
// At each scroller's start its first content stands wholly below the top,
// and the scroller itself reaches up beneath the top. Scrolled, her tile
// and his, a log entry and a card of Settings each cross the top's lower
// edge and are stacked beneath it: at a point of each under the top, the
// browser hits the top first. Over each view, the top draws no ground and
// no edge of its own: its ground is a layer of its own beneath its words,
// blurred and brightened in neither theme, and no mask lies on the words.
// Read from pixels over a view made black in light and white in dark, that
// ground is the page's own at full strength at the top's upper edge, the
// theme-color, falls without a step, and at its foot, where no line is
// drawn, is at most 0.08. With the words hidden, the name and each memory
// line hold 4.5 to 1 against the least favourable pixel of their boxes
// while his text, her tile, and a photo black in light and white in dark
// pass behind them; the memory line is in the ink. Tab backwards from the foot to
// the start of the conversation, and from the end of the log and of
// Settings to theirs, leaves every focused control wholly below the top,
// and so does Shift+Tab onto a link that lies across the top's edge, which
// the browser brings just below it; and on every stop it is the browser
// that placed the control, from the scroll padding, with no view moved by
// the App. The earlier messages, loaded from the start, keep the reading
// place to the pixel, and their control stands clear of the top. The
// conversation keeps its end in every frame while the top grows by the
// banner, read as each frame is about to be painted. The log's pill stands
// clear below the top. On a desktop Settings' index sticks below the top,
// and a move by it brings its section's heading to the top's edge, less
// the section's margin, with the focus on it. Back from the log opened
// from a message far up the conversation, that message stands in view
// again, its start at the top's lower edge, with the focus on its control;
// and in a conversation shown whole, a reply that grows past the screen
// after the way back from a message's log is followed to its end. No
// ResizeObserver's notice is left for a later frame on the way. Each check is named, and a check
// that fails says what it found. Run after `npm run build`:
// node e2e/under-the-top.mjs.

import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import puppeteer from 'puppeteer-core'
import { QUIET, listen, measure, quiet, refuse } from './drive.mjs'
import { logEntries } from './log-entries.mjs'
import { createStub } from './stub.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const APP = path.resolve(HERE, '../../src/theophilus/app_files')
const CHROME = process.env.CHROME_PATH ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const fixtures = JSON.parse(await readFile(path.join(HERE, 'fixtures.json'), 'utf8'))
const PHONE = { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
const DESKTOP = { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false, hasTouch: false }
const MODES = [
  { size: 'phone', viewport: PHONE, theme: 'light' },
  { size: 'phone', viewport: PHONE, theme: 'dark' },
  { size: 'desktop', viewport: DESKTOP, theme: 'light' },
  { size: 'desktop', viewport: DESKTOP, theme: 'dark' },
]
const CONVERSATION = 'main[data-testid=conversation-view]'
const LOG = '[data-testid=log-screen]'
const SETTINGS = '[data-testid=settings-page]'
// Past the kit's transitions, the longest of which is the theme's base.
const SETTLED = 350

const profile = await mkdtemp(path.join(tmpdir(), 'theophilus-under-the-top-'))
// The agent's photo the least favourable to the top's words in each theme,
// one colour edge to edge: black under the ink of light, white under the
// ink of dark.
const photos = await mkdtemp(path.join(tmpdir(), 'theophilus-under-the-top-photos-'))
const PHOTO = { light: path.join(photos, 'black.svg'), dark: path.join(photos, 'white.svg') }
for (const [theme, fill] of [['light', '#000'], ['dark', '#fff']]) {
  await writeFile(PHOTO[theme], `<svg xmlns="http://www.w3.org/2000/svg" width="768" height="768"><rect width="768" height="768" fill="${fill}"/></svg>`)
}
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

// The open session: `count` messages, hers and his in turn, his every
// fifth with a link in it, which the keyboard reaches.
function conversation(count) {
  const t = Date.now()
  return Array.from({ length: count }, (_, i) => ({
    id: i ? `m${i}` : 'first_words',
    sender: i % 2 ? 'user' : 'agent',
    text: i % 2 === 0 && i % 5 === 0
      ? `Reply ${i}: the trains are on [the timetable](https://example.com/timetable-${i}), and the first leaves at 8:15.`
      : `Message number ${i}, long enough to take a line or two on a phone, so that the conversation scrolls a long way.`,
    time: new Date(t - (count + 5 - i) * 60000).toISOString(),
  }))
}

// Two earlier sessions of thirty messages each, newest first, as the
// stub gives them a page of thirty at a time.
function earlier() {
  const t = Date.now() - 2 * 24 * 3600000
  return Array.from({ length: 60 }, (_, i) => ({
    session: i < 30 ? 's-2' : 's-1',
    sender: i % 2 ? 'agent' : 'user',
    text: `Earlier message ${i}, from a session before this one, kept as it was said.`,
    time: new Date(t - i * 60000).toISOString(),
  }))
}

// The App over a conversation, of 60 messages unless others are given,
// with the earlier sessions above it, or none, and the agent's photo from
// the file `photo`, where one is given.
async function open({ viewport, theme }, { messages = conversation(60), withEarlier = true, photo = null } = {}) {
  const stub = createStub({ root: APP, fixtures: photo ? { ...fixtures, files: { '/api/agent-photo': { type: 'image/svg+xml', path: photo } } } : fixtures })
  stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines', ...(photo ? { photo: 'least-favourable' } : {}) }
  stub.state.messages = messages
  if (withEarlier) {
    stub.state.earlier = earlier()
    stub.state.earlierSessions = { 's-1': { consolidation: 'done', wrapped_up_at: null }, 's-2': { consolidation: 'done', wrapped_up_at: null } }
  }
  stub.keepEntries(logEntries(Date.now()))
  const url = await stub.start()
  const context = await browser.createBrowserContext()
  const page = await context.newPage()
  await listen(page)
  await measure(page)
  await page.emulate({ viewport, userAgent: await browser.userAgent() })
  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
  // A ResizeObserver whose notices a change of the top's height would
  // leave for the next frame says so by an error event, which reaches no
  // console: each is counted.
  // Every scroll position the page's scripts set is counted, so that a
  // Tab walk can say whether the App moved a view itself to bring a stop
  // clear of the top, which it must never need to where the browser
  // honours the scroll padding.
  await page.evaluateOnNewDocument(() => {
    window.__scrolled = 0
    const native = Object.getOwnPropertyDescriptor(Element.prototype, 'scrollTop')
    Object.defineProperty(Element.prototype, 'scrollTop', {
      configurable: true,
      get() {
        return native.get.call(this)
      },
      set(value) {
        window.__scrolled += 1
        native.set.call(this, value)
      },
    })
  })
  await page.evaluateOnNewDocument(() => {
    window.__loops = 0
    window.addEventListener('error', (event) => {
      if (/ResizeObserver loop/.test(event.message)) window.__loops += 1
    })
  })
  await page.goto(url, { waitUntil: 'networkidle0' })
  await page.waitForSelector('#composer-text')
  await page.waitForFunction((count) => document.querySelectorAll('[data-testid=agent-message], [data-testid=user-message]').length >= count, {}, messages.length)
  if (photo) await page.waitForFunction(() => [...document.querySelectorAll('[data-testid=portrait-photo]')].some((img) => img.closest('[data-testid=opening]') && img.complete && img.naturalWidth > 0))
  await sleep(SETTLED)
  return { page, stub, close: async () => { await context.close(); await stub.stop() } }
}

// Runs in the page: the scroller at its start, how far up beneath the top
// it reaches, and where its first drawn content stands from the top's
// lower edge.
function atStart(selector) {
  const scroller = document.querySelector(selector)
  scroller.scrollTop = 0
  const top = document.querySelector('[data-testid=top]').getBoundingClientRect()
  let first = { gap: Infinity, name: null }
  for (const element of scroller.querySelectorAll('*')) {
    if (window.e2e.unseen(element)) continue
    const box = element.getBoundingClientRect()
    if (!box.width || !box.height) continue
    if (box.top - top.bottom < first.gap) first = { gap: box.top - top.bottom, name: element.dataset.testid || element.id || element.localName }
  }
  return { reach: Math.round((scroller.getBoundingClientRect().top - top.top) * 10) / 10, gap: Math.round(first.gap * 10) / 10, first: first.name }
}

// Runs in the page: scrolls the `at`th of the `items` in the scroller, from
// its end where `at` is below 0, so that it crosses the top's lower edge,
// half above it and half below, and says whether it does, and whether it
// is stacked beneath the top there: at a point of it under the top, the
// top comes first and the item after it, as the browser hits them. That
// the top lets it show through is topLook's, from the top's ground.
function underTheTop(selector, items, at) {
  const scroller = document.querySelector(selector)
  const header = document.querySelector('[data-testid=top]')
  const element = [...scroller.querySelectorAll(items)].at(at)
  const edge = header.getBoundingClientRect()
  let box = element.getBoundingClientRect()
  scroller.scrollTop += box.top - (edge.bottom - Math.min(box.height, edge.height) / 2)
  box = element.getBoundingClientRect()
  const x = box.left + Math.min(box.width / 2, 24)
  const y = (Math.max(box.top, edge.top) + edge.bottom) / 2
  const stack = document.elementsFromPoint(x, y)
  const topAt = stack.findIndex((each) => header.contains(each))
  const itemAt = stack.findIndex((each) => element.contains(each))
  return { crosses: box.top < edge.bottom - 1 && box.bottom > edge.bottom + 1, stacked: topAt >= 0 && itemAt > topAt, topAt, itemAt, box: [Math.round(box.top), Math.round(box.bottom)], edge: Math.round(edge.bottom) }
}

// Runs in the page: the top's look from computed style, against the theme.
// The top draws no ground, no edge and no filter of its own, and no mask
// lies on its words or on what holds them, so that no fade reaches them.
// Its ground is a layer of its own over the whole of the top and beneath
// its words, as the browser stacks them at the first of them, blurred as
// the theme's glass and brightened in neither theme. Its memory line,
// where it has one, is in the ink.
function topStyle() {
  const { colour } = window.e2e
  const header = document.querySelector('[data-testid=top]')
  const top = getComputedStyle(header)
  const problems = []
  const want = (label, found, meant) => {
    if (found !== meant) problems.push(`${label}: ${found}, where the theme gives ${meant}`)
  }
  want('the top\'s own ground', `${top.backgroundColor} ${top.backgroundImage}`, 'rgba(0, 0, 0, 0) none')
  want('the top\'s edges', [top.borderTopWidth, top.borderRightWidth, top.borderBottomWidth, top.borderLeftWidth].join(' '), '0px 0px 0px 0px')
  want('the top\'s own filter', top.backdropFilter, 'none')
  // The first of the words: the agent's name, or the way back.
  const words = header.querySelector('[data-testid=who-name], #back-to-conversation')
  for (let at = words; at && at !== header.parentElement; at = at.parentElement) want(`the mask on ${at.dataset.testid || at.localName}`, getComputedStyle(at).maskImage, 'none')
  const ground = header.querySelector(':scope > [data-testid=top-ground]')
  if (!ground) return [...problems, 'the top has no ground of its own']
  const box = (element) => {
    const { top, left, width, height } = element.getBoundingClientRect()
    return [top, left, width, height].map((each) => Math.round(each * 10) / 10).join(' ')
  }
  want('the ground\'s box', box(ground), box(header))
  const middle = words.getBoundingClientRect()
  const stack = document.elementsFromPoint(middle.left + Math.min(middle.width / 2, 12), middle.top + middle.height / 2)
  const wordsAt = stack.findIndex((each) => words.contains(each))
  want('the ground beneath the words', wordsAt >= 0 && stack.indexOf(ground) > wordsAt, true)
  want('the ground\'s blur', getComputedStyle(ground).backdropFilter, 'blur(16px) saturate(1.4)')
  const line = header.querySelector('[data-testid=who-text] > p')
  if (line) want('the memory line', getComputedStyle(line).color, colour('foreground'))
  return problems
}

// Runs in the page: each row of a picture given as a PNG in base64, as the
// mean of its pixels' red, green and blue.
async function rowsOf(picture) {
  const bytes = Uint8Array.from(atob(picture), (char) => char.charCodeAt(0))
  const image = await createImageBitmap(new Blob([bytes], { type: 'image/png' }))
  const g = new OffscreenCanvas(image.width, image.height).getContext('2d', { willReadFrequently: true })
  g.drawImage(image, 0, 0)
  const { data } = g.getImageData(0, 0, image.width, image.height)
  return Array.from({ length: image.height }, (_, y) => [0, 1, 2].map((channel) => {
    let sum = 0
    for (let x = 0; x < image.width; x += 1) sum += data[(y * image.width + x) * 4 + channel]
    return sum / image.width
  }))
}

// The top's ground as it is drawn, read from pixels. The view under the
// top is made one colour, black in light and white in dark, its content
// hidden, and a column of the top at its left edge, where it holds
// nothing, is read a row for each of the device's pixels: the share of the
// page's ground in each row, and the first row's colour, with the
// theme-color for the scheme. The view is then given back as it was.
async function groundDrawn(page, scroller) {
  const given = await page.$eval(scroller, (view) => {
    const dark = matchMedia('(prefers-color-scheme: dark)').matches
    view.style.backgroundColor = dark ? 'rgb(255, 255, 255)' : 'rgb(0, 0, 0)'
    for (const child of view.children) child.style.visibility = 'hidden'
    const top = document.querySelector('[data-testid=top]').getBoundingClientRect()
    const meta = [...document.querySelectorAll('meta[name=theme-color]')].find((each) => !each.media || matchMedia(each.media).matches)
    return { dark, y: top.top, height: top.height, ground: window.e2e.colour('background'), themeColour: meta?.content ?? '' }
  })
  await frames(page)
  const picture = await page.screenshot({ clip: { x: 1, y: given.y, width: 4, height: given.height }, encoding: 'base64' })
  await page.$eval(scroller, (view) => {
    view.style.removeProperty('background-color')
    for (const child of view.children) child.style.removeProperty('visibility')
  })
  const rows = await page.evaluate(rowsOf, picture)
  const mean = (colour) => (colour[0] + colour[1] + colour[2]) / 3
  const ground = mean(given.ground.match(/\d+/g).map(Number))
  // Over black a row is its share of the ground; over white, it is as far
  // from white as its share of the ground's own distance from it.
  const alpha = rows.map((row) => (given.dark ? (255 - mean(row)) / (255 - ground) : mean(row) / ground))
  const themeColour = given.themeColour.match(/^#(..)(..)(..)$/)?.slice(1).map((each) => parseInt(each, 16)) ?? null
  return { alpha, edge: rows[0], themeColour }
}

// The top's look over `scroller`, a line for each thing found wrong: its
// style, as topStyle reads it, and its ground as drawn. At the top's upper
// edge the ground is at full strength, to within 0.02, in the theme-color
// to within 2 in each channel, so that a phone's status area, which the
// system paints in it, and the top read as one surface. Down the top it
// falls without a step, rising by no more than 0.02 from one row to the
// next and falling by no more than 0.1; at the foot it is at most 0.08,
// with no line there.
async function topLook(page, scroller) {
  const problems = await page.evaluate(topStyle)
  const { alpha, edge, themeColour } = await groundDrawn(page, scroller)
  const at = (value) => Math.round(value * 1000) / 1000
  if (alpha[0] < 0.98) problems.push(`the ground at the top's upper edge is ${at(alpha[0])} of its strength`)
  if (!themeColour || edge.some((value, index) => Math.abs(value - themeColour[index]) > 2)) problems.push(`the top's upper edge is ${edge.map(Math.round).join(', ')}, where the theme-color is ${themeColour}`)
  const step = alpha.findIndex((value, row) => row > 0 && (value > alpha[row - 1] + 0.02 || alpha[row - 1] - value > 0.1))
  if (step > 0) problems.push(`the ground steps at row ${step} of ${alpha.length}, from ${at(alpha[step - 1])} to ${at(alpha[step])}`)
  if (alpha.at(-1) > 0.08) problems.push(`the ground at the top's foot is ${at(alpha.at(-1))}, where it is at most 0.08`)
  return problems
}

// Runs in the page: the least contrast each of `lines` has in a picture of
// the top given as a PNG in base64 over `clip`: every pixel of the line's
// box against the line's own ink, as WCAG counts it.
async function leastIn(picture, clip, lines) {
  const bytes = Uint8Array.from(atob(picture), (char) => char.charCodeAt(0))
  const image = await createImageBitmap(new Blob([bytes], { type: 'image/png' }))
  const canvas = new OffscreenCanvas(image.width, image.height).getContext('2d', { willReadFrequently: true })
  canvas.drawImage(image, 0, 0)
  const { data } = canvas.getImageData(0, 0, image.width, image.height)
  const scale = image.width / clip.width
  const linear = (value) => {
    value /= 255
    return value <= 0.03928 ? value / 12.92 : Math.pow((value + 0.055) / 1.055, 2.4)
  }
  const luminance = ([r, g, b]) => 0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b)
  return lines.map((line) => {
    const ink = luminance(line.ink.match(/[\d.]+/g).slice(0, 3).map(Number))
    let least = Infinity
    for (let y = Math.ceil((line.y - clip.y) * scale); y < Math.floor((line.y + line.height - clip.y) * scale); y += 1) {
      for (let x = Math.ceil((line.x - clip.x) * scale); x < Math.floor((line.x + line.width - clip.x) * scale); x += 1) {
        const at = (y * image.width + x) * 4
        const found = luminance([data[at], data[at + 1], data[at + 2]])
        least = Math.min(least, (Math.max(found, ink) + 0.05) / (Math.min(found, ink) + 0.05))
      }
    }
    return least
  })
}

// The top's words against what passes behind them. The words hidden, each
// of `contents`, as [what, items, at], the `at`th of the items in
// `scroller`, is moved behind them 4 points at a time, from wholly above
// them to wholly below, and at each step a picture of the top is read: the
// least contrast the box of the name and of each memory line gives the
// line's own ink, and what it was over. The words are then shown again.
async function wordsHeld(page, scroller, contents) {
  const lines = await page.evaluate(() => {
    const who = document.querySelector('[data-testid=top] [data-testid=who-text]')
    const paragraph = who.querySelector('p')
    const found = []
    for (const [name, selector] of [['the name', '[data-testid=who-name]'], ['the memory line', '[data-testid=memory-last]'], ['the next update', '[data-testid=memory-next]']]) {
      const element = who.querySelector(selector)
      if (!element) continue
      const box = element.getBoundingClientRect()
      // A line set inline, beside the other on a wide screen, is as tall as
      // its paragraph's line.
      const line = getComputedStyle(element).display === 'inline' ? paragraph.getBoundingClientRect() : box
      found.push({ name, x: box.left, y: line.top, width: box.width, height: line.height, ink: getComputedStyle(element).color })
    }
    for (const element of [who, ...who.querySelectorAll('*')]) element.style.color = 'transparent'
    return found
  })
  const from = Math.min(...lines.map((line) => line.y))
  const to = Math.max(...lines.map((line) => line.y + line.height))
  const clip = { x: Math.floor(Math.min(...lines.map((line) => line.x))), y: Math.floor(from) }
  clip.width = Math.ceil(Math.max(...lines.map((line) => line.x + line.width))) - clip.x
  clip.height = Math.ceil(to) - clip.y
  const least = lines.map((line) => ({ line: line.name, ratio: Infinity, over: null }))
  for (const [what, items, at] of contents) {
    const height = await page.$eval(scroller, (view, items, at) => [...view.querySelectorAll(items)].at(at).getBoundingClientRect().height, items, at)
    for (let start = from - height; start <= to; start += 4) {
      await page.$eval(scroller, (view, items, at, start) => {
        view.scrollTop += [...view.querySelectorAll(items)].at(at).getBoundingClientRect().top - start
      }, items, at, start)
      await frames(page)
      const found = await page.evaluate(leastIn, await page.screenshot({ clip, encoding: 'base64' }), clip, lines)
      found.forEach((ratio, index) => {
        if (ratio < least[index].ratio) least[index] = { ...least[index], ratio, over: what }
      })
    }
  }
  await page.evaluate(() => {
    const who = document.querySelector('[data-testid=top] [data-testid=who-text]')
    for (const element of [who, ...who.querySelectorAll('*')]) element.style.removeProperty('color')
  })
  return least.map((each) => ({ ...each, ratio: Math.round(each.ratio * 100) / 100 }))
}
const heldWhole = (least) => least.length === 3 && least.every((each) => each.ratio >= 4.5)
const heldWords = (least) => least.map((each) => `${each.line} ${each.ratio} to 1 over ${each.over}`).join(', ')

// Two frames, so that what follows a move of the focus by a frame has run.
const frames = (page) => page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
// How many scroll positions the page's scripts have set so far.
const scrolled = (page) => page.evaluate(() => window.__scrolled)

// Presses Shift+Tab from `from` until the focus leaves `selector` past
// its start, and gives each stop inside it, two frames after the press:
// the focused control's box from the top's lower edge, and from the
// scroller's foot; and how many scroll positions the App set on the way.
async function tabBack(page, selector, from) {
  await page.$eval(from, (element) => element.focus())
  await frames(page)
  const before = await scrolled(page)
  const stops = []
  for (let press = 0; press < 600; press += 1) {
    await page.keyboard.down('Shift')
    await page.keyboard.press('Tab')
    await page.keyboard.up('Shift')
    await frames(page)
    const stop = await page.evaluate((selector) => {
      const focused = document.activeElement
      const scroller = document.querySelector(selector)
      if (!focused || !scroller.contains(focused)) return null
      const box = focused.getBoundingClientRect()
      const edge = window.e2e.topEdge()
      return { name: focused.id || focused.dataset.testid || focused.textContent.trim().slice(0, 24), below: Math.round((box.top - edge) * 10) / 10, foot: Math.round((scroller.getBoundingClientRect().bottom - box.bottom) * 10) / 10 }
    }, selector)
    if (!stop) {
      if (stops.length) break
      continue
    }
    stops.push(stop)
  }
  const hidden = stops.filter((stop) => stop.below < -0.5 || stop.foot < -0.5)
  const least = stops.reduce((low, stop) => Math.min(low, stop.below), Infinity)
  return { stops: stops.length, hidden, least, last: stops.at(-1)?.name, moved: (await scrolled(page)) - before }
}

// Shift+Tab onto a link of a reply that lies across the top's lower edge,
// half under it, from its message's own control, which follows it: whether
// the link took the focus, and where its box then begins from the top's
// lower edge. The browser brings a control it finds partly hidden just
// into view, so this stop falls at the edge itself, where a scroll padding
// short of the top's height would leave it under the top.
async function tabOntoEdge(page) {
  await page.$eval(CONVERSATION, (scroller) => {
    const link = [...scroller.querySelectorAll('[data-testid=agent-message] [data-testid=message-text] a[href]')].at(-3)
    const edge = window.e2e.topEdge()
    const box = link.getBoundingClientRect()
    scroller.scrollTop += box.top - (edge - box.height / 2)
    link.dataset.edge = 'yes'
    link.closest('[data-testid=agent-message]').querySelector('[data-testid=message-more]').focus({ preventScroll: true })
  })
  await frames(page)
  const before = await scrolled(page)
  await page.keyboard.down('Shift')
  await page.keyboard.press('Tab')
  await page.keyboard.up('Shift')
  await frames(page)
  const stop = await page.evaluate(() => {
    const focused = document.activeElement
    const edge = window.e2e.topEdge()
    return { link: focused?.dataset.edge === 'yes', below: Math.round((focused.getBoundingClientRect().top - edge) * 10) / 10 }
  })
  return { ...stop, moved: (await scrolled(page)) - before }
}

// How far the conversation stands from its end in every frame from now
// until endsWatched(), as the frame is about to be painted. It is read in
// a ResizeObserver of the drive's own, which runs after the frame's layout
// and after the App's own observers, created before it, and before the
// frame is painted; a probe outside the App is resized on each frame to
// call it. The probe stands deeper than the App's scrollers, so that the
// depth at which the browser delivers the App's own notices is as it would
// be without it.
const watchEnd = (page) =>
  page.$eval(CONVERSATION, (scroller) => {
    window.__ends = []
    const holder = document.body.appendChild(document.createElement('div'))
    let probe = holder
    for (let depth = 0; depth < 3; depth += 1) probe = probe.appendChild(document.createElement('div'))
    probe.style.height = '1px'
    const observer = new ResizeObserver(() => window.__ends.push(Math.round((scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight) * 10) / 10))
    observer.observe(probe)
    let frames = 0
    let id = 0
    const step = () => {
      frames += 1
      probe.style.width = `${frames % 2 ? 1 : 2}px`
      id = requestAnimationFrame(step)
    }
    id = requestAnimationFrame(step)
    window.__unwatch = () => {
      cancelAnimationFrame(id)
      observer.disconnect()
      holder.remove()
    }
  })
// 5. A conversation shown whole, a reply on its way, and the log of her
// message visited and left while it arrives: the reply, growing past the
// screen afterwards, is followed to its end, as it would be had she not
// gone.
async function followsAfterTheWayBack({ size, viewport, theme }) {
  const mode = `${size}, ${theme}`
  const { page, stub, close } = await open({ viewport, theme }, { messages: [{ id: 'm1', sender: 'user', text: 'Plan the week, please.', time: new Date(Date.now() - 60000).toISOString() }], withEarlier: false })
  try {
    let release
    const gate = new Promise((resolve) => (release = resolve))
    const parts = Array.from({ length: 24 }, (_, i) => `Part ${i + 1} of the plan for the week, long enough to take a line or two on a phone.`)
    stub.script(async (turn) => {
      turn.record()
      turn.piece('Here is the plan.\n\n')
      await gate
      for (const part of parts) {
        turn.piece(`${part}\n\n`)
        await turn.wait(20)
      }
      turn.reply(['Here is the plan.', ...parts].join('\n\n'), 3000, 200000)
    })
    await page.click('#composer-text')
    await page.type('#composer-text', 'Plan the week.')
    await page.click('[data-testid=composer-send]')
    await page.waitForSelector('[data-testid=agent-message] [data-testid=replying]')
    await sleep(SETTLED)
    const shownWhole = await page.$eval(CONVERSATION, (scroller) => scroller.scrollHeight <= scroller.clientHeight + 1)
    await page.click('[data-testid=user-message]:has([data-testid=message-more]) [data-testid=message-text]')
    await page.waitForSelector('[data-testid=message-menu] button')
    await page.click('[data-testid=message-menu] button')
    await page.waitForSelector('[data-testid=log-screen]')
    await sleep(SETTLED)
    await page.click('#back-to-conversation')
    await page.waitForSelector(CONVERSATION)
    await sleep(SETTLED)
    release()
    await page.waitForFunction(() => !document.querySelector('[data-testid=replying]'), { timeout: 15000 })
    await sleep(SETTLED)
    const end = await page.$eval(CONVERSATION, (scroller) => ({ below: Math.round(scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight), past: Math.round(scroller.scrollHeight - scroller.clientHeight) }))
    record(`${mode}: in a conversation shown whole, a reply that grows past the screen after the way back from her message's log is followed to its end`,
      shownWhole && end.past > 200 && end.below < 1, JSON.stringify({ shownWhole, ...end }))
  } catch (error) {
    record(`${mode}: the way back in a conversation shown whole, the walk`, false, error.message.split('\n')[0])
  } finally {
    await close()
  }
}

const endsWatched = (page) => page.evaluate(() => (window.__unwatch(), window.__ends.splice(0)))

// 6. The agent's photo at the conversation's start, the least favourable
// to the top's words in the theme, passing behind them.
async function wordsOverAPhoto({ size, viewport, theme }) {
  const mode = `${size}, ${theme}`
  const { page, close } = await open({ viewport, theme }, { messages: conversation(20), withEarlier: false, photo: PHOTO[theme] })
  try {
    const least = await wordsHeld(page, CONVERSATION, [[`a ${theme === 'light' ? 'black' : 'white'} photo`, '[data-testid=opening] [data-testid=agent-portrait]', 0]])
    console.log(`  ${mode}: over the photo, ${heldWords(least)}`)
    record(`${mode}: with the words hidden, the name and each memory line hold 4.5 to 1 against the least favourable pixel of their boxes while the agent's photo, ${theme === 'light' ? 'black' : 'white'} edge to edge, passes behind them`,
      heldWhole(least), heldWords(least))
  } catch (error) {
    record(`${mode}: the photo behind the top's words, the walk`, false, error.message.split('\n')[0])
  } finally {
    await close()
  }
}

try {
  for (const { size, viewport, theme } of MODES) {
    const mode = `${size}, ${theme}`
    const { page, stub, close } = await open({ viewport, theme })
    try {
      // 1. The conversation.
      const start = await page.evaluate(atStart, CONVERSATION)
      record(`${mode}: at the conversation's start, its first content stands wholly below the top, and its scroller reaches up beneath the top`,
        start.gap >= 0 && start.reach <= 0.5, JSON.stringify(start))
      const control = await page.$eval('#earlier-messages', (button) => Math.round((button.getBoundingClientRect().top - window.e2e.topEdge()) * 10) / 10)
      record(`${mode}: at the start, Show earlier messages stands clear of the top`, control >= 0, `${control} below it`)

      const back = await tabBack(page, CONVERSATION, '#composer-text')
      const atEdge = await tabOntoEdge(page)
      console.log(`  ${mode}: the conversation, ${back.stops} stops by Shift+Tab, the nearest ${back.least} below the top, the last ${back.last}; onto a link across the edge, ${atEdge.below} below it`)
      record(`${mode}: Tab backwards from the box to the conversation's start, and onto a link across the top's edge, leaves every focused control wholly below the top, the link at the edge itself`,
        back.stops > 30 && back.hidden.length === 0 && back.last === 'earlier-messages' && atEdge.link && atEdge.below >= -0.5 && atEdge.below <= 1,
        JSON.stringify({ stops: back.stops, hidden: back.hidden.slice(0, 4), last: back.last, atEdge }))
      const walks = { conversation: back.moved + atEdge.moved }

      // The earlier messages, loaded from the start, keep the reading place.
      await page.$eval(CONVERSATION, (scroller) => (scroller.scrollTop = 0))
      await sleep(100)
      const watched = await page.evaluate(() => {
        const edge = window.e2e.topEdge()
        const seen = [...document.querySelectorAll('[data-testid=message-text]')].find((tile) => tile.getBoundingClientRect().top >= edge)
        seen.dataset.watched = 'yes'
        return seen.getBoundingClientRect().top
      })
      await page.click('#earlier-messages')
      await page.waitForFunction(() => document.querySelectorAll('[data-testid=earlier] [data-testid=message-text]').length === 60, { polling: 50 })
      await sleep(200)
      const after = await page.$eval('[data-watched="yes"]', (seen) => seen.getBoundingClientRect().top)
      record(`${mode}: the earlier messages, loaded from the start, keep the reading place to the pixel`, Math.abs(after - watched) <= 1, `${watched} to ${after}`)

      const hers = await page.evaluate(underTheTop, CONVERSATION, '[data-testid=user-message] [data-testid=message-text]', -6)
      const herLook = await topLook(page, CONVERSATION)
      const his = await page.evaluate(underTheTop, CONVERSATION, '[data-testid=agent-message] [data-testid=message-text]', -9)
      const hisLook = await topLook(page, CONVERSATION)
      record(`${mode}: scrolled, her tile crosses the top's lower edge and is stacked beneath the top there`, hers.crosses && hers.stacked, JSON.stringify(hers))
      record(`${mode}: scrolled, his tile crosses the top's lower edge and is stacked beneath the top there`, his.crosses && his.stacked, JSON.stringify(his))
      record(`${mode}: over them, the top draws no ground or edge of its own, and its ground, a layer beneath its words, blurred and brightened in neither theme, is the page's at full strength at its upper edge, the theme-color, falls without a step, and is at most 0.08 at its foot, with no line; its memory line is in the ink`,
        herLook.length === 0 && hisLook.length === 0, [...herLook, ...hisLook].join('; '))
      const held = await wordsHeld(page, CONVERSATION, [['his text', '[data-testid=agent-message] [data-testid=message-text]', -9], ['her tile', '[data-testid=user-message] [data-testid=message-text]', -6]])
      console.log(`  ${mode}: over his text and her tile, ${heldWords(held)}`)
      record(`${mode}: with the words hidden, the name and each memory line hold 4.5 to 1 against the least favourable pixel of their boxes while his text and her tile pass behind them`, heldWhole(held), heldWords(held))

      // The top grows by the banner while the conversation follows its end.
      await page.$eval('#composer-text', (box) => box.focus())
      await page.$eval(CONVERSATION, (scroller) => (scroller.scrollTop = scroller.scrollHeight))
      await sleep(SETTLED)
      const grownFrom = await page.$eval('[data-testid=top]', (top) => top.getBoundingClientRect().height)
      await page.setRequestInterception(true)
      const silence = (request) => (new URL(request.url()).pathname === '/api/messages' ? request.abort() : request.continue())
      page.on('request', silence)
      refuse('net::ERR_FAILED', '/api/messages')
      await watchEnd(page)
      await page.evaluate(() => window.dispatchEvent(new Event('online')))
      await page.waitForSelector('[data-testid=top] [data-testid=banner]')
      await sleep(400)
      const ends = await endsWatched(page)
      const grownTo = await page.$eval('[data-testid=top]', (top) => top.getBoundingClientRect().height)
      page.off('request', silence)
      await page.setRequestInterception(false)
      record(`${mode}: while the top grows by the banner, the conversation stands at its end in every frame, as it is about to be painted`,
        grownTo > grownFrom + 20 && ends.length > 3 && ends.every((below) => below < 1), JSON.stringify({ grownFrom, grownTo, frames: ends.length, worst: Math.max(...ends) }))

      // 2. Settings, on its way to the log.
      await page.click('#open-settings')
      await page.waitForSelector('#open-log')
      await sleep(SETTLED)
      const settingsStart = await page.evaluate(atStart, SETTINGS)
      record(`${mode}: at Settings' start, its first content stands wholly below the top, and its scroller reaches up beneath the top`,
        settingsStart.gap >= 0 && settingsStart.reach <= 0.5, JSON.stringify(settingsStart))
      const card = await page.evaluate(underTheTop, SETTINGS, '#settings-section-session [data-slot=card]', 0)
      const cardLook = await topLook(page, SETTINGS)
      record(`${mode}: scrolled, a card of Settings crosses the top's lower edge and is stacked beneath the top there`, card.crosses && card.stacked, JSON.stringify(card))
      record(`${mode}: over Settings, the top's ground is as over the conversation`, cardLook.length === 0, cardLook.join('; '))
      if (size === 'desktop') {
        await page.$eval(SETTINGS, (scroller) => (scroller.scrollTop = 900))
        await sleep(100)
        const stuck = await page.evaluate(() => Math.round((document.querySelector('[data-testid=settings-index]').getBoundingClientRect().top - window.e2e.topEdge()) * 10) / 10)
        record(`${mode}: scrolled, Settings' index sticks below the top, a step clear of it`, stuck >= 15.5 && stuck <= 16.5, `${stuck} below it`)
        await page.$eval('#settings-index-you', (button) => button.focus())
        await page.keyboard.press('Enter')
        await sleep(SETTLED)
        const moved = await page.evaluate(() => {
          const edge = window.e2e.topEdge()
          return {
            section: Math.round((document.getElementById('settings-section-you').getBoundingClientRect().top - edge) * 10) / 10,
            focus: document.activeElement?.id,
            heading: document.getElementById('settings-you').getBoundingClientRect().top - edge >= 0,
            marked: document.querySelector('[data-testid=settings-index] [aria-current]')?.id,
          }
        })
        record(`${mode}: a move by the index brings its section to a step below the top, its heading focused and clear of the top, and marks it`,
          Math.abs(moved.section - 16) <= 1 && moved.focus === 'settings-you' && moved.heading && moved.marked === 'settings-index-you', JSON.stringify(moved))
      }
      const settingsBack = await tabBack(page, SETTINGS, '#open-log')
      record(`${mode}: Tab backwards from the end of Settings to its start leaves every focused control wholly below the top`,
        settingsBack.stops > 10 && settingsBack.hidden.length === 0, JSON.stringify({ stops: settingsBack.stops, hidden: settingsBack.hidden.slice(0, 4), last: settingsBack.last }))

      // 3. The log.
      await page.click('#open-log')
      await page.waitForSelector('[data-testid=log] [data-testid=log-entry-row]')
      await sleep(SETTLED)
      const logStart = await page.evaluate(atStart, LOG)
      record(`${mode}: at the log's start, its first content stands wholly below the top, and its scroller reaches up beneath the top`,
        logStart.gap >= 0 && logStart.reach <= 0.5, JSON.stringify(logStart))
      const entry = await page.evaluate(underTheTop, LOG, '[data-testid=log-entry-row]', 8)
      const entryLook = await topLook(page, LOG)
      record(`${mode}: scrolled, a log entry crosses the top's lower edge and is stacked beneath the top there`, entry.crosses && entry.stacked, JSON.stringify(entry))
      record(`${mode}: over the log, the top's ground is as over the conversation`, entryLook.length === 0, entryLook.join('; '))
      const logBack = await tabBack(page, LOG, '[data-testid=log-older]')
      console.log(`  ${mode}: the log, ${logBack.stops} stops by Shift+Tab, the nearest ${logBack.least} below the top, the last ${logBack.last}`)
      record(`${mode}: Tab backwards from the log's end to its start leaves every focused control wholly below the top`,
        logBack.stops > 30 && logBack.hidden.length === 0 && logBack.last === 'log-level', JSON.stringify({ stops: logBack.stops, hidden: logBack.hidden.slice(0, 4), last: logBack.last }))
      walks.settings = settingsBack.moved
      walks.log = logBack.moved
      record(`${mode}: on every Tab stop of the three walks, the browser's own scroll padding placed the control, and the App moved no view to bring it clear of the top`,
        Object.values(walks).every((moved) => moved === 0), JSON.stringify(walks))

      // The pill of newer entries, while the reader is down the log.
      await page.$eval(LOG, (scroller) => (scroller.scrollTop = 1200))
      stub.addEntry({ component: 'agent', name: 'tool_called', level: 'info', fields: { tool: 'Bash', command: 'newer' } })
      await page.waitForSelector('[data-testid=log-pill]', { timeout: 12000 })
      await sleep(SETTLED)
      const pill = await page.evaluate(() => Math.round((document.querySelector('[data-testid=log-pill]').getBoundingClientRect().top - window.e2e.topEdge()) * 10) / 10)
      record(`${mode}: the log's pill of newer entries stands clear below the top`, pill >= 0, `${pill} below it`)
      // 4. Back from the log opened from a message far up the
      // conversation: that message is in view again, its start at the top's
      // lower edge, with the focus on its control.
      await page.click('#back-to-conversation')
      await page.waitForSelector('[data-testid=settings-panel]')
      await page.click('#back-to-conversation')
      await page.waitForSelector('#composer-text')
      await sleep(SETTLED)
      // The message's control, by its id, which outlives the view.
      const asked = await page.$eval(CONVERSATION, (scroller) => {
        scroller.scrollTop = scroller.scrollHeight / 2
        const edge = window.e2e.topEdge()
        const tile = [...scroller.querySelectorAll('[data-testid=agent-message] [data-testid=reply-tile]')].find((each) => each.getBoundingClientRect().top > edge + 40)
        tile.dataset.asked = 'yes'
        return tile.closest('[data-place]').querySelector('[data-testid=message-more]').id
      })
      await page.click('[data-asked=yes]')
      await page.waitForSelector('[data-testid=message-menu] button')
      await page.click('[data-testid=message-menu] button')
      await page.waitForSelector('[data-testid=log-screen]')
      await sleep(SETTLED)
      await page.click('#back-to-conversation')
      await page.waitForSelector(CONVERSATION)
      await sleep(SETTLED)
      const cameBack = await page.evaluate((id) => {
        const control = document.getElementById(id)
        const tile = control?.closest('[data-place]')?.querySelector('[data-testid=reply-tile]')
        const edge = window.e2e.topEdge()
        return {
          focus: document.activeElement === control,
          tile: tile ? Math.round((tile.getBoundingClientRect().top - edge) * 10) / 10 : null,
          view: Math.round(document.querySelector('main[data-testid=conversation-view]').getBoundingClientRect().bottom - edge),
        }
      }, asked)
      record(`${mode}: back from the log opened from a message far up the conversation, that message is in view again, its start at the top's lower edge, with the focus on its control`,
        cameBack.focus && cameBack.tile !== null && cameBack.tile >= -0.5 && cameBack.tile <= 1 && cameBack.tile < cameBack.view, JSON.stringify(cameBack))
      const loops = await page.evaluate(() => window.__loops)
      record(`${mode}: no change of the top's height, the banner's among them, left a ResizeObserver's notice for a later frame`, loops === 0, `${loops} left`)
    } catch (error) {
      record(`${mode}: the walk`, false, error.message.split('\n')[0])
    } finally {
      await close()
    }
    await followsAfterTheWayBack({ size, viewport, theme })
    await wordsOverAPhoto({ size, viewport, theme })
  }
  record(QUIET, quiet().length === 0, quiet().join(' | '))
} catch (error) {
  console.error(error)
  results.push({ name: 'the run itself', ok: false, detail: String(error) })
} finally {
  await browser.close()
  await rm(profile, { recursive: true, force: true })
  await rm(photos, { recursive: true, force: true })
}
const failedCount = results.filter((result) => !result.ok).length
console.log(`${results.length - failedCount} passed, ${failedCount} failed`)
process.exit(failedCount ? 1 : 0)
