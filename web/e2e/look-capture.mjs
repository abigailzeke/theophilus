// The look tool's capture: a built App, served by the stub, driven in
// headless Chrome through every state of look-states.mjs, or those `only`
// matches. Into the output folder go, first, look.json, which names the
// Chrome that draws the states, the --only pattern and the states the
// capture sets out to record, in order; then the build's rules
// (rules.json.br); then, for each state, its record (state.json.br) and a
// picture of the screen at twice its size (state.png); and last, look.json
// again, marked finished. A capture that stops is never marked, and one
// whose `only` matches no state is refused before Chrome starts. A record
// is JSON, compressed with Brotli.
//
// What makes two captures of one build alike: both clocks held at
// HELD_AT; the drives' fixtures; less motion asked for, and every
// animation still running finished, or paused at its start if it never
// ends; the fonts and images loaded; no request begun for a moment before
// recording; and the stub's origin and the hashes of the built files' names
// cut from every address recorded.

import { mkdir, readdir, readFile, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import zlib from 'node:zlib'
import { launchChrome } from './chrome.mjs'
import { holdClock, holdPageClock } from './look-clock.mjs'
import { Refusal } from './look-refusal.mjs'
import { addressCutter, cutRecordAddresses, cutRuleAddresses, ruleList, snapshot, unhashedNames } from './look-record.mjs'
import { HELD_AT, STATES } from './look-states.mjs'
import { createStub } from './stub.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const fixtures = JSON.parse(await readFile(path.join(HERE, 'fixtures.json'), 'utf8'))

// `only`, a RegExp or nothing, keeps the states whose names it matches.
export async function capture({ app, out, only }) {
  const states = STATES.filter((state) => !only || only.test(state.name))
  if (!states.length) throw new Refusal(`--only ${only.source} matches no state, so there is nothing to capture`)
  await emptyFolder(out)
  const unhashed = unhashedNames(await readdir(path.join(app, 'assets')))
  const releaseClock = holdClock(HELD_AT)
  let chrome = null
  try {
    chrome = await launchChrome('theophilus-look')
    const look = { chrome: await chrome.browser.version(), only: only?.source ?? null, states: states.map((state) => state.name) }
    await writeLook(out, look)
    await writeRecord(path.join(out, 'rules.json.br'), await rulesOf(chrome.browser, app, unhashed))
    for (const state of states) {
      await captureState(chrome.browser, app, unhashed, out, state)
      console.log(`captured ${state.name}`)
    }
    await writeLook(out, { ...look, finished: true })
  } finally {
    releaseClock()
    await chrome?.close()
  }
}

async function captureState(browser, app, unhashed, out, state) {
  const stub = createStub({ root: app, fixtures })
  const recorded = Promise.withResolvers()
  let context = null
  try {
    await stub.start()
    context = await browser.createBrowserContext()
    const page = await context.newPage()
    await prepare(page, state)
    const steps = { page, stub, app, recorded: recorded.promise, quiet: () => quiet(page) }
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
    await undoEach([() => context?.close(), recorded.resolve, () => stub.stop()])
  }
}

async function rulesOf(browser, app, unhashed) {
  const stub = createStub({ root: app, fixtures })
  let context = null
  try {
    await stub.start()
    context = await browser.createBrowserContext()
    const page = await context.newPage()
    await page.goto(stub.url, { waitUntil: 'load' })
    return cutRuleAddresses(await page.evaluate(ruleList), addressCutter(stub.url, unhashed))
  } finally {
    await undoEach([() => context?.close(), () => stub.stop()])
  }
}

async function prepare(page, state) {
  await page.emulate({ viewport: state.viewport, userAgent: await page.browser().userAgent() })
  await page.emulateMediaFeatures([
    { name: 'prefers-color-scheme', value: state.theme },
    { name: 'prefers-reduced-motion', value: 'reduce' },
  ])
  await page.emulateTimezone('Europe/London')
  await holdPageClock(page, HELD_AT)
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

// No request begun for a moment, but for the streams a state holds open.
function quiet(page) {
  return page.waitForNetworkIdle({ idleTime: 250, concurrency: 2 })
}

// Runs every step, in order, whatever an earlier one throws, and then
// throws the first error any threw.
async function undoEach(steps) {
  const errors = []
  for (const step of steps) {
    try {
      await step()
    } catch (error) {
      errors.push(error)
    }
  }
  if (errors.length) throw errors[0]
}

async function emptyFolder(folder) {
  await mkdir(folder, { recursive: true })
  if ((await readdir(folder)).length) throw new Error(`${folder} is not empty: capture into a new folder`)
}

function writeLook(out, look) {
  return writeFile(path.join(out, 'look.json'), `${JSON.stringify(look)}\n`)
}

function writeRecord(file, record) {
  const packed = zlib.brotliCompressSync(JSON.stringify(record), { params: { [zlib.constants.BROTLI_PARAM_QUALITY]: 9 } })
  return writeFile(file, packed)
}
