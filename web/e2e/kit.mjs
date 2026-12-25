// The end-to-end test of the kit page: every page in kit/pages, as
// `npm run kit:build` builds them into kit/dist, served by the stub as
// index.html from that folder, so that the page carries the App's content
// security policy, and driven in headless Chrome in five modes: a phone,
// 390 by 844 points at a scale of 2, and a laptop, 1280 by 800, each in
// the system's light and dark, and a phone with the App's own Dark chosen
// on a light system. The pages are driven one after another, and the one
// that is driven is the only one laid out.
//
//   node e2e/kit.mjs [page ...]
//
// drives the pages that are named, or all of them.
//
// The frame holds, for every page in every mode, each check named by the
// page and the mode: that it comes with the App's policy and on the
// theme's ground; that every state of it is pictured, at rest; that every
// control in it is 44 by 44 points at least; that its words and
// placeholders keep 4.5 to 1 against what is behind them; that nothing of
// it runs past the window's side; that its own steps, from the module of
// its name in e2e/kit/, which drive its parts and hold their looks, ran to
// their end; and that nothing was written to the console or broke the
// policy while it was driven. A page with no module fails, and a module
// that throws fails its own page and mode alone. An error anywhere else ends
// the run, as one check failed, which says where it was. A module may export
// fixtures, laid over the drives' own for the stub, the policy excepted,
// and among them files, which the stub serves at their paths.
// Last, the frame holds that no line was heard outside a page and every
// refusal declared was logged.
//
// The pictures, named by the state, the mode's size and its theme, go to
// E2E_SHOTS, or to e2e/shots.
//
// Chrome is the one on this machine (CHROME_PATH), started headless with a
// profile of its own in a temporary folder; it opens no window.

import { access, readFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { launchChrome } from './chrome.mjs'
import { QUIET, heard, listen, measure, quiet } from './drive.mjs'
import { KIT_PAGES } from './kit-pages.mjs'
import { SHOTS } from './shots.mjs'
import { createStub } from './stub.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const KIT = path.resolve(HERE, '../kit/dist')
const STEPS = path.join(HERE, 'kit')
const fixtures = JSON.parse(await readFile(path.join(HERE, 'fixtures.json'), 'utf8'))

const PHONE = { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
const LAPTOP = { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false, hasTouch: false }
const MODES = [
  { name: 'phone light', shot: 'phone-light', viewport: PHONE, scheme: 'light' },
  { name: 'phone dark', shot: 'phone-dark', viewport: PHONE, scheme: 'dark' },
  { name: 'laptop light', shot: 'laptop-light', viewport: LAPTOP, scheme: 'light' },
  { name: 'laptop dark', shot: 'laptop-dark', viewport: LAPTOP, scheme: 'dark' },
  { name: 'phone, Dark chosen on a light system', shot: 'phone-chosen-dark', viewport: PHONE, scheme: 'light', chosen: 'dark' },
]

// The theme's ground, --color-background, as Chrome computes it.
const GROUND = { light: 'rgb(243, 245, 244)', dark: 'rgb(14, 19, 17)' }

// The pages, each with its own steps, or none, and the fixtures its module
// gives the stub; and those that are driven.
const pages = []
for (const name of KIT_PAGES) pages.push({ name, ...(await moduleOf(name)) })
const named = process.argv.slice(2)
const unknown = named.filter((name) => !KIT_PAGES.includes(name))
if (unknown.length) {
  console.error(`no page of the kit is named ${unknown.join(' or ')}`)
  process.exit(2)
}
const driven = pages.filter(({ name }) => !named.length || named.includes(name))

// The stub's fixtures: the drives' own, with each page's laid over them in
// the order of the pages, the files every page serves together, and always
// the App's own policy.
const served = Object.assign({}, fixtures, ...pages.map((page) => page.fixtures), {
  files: Object.assign({}, fixtures.files, ...pages.map((page) => page.fixtures.files)),
  csp: fixtures.csp,
})

const chrome = await launchChrome('theophilus-kit')

const results = []
function record(name, ok, detail) {
  results.push({ name, ok })
  console.log(`${ok ? 'pass' : 'FAIL'}: ${name}${detail && !ok ? ` (${detail})` : ''}`)
}

// Where the run is, by the page and the mode.
let place = 'the kit'

// The lines of `heard` a check has already told, by their places in it.
const told = new Set()
function tell(from) {
  for (let at = from; at < heard.length; at += 1) told.add(at)
  return heard.slice(from)
}

try {
  for (const { name, steps } of driven) record(`${name}: has steps of its own, in e2e/kit/${name}.mjs`, Boolean(steps))
  for (const mode of MODES) await drive(mode)
  const left = quiet().filter((_line, at) => at >= heard.length || !told.has(at))
  record(QUIET, left.length === 0, left.join(' | '))
} catch (error) {
  record(`${place}: the run goes on to its end`, false, String(error?.stack ?? error))
} finally {
  await chrome.close()
}
const failedCount = results.filter((result) => !result.ok).length
console.log(`${results.length - failedCount} passed, ${failedCount} failed`)
process.exit(failedCount ? 1 : 0)

// A page's module, e2e/kit/<name>.mjs: its steps, the default export, and
// the fixtures it may export for the stub; or none.
async function moduleOf(name) {
  const file = path.join(STEPS, `${name}.mjs`)
  try {
    await access(file)
  } catch {
    return { steps: null, fixtures: {} }
  }
  const module = await import(pathToFileURL(file).href)
  return { steps: module.default ?? null, fixtures: module.fixtures ?? {} }
}

async function drive(mode) {
  place = `the kit, ${mode.name}`
  const theme = mode.chosen ?? mode.scheme
  const stub = createStub({ root: KIT, fixtures: served })
  await stub.start()
  const context = await chrome.browser.createBrowserContext()
  const page = await context.newPage()
  try {
    await page.emulate({ viewport: mode.viewport, userAgent: await chrome.browser.userAgent() })
    await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: mode.scheme }])
    await listen(page, { label: mode.name })
    await measure(page)
    await page.evaluateOnNewDocument(looks)
    const loading = heard.length
    const response = await page.goto(stub.url, { waitUntil: 'networkidle0' })
    await page.waitForFunction((wanted) => wanted.every((name) => document.getElementById(`kit-page-${name}`)), {}, KIT_PAGES)
    if (mode.chosen) {
      await page.evaluate((chosen) => document.documentElement.setAttribute('data-theme', chosen), mode.chosen)
      await page.evaluate(() => window.kit.settle())
    }
    const loaded = tell(loading)
    record(`the kit, ${mode.name}: loads with nothing heard`, loaded.length === 0, loaded.join(' | '))

    for (const { name, steps } of driven) {
      const section = `#kit-page-${name}`
      const from = heard.length
      place = `${name}, ${mode.name}`
      const check = (what, ok, detail) => record(`${place}: ${what}`, ok, detail)
      // The kit's other pages are not there meanwhile: a picture takes as long
      // as the whole document is tall, and together they are 60 screens. The
      // page before gives up the focus and the selection and comes to rest
      // first, so that nothing it began is under way as it goes.
      await page.evaluate(async (section) => {
        document.activeElement.blur()
        getSelection().removeAllRanges()
        await window.kit.settle()
        for (const each of document.querySelectorAll('[id^=kit-page-]')) each.hidden = !each.matches(section)
        await window.kit.settle()
      }, section)

      check('comes with the App\'s content security policy, to the letter', response.headers()['content-security-policy'] === fixtures.csp, response.headers()['content-security-policy'])
      const ground = await page.evaluate(() => getComputedStyle(document.body).backgroundColor)
      check('is drawn on the theme\'s ground', ground === GROUND[theme], ground)

      const states = await page.$$eval(`${section} [data-testid^=kit-]`, (each) => each.map((element) => element.dataset.testid))
      const unpictured = []
      for (const state of states) {
        try {
          await picture(page, `${section} [data-testid=${state}]`, `${state}-${mode.shot}`)
        } catch (error) {
          unpictured.push(`${state}: ${error.message}`)
        }
      }
      check('every state of it is pictured', unpictured.length === 0, unpictured.join(' | '))

      const targets = await page.$eval(section, (root) => window.e2e.controls(root).problems)
      check('every control is 44 by 44 points at least', targets.length === 0, targets.join(' | '))
      const contrast = await page.$eval(section, (root) => [...window.e2e.contrast(window.e2e.texts(root, { anywhere: true })).problems, ...window.kit.placeholders(root)])
      check('its words and placeholders keep 4.5 to 1 against what is behind them', contrast.length === 0, contrast.join(' | '))
      const sides = await page.$eval(section, (root) => [
        ...window.e2e.pastTheSide(root.querySelectorAll('*')),
        ...(document.documentElement.scrollWidth > window.innerWidth ? [`the page is ${document.documentElement.scrollWidth} wide`] : []),
      ])
      check('nothing of it runs past the window\'s side', sides.length === 0, sides.join(' | '))

      if (steps) {
        try {
          await steps(helpers(page, mode, section, check))
          check('its own steps ran to their end', true)
        } catch (error) {
          check('its own steps ran to their end', false, String(error?.stack ?? error))
        }
      }
      const said = tell(from)
      check('nothing was written to the console or broke the policy', said.length === 0, said.join(' | '))
    }
  } finally {
    await page.close().catch(() => undefined)
    await context.close().catch(() => undefined)
    await stub.stop()
  }
}

// What a page's steps are given: the page and its mode, the section its
// parts stand in, a check named by the page and the mode, and the ways the
// frame presses, focuses, waits and keeps pictures.
function helpers(page, mode, section, check) {
  const touch = mode.viewport.hasTouch
  return {
    page,
    mode,
    section,
    check,
    // A state of the page's parts, by its handle, inside the page's section.
    state: (name) => `${section} [data-testid=kit-${name}]`,
    press: (selector) => pressOn(page, selector, touch),
    tabTo: (selector) => tabTo(page, selector),
    settle: () => page.evaluate(() => window.kit.settle()),
    shoot: (selector, state, more) => picture(page, selector, `${state}-${mode.shot}`, more),
    shootAround: (selectors, state) => pictureAround(page, selectors, `${state}-${mode.shot}`),
  }
}

// A press at the middle of what the selector finds: a tap on a phone, a
// click otherwise, after which the mouse leaves, so that a picture shows
// no hover.
async function pressOn(page, selector, touch) {
  const element = await page.waitForSelector(selector)
  await element.scrollIntoView()
  const box = await element.boundingBox()
  const x = box.x + box.width / 2
  const y = box.y + box.height / 2
  if (touch) await page.touchscreen.tap(x, y)
  else {
    await page.mouse.click(x, y)
    await page.mouse.move(0, 0)
  }
  await page.evaluate(() => window.kit.settle())
}

// Focuses what the selector finds by the keyboard: one Tab from the start
// of the state it stands in.
async function tabTo(page, selector) {
  await page.$eval(selector, (control) => {
    const start = control.closest('[data-testid^=kit-]')
    start.tabIndex = -1
    start.focus({ preventScroll: true })
  })
  await page.keyboard.press('Tab')
  const there = await page.evaluate((wanted) => {
    for (const start of document.querySelectorAll('[data-testid^=kit-][tabindex]')) start.removeAttribute('tabindex')
    return document.activeElement?.matches(wanted) ?? false
  }, selector)
  if (!there) throw new Error(`one Tab from the start of its state did not reach ${selector}`)
}

// A picture of what the selector finds, taken as `more` says besides.
async function picture(page, selector, file, more) {
  const element = await page.$(selector)
  await element.screenshot({ path: path.join(SHOTS, `${file}.png`), ...more })
}

// A picture of the window round what the selectors find, a part that sits
// outside its state, as an open menu does, among them.
async function pictureAround(page, selectors, file) {
  const boxes = []
  for (const selector of selectors) boxes.push(await (await page.$(selector)).boundingBox())
  const left = Math.max(0, Math.min(...boxes.map((box) => box.x)))
  const top = Math.max(0, Math.min(...boxes.map((box) => box.y)))
  const right = Math.max(...boxes.map((box) => box.x + box.width))
  const bottom = Math.max(...boxes.map((box) => box.y + box.height))
  await page.screenshot({ path: path.join(SHOTS, `${file}.png`), clip: { x: left, y: top, width: right - left, height: bottom - top } })
}

// Runs in the page before its own scripts: what the kit's checks read of a
// look, as window.kit.
function looks() {
  // A colour as { r, g, b, a }.
  function parse(colour) {
    const found = colour.match(/rgba?\(([^)]+)\)/)
    if (!found) return { r: 0, g: 0, b: 0, a: 0 }
    const parts = found[1].split(/[ ,/]+/).filter(Boolean).map(Number)
    return { r: parts[0], g: parts[1], b: parts[2], a: parts.length > 3 ? parts[3] : 1 }
  }
  const blend = (top, under) => ({ r: top.r * top.a + under.r * (1 - top.a), g: top.g * top.a + under.g * (1 - top.a), b: top.b * top.a + under.b * (1 - top.a), a: 1 })
  function luminance({ r, g, b }) {
    const linear = (v) => {
      v /= 255
      return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4)
    }
    return 0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b)
  }
  function ratio(a, b) {
    const [high, low] = [luminance(a), luminance(b)].sort((x, y) => y - x)
    return (high + 0.05) / (low + 0.05)
  }
  // The colour behind an element: its own and its ancestors' grounds, laid
  // over the page's.
  function ground(element) {
    const layers = []
    for (let at = element; at; at = at.parentElement) {
      const colour = parse(getComputedStyle(at).backgroundColor)
      if (colour.a > 0) layers.push(colour)
      if (colour.a === 1) break
    }
    let colour = parse(getComputedStyle(document.body).backgroundColor)
    for (let index = layers.length - 1; index >= 0; index -= 1) colour = blend(layers[index], colour)
    return colour
  }

  // A colour of the theme's, by its name, as Chrome computes it here.
  function token(name) {
    const probe = document.createElement('i')
    probe.style.color = `var(--color-${name})`
    document.body.append(probe)
    const colour = getComputedStyle(probe).color
    probe.remove()
    return colour
  }

  // The contrast of the placeholder of each empty field inside `root`.
  function placeholders(root) {
    const problems = []
    for (const field of root.querySelectorAll('textarea, input')) {
      if (window.e2e.unseen(field) || field.value || !field.placeholder) continue
      const under = ground(field)
      const found = ratio(blend(parse(getComputedStyle(field, '::placeholder').color), under), under)
      if (found < 4.5) problems.push(`contrast ${found.toFixed(2)}: the placeholder "${field.placeholder}"`)
    }
    return problems
  }

  // How the focused control draws its ring, on itself or, for a round
  // button, on its face: its style, width and colour, and its least
  // contrast against what it is drawn on. A ring inside the box, by a
  // negative offset, lies on the box's own fill; a ring outside it, on
  // the ground round the box; a ring across its edge, on both.
  function focusRing() {
    const at = document.activeElement
    const face = getComputedStyle(at, '::before')
    const onFace = face.content !== 'none' && face.outlineStyle !== 'none'
    const ring = onFace ? face : getComputedStyle(at)
    const offset = parseFloat(ring.outlineOffset)
    const width = parseFloat(ring.outlineWidth)
    const fill = onFace ? blend(parse(face.backgroundColor), ground(at)) : ground(at)
    const round = onFace ? ground(at) : ground(at.parentElement)
    const colour = parse(ring.outlineColor)
    const drawnOn = [...(offset < 0 ? [fill] : []), ...(offset + width > 0 ? [round] : [])]
    return { style: ring.outlineStyle, width, offset, colour: ring.outlineColor, contrast: Math.min(...drawnOn.map((under) => ratio(colour, under))) }
  }

  // Every opacity under 1 on a control: on it, its face, what it holds and
  // what holds it; and its words in a colour that is not whole.
  function faded(control) {
    const found = []
    for (const element of [control, ...control.querySelectorAll('*')]) {
      const opacity = getComputedStyle(element).opacity
      if (Number(opacity) < 1) found.push(`opacity ${opacity} on ${element.tagName.toLowerCase()}`)
    }
    const face = getComputedStyle(control, '::before').opacity
    if (Number(face) < 1) found.push(`opacity ${face} on its face`)
    for (let at = control.parentElement; at; at = at.parentElement) {
      const opacity = getComputedStyle(at).opacity
      if (Number(opacity) < 1) found.push(`opacity ${opacity} on what holds it, ${at.tagName.toLowerCase()}`)
    }
    const words = getComputedStyle(control).color
    if (parse(words).a < 1) found.push(`its words in ${words}`)
    return found
  }

  // Whether a box shadow draws anything: a shadow of some colour with an
  // offset, a blur or a spread. Tailwind's shadow-none is transparent
  // shadows of nothing, and draws nothing.
  function shadowed(shadow) {
    if (shadow === 'none') return false
    return shadow.split(/,(?![^(]*\))/).some((one) => {
      const colour = one.match(/rgba?\([^)]*\)/)?.[0] ?? 'rgb(0, 0, 0)'
      const lengths = one.replace(colour, '').match(/-?[\d.]+px/g) ?? []
      return parse(colour).a > 0 && lengths.some((length) => parseFloat(length) !== 0)
    })
  }

  // An element's own words, without those of what stands in it.
  const ownWords = (element) => [...element.childNodes].filter((node) => node.nodeType === Node.TEXT_NODE).map((node) => node.textContent).join('').trim()

  // Whether the whole of an element is cut away by what holds it, as what
  // finds no room in a room (ui/room) is.
  function cutAway(element) {
    const box = element.getBoundingClientRect()
    for (let at = element.parentElement; at; at = at.parentElement) {
      if (getComputedStyle(at).overflow === 'visible') continue
      const clip = at.getBoundingClientRect()
      if (box.left >= clip.right - 0.5 || box.right <= clip.left + 0.5 || box.top >= clip.bottom - 0.5 || box.bottom <= clip.top + 0.5) return true
    }
    return false
  }

  // How many of the parts of a line that wraps, and is cut after its first,
  // have room on that one, side by side; or 0 where a part of the page has no
  // such line.
  function fitting(root) {
    const line = [...root.querySelectorAll('*')].find((each) => getComputedStyle(each).flexWrap === 'wrap' && getComputedStyle(each).overflow === 'hidden' && getComputedStyle(each).flexDirection === 'row')
    let left = line?.clientWidth ?? 0
    return [...line?.children ?? []].filter((part) => (left -= part.getBoundingClientRect().width) >= -0.5).length
  }

  // Waits for what a press or a key set going to come about, a task later,
  // and for every transition it began to end. A transition cancelled on
  // its way, as one is when a tap lets go of the look it was still being
  // drawn toward, has ended too, and the one that takes it back is waited
  // for in its turn.
  async function settle() {
    await new Promise((resolve) => setTimeout(resolve, 20))
    const running = () => document.getAnimations().filter((animation) => animation.playState !== 'finished' && animation.effect?.getTiming().iterations !== Infinity)
    for (let ending = running(); ending.length; ending = running()) await Promise.allSettled(ending.map((animation) => animation.finished))
  }

  Object.defineProperty(window, 'kit', { value: Object.freeze({ parse, ground, ratio, token, placeholders, focusRing, faded, shadowed, ownWords, cutAway, fitting, settle }) })
}
