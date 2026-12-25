// What the drives of a dialog press as a double tap does: once on what opens
// it, and again, before it takes a press, at a place of its own.

// The time after a dialog is shown in which it takes no press, and past it,
// in milliseconds.
const INERT = 400
export const PAST = 500
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

// A press at a place in the window: a tap where there is touch, and else a
// click, the first of its kind there or the one that it is `counted`.
export async function pressAt({ page, mode }, [x, y], counted = 1) {
  if (mode.viewport.hasTouch) return page.touchscreen.tap(x, y)
  await page.mouse.move(x, y)
  await page.mouse.down({ clickCount: counted })
  await page.mouse.up({ clickCount: counted })
}

// Presses what `opener` finds, and `gap` ms later the place `at` in the
// window, as the second of a double click, which selects a word; and waits
// until the dialog takes a press. Tried again where the
// machine was late with the second, so that it fell before the dialog was
// there or past that time. Gives how long after the first the second began,
// or null where it never was in time.
export async function pressTwice(kit, opener, at, gap) {
  const { page, settle } = kit
  for (let tries = 0; tries < 5; tries += 1) {
    const first = await page.$eval(opener, beginHearing)
    await pressAt(kit, first)
    await sleep(gap)
    await pressAt(kit, at, 2)
    await sleep(PAST)
    const after = await page.evaluate(() => {
      const [opened] = window.__presses.filter(({ type }) => type === 'click')
      const second = window.__presses.filter(({ type }) => type === 'pointerdown').at(-1)
      return second.isInIt ? Math.round(second.at - opened.at) : null
    })
    if (after !== null && after < INERT) return after
    if (await page.$('dialog[open]')) await page.keyboard.press('Escape')
    await settle()
  }
  return null
}

// Runs in the page, on what opens a dialog: hears each press from here on,
// when it was and whether it fell on an open dialog; and gives the middle of
// the control, brought into the window.
function beginHearing(control) {
  if (!window.__presses) {
    for (const type of ['pointerdown', 'click']) window.addEventListener(type, ({ target, timeStamp }) => window.__presses.push({ type, at: timeStamp, isInIt: target.closest('dialog[open]') !== null }), true)
  }
  window.__presses = []
  control.scrollIntoView({ block: 'center' })
  const { left, top, width, height } = control.getBoundingClientRect()
  return [left + width / 2, top + height / 2]
}
