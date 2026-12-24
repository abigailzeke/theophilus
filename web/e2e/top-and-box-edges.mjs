// The edges of the top in one row and the box to type in as one card: the
// built App, against the stub, in headless Chrome. Where a thumb lands
// round Send and Update now, and what a tap on the card outside its text
// does; a click and a drag in the text, which stay the text's; the focus
// on the card in each theme and with forced colours, and the edge the top's
// glasses have then, and where more contrast is asked for; a model's name of
// forty characters with no space, at 320 points with the text raised by
// half; what the App counts as covered at its foot while the page is
// pinch-zoomed with no keyboard; and the foot's room for the home
// indicator, less what is covered. Each check is named, and a check that
// fails says what it found. Then the card's padding under the row, at the
// phone sizes where the row is one line; the box, its card and its row of
// the model and the rings as A draws them, with the week's usage, before it
// is reported and where it never is; the model's menu above the card, and
// closed by a press outside one frame after it opens; and a model chosen
// and not saved. Run after `npm run build`: node e2e/top-and-box-edges.mjs.
// APP may name another build to drive.

import { mkdtemp, readFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import puppeteer from 'puppeteer-core'
import { QUIET, listen, measure, quiet, refuse } from './drive.mjs'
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
// A week's usage, as the server gives it, a day before its reset.
const WEEK = { window: 604800, used: 0.37, resets_at: new Date(Date.now() + 24 * HOUR).toISOString().replace(/\.\d+Z$/, 'Z') }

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

// A conversation with something to update, a model and the context known.
async function open(viewport, theme, { model = 'opus', context = { tokens: 30000, window: 200000 }, agent = 'Rowan', forced = false, contrast = false, raised = false, reportsUsage = true, usage = null } = {}) {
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
  Object.assign(stub.state, { reportsUsage, usage })
  const url = await stub.start()
  const ctx = await browser.createBrowserContext()
  const page = await ctx.newPage()
  await listen(page)
  await measure(page)
  await page.emulate({ viewport, userAgent: await browser.userAgent() })
  const features = [{ name: 'prefers-color-scheme', value: theme }]
  if (forced) features.push({ name: 'forced-colors', value: 'active' })
  if (contrast) features.push({ name: 'prefers-contrast', value: 'more' })
  await page.emulateMediaFeatures(features)
  await page.emulateTimezone('Asia/Singapore')
  await page.goto(url, { waitUntil: 'networkidle0' })
  await page.waitForSelector('#composer-text')
  if (raised) await page.evaluate(() => (document.documentElement.style.fontSize = '150%'))
  await sleep(400)
  return { page, stub, close: async () => { await ctx.close(); await stub.stop() } }
}

// The top's glasses, over the conversation and then over Settings: what each
// holds, the line round it, the text's colour and its shadow; and whether
// they are the agent, the controls and the way back, each inside a line of
// that colour.
async function glassEdges(page) {
  const edges = () => page.$$eval('[data-testid=top] [data-slot=glass]', (glasses) => glasses.map((glass) => {
    const drawn = getComputedStyle(glass)
    return { holds: glass.querySelector('button').id, edge: `${drawn.outlineWidth} ${drawn.outlineStyle} ${drawn.outlineColor}`, text: getComputedStyle(document.body).color, shadow: drawn.boxShadow }
  }))
  const glasses = await edges()
  await page.click('#open-settings')
  await page.waitForSelector('#back-to-conversation')
  glasses.push(...(await edges()))
  return { glasses, lined: glasses.map((glass) => glass.holds).join() === 'open-agent,update-now,back-to-conversation' && glasses.every((glass) => glass.edge === `1px solid ${glass.text}`) }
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
      // as it does round any button, the model's pill among them, and so a
      // tap under the row is taken under the context's ring, where no
      // control stands within that reach. A tap in the card's padding beside
      // the text is given to the box itself, which places the caret beside
      // it, at the start of the line, as a tap in the text does.
      const spots = [
        ['the empty part of the row, between the context and Send', (context.right + send.left) / 2, row.top + row.height / 2, 'end'],
        ['the context\'s ring and its words, in the row', context.left + 8, context.top + context.height / 2, 'end'],
        ['the card\'s padding, left of the text', card.left + 2, text.top + text.height / 2, 'start'],
        ['the card\'s padding, under the row, under the context\'s ring', context.left + context.width / 2, card.bottom - 2, 'end'],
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
      // The glasses of the top, over the conversation and over Settings,
      // whose edge is otherwise a shadow, which these colours do not draw.
      await blur(page)
      const { glasses, lined } = await glassEdges(page)
      record('with forced colours, the agent, the controls and the way back each stand inside an edge, a line in the text\'s colour',
        lined && glasses.every((glass) => glass.shadow === 'none'), JSON.stringify(glasses))
    } finally {
      await close()
    }
  }

  // The same edge where more contrast is asked for, in each theme, since the
  // glass has the colour of the page's ground there.
  for (const theme of ['light', 'dark']) {
    const { page, close } = await open(PHONE, theme, { contrast: true })
    try {
      const asked = await page.evaluate(() => matchMedia('(prefers-contrast: more)').matches)
      if (process.env.E2E_SHOTS) await page.screenshot({ path: path.join(process.env.E2E_SHOTS, `edges-more-contrast-${theme}.png`) })
      const { glasses, lined } = await glassEdges(page)
      record(`${theme}: with more contrast asked for, the agent, the controls and the way back each stand inside an edge, a line in the text's colour`, asked && lined, JSON.stringify(glasses))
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
        const past = window.e2e.pastTheSide(document.querySelectorAll('[data-testid=top] *, [data-testid=foot] *'))
        // The agent's name and the memory's line, inside their glass.
        const words = document.querySelector('[data-testid=who-text]').getBoundingClientRect()
        const glass = document.querySelector('[data-testid=who-text]').closest('[data-slot=glass]').getBoundingClientRect()
        const inside = words.top >= glass.top - 0.5 && words.bottom <= glass.bottom + 0.5 && words.right <= glass.right
        return { width, sendRight: send.right, sendLeft: send.left, cardRight: card.right, model: model ? { shown: model.textContent.trim(), cut: model.scrollWidth > model.clientWidth } : null, past, inside, glass: [glass.top, glass.bottom], pageWidth: document.documentElement.scrollWidth }
      })
      record(`320 points, text raised by half, ${what}: Send in the card, the name and the memory's line inside their glass, and nothing past the window`,
        found.inside && found.sendRight <= found.cardRight + 0.5 && found.sendRight <= found.width && found.past.length === 0 && found.pageWidth <= found.width,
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
  // 6. The card's padding under the row, at the phone sizes where the row
  // is one line, under the context's ring, where no control stands within
  // the browser's reach: a tap there is the box's, and puts the caret at
  // the end of its text. Within that reach of the model's pill or Send, a
  // tap is theirs, as round any button.
  for (const width of [402, 430, 440]) {
    const { page, close } = await open({ ...PHONE, width }, 'light')
    try {
      await typeInto(page, 'Three words here')
      await page.$eval('#composer-text', (box) => box.setSelectionRange(5, 5))
      await blur(page)
      const card = await rect(page, '[data-testid=composer-card]')
      const context = await rect(page, '[data-testid=context-ring]')
      const [x, y] = [context.left + context.width / 2, card.bottom - 2]
      await page.touchscreen.tap(x, y)
      await sleep(400)
      const seen = await page.evaluate(() => {
        const box = document.getElementById('composer-text')
        return { menu: Boolean(document.querySelector('[role=menu]')), focus: document.activeElement?.id || document.activeElement?.localName, caret: [box.selectionStart, box.selectionEnd], end: box.value.length }
      })
      record(`at ${width} points, a tap on the card's padding under the row, under the context's ring, puts the caret in the box at the end of its text`,
        !seen.menu && seen.focus === 'composer-text' && seen.caret[0] === seen.end && seen.caret[1] === seen.end,
        `tap at ${x.toFixed(0)},${y.toFixed(0)}: menu ${seen.menu ? 'open' : 'shut'}, focus on ${seen.focus}, caret at ${seen.caret.join('-')} of ${seen.end}`)
    } finally {
      await close()
    }
  }

  // 7. The box as A draws it, in each theme, with the week's usage, before
  // it is reported and with a provider that does not report it: the card's
  // edge, corner and elevation, the room under its row, Send's face, and
  // the row of the model and the rings, each ring's words 4 from it, the
  // rings 8 apart, the model's pill holding its own room before them; the
  // week's ring filled to its share, or its track alone with "Week" beside
  // it and no number, or no ring of it and nothing in its place.
  for (const theme of ['light', 'dark']) {
    for (const [state, usage, reportsUsage] of [['with the week\'s usage', WEEK, true], ['before the usage is reported', null, true], ['with a provider that reports no usage', null, false]]) {
      const { page, close } = await open(PHONE, theme, { usage, reportsUsage })
      try {
        await blur(page)
        await sleep(300)
        const held = await page.evaluate(boxLook, { rings: reportsUsage ? ['context-ring', 'usage-ring'] : ['context-ring'], week: usage && 37 })
        await typeInto(page, 'Ready to send')
        await blur(page)
        await sleep(300)
        const ready = await page.evaluate(sendFace)
        const problems = [...held, ...ready]
        record(`${theme}, ${state}: the card's edge, corner and elevation, the room under its row, its words at a field's size, Send's face held and ready, and the row of the model and the ${reportsUsage ? 'two rings' : 'context\'s ring alone'} as A draws them`,
          problems.length === 0, problems.join(' | '))
        if (reportsUsage) {
          // The week's ring, as Chrome gives it to a screen reader: one
          // meter, named in full, at its value, and the drawn "Week" and
          // "37%" not heard again beside it; or no meter, its name in full
          // and that there is no reading.
          const meant = usage ? 'meter "Weekly usage" 37' : 'text "Weekly usage", text "No reading yet"'
          const heard = []
          const walk = (node) => {
            if (node.role === 'meter') heard.push(`meter "${node.name}" ${node.value}`)
            else if (node.role === 'StaticText') heard.push(`text "${node.name}"`)
            for (const child of node.children ?? []) walk(child)
          }
          walk(await page.accessibility.snapshot({ root: await page.$('[data-testid=usage-ring]'), interestingOnly: false }))
          record(`${theme}, ${state}: the week's ring is heard as ${meant}, while "Week" is drawn`, heard.join(', ') === meant, heard.join(', '))
        }
      } finally {
        await close()
      }
    }
  }

  // 8. The model's menu: it opens above the card, its left edge on the
  // card's, so the words in the box stay in view; and a press outside it,
  // from one frame after it opens, closes it.
  for (const [viewport, how] of [[PHONE, 'tap'], [DESKTOP, 'click']]) {
    const { page, close } = await open(viewport, 'light')
    try {
      await typeInto(page, 'Words that stay in view')
      await blur(page)
      const press = (x, y) => (how === 'tap' ? page.touchscreen.tap(x, y) : page.mouse.click(x, y))
      const trigger = await rect(page, '[data-testid=model-menu-trigger]')
      await press(trigger.left + trigger.width / 2, trigger.top + trigger.height / 2)
      await page.waitForSelector('[role=menu]')
      await sleep(300)
      const menu = await rect(page, '[role=menu]')
      const card = await rect(page, '[data-testid=composer-card]')
      record(`${how}: the model's menu opens 8 above the card, its left edge on the card's, inside the window`,
        Math.abs(card.top - menu.bottom - 8) <= 1 && Math.abs(menu.left - card.left) <= 1 && menu.top >= 0,
        `menu ${JSON.stringify(menu)}, card ${JSON.stringify(card)}`)
      await page.keyboard.press('Escape')
      await page.waitForFunction(() => !document.querySelector('[role=menu]'), { timeout: 3000 })
      await press(trigger.left + trigger.width / 2, trigger.top + trigger.height / 2)
      await page.waitForSelector('[role=menu]')
      await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
      const held = await page.evaluate(() => ({ menu: document.querySelector('[role=menu]')?.dataset.state ?? null, trigger: document.querySelector('[data-testid=model-menu-trigger]')?.dataset.state ?? null }))
      const outside = await rect(page, '[data-testid=who-text]')
      await press(outside.left + outside.width / 2, outside.top + outside.height / 2)
      await sleep(400)
      const shut = await page.evaluate(() => ({ menu: Boolean(document.querySelector('[role=menu]')), expanded: document.querySelector('[data-testid=model-menu-trigger]')?.getAttribute('aria-expanded') }))
      record(`${how}: a press outside the model's menu, open one frame before, closes it`, held.menu === 'open' && held.trigger === 'open' && !shut.menu && shut.expanded === 'false', `before the press ${JSON.stringify(held)}, after it ${JSON.stringify(shut)}`)
    } finally {
      await close()
    }
  }

  // 9. A model chosen in the menu that could not be saved: the App's
  // sentence, red with its icon, on a line of its own in the row, as an
  // alert; the pill names the model the server holds; and the next choice,
  // saved, takes the sentence away.
  {
    const { page, close } = await open(PHONE, 'light')
    try {
      await page.setRequestInterception(true)
      let failing = true
      const drop = (request) => (failing && request.method() === 'PUT' && new URL(request.url()).pathname === '/api/models' ? request.abort() : request.continue())
      page.on('request', drop)
      const choose = async (label) => {
        await page.tap('[data-testid=model-menu-trigger]')
        await page.waitForSelector('[role=menuitemradio]')
        await sleep(200)
        const items = await page.$$('[role=menuitemradio]')
        for (const item of items) if ((await item.evaluate((element) => element.textContent.trim())) === label) await item.tap()
        await sleep(600)
      }
      refuse('net::ERR_FAILED', '/api/models')
      await choose('Haiku')
      const failed = await page.evaluate(() => {
        const sentence = document.querySelector('[data-testid=conversation-facts] [data-testid=model-sentence]')
        const red = window.e2e.colour('destructive')
        return {
          says: sentence?.textContent.trim() ?? null,
          role: sentence?.getAttribute('role') ?? null,
          red: sentence ? getComputedStyle(sentence).color === red && getComputedStyle(sentence.querySelector('svg')).color === red : false,
          own: sentence ? sentence.getBoundingClientRect().top >= document.querySelector('[data-testid=context-ring]').getBoundingClientRect().bottom - 1 : false,
          model: document.querySelector('[data-testid=model-menu-trigger] bdi')?.textContent,
        }
      })
      if (process.env.E2E_SHOTS) await page.screenshot({ path: path.join(process.env.E2E_SHOTS, 'edges-model-not-saved.png') })
      failing = false
      await choose('Haiku')
      const after = await page.evaluate(() => ({ sentence: Boolean(document.querySelector('[data-testid=model-sentence]')), model: document.querySelector('[data-testid=model-menu-trigger] bdi')?.textContent }))
      record('a model chosen and not saved: its sentence red with its icon on a line of its own, an alert, the pill naming the model held; the next choice saved takes it away',
        failed.says === 'Could not change the model.' && failed.role === 'alert' && failed.red && failed.own && failed.model === 'Opus' && !after.sentence && after.model === 'Haiku',
        `failed ${JSON.stringify(failed)}, after ${JSON.stringify(after)}`)
      page.off('request', drop)
      await page.setRequestInterception(false)
    } finally {
      await close()
    }
  }
  record(QUIET, quiet().length === 0, quiet().join(' | '))
} catch (error) {
  record('the drive ran to its end', false, String(error?.stack ?? error))
} finally {
  await browser.close()
  await rm(profile, { recursive: true, force: true })
}

// Runs in the page: what is not drawn as A draws the box at rest, its
// text empty: the card's edge, corner and elevation; the room under its
// row; Send's face held; and the row of the model and the rings, those
// `meant.rings` names, the week's filled to `meant.week` percent, or empty.
function boxLook(meant) {
  const { colour, themed: read } = window.e2e
  const spacing = (steps) => steps * parseFloat(read('width', '--spacing'))
  const problems = []
  const want = (label, found, meant) => {
    if (found !== meant) problems.push(`${label}: ${found}, where A gives ${meant}`)
  }
  const card = getComputedStyle(document.querySelector('[data-testid=composer-card]'))
  want('the card\'s edge', `${card.borderTopStyle} ${card.borderTopWidth} ${card.borderTopColor}`, `solid 1px ${colour('input')}`)
  want('the card\'s fill', card.backgroundColor, colour('card'))
  want('the card\'s corner', card.borderTopLeftRadius, read('border-top-left-radius', '--radius-composer'))
  if (!card.boxShadow.includes(read('box-shadow', '--elevation-sm'))) problems.push(`the card's elevation: ${card.boxShadow}`)
  want('the room under the row', getComputedStyle(document.querySelector('[data-testid=composer-row]')).paddingBottom, `${spacing(1)}px`)
  // The box's words at a text field's size: 16 points at the least, under
  // which a phone zooms into the box.
  const words = getComputedStyle(document.getElementById('composer-text')).fontSize
  want('the box\'s words', parseFloat(words) >= 16 ? words : `${words}, under 16`, read('font-size', '--text-field'))
  const send = getComputedStyle(document.querySelector('[data-testid=composer-send]'), '::before')
  want('Send\'s face, held', `${send.width} ${send.backgroundColor} ${send.borderTopColor}`, `36px ${colour('muted')} rgba(0, 0, 0, 0)`)
  // The row: each ring's words 4 from it, the rings 8 apart, and the
  // model's pill holding its own room before the first.
  const facts = document.querySelector('[data-testid=conversation-facts]')
  const trigger = facts.querySelector('[data-testid=model-menu-trigger]').getBoundingClientRect()
  const rings = [...facts.querySelectorAll('[data-testid$=-ring]')]
  want('the rings', rings.map((ring) => ring.dataset.testid).join(), meant.rings.join())
  want('what follows the last ring', facts.lastElementChild === rings.at(-1), true)
  for (const ring of rings) {
    const svg = ring.querySelector('svg').getBoundingClientRect()
    const words = ring.querySelector('[data-testid=meter-ring-label]').getBoundingClientRect()
    want(`${ring.dataset.testid}'s words from it`, Math.round((words.left - svg.right) * 10) / 10, spacing(1))
  }
  want('the context\'s ring after the model\'s pill', Math.round((rings[0].getBoundingClientRect().left - trigger.right) * 10) / 10, 0)
  const usage = facts.querySelector('[data-testid=usage-ring]')
  if (usage) {
    want('the week\'s ring after the context\'s', Math.round((usage.getBoundingClientRect().left - rings[0].getBoundingClientRect().right) * 10) / 10, spacing(2))
    const drawn = [...usage.querySelectorAll('[data-testid^=meter-ring-]')].filter((part) => !window.e2e.unseen(part)).map((part) => part.textContent.trim()).join(' ')
    want('the week\'s words drawn', drawn, meant.week === null ? 'Week' : `Week ${meant.week}%`)
    const [track, arc] = [...usage.querySelectorAll('circle')].map((circle) => getComputedStyle(circle))
    want('the week\'s track', track.stroke, colour('meter-track'))
    want('the week\'s arc', arc ? `${parseFloat(arc.strokeDasharray)} ${arc.stroke}` : null, meant.week === null ? null : `${meant.week} ${colour('meter')}`)
    want('the rings on the model\'s line', Math.abs(usage.getBoundingClientRect().top - rings[0].getBoundingClientRect().top) < 1, true)
  }
  return problems
}

// Runs in the page: what is not drawn as A draws Send ready, its face of
// her green.
function sendFace() {
  const green = window.e2e.colour('primary')
  const face = getComputedStyle(document.querySelector('[data-testid=composer-send]'), '::before')
  return face.backgroundColor === green && face.width === '36px' ? [] : [`Send's face, ready: ${face.width} ${face.backgroundColor}, where A gives 36px ${green}`]
}

const failed = results.filter((result) => !result.ok)
console.log(`${results.length - failed.length} passed, ${failed.length} failed`)
process.exit(failed.length ? 1 : 0)
