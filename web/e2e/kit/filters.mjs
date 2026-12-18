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
// behind it. Its readers of the checkbox and the chip are exported, and the
// log's drive reads its own checkboxes and chips by them.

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
  for (const [each, look] of [['checkbox-unchecked', 'unchecked'], ['checkbox-checked', 'checked'], ['checkbox-held', 'held'], ['checkbox-held-unchecked', 'held-unchecked']]) {
    const problems = await page.$eval(`${state(each)} [role=checkbox]`, checkboxLook, look)
    const faded = await page.$eval(`${state(each)} [role=checkbox]`, (control) => window.kit.faded(control))
    check(`${each}: a box of 20 at the smallest corner, drawn ${look}, and nothing faded`, problems.length === 0 && faded.length === 0, [...problems, ...faded].join(' | '))
  }

  // Named by its words, as Chrome's accessibility tree names it.
  const cdp = await page.createCDPSession()
  for (const each of ['checkbox-unchecked', 'checkbox-checked', 'checkbox-held', 'checkbox-held-unchecked']) {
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

  // Held, checked or not: a press reaches nothing and gives it no focus.
  for (const [each, checked] of [['checkbox-held', 'true'], ['checkbox-held-unchecked', 'false']]) {
    const held = `${state(each)} [role=checkbox]`
    await page.evaluate(() => document.activeElement?.blur())
    await press(`${state(each)} label span`)
    await press(held)
    const after = await page.$eval(held, (control) => ({ checked: control.getAttribute('aria-checked'), focused: document.activeElement === control }))
    check(`${each} takes no press and no focus`, after.checked === checked && !after.focused, JSON.stringify(after))
  }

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

// Each chip, as A draws it: a pill of the control's edge on the card, at
// the control's corner, its words small and medium in the text's colour,
// as tall as its control's target and its two edges; its control a round
// target with no fill, its cross of the small icon's size, grey, at A's
// stroke.
export function chipLook(pill) {
  const { colour, themed } = window.e2e
  const problems = []
  const want = (what, found, wanted) => {
    if (JSON.stringify(found) !== JSON.stringify(wanted)) problems.push(`${what}: ${JSON.stringify(found)}, where A gives ${JSON.stringify(wanted)}`)
  }
  const style = getComputedStyle(pill)
  const target = parseFloat(themed('width', '--spacing-target'))
  const small = parseFloat(themed('width', '--spacing-icon-sm'))
  want('a chip', {
    edge: `${style.borderTopWidth} ${style.borderTopStyle} ${style.borderTopColor}`,
    fill: style.backgroundColor,
    corner: style.borderTopLeftRadius,
    words: [style.color, style.fontSize, style.fontWeight],
    height: pill.getBoundingClientRect().height,
  }, {
    edge: `1px solid ${colour('input')}`,
    fill: colour('card'),
    corner: themed('border-top-left-radius', '--radius-control'),
    words: [colour('foreground'), themed('font-size', '--text-sm'), '500'],
    height: target + 2,
  })
  const button = pill.querySelector('button')
  const face = button.getBoundingClientRect()
  const cross = button.querySelector('svg')
  want('a chip\'s control', {
    size: [face.width, face.height],
    corner: getComputedStyle(button).borderTopLeftRadius,
    fill: getComputedStyle(button).backgroundColor,
    cross: [cross.getBoundingClientRect().width, getComputedStyle(cross).color, getComputedStyle(cross).strokeWidth],
  }, {
    size: [target, target],
    corner: themed('border-top-left-radius', '--radius-control'),
    fill: 'rgba(0, 0, 0, 0)',
    cross: [small, colour('muted-foreground'), '1.75px'],
  })
  return problems
}

// A checkbox, as A draws it in each state: a box of 20 at the smallest
// corner; unchecked, the card in the control's edge, with nothing in it;
// checked, her green in its edge, with its check of 14 in the green's
// words at the board's stroke of 2.5; held, checked (held) or not
// (held-unchecked), dashed in the control's edge and empty, its check, if
// any, grey.
export function checkboxLook(control, look) {
  const { colour, themed } = window.e2e
  const problems = []
  const want = (what, found, wanted) => {
    if (JSON.stringify(found) !== JSON.stringify(wanted)) problems.push(`${what}: ${JSON.stringify(found)}, where A gives ${JSON.stringify(wanted)}`)
  }
  const held = look.startsWith('held')
  const checked = look === 'checked' || look === 'held'
  const style = getComputedStyle(control)
  const box = control.getBoundingClientRect()
  want('its size', [box.width, box.height], [20, 20])
  want('its corner', style.borderTopLeftRadius, themed('border-top-left-radius', '--radius-xs'))
  want('its edge', `${style.borderTopWidth} ${style.borderTopStyle} ${style.borderTopColor}`, `1px ${held ? 'dashed' : 'solid'} ${colour(look === 'checked' ? 'primary-edge' : 'input')}`)
  want('its fill', style.backgroundColor, held ? 'rgba(0, 0, 0, 0)' : colour(checked ? 'primary' : 'card'))
  const check = control.querySelector('svg')
  if (!checked) {
    if (check) problems.push('a check drawn in an unchecked box')
    return problems
  }
  if (!check) return [...problems, 'no check drawn']
  const drawn = check.getBoundingClientRect()
  want('its check', [drawn.width, drawn.height, getComputedStyle(check).strokeWidth, getComputedStyle(check).color], [14, 14, '2.5px', colour(held ? 'muted-foreground' : 'primary-foreground')])
  return problems
}
