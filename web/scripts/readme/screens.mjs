// The App's own screens for the readme's pictures: the built App, over the drives'
// scripted server with the readme's sample life in it, in headless Chrome, brought
// to a view as a user brings it there, and photographed. Nothing on a screen is
// drawn here: its pixels are the App's.
//
// Two runs over one build give pictures that no eye can tell apart, though Chrome
// may draw a few of their pixels a shade lighter or darker: every clock stands at
// the life's one moment, less motion is asked for, and a view is photographed once
// its fonts and pictures are there and nothing on it moves.

import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { TAKES, pressSend } from '../../e2e/drive.mjs'
import { heldDate, holdClock } from '../../e2e/look-clock.mjs'
import { createStub } from '../../e2e/stub.mjs'
import { FILES, NOW, PORTRAIT, STOPPED, ZONE, lifeOf } from './life.mjs'

const APP = fileURLToPath(new URL('../../../src/theophilus/app_files', import.meta.url))
const FIXTURES = JSON.parse(await readFile(new URL('../../e2e/fixtures.json', import.meta.url), 'utf8'))
const CONVERSATION = 'main[data-testid=conversation-view]'
const DASHBOARD = 'main[data-testid=dashboard-view]'
const tileOf = (id) => `${DASHBOARD} [data-panel="${id}"]`

// Past the App's own transitions, in milliseconds.
const SETTLED = 400

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

// A press, and the pointer away again. What has only just come takes none in its
// first moments.
async function press(page, what) {
  await page.waitForSelector(what, { visible: true })
  await sleep(TAKES)
  await page.click(what)
  await page.mouse.move(0, 0)
}

async function dashboard({ page }) {
  await press(page, '#open-dashboard')
  await page.waitForSelector(tileOf('files'))
}

async function editing(context) {
  await dashboard(context)
  await press(context.page, '[data-testid=dashboard-edit]')
  await context.page.waitForSelector('[data-testid=tile-pick]')
}

const middleOf = async (page, what) => {
  const { x, y, width, height } = await (await page.waitForSelector(what)).boundingBox()
  return [x + width / 2, y + height / 2]
}

// A view scrolled until what is named has passed `under` points beneath the foot of
// the App's top.
const scrolledTo = (page, view, what, under) =>
  page.evaluate((view, what, under) => {
    const scroller = document.querySelector(view)
    const foot = document.querySelector('[data-testid=top]').getBoundingClientRect().bottom
    scroller.scrollBy(0, document.querySelector(what).getBoundingClientRect().top - foot + under)
  }, view, what, under)

// Each view by its name: the moment of the life that it begins from, `booked`
// where none is named, and how it is reached from the conversation.
const VIEWS = {
  conversation: { reach: async () => {} },
  // The conversation from its very start, the evening before, to the first reply of
  // the morning: over its start there is nothing that could pass beneath the App's
  // top and show there.
  recalling: { moment: 'asked', reach: ({ page }) => page.evaluate((view) => document.querySelector(view).scrollTo(0, 0), CONVERSATION) },
  // The same moment at the conversation's end, where a user finds it: the first reply
  // of the morning, whole.
  recalled: { moment: 'asked', reach: async () => {} },
  dashboard: { reach: dashboard },
  // The planner's tile in the hand, over the first place, which it would take. It is
  // held as far from there as shows that place, and hides the whole head of the tile
  // beneath, so that no word there is cut or too deep in its shadow to be read.
  moving: {
    reach: async (context) => {
      await editing(context)
      const { mouse } = context.page
      await sleep(TAKES)
      await mouse.move(...await middleOf(context.page, `${tileOf('hudson.planner')} [data-testid=tile-pick]`))
      await mouse.down()
      const [x, y] = await middleOf(context.page, tileOf('queue'))
      await mouse.move(x - 10, y + 46, { steps: 20 })
    },
  },
  // The planner's tile picked, with the sizes it can have, and made tall; and the
  // words of the tile over it gone from beneath the App's top.
  sizing: {
    reach: async (context) => {
      await editing(context)
      await press(context.page, `${tileOf('hudson.planner')} [data-testid=tile-pick]`)
      await press(context.page, '[data-testid=arrange-tall]')
      await sleep(SETTLED)
      await scrolledTo(context.page, DASHBOARD, tileOf('hudson.planner'), 9)
    },
  },
  // The first question, quoted in the message box, and what the agent suggests
  // taken for its answer.
  answering: {
    reach: async (context) => {
      await dashboard(context)
      await press(context.page, `${tileOf('queue')} [data-slot=block-question] button`)
      await press(context.page, '[data-testid=quoted-suggestion]')
    },
  },
  // A reply that is being stopped, and the next message written meanwhile.
  stopping: {
    moment: 'answered',
    reach: async ({ page, stub, photographed }) => {
      stub.script(async (turn) => {
        turn.record()
        turn.piece(STOPPED.says)
        await turn.stopped
        await photographed
      })
      await page.type('#composer-text', STOPPED.asks)
      await pressSend(page)
      await press(page, '[data-testid=composer-send][data-state=stop]')
      await page.type('#composer-text', STOPPED.adds)
    },
  },
}

// The App's screens, over one browser; close() removes the files that the life
// has.
export async function openScreens(browser) {
  const folder = await mkdtemp(path.join(tmpdir(), 'theophilus-readme-'))
  const outputs = []
  for (const { path: name, drawing, words, changed } of FILES) {
    const at = path.join(folder, name)
    await writeFile(at, drawing ? await pictureOf(browser, drawing) : words)
    outputs.push({ path: name, at, changed: Date.parse(changed) })
  }

  // A view in a window of `width` by `height` points, in a theme, as a PNG at
  // `scale` pixels to the point.
  async function photograph({ view, width, height, isPhone }, theme, scale) {
    const { moment = 'booked', reach } = VIEWS[view]
    const release = holdClock(NOW)
    const stub = createStub({ root: APP, fixtures: { ...FIXTURES, files: { '/api/agent-photo': { type: 'image/png', path: PORTRAIT } } } })
    Object.assign(stub.state, lifeOf(outputs, moment))
    const photographed = Promise.withResolvers()
    const context = await browser.createBrowserContext()
    try {
      const page = await context.newPage()
      const heard = []
      page.on('console', (message) => heard.push(message.text()))
      page.on('pageerror', (error) => heard.push(error.message))
      await page.emulate({ viewport: { width, height, deviceScaleFactor: scale, isMobile: isPhone, hasTouch: isPhone }, userAgent: await browser.userAgent() })
      await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }, { name: 'prefers-reduced-motion', value: 'reduce' }])
      await page.emulateTimezone(ZONE)
      await page.evaluateOnNewDocument(`globalThis.Date = (${heldDate})(Date, ${NOW}, true)`)
      await page.goto(await stub.start(), { waitUntil: 'load' })
      await page.waitForSelector('#composer-text')
      await stands(page)
      await reach({ page, stub, photographed: photographed.promise })
      await stands(page)
      if (heard.length) throw new Error(`${view}, ${theme}: the page said ${heard.join('; ')}`)
      return Buffer.from(await page.screenshot({ type: 'png' }))
    } finally {
      photographed.resolve()
      await context.close()
      await stub.stop()
      release()
    }
  }

  return { photograph, close: () => rm(folder, { recursive: true, force: true }) }
}

// Once the page asks for nothing more: its fonts and pictures there, each animation
// at its end, or at its start where it has none, and the caret as it is between two
// of its blinks.
async function stands(page) {
  await page.waitForNetworkIdle({ idleTime: 300, concurrency: 2 })
  await sleep(SETTLED)
  await page.evaluate(async () => {
    await document.fonts.ready
    await Promise.all([...document.images].map((image) => image.decode()))
    for (const animation of document.getAnimations()) {
      if (animation.effect.getComputedTiming().endTime !== Infinity) {
        animation.finish()
        continue
      }
      animation.pause()
      animation.currentTime = 0
    }
    document.activeElement.style.caretColor = 'transparent'
  })
}

// A drawing as a PNG, a pixel to its unit.
async function pictureOf(browser, drawing) {
  const markup = await readFile(drawing, 'utf8')
  const [, width, height] = /width="(\d+)" height="(\d+)"/.exec(markup).map(Number)
  const page = await browser.newPage()
  await page.setViewport({ width, height })
  await page.setContent(`<style>body{margin:0}svg{display:block}</style>${markup}`)
  const picture = await page.screenshot({ type: 'png' })
  await page.close()
  return picture
}
