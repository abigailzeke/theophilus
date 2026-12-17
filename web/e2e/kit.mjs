// The end-to-end test of the kit's controls, on the kit page's
// pages/controls.vue: the page as `npm run kit:build` builds it into
// kit/dist, served by the stub as index.html from that folder, so that it
// carries the App's content security policy, and driven in headless Chrome
// at a phone's size, 390 by 844 points at a scale of 2, and at a laptop's,
// 1280 by 800, in light and in dark. On each it checks that the page comes
// with the App's policy and in the theme asked for; that every control's
// target is 44 by 44 points at least, by the shared measure, the open menu
// included; that each control works by the keyboard and by a press: a
// button of each variant pressed, the switch on and off, a segment chosen,
// by the arrow keys too, words typed into the input, an option chosen in
// the select and a choice made in the menu; that a checked switch and a
// chosen segment are drawn otherwise than unchecked ones, as their computed
// styles say; that a held control takes no input and no focus by a press,
// and is passed over by the keyboard; and, last, that no page wrote to the
// console or broke its policy. Each check is named, and one that fails says
// what it found.
//
// It keeps a picture of each state of each control, at rest, focused by
// the keyboard and opened, named by the state, the size and the theme, in
// KIT_SHOTS, or in e2e/shots.
//
// Chrome is the one on this machine (CHROME_PATH), started headless with a
// profile of its own in a temporary folder; it opens no window.

import { mkdir, readFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { launchChrome } from './chrome.mjs'
import { QUIET, heard, listen, measure, quiet } from './drive.mjs'
import { createStub } from './stub.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const KIT = path.resolve(HERE, '../kit/dist')
const SHOTS = path.resolve(process.env.KIT_SHOTS ?? path.join(HERE, 'shots'))
const fixtures = JSON.parse(await readFile(path.join(HERE, 'fixtures.json'), 'utf8'))

const PHONE = { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
const LAPTOP = { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false, hasTouch: false }
const VARIANTS = [
  { name: 'phone', viewport: PHONE, theme: 'light' },
  { name: 'phone', viewport: PHONE, theme: 'dark' },
  { name: 'laptop', viewport: LAPTOP, theme: 'light' },
  { name: 'laptop', viewport: LAPTOP, theme: 'dark' },
]

// The theme's ground, --color-background, as Chrome computes it.
const GROUND = { light: 'rgb(243, 245, 244)', dark: 'rgb(14, 19, 17)' }

// Each state of the page's, by its handle.
const state = (name) => `[data-testid=kit-${name}]`

// The parts of the page this drive drives: the controls. Other pages of
// the kit hold other parts.
const PARTS = ['button', 'dropdown-menu', 'field', 'input', 'native-select', 'switch', 'radio-group']
const ours = (testid) => PARTS.some((part) => testid.startsWith(`kit-${part}-`))

// The buttons that can be pressed, and the held ones, by state.
const BUTTONS = ['button-default', 'button-outline', 'button-ghost', 'button-round', 'button-round-outline']
const HELD_BUTTONS = BUTTONS.map((name) => `${name}-held`)

// Every held control on the page, by the state it stands in and what it is.
const HELD = [
  ...HELD_BUTTONS.map((name) => `${state(name)} button`),
  `${state('field-held')} input`,
  `${state('input-held')} input`,
  `${state('native-select-held')} select`,
  `${state('switch-held')} [role=switch]`,
  `${state('switch-held-on')} [role=switch]`,
  `${state('radio-group-held')} [role=radio]`,
]

await mkdir(SHOTS, { recursive: true })
const chrome = await launchChrome('theophilus-kit')

const results = []
function record(name, ok, detail) {
  results.push({ name, ok })
  console.log(`${ok ? 'pass' : 'FAIL'}: ${name}${detail && !ok ? ` (${detail})` : ''}`)
}

try {
  for (const variant of VARIANTS) await run(variant)
  const left = quiet()
  record(QUIET, left.length === 0, left.join(' | '))
} catch (error) {
  console.error(error)
  results.push({ name: 'the run itself', ok: false })
} finally {
  await chrome.close()
}
const failedCount = results.filter((result) => !result.ok).length
console.log(`${results.length - failedCount} passed, ${failedCount} failed`)
process.exit(failedCount ? 1 : 0)

async function run({ name, viewport, theme }) {
  const where = `${name} ${theme}`
  const stub = createStub({ root: KIT, fixtures })
  await stub.start()
  const context = await chrome.browser.createBrowserContext()
  const page = await context.newPage()
  try {
    await page.emulate({ viewport, userAgent: await chrome.browser.userAgent() })
    await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
    await listen(page, { label: where })
    await measure(page)
    const response = await page.goto(stub.url, { waitUntil: 'networkidle0' })
    await page.waitForSelector(state('radio-group-held'))
    await page.evaluate(countPresses)

    const press = (selector) => pressOn(page, selector, viewport.hasTouch)
    const shoot = (selector, shot) => picture(page, selector, `${shot}-${name}-${theme}`)
    // Focuses a control by the keyboard, holds it to the theme's ring, and
    // keeps a picture of its state so.
    const focusByKeyboard = async (selector, shot) => {
      await tabTo(page, selector)
      const ring = await page.evaluate(focusRing)
      record(`${where}: ${selector}, focused by the keyboard, draws the focus ring`, ring.drawn, JSON.stringify(ring))
      await shoot(state(shot), `kit-${shot}-focused`)
    }

    record(`${where}: the page comes with the App's content security policy, to the letter`,
      response.headers()['content-security-policy'] === fixtures.csp, response.headers()['content-security-policy'])
    const ground = await page.evaluate(() => getComputedStyle(document.body).backgroundColor)
    record(`${where}: the page is drawn on the theme's ground`, ground === GROUND[theme], ground)

    const states = (await page.$$eval('[data-testid^=kit-]', (each) => each.map((element) => element.dataset.testid))).filter(ours)
    for (const each of states.filter((testid) => testid !== 'kit-dropdown-menu-opened')) await shoot(`[data-testid=${each}]`, each)

    const atRest = await page.evaluate(() => window.e2e.controls().problems)
    record(`${where}: every control is 44 by 44 points at least`, atRest.length === 0, atRest.join(' | '))

    // A held control: a press reaches nothing, and gives it no focus.
    for (const selector of HELD) {
      const before = await stateOf(page, selector)
      await page.evaluate(() => document.activeElement?.blur())
      await press(selector)
      await page.keyboard.type('x')
      const after = await stateOf(page, selector)
      const presses = await page.evaluate(() => window.kitPresses)
      record(`${where}: ${selector}, held, takes no input and no focus by a press`,
        !after.focused && after.value === before.value && after.checked === before.checked && presses === 0,
        `before ${JSON.stringify(before)}, after ${JSON.stringify(after)}, presses ${presses}`)
    }

    // The keyboard's stops, once round the page: every control but the held
    // ones, and no held one.
    const stops = await tabStops(page)
    const heldStops = stops.filter((stop) => stop.held)
    record(`${where}: the keyboard passes over every held control`, heldStops.length === 0, JSON.stringify(heldStops))
    const reached = new Set(stops.map((stop) => stop.state))
    const unreached = states.filter((testid) => !testid.endsWith('-held') && !testid.endsWith('-held-on') && testid !== 'kit-dropdown-menu-opened' && !reached.has(testid))
    record(`${where}: the keyboard reaches a control in every state that is not held`, unreached.length === 0, unreached.join(', '))

    // Buttons: each variant pressed, and by Enter and by Space.
    for (const each of BUTTONS) {
      const button = `${state(each)} button`
      await page.evaluate(() => (window.kitPresses = 0))
      await press(button)
      await focusByKeyboard(button, each)
      await page.keyboard.press('Enter')
      await page.keyboard.press('Space')
      const presses = await page.evaluate(() => window.kitPresses)
      record(`${where}: the ${each.replace('-', ' ')} takes a press, Enter and Space`, presses === 3, `pressed ${presses} times`)
    }

    // The switch: drawn otherwise when on, and turned on and off.
    const off = await switchLook(page, state('switch-off'))
    const on = await switchLook(page, state('switch-on'))
    record(`${where}: a switch on is drawn otherwise than one off, its track and its thumb`,
      off.checked === 'false' && on.checked === 'true' && off.track !== on.track && off.thumb !== on.thumb && off.offset < on.offset,
      `off ${JSON.stringify(off)}, on ${JSON.stringify(on)}`)
    const heldOff = await switchLook(page, state('switch-held'))
    const heldOn = await switchLook(page, state('switch-held-on'))
    record(`${where}: a held switch on is drawn otherwise than one off`, heldOff.offset < heldOn.offset && heldOff.track !== heldOn.track,
      `off ${JSON.stringify(heldOff)}, on ${JSON.stringify(heldOn)}`)
    const toggle = `${state('switch-off')} [role=switch]`
    await press(toggle)
    const pressedOn = await switchLook(page, state('switch-off'))
    await press(toggle)
    const pressedOff = await switchLook(page, state('switch-off'))
    record(`${where}: a press turns the switch on, drawn as on, and off again`,
      pressedOn.checked === 'true' && pressedOn.track === on.track && pressedOn.thumb === on.thumb && pressedOff.checked === 'false' && pressedOff.track === off.track,
      `on ${JSON.stringify(pressedOn)}, off ${JSON.stringify(pressedOff)}`)
    await focusByKeyboard(toggle, 'switch-off')
    await page.keyboard.press('Space')
    const spaceOn = await switchLook(page, state('switch-off'))
    await page.keyboard.press('Enter')
    const enterOff = await switchLook(page, state('switch-off'))
    record(`${where}: Space turns the switch on and Enter off`, spaceOn.checked === 'true' && enterOff.checked === 'false',
      `${spaceOn.checked}, then ${enterOff.checked}`)

    // The segments: the chosen one drawn otherwise, chosen by a press and by
    // the arrow keys.
    const radios = `${state('radio-group-rest')} [role=radio]`
    const looks = await page.$$eval(radios, (each) => each.map((radio) => {
      const style = getComputedStyle(radio)
      return { checked: radio.getAttribute('aria-checked'), look: `${style.backgroundColor} ${style.color} ${style.borderTopColor}` }
    }))
    const chosenLook = looks.find((each) => each.checked === 'true')?.look
    record(`${where}: the chosen segment is drawn otherwise than the others`,
      looks.filter((each) => each.checked === 'true').length === 1 && looks.filter((each) => each.checked === 'false').every((each) => each.look !== chosenLook),
      JSON.stringify(looks))
    const heldLooks = await page.$$eval(`${state('radio-group-held')} [role=radio]`, (each) => each.map((radio) => {
      const style = getComputedStyle(radio)
      return { checked: radio.getAttribute('aria-checked'), look: `${style.borderTopColor} ${style.borderTopStyle}` }
    }))
    const heldChosen = heldLooks.find((each) => each.checked === 'true')?.look
    record(`${where}: the chosen segment of a held choice is drawn otherwise than the others`,
      heldLooks.filter((each) => each.checked === 'false').every((each) => each.look !== heldChosen), JSON.stringify(heldLooks))
    await press(`${radios}:nth-child(3)`)
    const pressed = await chosenSegment(page, radios)
    await focusByKeyboard(radios, 'radio-group-rest')
    await page.keyboard.press('ArrowLeft')
    const left = await chosenSegment(page, radios)
    await page.keyboard.press('ArrowRight')
    const right = await chosenSegment(page, radios)
    record(`${where}: a segment is chosen by a press, and by the arrow keys with the focus on it`,
      pressed.chosen === 'Three' && left.chosen === 'Two' && left.focused === 'Two' && right.chosen === 'Three' && right.focused === 'Three',
      `pressed ${JSON.stringify(pressed)}, left ${JSON.stringify(left)}, right ${JSON.stringify(right)}`)

    // The input: words typed after a press, and after the keyboard's Tab.
    const input = `${state('input-rest')} input`
    await press(input)
    await page.keyboard.type('Pressed')
    const afterPress = await page.$eval(input, (field) => ({ value: field.value, focused: document.activeElement === field }))
    await page.evaluate(() => document.activeElement?.blur())
    await focusByKeyboard(input, 'input-rest')
    await page.keyboard.press('End')
    await page.keyboard.type(' and typed')
    const afterTab = await page.$eval(input, (field) => field.value)
    record(`${where}: the input takes words after a press and after Tab`,
      afterPress.focused && afterPress.value === 'Pressed' && afterTab === 'Pressed and typed', `${JSON.stringify(afterPress)}, then "${afterTab}"`)
    await focusByKeyboard(`${state('field-rest')} input`, 'field-rest')
    await focusByKeyboard(`${state('field-error')} input`, 'field-error')

    // The select: an option chosen by the keyboard, and after a press.
    const select = `${state('native-select-rest')} select`
    await focusByKeyboard(select, 'native-select-rest')
    await page.keyboard.type('Th')
    const typedChoice = await page.$eval(select, (field) => field.value)
    await page.evaluate(() => document.activeElement?.blur())
    await press(select)
    const pressedFocus = await page.$eval(select, (field) => document.activeElement === field)
    await page.keyboard.type('Tw')
    await page.keyboard.press('Enter')
    const pressedChoice = await page.$eval(select, (field) => field.value)
    record(`${where}: an option is chosen in the select by the keyboard, and after a press`,
      typedChoice === 'Three' && pressedFocus && pressedChoice === 'Two', `typed "${typedChoice}", focused by the press ${pressedFocus}, then "${pressedChoice}"`)

    // The menu: opened by a press and a choice pressed, then by Enter and
    // a choice made by the arrow keys.
    const trigger = `${state('dropdown-menu-rest')} button`
    await page.keyboard.press('Escape')
    await focusByKeyboard(trigger, 'dropdown-menu-rest')
    await page.evaluate(() => document.activeElement?.blur())
    await press(trigger)
    await page.waitForSelector('[role=menu]', { visible: true })
    await new Promise((resolve) => setTimeout(resolve, 300))
    const opened = await page.evaluate(() => window.e2e.controls().problems)
    record(`${where}: every control of the open menu is 44 by 44 points at least`, opened.length === 0, opened.join(' | '))
    await pictureAround(page, [state('dropdown-menu-rest'), state('dropdown-menu-opened')], `kit-dropdown-menu-opened-${name}-${theme}`)
    await press('[role=menu] [role=menuitemradio]::-p-text(Two)')
    await page.waitForSelector('[role=menu]', { hidden: true })
    const pressedItem = await page.$eval(trigger, (button) => button.textContent.trim())
    await tabTo(page, trigger)
    await page.keyboard.press('Enter')
    await page.waitForSelector('[role=menu]', { visible: true })
    await page.keyboard.press('End')
    await page.keyboard.press('Enter')
    await page.waitForSelector('[role=menu]', { hidden: true })
    const keyedItem = await page.$eval(trigger, (button) => button.textContent.trim())
    const focusBack = await page.$eval(trigger, (button) => document.activeElement === button)
    record(`${where}: the menu opens by a press and by Enter, and takes a choice by a press and by the arrow keys`,
      pressedItem === 'Two' && keyedItem === 'Three' && focusBack, `pressed "${pressedItem}", keyed "${keyedItem}", focus back on its button ${focusBack}`)
    await press(trigger)
    await page.waitForSelector('[role=menu]', { visible: true })
    await new Promise((resolve) => setTimeout(resolve, 300))
    await pictureAround(page, [state('dropdown-menu-rest'), state('dropdown-menu-opened')], `kit-dropdown-menu-chosen-${name}-${theme}`)
    await page.keyboard.press('Escape')
    await page.waitForSelector('[role=menu]', { hidden: true })

    record(`${where}: nothing was heard on the way`, heard.length === 0, heard.join(' | '))
  } finally {
    await page.close().catch(() => undefined)
    await context.close().catch(() => undefined)
    await stub.stop()
  }
}

// Runs in the page: counts each press that reaches a button, as
// window.kitPresses.
function countPresses() {
  window.kitPresses = 0
  document.addEventListener('click', (event) => {
    if (event.target instanceof Element && event.target.closest('button')) window.kitPresses += 1
  }, true)
}

// A press at the middle of what the selector finds: a tap on a phone, a
// click otherwise.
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
  await new Promise((resolve) => setTimeout(resolve, 100))
}

// What a control says of itself: whether it has the focus, its value and
// whether it is checked.
function stateOf(page, selector) {
  return page.$eval(selector, (control) => ({
    focused: control.contains(document.activeElement),
    value: 'value' in control ? control.value : null,
    checked: control.getAttribute('aria-checked'),
  }))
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

// Each place the keyboard stops, Tab after Tab from the page's start to
// its end: the state it is in, and whether it is held.
async function tabStops(page) {
  await page.$eval('#kit', (root) => {
    root.tabIndex = -1
    root.focus({ preventScroll: true })
  })
  const stops = []
  for (let step = 0; step < 100; step += 1) {
    await page.keyboard.press('Tab')
    const stop = await page.evaluate(() => {
      const at = document.activeElement
      if (!at || at === document.body || at.id === 'kit') return null
      return {
        state: at.closest('[data-testid^=kit-]')?.dataset.testid ?? null,
        what: at.tagName.toLowerCase(),
        held: at.matches(':disabled, [aria-disabled=true], [data-disabled]'),
      }
    })
    if (!stop) break
    stops.push(stop)
  }
  await page.$eval('#kit', (root) => root.removeAttribute('tabindex'))
  return stops
}

// Runs in the page: waits for what a press or a key set going to come
// about, a task later, and for every transition it began to end.
async function settle() {
  await new Promise((resolve) => setTimeout(resolve, 20))
  const ending = document.getAnimations().filter((animation) => animation.effect?.getTiming().iterations !== Infinity)
  await Promise.all(ending.map((animation) => animation.finished))
}

// Runs in the page: whether the focused control draws a ring, on itself
// or, for a round button, on its face.
function focusRing() {
  const at = document.activeElement
  const drawn = (style) => style.outlineStyle !== 'none' && parseFloat(style.outlineWidth) >= 2
  const own = getComputedStyle(at)
  const face = getComputedStyle(at, '::before')
  return {
    drawn: drawn(own) || (face.content !== 'none' && drawn(face)),
    own: `${own.outlineStyle} ${own.outlineWidth} ${own.outlineColor}`,
    face: `${face.outlineStyle} ${face.outlineWidth} ${face.outlineColor}`,
  }
}

// How a switch is drawn, once settled: whether it is checked, its track's
// fill and edge, its thumb's fill, and how far the thumb sits from the
// track's start.
async function switchLook(page, where) {
  await page.evaluate(settle)
  return page.$eval(where, (state) => {
    const control = state.querySelector('[role=switch]')
    const track = state.querySelector('[data-slot=switch-track]')
    const thumb = state.querySelector('[data-slot=switch-thumb]')
    const trackStyle = getComputedStyle(track)
    return {
      checked: control.getAttribute('aria-checked'),
      track: `${trackStyle.backgroundColor} ${trackStyle.borderTopColor}`,
      thumb: getComputedStyle(thumb).backgroundColor,
      offset: Math.round(thumb.getBoundingClientRect().left - track.getBoundingClientRect().left),
    }
  })
}

// The chosen segment's words, and the focused one's, once settled.
async function chosenSegment(page, radios) {
  await page.evaluate(settle)
  return page.$$eval(radios, (each) => ({
    chosen: each.find((radio) => radio.getAttribute('aria-checked') === 'true')?.textContent.trim() ?? null,
    focused: each.find((radio) => radio === document.activeElement)?.textContent.trim() ?? null,
  }))
}

// A picture of what the selector finds.
async function picture(page, selector, file) {
  const element = await page.$(selector)
  await element.screenshot({ path: path.join(SHOTS, `${file}.png`) })
}

// A picture of the window round what the selectors find, the open menu
// among them, which sits outside its state.
async function pictureAround(page, selectors, file) {
  const boxes = []
  for (const selector of selectors) boxes.push(await (await page.$(selector)).boundingBox())
  const left = Math.max(0, Math.min(...boxes.map((box) => box.x)))
  const top = Math.max(0, Math.min(...boxes.map((box) => box.y)))
  const right = Math.max(...boxes.map((box) => box.x + box.width))
  const bottom = Math.max(...boxes.map((box) => box.y + box.height))
  await page.screenshot({ path: path.join(SHOTS, `${file}.png`), clip: { x: left, y: top, width: right - left, height: bottom - top } })
}
