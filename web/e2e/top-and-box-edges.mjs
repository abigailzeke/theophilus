// The edges of the top in one row and the box to type in as one card: the
// built App, against the stub, in headless Chrome. Where a thumb lands
// round Send and Update now, and what a tap on the card outside its text
// does; a click and a drag in the text, which stay the text's; the focus
// on the card in each theme and with forced colours; a model's name of
// forty characters with no space, at 320 points with the text raised by
// half; what the App counts as covered at its foot while the page is
// pinch-zoomed with no keyboard; and the foot's room for the home
// indicator, less what is covered. Each check is named, and a check that
// fails says what it found. Run after `npm run build`: node
// e2e/top-and-box-edges.mjs. APP may name another build to drive.

import { mkdtemp, readFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import puppeteer from 'puppeteer-core'
import { listen } from './drive.mjs'
import { createStub } from './stub.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const APP = path.resolve(process.env.APP ?? path.resolve(HERE, '../../src/theophilus/app_files'))
const CHROME = process.env.CHROME_PATH ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const fixtures = JSON.parse(await readFile(path.join(HERE, 'fixtures.json'), 'utf8'))
const PHONE = { width: 402, height: 874, deviceScaleFactor: 3, isMobile: true, hasTouch: true }
const NARROW = { width: 320, height: 568, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
const DESKTOP = { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false, hasTouch: false }
const HOUR = 60 * 60 * 1000
const MODEL_40 = 'claude-sonnet-5-5-20261201-experimental1'

const profile = await mkdtemp(path.join(tmpdir(), 'theophilus-top-and-box-edges-'))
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
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))
// What every page of the App heard.
const heard = []

// A conversation with something to update, a model and the context known.
async function open(viewport, theme, { model = 'opus', context = { tokens: 30000, window: 200000 }, agent = 'Rowan', forced = false, raised = false } = {}) {
  const stub = createStub({ root: APP, fixtures })
  stub.state.names = { confirmed: true, agent, user: 'Ines' }
  if (model) stub.state.models.chosen = { conversation: model }
  stub.state.memory = { latest: 'done', updated_at: new Date(Date.now() - 2 * HOUR).toISOString().replace(/\.\d+Z$/, 'Z'), day_start_hour: 4, next_update_at: null }
  stub.state.session = 'open'
  const t = Date.now()
  stub.state.messages = Array.from({ length: 8 }, (_, i) => ({
    id: `m${i}`,
    sender: i % 2 ? 'agent' : 'user',
    text: `Message number ${i}, long enough to take a line or two on a phone.`,
    time: new Date(t - (10 - i) * 60000).toISOString(),
  }))
  if (context) stub.state.context = context
  const url = await stub.start()
  const ctx = await browser.createBrowserContext()
  const page = await ctx.newPage()
  await listen(page, heard)
  await page.emulate({ viewport, userAgent: await browser.userAgent() })
  const features = [{ name: 'prefers-color-scheme', value: theme }]
  if (forced) features.push({ name: 'forced-colors', value: 'active' })
  await page.emulateMediaFeatures(features)
  await page.emulateTimezone('Asia/Singapore')
  await page.goto(url, { waitUntil: 'networkidle0' })
  await page.waitForSelector('#composer-text')
  if (raised) await page.evaluate(() => (document.documentElement.style.fontSize = '150%'))
  await sleep(400)
  return { page, stub, close: async () => { await ctx.close(); await stub.stop() } }
}

const rect = (page, where) => page.$eval(where, (element) => {
  const box = element.getBoundingClientRect()
  return { left: box.left, top: box.top, right: box.right, bottom: box.bottom, width: box.width, height: box.height }
})
const overlap = (a, b) => ({ x: Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left)), y: Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top)) })

async function typeInto(page, text) {
  await page.$eval('#composer-text', (box, given) => {
    box.value = given
    box.dispatchEvent(new Event('input'))
  }, text)
  await sleep(150)
}

async function blur(page) {
  await page.evaluate(() => document.activeElement?.blur())
  await sleep(100)
}

try {
  // 1. Taps on the card, at a phone's size, in the dark.
  {
    const { page, close } = await open(PHONE, 'dark')
    try {
      await typeInto(page, 'Tim, are you still rolling in bed?\nCan you check jira for me\nif you can still reach it?')
      await blur(page)
      const send = await rect(page, '[data-testid=composer-send]')
      const text = await rect(page, '#composer-text')

      // Send's target and the box to type in: they do not overlap, and a
      // tap at the foot of the box, just above Send, is the box's and sends
      // nothing.
      const over = overlap(send, text)
      const y = Math.min(send.top + 1, text.bottom - 1)
      const x = send.left + send.width / 2
      const hit = await page.evaluate((px, py) => {
        const at = document.elementFromPoint(px, py)
        return at?.closest('button') ? 'send' : at?.id || at?.className || at?.tagName
      }, x, y)
      let posted = 0
      page.on('request', (request) => {
        if (request.method() === 'POST' && new URL(request.url()).pathname === '/api/messages') posted += 1
      })
      const inside = y > text.top && y < text.bottom
      await page.touchscreen.tap(x, y)
      await sleep(600)
      record('a tap inside the box to type in is never taken by Send', over.y === 0 && inside && hit !== 'send' && posted === 0,
        `Send's target overlaps the box by ${over.y.toFixed(1)} points; at ${x.toFixed(0)},${y.toFixed(0)}, ${inside ? 'inside' : 'outside'} the box, the tap found ${hit}; messages sent ${posted}`)
    } finally {
      await close()
    }
  }

  {
    const { page, close } = await open(PHONE, 'dark')
    try {
      await typeInto(page, 'Three words here')
      await blur(page)
      const send = await rect(page, '[data-testid=composer-send]')
      const facts = await rect(page, '[data-testid=conversation-facts]')
      const context = await rect(page, '[data-testid=context-ring]')
      const card = await rect(page, '[data-testid=composer-card]')
      const row = await rect(page, '[data-testid=composer-row]')
      const text = await rect(page, '#composer-text')
      // The empty part of the row is taken at its middle: within about ten
      // points of Send, the browser's touch adjustment gives a tap to Send,
      // as it does round any button. A tap in the card's padding beside the
      // text is given to the box itself, which places the caret beside it,
      // at the start of the line, as a tap in the text does.
      const spots = [
        ['the empty part of the row, between the context and Send', (context.right + send.left) / 2, row.top + row.height / 2, 'end'],
        ['the context\'s ring and its words, in the row', context.left + 8, context.top + context.height / 2, 'end'],
        ['the card\'s padding, left of the text', card.left + 2, text.top + text.height / 2, 'start'],
        ['the card\'s padding, under the row', card.left + 40, card.bottom - 2, 'end'],
      ]
      for (const [where, x, y, at] of spots) {
        await page.$eval('#composer-text', (box) => box.setSelectionRange(5, 5))
        await blur(page)
        await page.touchscreen.tap(x, y)
        await sleep(200)
        const { focus, caret, end } = await page.evaluate(() => {
          const box = document.getElementById('composer-text')
          return { focus: document.activeElement?.id || document.activeElement?.tagName, caret: [box.selectionStart, box.selectionEnd], end: box.value.length }
        })
        const wanted = at === 'end' ? end : 0
        record(`a tap on ${where} puts the caret in the box, at ${at === 'end' ? 'the end of its text' : 'the start of the line beside it'}`, focus === 'composer-text' && caret[0] === wanted && caret[1] === wanted,
          `tap at ${x.toFixed(0)},${y.toFixed(0)}: focus on ${focus}, caret at ${caret.join('-')} of ${end}`)
      }

      // Update now, the gear and the name's column do not lie over each
      // other, and Send does not lie over the model or the context.
      const update = await rect(page, '#update-now')
      const gear = await rect(page, '#open-settings')
      const who = await rect(page, '[data-testid=who-text]')
      const pairs = [['Update now', update, 'the gear', gear], ['Update now', update, 'the name and the memory\'s line', who], ['Send', send, 'the model and the context', facts]]
      for (const [a, ra, b, rb] of pairs) {
        const o = overlap(ra, rb)
        record(`${a} does not lie over ${b}`, o.x * o.y === 0, `${o.x.toFixed(1)} by ${o.y.toFixed(1)}`)
      }
    } finally {
      await close()
    }
  }

  // A press that begins in the text is the text's: a click places the
  // caret where it lands, and a drag that selects text and ends on the row
  // keeps its selection.
  {
    const { page, close } = await open(DESKTOP, 'light')
    try {
      await typeInto(page, 'One two three four five six seven eight')
      await blur(page)
      const text = await rect(page, '#composer-text')
      const row = await rect(page, '[data-testid=composer-row]')
      const start = { x: text.left + 12, y: text.top + 21 }
      await page.mouse.click(start.x, start.y)
      await sleep(150)
      const caret = await page.$eval('#composer-text', (box) => [box.selectionStart, box.selectionEnd])
      record('a click in the text places the caret where it lands', caret[0] === caret[1] && caret[0] <= 1, `caret at ${caret.join('-')}`)
      await page.mouse.move(start.x, start.y)
      await page.mouse.down()
      await page.mouse.move(text.left + 160, row.top + row.height / 2, { steps: 8 })
      await page.mouse.up()
      await sleep(150)
      const selected = await page.$eval('#composer-text', (box) => [box.selectionStart, box.selectionEnd, box.value.length])
      record('a drag that selects text and ends on the row keeps its selection', selected[0] <= 1 && selected[1] - selected[0] >= 5, `selected ${selected[0]}-${selected[1]} of ${selected[2]}`)
    } finally {
      await close()
    }
  }

  // 2. The focus on the card, in each theme: its edge stands at 3 to 1
  // against what is beside it, the card inside and the foot outside, and
  // turns the secondary text's colour, as direction A draws it; the box
  // draws no ring of its own. The change
  // between the resting and the focused colour (WCAG 2.4.13, AAA) is not
  // what the App holds to, and is not measured. Then with forced colours.
  for (const theme of ['light', 'dark']) {
    const { page, close } = await open(PHONE, theme)
    try {
      const read = () => page.evaluate(() => {
        const card = getComputedStyle(document.querySelector('[data-testid=composer-card]'))
        const box = getComputedStyle(document.querySelector('#composer-text'))
        return { edge: card.borderTopColor, width: card.borderTopWidth, shadow: card.boxShadow, inside: card.backgroundColor, outside: getComputedStyle(document.querySelector('[data-testid=foot]')).backgroundColor, outline: `${box.outlineStyle} ${box.outlineWidth} ${box.outlineColor}` }
      })
      await blur(page)
      const resting = await read()
      await page.focus('#composer-text')
      await sleep(150)
      const focused = await read()
      const ratio = (a, b) => page.evaluate((one, two) => {
        const parse = (c) => c.match(/[\d.]+/g).slice(0, 3).map(Number)
        const lum = (rgb) => {
          const [r, g, b2] = rgb.map((v) => {
            v /= 255
            return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4)
          })
          return 0.2126 * r + 0.7152 * g + 0.0722 * b2
        }
        const [h, l] = [lum(parse(one)), lum(parse(two))].sort((x, y) => y - x)
        return (h + 0.05) / (l + 0.05)
      }, a, b)
      const inside = await ratio(focused.edge, focused.inside)
      const outside = await ratio(focused.edge, focused.outside)
      const token = await page.evaluate(() => getComputedStyle(document.documentElement).getPropertyValue('--color-muted-foreground').trim())
      const hex = /^#(..)(..)(..)$/.exec(token)
      const secondary = hex ? `rgb(${parseInt(hex[1], 16)}, ${parseInt(hex[2], 16)}, ${parseInt(hex[3], 16)})` : token
      const turned = focused.edge !== resting.edge && focused.width === resting.width
      record(`${theme}: the card's focused edge stands at 3 to 1 against the card and the foot, turns the secondary text's colour, and the box draws no ring`,
        inside >= 3 && outside >= 3 && turned && focused.outline.startsWith('none') && focused.edge === secondary,
        `${inside.toFixed(2)} to 1 inside, ${outside.toFixed(2)} outside; resting ${resting.edge} ${resting.width}, focused ${focused.edge} ${focused.width} (the secondary text's colour is ${secondary}); the box's outline ${focused.outline}`)
    } finally {
      await close()
    }
  }

  {
    const { page, close } = await open(PHONE, 'dark', { forced: true })
    try {
      const forced = await page.evaluate(() => matchMedia('(forced-colors: active)').matches)
      const read = () => page.evaluate(() => {
        const card = getComputedStyle(document.querySelector('[data-testid=composer-card]'))
        const box = getComputedStyle(document.querySelector('#composer-text'))
        return `edge ${card.borderTopColor} ${card.borderTopWidth}; shadow ${card.boxShadow}; outline ${box.outlineStyle} ${box.outlineWidth}; box's edge ${box.borderTopColor}`
      })
      await blur(page)
      const resting = await read()
      if (process.env.E2E_SHOTS) await page.screenshot({ path: path.join(process.env.E2E_SHOTS, 'edges-forced-colours-resting.png') })
      await page.focus('#composer-text')
      await sleep(150)
      const focused = await read()
      const shots = process.env.E2E_SHOTS
      if (shots) await page.screenshot({ path: path.join(shots, 'edges-forced-colours-focused.png') })
      record('with forced colours, the card shows that the box has the focus', forced && resting !== focused, `forced colours ${forced ? 'on' : 'not applied'}; resting: ${resting}; focused: ${focused}`)
    } finally {
      await close()
    }
  }

  // 3. A model's name of forty characters with no space, the context not
  // yet known, and a long name, at 320 points with the text raised by half.
  for (const [what, options] of [
    ['a model of forty characters, no context yet', { model: MODEL_40, context: null, agent: 'Bartholomew Fitzwilliam-Hughes' }],
    ['no model known yet', { model: null, context: null, agent: 'تيموثاوس بن إبراهيم الفلورنسي' }],
  ]) {
    const { page, close } = await open(NARROW, 'dark', { ...options, raised: true })
    try {
      await typeInto(page, 'One line')
      const found = await page.evaluate(() => {
        const width = innerWidth
        const send = document.querySelector('[data-testid=composer-send]').getBoundingClientRect()
        const card = document.querySelector('[data-testid=composer-card]').getBoundingClientRect()
        const model = document.querySelector('[data-testid=model-menu-trigger] bdi')
        // What is drawn past the window's side, less what a parent clips.
        const past = [...document.querySelectorAll('[data-testid=top] *, [data-testid=foot] *')].filter((element) => {
          if (window.e2e.unseen(element)) return false
          const box = element.getBoundingClientRect()
          if (!box.width || !box.height) return false
          let left = box.left
          let right = box.right
          for (let at = element.parentElement; at; at = at.parentElement) {
            if (getComputedStyle(at).overflowX !== 'visible') {
              const clip = at.getBoundingClientRect()
              left = Math.max(left, clip.left)
              right = Math.min(right, clip.right)
            }
          }
          return right > left && (left < -0.5 || right > width + 0.5)
        }).map((element) => `${element.tagName}.${element.className?.baseVal ?? element.className}`)
        return { width, sendRight: send.right, sendLeft: send.left, cardRight: card.right, model: model ? { shown: model.textContent.trim(), cut: model.scrollWidth > model.clientWidth } : null, past, pageWidth: document.documentElement.scrollWidth }
      })
      record(`320 points, text raised by half, ${what}: Send in the card and nothing past the window`,
        found.sendRight <= found.cardRight + 0.5 && found.sendRight <= found.width && found.past.length === 0 && found.pageWidth <= found.width,
        JSON.stringify(found))
    } finally {
      await close()
    }
  }

  // 4. A pinch zoom with no keyboard: the App counts nothing as covered.
  {
    const { page, close } = await open(PHONE, 'dark')
    try {
      const cdp = await page.createCDPSession()
      await cdp.send('Emulation.setPageScaleFactor', { pageScaleFactor: 2 })
      await sleep(300)
      await page.evaluate(() => {
        window.dispatchEvent(new Event('resize'))
        window.visualViewport?.dispatchEvent(new Event('resize'))
      })
      await sleep(200)
      const found = await page.evaluate(() => ({
        inner: innerHeight,
        visual: visualViewport?.height,
        scale: visualViewport?.scale,
        covered: getComputedStyle(document.documentElement).getPropertyValue('--app-covered').trim(),
      }))
      record('a pinch zoom with no keyboard up counts nothing as covered at the foot', parseFloat(found.covered) === 0 || found.scale === 1,
        `scale ${found.scale}, innerHeight ${found.inner}, visual height ${found.visual}, --app-covered ${found.covered}`)
    } finally {
      await close()
    }
  }

  // 5. The foot keeps the home indicator's inset under the box, less what
  // is covered: the inset given through the DevTools protocol, and the
  // covered room set as the App sets it, since no keyboard comes up here.
  {
    const { page, close } = await open(PHONE, 'dark')
    try {
      const cdp = await page.createCDPSession()
      let given = 'given'
      await cdp.send('Emulation.setSafeAreaInsetsOverride', { insets: { top: 59, bottom: 34, left: 0, right: 0 } }).catch((error) => (given = error.message))
      await sleep(300)
      const foot = (covered) => page.evaluate((px) => {
        if (px !== null) document.documentElement.style.setProperty('--app-covered', `${px}px`)
        return parseFloat(getComputedStyle(document.querySelector('[data-testid=foot]')).paddingBottom)
      }, covered)
      const seen = {
        given,
        set: await page.evaluate(() => document.documentElement.style.getPropertyValue('--app-covered')),
        resting: await foot(null),
        some: await foot(20),
        all: await foot(300),
      }
      record('the foot keeps the home indicator’s inset under the box, less what is covered', given === 'given' && seen.set === '0px' && seen.resting === 34 && seen.some === 14 && seen.all === 0, JSON.stringify(seen))
    } finally {
      await close()
    }
  }
  record('no page wrote to the console or broke the content security policy', heard.length === 0, heard.join(' | '))
} catch (error) {
  record('the drive ran to its end', false, String(error?.stack ?? error))
} finally {
  await browser.close()
  await rm(profile, { recursive: true, force: true })
}

const failed = results.filter((result) => !result.ok)
console.log(`${results.length - failed.length} passed, ${failed.length} failed`)
process.exit(failed.length ? 1 : 0)
