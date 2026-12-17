// The look tool's capture: a built App, served by the stub, driven in
// headless Chrome through every state of look-states.mjs. Into the output
// folder go, for each state, its record (state.json.br) and a picture of
// the screen at twice its size (state.png); once, the build's rules
// (rules.json.br); and the version of Chrome that drew them (look.json).
// A record is JSON, compressed with Brotli.
//
// What makes two captures of one build alike: both clocks held at HELD;
// the drives' fixtures; less motion asked for, and every animation still
// running finished, or paused at its start if it never ends; the fonts
// and images loaded; no request begun for a moment before recording; and
// the stub's origin and the hashes of the built files' names cut from
// every address recorded.

import { mkdir, readdir, readFile, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import zlib from 'node:zlib'
import { launchChrome } from './chrome.mjs'
import { addressCutter, cutRecordAddresses, cutRuleAddresses, ruleList, snapshot, unhashedNames } from './look-record.mjs'
import { HELD, STATES, quiet } from './look-states.mjs'
import { createStub } from './stub.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const fixtures = JSON.parse(await readFile(path.join(HERE, 'fixtures.json'), 'utf8'))

// `only` keeps the states whose names it matches.
export async function capture({ app, out, only = /./ }) {
  await emptyFolder(out)
  const unhashed = unhashedNames(await readdir(path.join(app, 'assets')))
  holdClock(HELD)
  const chrome = await launchChrome('theophilus-look')
  try {
    await writeFile(path.join(out, 'look.json'), `${JSON.stringify({ chrome: await chrome.browser.version() })}\n`)
    await writeRecord(path.join(out, 'rules.json.br'), await rulesOf(chrome.browser, app, unhashed))
    for (const state of STATES.filter((each) => only.test(each.name))) {
      await captureState(chrome.browser, app, unhashed, out, state)
      console.log(`captured ${state.name}`)
    }
  } finally {
    await chrome.close()
  }
}

async function captureState(browser, app, unhashed, out, state) {
  const stub = createStub({ root: app, fixtures })
  await stub.start()
  const context = await browser.createBrowserContext()
  let release
  const held = new Promise((resolve) => (release = resolve))
  try {
    const page = await context.newPage()
    await prepare(page, state)
    const steps = { page, stub, app, held }
    await state.before?.(steps)
    await page.goto(stub.url, { waitUntil: 'load' })
    await state.reach(steps)
    await settle(page)
    const record = cutRecordAddresses(await page.evaluate(snapshot), addressCutter(stub.url, unhashed))
    await writeRecord(path.join(out, `${state.name}.json.br`), record)
    await page.screenshot({ path: path.join(out, `${state.name}.png`) })
  } catch (error) {
    throw new Error(`could not capture ${state.name}`, { cause: error })
  } finally {
    await context.close()
    release()
    await stub.stop()
  }
}

async function rulesOf(browser, app, unhashed) {
  const stub = createStub({ root: app, fixtures })
  await stub.start()
  const context = await browser.createBrowserContext()
  try {
    const page = await context.newPage()
    await page.goto(stub.url, { waitUntil: 'load' })
    return cutRuleAddresses(await page.evaluate(ruleList), addressCutter(stub.url, unhashed))
  } finally {
    await context.close()
    await stub.stop()
  }
}

async function prepare(page, state) {
  await page.emulate({ viewport: state.viewport, userAgent: await page.browser().userAgent() })
  await page.emulateMediaFeatures([
    { name: 'prefers-color-scheme', value: state.theme },
    { name: 'prefers-reduced-motion', value: 'reduce' },
  ])
  await page.emulateTimezone('Europe/London')
  await page.evaluateOnNewDocument(holdPageClock, HELD)
}

async function settle(page) {
  await quiet(page)
  await page.evaluate(async () => {
    await document.fonts.ready
    await Promise.all([...document.images].map((image) => image.decode().catch(() => undefined)))
    for (const animation of document.getAnimations()) {
      if (animation.effect.getComputedTiming().endTime === Infinity) {
        animation.pause()
        animation.currentTime = 0
      } else {
        animation.finish()
      }
    }
    await new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve)))
  })
}

// The stub's clock stands still at `held`, so the times it gives, and the
// seconds a request has left, are the same in every capture.
function holdClock(held) {
  const Real = Date
  globalThis.Date = class extends Real {
    constructor(...given) {
      if (given.length === 0) super(held)
      else super(...given)
    }

    static now() {
      return held
    }
  }
}

// The page's clock, run in the page before its first script: every date
// it makes is `held`, and performance.now() stands still, so a request's
// time left does not run down. Date.now() runs on from `held`, since Vue
// orders a bubbling event after the handlers it reaches by it.
function holdPageClock(held) {
  const Real = Date
  const opened = Real.now()
  globalThis.Date = class extends Real {
    constructor(...given) {
      if (given.length === 0) super(held)
      else super(...given)
    }

    static now() {
      return held + (Real.now() - opened)
    }
  }
  performance.now = () => 1000
}

async function emptyFolder(folder) {
  await mkdir(folder, { recursive: true })
  if ((await readdir(folder)).length) throw new Error(`${folder} is not empty: capture into a new folder`)
}

function writeRecord(file, record) {
  const packed = zlib.brotliCompressSync(JSON.stringify(record), { params: { [zlib.constants.BROTLI_PARAM_QUALITY]: 9 } })
  return writeFile(file, packed)
}
