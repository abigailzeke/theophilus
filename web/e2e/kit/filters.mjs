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
// behind it.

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
    check(`${each}: a box of 20 at the smallest corner, drawn ${look}`, problems.length === 0, problems.join(' | '))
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

// Runs in the page, on a checkbox: what is not drawn as A draws it in that
// state.
function checkboxLook(control, look) {
  const kit = window.kit
  const problems = [...kit.faded(control)]
  const style = getComputedStyle(control)
  const box = control.getBoundingClientRect()
  const probe = document.createElement('i')
  probe.style.borderTopLeftRadius = 'var(--radius-xs)'
  document.body.append(probe)
  const corner = getComputedStyle(probe).borderTopLeftRadius
  probe.remove()
  const want = (what, found, wanted) => {
    if (found !== wanted) problems.push(`${what}: ${found}, where A gives ${wanted}`)
  }
  want('its size', `${box.width} by ${box.height}`, '20 by 20')
  want('its corner', style.borderTopLeftRadius, corner)
  const edge = look === 'checked' ? kit.token('primary-edge') : kit.token('input')
  want('its edge', `${style.borderTopWidth} ${style.borderTopStyle} ${style.borderTopColor}`, `1px ${look === 'held' ? 'dashed' : 'solid'} ${edge}`)
  const fill = { unchecked: kit.token('card'), checked: kit.token('primary'), held: 'rgba(0, 0, 0, 0)' }[look]
  want('its fill', style.backgroundColor, fill)
  const check = control.querySelector('svg')
  if (look === 'unchecked') {
    if (check) problems.push('a check drawn in an unchecked box')
    return problems
  }
  if (!check) return [...problems, 'no check drawn']
  const mark = getComputedStyle(check)
  const drawn = check.getBoundingClientRect()
  want('its check\'s size', `${drawn.width} by ${drawn.height}`, '14 by 14')
  want('its check\'s stroke', mark.strokeWidth, '2.5px')
  want('its check\'s ink', mark.color, kit.token(look === 'held' ? 'muted-foreground' : 'primary-foreground'))
  return problems
}

// Runs in the page, on a chip: what is not drawn as A draws it.
function chipLook(pill) {
  const kit = window.kit
  const problems = []
  const want = (what, found, wanted) => {
    if (found !== wanted) problems.push(`${what}: ${found}, where A gives ${wanted}`)
  }
  const themed = (property, token) => {
    const probe = document.createElement('i')
    probe.style.setProperty(property, `var(${token})`)
    document.body.append(probe)
    const found = getComputedStyle(probe).getPropertyValue(property)
    probe.remove()
    return found
  }
  const style = getComputedStyle(pill)
  const edge = `1px solid ${kit.token('input')}`
  want('its edge', `${style.borderTopWidth} ${style.borderTopStyle} ${style.borderTopColor}`, edge)
  want('its fill', style.backgroundColor, kit.token('card'))
  want('its corner', style.borderTopLeftRadius, themed('border-top-left-radius', '--radius-control'))
  want('its words', [style.color, style.fontSize, style.fontWeight].join(' '), [kit.token('foreground'), themed('font-size', '--text-sm'), '500'].join(' '))
  const target = parseFloat(themed('width', '--spacing-target'))
  want('its height', pill.getBoundingClientRect().height, target + 2)
  const button = pill.querySelector('button')
  const face = button.getBoundingClientRect()
  want('its control\'s size', `${face.width} by ${face.height}`, `${target} by ${target}`)
  want('its control\'s corner', getComputedStyle(button).borderTopLeftRadius, themed('border-top-left-radius', '--radius-control'))
  want('its control\'s fill', getComputedStyle(button).backgroundColor, 'rgba(0, 0, 0, 0)')
  const cross = getComputedStyle(button.querySelector('svg'))
  const drawn = button.querySelector('svg').getBoundingClientRect()
  want('its cross\'s size', `${drawn.width} by ${drawn.height}`, `${parseFloat(themed('width', '--spacing-icon-sm'))} by ${parseFloat(themed('width', '--spacing-icon-sm'))}`)
  want('its cross\'s ink', cross.color, kit.token('muted-foreground'))
  want('its cross\'s stroke', cross.strokeWidth, '1.75px')
  return problems
}
