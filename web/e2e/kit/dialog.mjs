// The kit's dialog page, kit/pages/dialog.vue, driven by e2e/kit.mjs in each
// of its modes: a dialog as tall as what it holds, and one that holds more
// than the window. Each is the browser's modal dialog, named by its title
// in Chrome's tree, its title with the focus as it opens and no ring.
// While it is open the focus stays inside it, whatever Tab, Shift+Tab or a
// script does, and nothing behind it takes a press or a scroll. Escape
// closes it, and so does its close control, by a press and by Enter, and
// the focus is then on the control that opened it; a press on the scrim
// does nothing. Its look is read from computed style and from its box: the
// popover's fill and words, the dialog's corner and shadow, the theme's
// scrim, in the middle of the window, its width the theme's at the most and
// the page's margin of 16 round it at a phone's; the long one within 16 of
// the window's top and foot, its header where it was as its body scrolls,
// by the keys with the focus on its title too.
//
// It takes no press in its first 400 ms, as the second tap of a double tap on
// what opened it, on its close control, on a control of its own, on a word or
// on the dimmed page, and the focus is on its title still, and no word is
// selected; and a key it takes at once.
//
// A third takes the option by which a press on the dimmed page closes it:
// it does, by a tap or a click that begins and ends there, and a drag out of
// its words, or into it, closes nothing. Held, neither the dimmed page, nor
// Escape, again and again, nor its close control, drawn as held, closes it,
// and closed by a script it opens again; let go, each closes it.

import { PAST, pressAt, pressTwice } from './press-twice.mjs'

// The room between a dialog and the window's sides, in points, and a
// dialog's widest, --container-dialog.
const MARGIN = 16
const WIDEST = 544

export default async function dialog(kit) {
  const { page, mode, check, state, press, tabTo, settle } = kit
  const opener = (name) => `${state(`dialog-${name}`)} > button`
  const inside = (name) => `[data-testid=dialog-${name}]`
  const isOpen = (name) => page.$eval(inside(name), (element) => element.open && element.matches(':modal'))
  // Where the focus is: a part of the open dialog, the page, or behind.
  const focus = () => page.evaluate(() => {
    const at = document.activeElement
    const open = document.querySelector('dialog[open]')
    if (!at || at === document.body) return 'the page'
    if (!open?.contains(at)) return open ? `behind: ${at.textContent.trim().slice(0, 24)}` : at.textContent.trim()
    return at.dataset.slot === 'dialog-title' ? 'its title' : at.getAttribute('aria-label') || at.textContent.trim()
  })
  const cdp = await page.createCDPSession()
  // A press on something in a dialog, once that takes one.
  const past = () => new Promise((resolve) => setTimeout(resolve, PAST))
  const pressIn = async (selector) => {
    await past()
    await press(selector)
  }

  for (const [name, title] of [['short', 'A short dialog'], ['long', 'A long dialog, whose title goes on until it wraps onto a second line on a phone']]) {
    const closed = await page.$eval(inside(name), (element) => ({ open: element.open, holds: element.childElementCount, drawn: element.getBoundingClientRect().height }))
    check(`dialog-${name}: closed, it is drawn nowhere and holds nothing`, !closed.open && closed.holds === 0 && closed.drawn === 0, JSON.stringify(closed))

    await press(opener(name))
    const { result } = await cdp.send('Runtime.evaluate', { expression: `document.querySelector(${JSON.stringify(inside(name))})` })
    const { nodes: [heard] } = await cdp.send('Accessibility.getPartialAXTree', { objectId: result.objectId, fetchRelatives: false })
    const spoken = { role: heard?.role?.value, name: heard?.name?.value, modal: heard?.properties?.find((each) => each.name === 'modal')?.value?.value }
    check(`dialog-${name}: a press opens the browser's modal dialog, named by its title in Chrome's tree, the focus on its title`,
      (await isOpen(name)) && spoken.role === 'dialog' && spoken.name === title && spoken.modal === true && (await focus()) === 'its title', JSON.stringify({ ...spoken, focus: await focus() }))

    const look = await page.$eval(inside(name), dialogLook, { margin: MARGIN, widest: WIDEST, tall: name === 'long' })
    check(`dialog-${name}: the popover's fill and words, the dialog's corner and shadow over the theme's scrim, in the middle of the window with its margins round it`, look.length === 0, look.join(' | '))
    const inner = await page.$eval(inside(name), (element) => [...window.e2e.controls(element).problems, ...window.e2e.contrast(window.e2e.texts(element, { anywhere: true })).problems, ...window.e2e.pastTheSide(element.querySelectorAll('*'))])
    check(`dialog-${name}: its controls are 44 points, its words hold 4.5 to 1, and nothing of it runs past the side`, inner.length === 0, inner.join(' | '))
    await kit.shoot(inside(name), `kit-dialog-${name}-open`)

    // The focus, walked both ways past its ends, and asked for by a
    // script, never reaches what is behind.
    const walked = []
    for (let at = 0; at < 6; at += 1) {
      await page.keyboard.press('Tab')
      walked.push(await focus())
    }
    for (let at = 0; at < 6; at += 1) {
      await page.keyboard.down('Shift')
      await page.keyboard.press('Tab')
      await page.keyboard.up('Shift')
      walked.push(await focus())
    }
    const taken = await page.$eval('[data-testid=behind-control]', (control) => {
      control.focus()
      return document.activeElement === control
    })
    check(`dialog-${name}: the focus stays inside it, by Tab, by Shift+Tab and by a script, and reaches its close control`,
      !taken && walked.includes('Close') && walked.every((each) => !each.startsWith('behind')), JSON.stringify({ taken, walked }))

    // Nothing behind takes a press or a scroll, and a press on the scrim
    // does nothing.
    const behind = async () => page.evaluate(() => ({ pressed: document.querySelector('[data-testid=behind-control]').dataset.pressed, scrolled: document.querySelector('[data-testid=behind-box]').scrollTop }))
    const before = await behind()
    await past()
    for (const target of ['[data-testid=behind-control]', '[data-testid=behind-box]']) {
      const point = await page.$eval(target, (element) => {
        const box = element.getBoundingClientRect()
        return { x: box.left + 4, y: box.top + box.height / 2, height: window.innerHeight }
      })
      if (point.y < 0 || point.y > point.height) continue
      await pressAt(kit, [point.x, point.y])
      await page.mouse.move(point.x, point.y)
      await page.mouse.wheel({ deltaY: 200 })
      await settle()
    }
    await pressAt(kit, [4, 4])
    await page.mouse.move(0, 0)
    await settle()
    const after = await behind()
    check(`dialog-${name}: nothing behind it takes a press or a scroll, and a press on the scrim closes nothing`, (await isOpen(name)) && JSON.stringify(after) === JSON.stringify(before), JSON.stringify({ before, after, open: await isOpen(name) }))

    await page.keyboard.press('Escape')
    await settle()
    check(`dialog-${name}: Escape closes it, and the focus is on the control that opened it`, !(await page.$eval(inside(name), (element) => element.open)) && (await focus()).startsWith('Open the'), await focus())
    await press(opener(name))
    await pressIn(`${inside(name)} [aria-label=Close]`)
    check(`dialog-${name}: a press on its close control closes it, and the focus is on the control that opened it`, !(await page.$eval(inside(name), (element) => element.open)) && (await focus()).startsWith('Open the'), await focus())
  }

  // By the keyboard alone: opened by Enter, its title with no ring, its
  // close control, the one before its title, with the theme's, and closed
  // by Enter there.
  await tabTo(opener('short'))
  await page.keyboard.press('Enter')
  await settle()
  const bare = await page.evaluate(() => ({ title: document.activeElement.dataset.slot, ring: getComputedStyle(document.activeElement).outlineStyle, dialog: getComputedStyle(document.querySelector('dialog[open]')).outlineStyle }))
  await page.keyboard.down('Shift')
  await page.keyboard.press('Tab')
  await page.keyboard.up('Shift')
  await settle()
  const at = await focus()
  const ring = await page.evaluate(() => ({ ...window.kit.focusRing(), ring: window.kit.token('ring') }))
  await page.keyboard.press('Enter')
  await settle()
  const closedBy = { open: await page.$eval(inside('short'), (element) => element.open), focus: await focus() }
  check('by the keyboard, Enter opens it, its title with no ring, and Enter on its close control, which draws the theme\'s ring, closes it, the focus on the control that opened it',
    bare.title === 'dialog-title' && bare.ring === 'none' && bare.dialog === 'none' && at === 'Close' && ring.style !== 'none' && ring.colour === ring.ring && ring.contrast >= 3 && !closedBy.open && closedBy.focus.startsWith('Open the'),
    JSON.stringify({ bare, at, ring, closedBy }))

  // The long one scrolls inside: by a key with the focus on its title, and
  // by the wheel, its header where it was, and at its end nothing behind it
  // moves.
  await press(opener('long'))
  const where = () => page.$eval(inside('long'), (element) => {
    const body = element.querySelector('[data-slot=dialog-body]')
    return { scrolled: body.scrollTop, most: body.scrollHeight - body.clientHeight, header: element.querySelector('[data-slot=dialog-header]').getBoundingClientRect().top, page: window.scrollY, behind: document.querySelector('[data-testid=behind-box]').scrollTop }
  })
  const top = await where()
  await page.keyboard.press('PageDown')
  await page.waitForFunction((selector) => document.querySelector(selector).querySelector('[data-slot=dialog-body]').scrollTop > 0, { timeout: 3000 }, inside('long')).catch(() => {})
  await settle()
  const byKey = await where()
  await page.keyboard.press('End')
  await page.waitForFunction((selector) => {
    const body = document.querySelector(selector).querySelector('[data-slot=dialog-body]')
    return body.scrollTop >= body.scrollHeight - body.clientHeight - 1
  }, { timeout: 3000 }, inside('long')).catch(() => {})
  const point = await page.$eval(inside('long'), (element) => {
    const box = element.getBoundingClientRect()
    return { x: box.left + box.width / 2, y: box.top + box.height / 2 }
  })
  await page.mouse.move(point.x, point.y)
  await page.mouse.wheel({ deltaY: 400 })
  await settle()
  const end = await where()
  check('dialog-long: its body scrolls inside it, by the keys with the focus on its title, its header where it was, and past its end nothing behind it moves',
    top.scrolled === 0 && byKey.scrolled > 0 && end.scrolled >= end.most - 1 && end.header === top.header && end.page === top.page && end.behind === top.behind, JSON.stringify({ top, byKey, end }))
  await page.mouse.move(0, 0)
  await page.keyboard.press('Escape')
  await settle()
  await cdp.detach()

  // The one the dimmed page closes. The dimmed page is pressed at the
  // window's side, half way down.
  const side = [4, mode.viewport.height / 2]
  const pressSide = async () => {
    await past()
    await pressAt(kit, side)
    await settle()
  }
  const drag = async (from, to) => {
    await past()
    await page.mouse.move(...from)
    await page.mouse.down()
    await page.mouse.move(...to, { steps: 8 })
    await page.mouse.up()
    await page.mouse.move(0, 0)
    await settle()
  }
  const again = async () => {
    if (!(await isOpen('light'))) await press(opener('light'))
  }
  await press(opener('light'))
  const words = await page.$eval('[data-testid=light-words]', (line) => {
    const box = line.getBoundingClientRect()
    return [box.left + 80, box.top + box.height / 2]
  })
  await drag(words, side)
  const out = { open: await isOpen('light'), selected: await page.evaluate(() => String(window.getSelection()).trim()) }
  await again()
  await drag(side, words)
  const into = await isOpen('light')
  await again()
  await pressSide()
  const closed = { open: await page.$eval(inside('light'), (element) => element.open), focus: await focus() }
  check('dialog-light: a press on the dimmed page closes it, the focus on the control that opened it, and a drag out of its words or into it closes nothing',
    out.open && out.selected.length > 0 && into && !closed.open && closed.focus.startsWith('Open the light'), JSON.stringify({ out, into, closed }))

  // The second press of a double tap on its opener, on each of its controls,
  // on its words and on the dimmed page; and a key at once.
  const middle = (selector) => page.$eval(selector, (control) => {
    const { left, top, width, height } = control.getBoundingClientRect()
    return [left + width / 2, top + height / 2]
  })
  const startOf = (selector) => page.$eval(selector, (words) => {
    const { left, top, height } = words.getBoundingClientRect()
    return [left + 30, top + height / 2]
  })
  await again()
  const places = { 'its close control': await middle(`${inside('light')} [aria-label=Close]`), 'a control of its own': await middle('[data-testid=light-hold]'), 'a word of its title': await startOf(`${inside('light')} [data-slot=dialog-title]`), 'a word of its own': await startOf('[data-testid=light-words]'), 'the dimmed page': side }
  const twice = []
  for (const [what, place] of Object.entries(places)) {
    for (const gap of [60, 250]) {
      await page.keyboard.press('Escape')
      await settle()
      const after = await pressTwice(kit, opener('light'), place, gap)
      const [open, isHeld] = [await page.$eval(inside('light'), (element) => element.open), await page.$eval(inside('light'), (element) => element.querySelector('[data-testid=light-hold]')?.getAttribute('aria-pressed'))]
      const [at, selected] = [await focus(), await page.evaluate(() => String(window.getSelection()))]
      if (after === null || !open || isHeld !== 'false' || at !== 'its title' || selected !== '') twice.push(`on ${what}, ${after} ms after: ${JSON.stringify({ open, isHeld, at, selected })}`)
      await again()
    }
  }
  await page.keyboard.press('Escape')
  await settle()
  await page.$eval(opener('light'), (control) => control.click())
  await page.focus(`${inside('light')} [aria-label=Close]`)
  await page.keyboard.press('Enter')
  await settle()
  const isStillOpen = await page.$eval(inside('light'), (element) => element.open)
  check('dialog-light: the second press of a double tap on what opened it does nothing, on its close control, on a control of its own, on a word or on the dimmed page, and leaves the focus on its title and no word selected; and Enter on its close control closes it at once', twice.length === 0 && !isStillOpen, JSON.stringify({ twice, isStillOpen }))

  // Held, and let go.
  await again()
  await pressIn('[data-testid=light-hold]')
  const heldLook = await page.$eval(`${inside('light')} [aria-label=Close]`, (control) => `${control.getAttribute('aria-disabled')} ${getComputedStyle(control, '::before').borderTopStyle}`)
  const held = {}
  const tries = [
    ['the dimmed page', pressSide],
    ['Escape', async () => {
      for (let time = 0; time < 4; time += 1) await page.keyboard.press('Escape')
      await settle()
    }],
    ['its close control', () => pressIn(`${inside('light')} [aria-label=Close]`)],
    ['a script', async () => {
      await page.$eval(inside('light'), (element) => element.close())
      await settle()
    }],
  ]
  for (const [how, tried] of tries) {
    await tried()
    held[how] = await isOpen('light')
    await again()
  }
  check('dialog-light, held: neither the dimmed page, nor Escape, nor its close control, drawn as held, closes it, and closed by a script it opens again',
    Object.values(held).every(Boolean) && heldLook === 'true dashed', JSON.stringify({ held, heldLook }))
  await kit.shoot(inside('light'), 'kit-dialog-light-held')
  await pressIn('[data-testid=light-hold]')
  const free = {}
  for (const [how, tried] of tries) {
    await again()
    await tried()
    free[how] = !(await page.$eval(inside('light'), (element) => element.open))
  }
  check('dialog-light, let go: each of them closes it', Object.values(free).every(Boolean), JSON.stringify(free))
}

// Runs in the page, on an open dialog: what is not drawn as the theme's
// dialog is.
function dialogLook(element, meant) {
  const problems = []
  const style = getComputedStyle(element)
  const expect = (what, found, wanted) => {
    if (found !== wanted) problems.push(`${what} ${found}, for ${wanted}`)
  }
  expect('its fill', style.backgroundColor, window.kit.token('popover'))
  expect('its words', style.color, window.kit.token('popover-foreground'))
  expect('its corner', style.borderTopLeftRadius, window.e2e.themed('border-top-left-radius', '--radius-dialog'))
  expect('its scrim', getComputedStyle(element, '::backdrop').backgroundColor, window.kit.token('scrim'))
  const shadow = (one) => [...new Set(one.split(/,(?![^(]*\))/).map((each) => each.trim()).filter((each) => window.kit.shadowed(each)))].join(', ')
  expect('its shadow', shadow(style.boxShadow), shadow(window.e2e.themed('box-shadow', '--elevation-xl')))
  const box = element.getBoundingClientRect()
  // The page itself scrolls on the kit's page alone, so its width is the
  // window's less the scroll bar's.
  const width = document.documentElement.clientWidth
  expect('its width', Math.round(box.width), Math.min(meant.widest, width - 2 * meant.margin))
  if (Math.abs(box.left - (width - box.right)) > 1) problems.push(`its sides ${box.left} and ${width - box.right}`)
  if (Math.abs(box.top - (window.innerHeight - box.bottom)) > 1) problems.push(`its top ${box.top} and its foot ${window.innerHeight - box.bottom}`)
  if (box.top < meant.margin - 0.5) problems.push(`its top ${box.top}`)
  const body = element.querySelector('[data-slot=dialog-body]')
  if (meant.tall !== body.scrollHeight > body.clientHeight + 1) problems.push(`its body holds ${body.scrollHeight} in ${body.clientHeight}`)
  if (meant.tall && Math.abs(box.top - meant.margin) > 1) problems.push(`a tall one's top ${box.top}`)
  return problems
}
