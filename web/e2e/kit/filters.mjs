// The kit's filters page, kit/pages/filters.vue, driven by e2e/kit.mjs in
// each of its modes. Its looks are read from computed style against the
// theme: the checkbox a box of 20 at the smallest corner, unchecked on the
// card in the control's edge, checked in her green with its check in the
// green's words at the board's stroke, held dashed and empty with its check
// grey; and the chip a pill of the control's edge on the card in the small
// medium words, as tall as its control's target and its edges, that
// control a round target whose cross is grey and of A's stroke. The
// checkbox is worked by a press on its words and by Space, named by its
// words in Chrome's tree, and held takes no press and no focus; the chip's
// control is named by what it takes away, and takes it away. Each control
// focused by the keyboard draws the theme's ring, 3 to 1 against what is
// behind it. The looks are log-look.mjs's, which the log's drive reads too.

import { checkboxLook, chipLook } from '../log-look.mjs'

export default async function filters(kit) {
  const { page, check, state, press, tabTo, settle, shoot } = kit

  async function focusByKeyboard(selector, shot) {
    await tabTo(selector)
    await settle()
    const ring = await page.evaluate(() => ({ ...window.kit.focusRing(), ring: window.kit.token('ring') }))
    check(`${selector}, focused by the keyboard, draws the theme's ring, 3 to 1 against what is behind it`,
      ring.style !== 'none' && ring.width >= 2 && ring.colour === ring.ring && ring.contrast >= 3, JSON.stringify(ring))
    await shoot(state(shot), `kit-${shot}-focused`)
  }

  // The checkbox, in each of its states.
  for (const [each, look] of [['checkbox-unchecked', 'unchecked'], ['checkbox-checked', 'checked'], ['checkbox-held', 'held']]) {
    const problems = await page.$eval(`${state(each)} [role=checkbox]`, checkboxLook, look)
    const faded = await page.$eval(`${state(each)} [role=checkbox]`, (control) => window.kit.faded(control))
    check(`${each}: a box of 20 at the smallest corner, drawn ${look}, and nothing faded`, problems.length === 0 && faded.length === 0, [...problems, ...faded].join(' | '))
  }

  // Named by its words, as Chrome's accessibility tree names it.
  const cdp = await page.createCDPSession()
  for (const each of ['checkbox-unchecked', 'checkbox-checked', 'checkbox-held']) {
    const { result } = await cdp.send('Runtime.evaluate', { expression: `document.querySelector(${JSON.stringify(state(each))})` })
    const { nodes } = await cdp.send('Accessibility.queryAXTree', { objectId: result.objectId, role: 'checkbox' })
    const words = await page.$eval(`${state(each)} label`, (label) => label.textContent.trim())
    check(`${each}: named by its words in Chrome's tree`, nodes.length === 1 && nodes[0].name?.value === words, JSON.stringify(nodes.map((node) => node.name?.value)))
  }
  await cdp.detach()

  // A press on its words checks it and unchecks it, and Space does too.
  const box = `${state('checkbox-unchecked')} [role=checkbox]`
  const checkedOf = () => page.$eval(box, (control) => control.getAttribute('aria-checked'))
  await press(`${state('checkbox-unchecked')} label span`)
  const pressedOn = await checkedOf()
  await press(`${state('checkbox-unchecked')} label span`)
  const pressedOff = await checkedOf()
  await focusByKeyboard(box, 'checkbox-unchecked')
  await page.keyboard.press('Space')
  await settle()
  const spaceOn = await checkedOf()
  await page.keyboard.press('Space')
  await settle()
  const spaceOff = await checkedOf()
  check('a press on its words checks the box and unchecks it, and Space does too',
    pressedOn === 'true' && pressedOff === 'false' && spaceOn === 'true' && spaceOff === 'false', JSON.stringify({ pressedOn, pressedOff, spaceOn, spaceOff }))
  await focusByKeyboard(`${state('checkbox-checked')} [role=checkbox]`, 'checkbox-checked')

  // Held: a press reaches nothing and gives it no focus.
  const held = `${state('checkbox-held')} [role=checkbox]`
  await page.evaluate(() => document.activeElement?.blur())
  await press(`${state('checkbox-held')} label span`)
  await press(held)
  const after = await page.$eval(held, (control) => ({ checked: control.getAttribute('aria-checked'), focused: document.activeElement === control }))
  check('checkbox-held takes no press and no focus', after.checked === 'true' && !after.focused, JSON.stringify(after))

  // The chip and its control.
  const chip = await page.$eval(`${state('chip-rest')} [data-slot=chip]`, chipLook)
  check('chip-rest: a pill of the control\'s edge on the card, in the small medium words, as tall as its control\'s target and its edges, its control a round target whose cross is grey at A\'s stroke', chip.length === 0, chip.join(' | '))
  const long = await page.$eval(`${state('chip-long')} [data-slot=chip]`, (pill) => {
    const box = pill.getBoundingClientRect()
    const state = pill.closest('[data-testid]').getBoundingClientRect()
    return { inside: box.left >= state.left - 0.5 && box.right <= state.right + 0.5, holds: pill.scrollWidth <= pill.clientWidth + 1 }
  })
  check('chip-long: its words wrap inside the pill, and the pill stays inside its place', long.inside && long.holds, JSON.stringify(long))
  const named = await page.$$eval(`${state('chip-rest')} button`, (buttons) => buttons.map((button) => button.getAttribute('aria-label')))
  check('each chip\'s control is named by what it takes away', JSON.stringify(named) === JSON.stringify(['Remove A choice', 'Remove Another']), JSON.stringify(named))
  await focusByKeyboard(`${state('chip-rest')} button`, 'chip-rest')
  await press(`${state('chip-rest')} button[aria-label="Remove Another"]`)
  const left = await page.$$eval(`${state('chip-rest')} [data-slot=chip]`, (pills) => pills.map((pill) => pill.textContent.trim()))
  check('a press on a chip\'s control takes the chip away', JSON.stringify(left) === JSON.stringify(['A choice']), JSON.stringify(left))
}
