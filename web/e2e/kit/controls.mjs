// The kit's controls page, kit/pages/controls.vue, driven by e2e/kit.mjs in
// each of its modes. Its looks are read from computed style against the
// theme's own colours: a held control of every kind dashed or muted, its
// face unshadowed, with grey words and no opacity under 1 anywhere on it; a
// field in error edged twice in red, its sentence and its icon in red, the
// icon at A's stroke, and a field's own sentence, no alert, heard as the
// field's description; the words of every input, textarea and select at 16
// points or more; the textarea at rest at the board's height, and stopped at
// eight lines; a switch on and a chosen segment drawn otherwise than off and
// unchosen; and the focus ring, of the ring's colour and 3 to 1 against what
// it is drawn on. Its parts are worked by the keyboard and by a press: a
// button of each kind, the switch, the segments, the input, the textarea,
// the select and the menu, which opens on top of the page. The share
// control is a link to a new tab with no opener and no referrer, round with
// the round outline's face or the outline pill with its words, its mark the
// share mark or the new tab's, hidden from a screen reader, and taken by a
// press and by Enter. A control held by
// disabled takes no press, no input and no focus, and the keyboard passes
// over it; one held by aria-disabled takes no press and no key, and keeps
// its focus. Every switch is named by its words alone, as Chrome's
// accessibility tree names it, every radio group has a name, and no field is
// a group. On a phone, at twice the text size, no segment leaves its pill or
// the window, and no chosen segment's fill crosses the pill's curved edge.

// The buttons that take a press, by state.
const BUTTONS = ['button-default', 'button-outline', 'button-ghost', 'button-round', 'button-round-outline', 'button-round-ghost', 'button-round-small', 'button-figure', 'button-slim', 'button-tall', 'button-tall-outline']

// Each held control: its state, what it is in that state, and how it is
// drawn held, an edge dashed, a face muted or dashed, or a track dashed.
const HELD = [
  { state: 'button-default-held', control: 'button', look: 'edge' },
  { state: 'button-outline-held', control: 'button', look: 'edge' },
  { state: 'button-ghost-held', control: 'button', look: 'edge' },
  { state: 'button-tall-held', control: 'button', look: 'edge' },
  { state: 'button-round-held', control: 'button', look: 'muted face' },
  { state: 'button-round-outline-held', control: 'button', look: 'dashed face' },
  { state: 'button-round-ghost-held', control: 'button', look: 'dashed face' },
  { state: 'field-held', control: 'input', look: 'edge' },
  { state: 'input-held', control: 'input', look: 'edge' },
  { state: 'textarea-held', control: 'textarea', look: 'edge' },
  { state: 'textarea-held-tall', control: 'textarea', look: 'edge' },
  { state: 'native-select-held', control: 'select', look: 'edge' },
  { state: 'switch-held', control: '[role=switch]', look: 'track' },
  { state: 'switch-held-on', control: '[role=switch]', look: 'track' },
]

// Each control held by aria-disabled, which keeps its focus.
const ARIA_HELD = [
  { state: 'button-default-aria-held', control: 'button', look: 'edge' },
  { state: 'button-outline-aria-held', control: 'button', look: 'edge' },
  { state: 'button-ghost-aria-held', control: 'button', look: 'edge' },
  { state: 'button-round-aria-held', control: 'button', look: 'muted face' },
  { state: 'button-round-outline-aria-held', control: 'button', look: 'dashed face' },
  { state: 'button-round-ghost-aria-held', control: 'button', look: 'dashed face' },
  { state: 'switch-aria-held', control: '[role=switch]', look: 'track' },
  { state: 'share-round-waiting', control: 'a', look: 'dashed face' },
  { state: 'share-words-waiting', control: 'a', look: 'edge' },
]

// The share control's states: round, or with its words, to the share sheet
// and to a new tab; and, not ready, held with the spinner in its mark's
// place.
const SHARES = ['share-round', 'share-round-tab', 'share-words', 'share-words-tab']
const WAITING = ['share-round-waiting', 'share-words-waiting']

// The open menu, which sits outside the page's section, in a portal.
const OPENED = '[data-testid=kit-dropdown-menu-opened]'

// The fields in error.
const ERRORS = [['input-error', 'input'], ['textarea-error', 'textarea'], ['native-select-error', 'select'], ['field-error', 'input']]

export default async function controls(kit) {
  const { page, check, state, press, tabTo, settle, shoot, shootAround, section } = kit
  const big = kit.mode.viewport.hasTouch && !kit.mode.chosen
  await page.evaluate(countPresses)
  const presses = async () => page.evaluate(() => window.kitPresses)
  const resetPresses = () => page.evaluate(() => (window.kitPresses = 0))

  // Focuses a control by the keyboard, holds its ring to the theme's, and
  // keeps a picture of its state so.
  async function focusByKeyboard(selector, shot) {
    await tabTo(selector)
    await settle()
    const ring = await page.evaluate(() => ({ ...window.kit.focusRing(), ring: window.kit.token('ring') }))
    check(`${selector}, focused by the keyboard, draws the theme's ring, 3 to 1 against what is behind it`,
      ring.style !== 'none' && ring.width >= 2 && ring.colour === ring.ring && ring.contrast >= 3, JSON.stringify(ring))
    await shoot(state(shot), `kit-${shot}-focused`)
  }

  // The held look of every held control, either way it is held.
  for (const held of [...HELD, ...ARIA_HELD]) {
    const problems = await page.$eval(`${state(held.state)} ${held.control}`, heldLook, held.look)
    check(`${held.state}: drawn held, ${held.look === 'edge' ? 'its edge dashed' : held.look === 'track' ? 'its track dashed' : `its face ${held.look.split(' ')[0]}`}, its words grey, and nothing faded`, problems.length === 0, problems.join(' | '))
  }
  const segments = await page.$eval(state('radio-group-held'), heldSegments)
  check('radio-group-held: drawn held, the pill dashed, every segment\'s words grey, the chosen one told by its fill alone, and nothing faded', segments.length === 0, segments.join(' | '))

  // A field in error: edged in red, twice.
  for (const [each, control] of ERRORS) {
    const edge = await page.$eval(`${state(each)} ${control}`, (field) => {
      const red = window.kit.token('destructive')
      const style = getComputedStyle(field)
      return { red, edge: style.borderTopColor, ring: style.boxShadow.includes(`${red} 0px 0px 0px 1px`) }
    })
    check(`${each}: edged twice in red`, edge.edge === edge.red && edge.ring, JSON.stringify(edge))
  }
  const said = await page.$eval(`${state('field-error')} [data-slot=field-error]`, fieldErrorLook)
  check("field-error: its sentence in red, after its icon in red at A's stroke of 1.75", said.length === 0, said.join(' | '))
  const selected = await page.$eval(`${state('native-select-rest')} select`, selectLook, 'rest')
  check("native-select-rest: the card's fill in the control's edge, a field's corner and height, its words 16 or more", selected.length === 0, selected.join(' | '))
  const chevrons = await page.$$eval(`${section} [data-slot=native-select-icon]`, (icons) => {
    const grey = window.kit.token('muted-foreground')
    return icons.map((icon) => ({ state: icon.closest('[data-testid]')?.dataset.testid, colour: getComputedStyle(icon).color, stroke: getComputedStyle(icon).strokeWidth, grey }))
  })
  check("every select's chevron is drawn in grey at A's stroke of 1.75", chevrons.length > 0 && chevrons.every((each) => each.colour === each.grey && each.stroke === '1.75px'), JSON.stringify(chevrons))

  // The words of every input, textarea and select: 16 points or more.
  const small = await page.$eval(section, (root) => [...root.querySelectorAll('input, textarea, select')].filter((field) => parseFloat(getComputedStyle(field).fontSize) < 16).map((field) => `${field.closest('[data-testid]')?.dataset.testid}: ${getComputedStyle(field).fontSize}`))
  check('the words of every input, textarea and select are 16 points or more', small.length === 0, small.join(' | '))

  const cdp = await page.createCDPSession()

  // A field's own sentence, no alert: drawn as the alert is, and heard as
  // its field's description, from Chrome's tree.
  const described = await page.$eval(`${state('field-error-described')} [data-slot=field-error]`, (error) => {
    const icon = getComputedStyle(error.querySelector('svg'))
    return { red: window.kit.token('destructive'), words: getComputedStyle(error).color, icon: icon.color, stroke: icon.strokeWidth, role: error.getAttribute('role'), alert: document.querySelector('[data-testid=kit-field-error] [data-slot=field-error]').getAttribute('role') }
  })
  const fieldNode = await cdp.send('Runtime.evaluate', { expression: `document.querySelector(${JSON.stringify(`${state('field-error-described')} input`)})` })
  const { nodes: [heardField] } = await cdp.send('Accessibility.getPartialAXTree', { objectId: fieldNode.result.objectId, fetchRelatives: false })
  const description = heardField?.description?.value ?? ''
  check("field-error-described: its sentence drawn as field-error's, no alert where field-error is one, and heard as its field's description",
    described.words === described.red && described.icon === described.red && described.stroke === '1.75px' && described.role === null && described.alert === 'alert' && description === 'Enter a name.',
    JSON.stringify({ ...described, description }))

  // Every switch is named by its words alone, as Chrome's accessibility
  // tree names it: its state word, drawn for the eye, is no part of it.
  const { result } = await cdp.send('Runtime.evaluate', { expression: `document.querySelector(${JSON.stringify(section)})` })
  const { nodes } = await cdp.send('Accessibility.queryAXTree', { objectId: result.objectId, role: 'switch' })
  const spoken = nodes.map((node) => node.name?.value ?? '')
  const words = await page.$$eval(`${section} [role=switch] [data-slot=switch-label]`, (labels) => labels.map((label) => label.textContent.trim()))
  check('every switch is named by its words alone, its state said once, by its role', spoken.length === words.length && spoken.length > 0 && spoken.every((name, at) => name === words[at]), `named ${JSON.stringify(spoken)}, words ${JSON.stringify(words)}`)

  // Every radio group has a name.
  const unnamed = await page.$eval(section, (root) => [...root.querySelectorAll('[role=radiogroup]')].filter((group) => {
    const by = (group.getAttribute('aria-labelledby') ?? '').split(/\s+/).filter(Boolean).map((id) => document.getElementById(id)?.textContent?.trim() ?? '').join('')
    return !(group.getAttribute('aria-label') ?? '').trim() && !by
  }).map((group) => group.closest('[data-testid]')?.dataset.testid))
  check('every radio group has a name', unnamed.length === 0, unnamed.join(', '))

  // No field is a group: a control with its label is named by the label,
  // and several controls are a FieldSet. Neither the markup nor Chrome's
  // accessibility tree holds a group in any field's state.
  for (const each of ['field-rest', 'field-error', 'field-held', 'field-horizontal', 'field-group']) {
    const { result: held } = await cdp.send('Runtime.evaluate', { expression: `document.querySelector(${JSON.stringify(state(each))})` })
    const { nodes: groups } = await cdp.send('Accessibility.queryAXTree', { objectId: held.objectId, role: 'group' })
    const roles = await page.$$eval(`${state(each)} [data-slot=field]`, (fields) => fields.map((field) => field.getAttribute('role')))
    check(`${each}: no field is a group, in its markup or in Chrome's tree`, groups.length === 0 && roles.length > 0 && roles.every((role) => role === null), JSON.stringify({ groups: groups.length, roles }))
  }

  // A control held by disabled: a press reaches nothing, gives it no focus,
  // and what is typed after does not reach it.
  for (const held of [...HELD, { state: 'radio-group-held', control: '[role=radio]' }]) {
    const selector = `${state(held.state)} ${held.control}`
    const before = await stateOf(page, selector)
    await page.evaluate(() => document.activeElement?.blur())
    await resetPresses()
    await press(selector)
    await page.keyboard.type('x')
    const after = await stateOf(page, selector)
    const pressed = await presses()
    check(`${held.state}, held by disabled, takes no press, no input and no focus`,
      !after.focused && after.value === before.value && after.checked === before.checked && pressed === 0,
      `before ${JSON.stringify(before)}, after ${JSON.stringify(after)}, presses ${pressed}`)
  }

  // A control held by aria-disabled: a press, Enter and Space reach
  // nothing, and it keeps its focus.
  for (const held of ARIA_HELD) {
    const selector = `${state(held.state)} ${held.control}`
    const before = await stateOf(page, selector)
    await resetPresses()
    await press(selector)
    await tabTo(selector)
    await page.keyboard.press('Enter')
    await page.keyboard.press('Space')
    await settle()
    const after = await stateOf(page, selector)
    const pressed = await presses()
    check(`${held.state}, held by aria-disabled, takes no press and no key, and keeps its focus`,
      after.focused && after.checked === before.checked && pressed === 0, `before ${JSON.stringify(before)}, after ${JSON.stringify(after)}, presses ${pressed}`)
  }

  // The keyboard's stops, from the page's start to its end: every control
  // but those held by disabled, and none of those.
  const states = await page.$$eval(`${section} [data-testid^=kit-]`, (each) => each.map((element) => element.dataset.testid))
  const stops = await tabStops(page, section)
  const heldStops = stops.filter((stop) => stop.held)
  check('the keyboard passes over every control held by disabled', heldStops.length === 0, JSON.stringify(heldStops))
  const heldByDisabled = new Set([...HELD, { state: 'radio-group-held' }].map((held) => `kit-${held.state}`))
  const reached = new Set(stops.map((stop) => stop.state))
  const unreached = states.filter((testid) => !heldByDisabled.has(testid) && !reached.has(testid))
  check('the keyboard reaches a control in every state not held by disabled', unreached.length === 0, unreached.join(', '))

  // Buttons: each kind pressed, and by Enter and by Space.
  for (const each of BUTTONS) {
    const button = `${state(each)} button`
    await resetPresses()
    await press(button)
    await focusByKeyboard(button, each)
    await page.keyboard.press('Enter')
    await page.keyboard.press('Space')
    const pressed = await presses()
    check(`the ${each.replace(/-/g, ' ')} takes a press, Enter and Space`, pressed === 3, `pressed ${pressed} times`)
  }

  // The small round button: the target of 44, its face the round outline's
  // at 24 in its middle, and its icon at 14.
  const smallRound = await page.$eval(`${state('button-round-small')} button`, smallRoundLook)
  check('button-round-small: a target of 44 whose face is the round outline\'s, the card under the theme\'s edge, 24 across in its middle, its icon 14', smallRound.length === 0, smallRound.join(' | '))

  // The ghosts that stand in a Bubble: the round one's face and the slim
  // one's alike 36 inside the target, and drawn as nothing at rest.
  for (const each of ['button-round-ghost', 'button-slim']) {
    const ghost = await page.$eval(`${state(each)} button`, ghostLook)
    check(`${each}: a target of 44 whose face of 36 is drawn as nothing at rest`, ghost.length === 0, ghost.join(' | '))
  }

  // The button round a figure: the target of 44, with nothing of its own
  // drawn at rest and the figure of 40 in its middle, its ring 2 off the
  // figure, as a round button's is off its face.
  await page.evaluate(() => document.activeElement?.blur())
  await settle()
  const figure = await page.$eval(`${state('button-figure')} button`, figureLook)
  check('button-figure: a round target of 44 that draws no fill, no edge and no shadow at rest, its figure in its middle', figure.length === 0, figure.join(' | '))
  await tabTo(`${state('button-figure')} button`)
  await settle()
  const about = await page.evaluate(() => {
    const box = document.activeElement.getBoundingClientRect()
    const held = document.activeElement.firstElementChild.getBoundingClientRect()
    const style = getComputedStyle(document.activeElement)
    const ground = window.kit.token('background')
    return {
      ring: held.left - box.left + window.kit.focusRing().offset,
      gap: [style.backgroundColor === ground, style.backgroundClip, parseFloat(style.borderTopLeftRadius) >= box.width / 2],
      contrast: window.kit.ratio(window.kit.parse(style.outlineColor), window.kit.parse(ground)),
    }
  })
  check("button-figure: its ring stands 2 off its figure, as a round button's stands off its face, the gap between them round and filled with the page's ground, against which the ring holds 3 to 1 over whatever passes under it",
    about.ring === 2 && about.gap[0] && about.gap[2] && about.contrast >= 3, JSON.stringify(about))
  // The gap as it is drawn, over a black ground and over a white one.
  const gaps = []
  for (const under of ['#000', '#fff']) {
    await page.$eval(state('button-figure'), (holder, under) => (holder.style.background = under), under)
    await settle()
    gaps.push(await gapPixel(page, `${state('button-figure')} button`))
  }
  await page.$eval(state('button-figure'), (holder) => (holder.style.background = ''))
  const wanted = await page.evaluate(() => window.kit.parse(window.kit.token('background')))
  check("button-figure, focused over black and over white: the gap inside its ring is drawn in the page's ground",
    gaps.every((pixel) => ['r', 'g', 'b'].every((part) => Math.abs(pixel[part] - wanted[part]) <= 2)), JSON.stringify({ gaps, wanted }))

  // The share control: each a link to a new tab, of its look, taken by a
  // press and by Enter, which the page's own listener stops, as the App
  // stops it where it shares the file, so that no tab opens here.
  await page.evaluate(countShares)
  for (const each of SHARES) {
    const link = `${state(each)} a`
    const round = each.startsWith('share-round')
    const drawn = await page.$eval(link, shareLook, round)
    check(`${each}: a link to the bytes in a new tab with no opener and no referrer, its mark hidden, ${round ? "a target of 44 whose face is the round outline's, the card under the theme's edge, 36 across, its mark 20" : "the outline pill on the card in the control's edge, 44 high at the least, its mark 16 before its words"}`,
      drawn.length === 0, drawn.join(' | '))
    await page.evaluate(() => (window.kitShares = 0))
    await press(link)
    await focusByKeyboard(link, each)
    await page.keyboard.press('Enter')
    const pressed = await page.evaluate(() => window.kitShares)
    check(`the ${each.replace(/-/g, ' ')} takes a press and Enter`, pressed === 2, `pressed ${pressed} times`)
  }
  for (const each of WAITING) {
    const link = `${state(each)} a`
    await page.evaluate(() => (window.kitShares = 0))
    await press(link)
    await tabTo(link)
    await page.keyboard.press('Enter')
    await settle()
    const waiting = await page.$eval(link, (control) => ({
      spinner: control.querySelector('[data-slot=spinner]') !== null,
      marks: control.querySelectorAll('svg').length,
      held: [control.getAttribute('aria-disabled'), control.getAttribute('aria-busy')],
      focused: document.activeElement === control,
      shares: window.kitShares,
    }))
    check(`${each}: not ready, the kit's spinner stands in its mark's place, it is held and busy, and it takes no press and no Enter, keeping its focus`,
      waiting.spinner && waiting.marks === 1 && waiting.held.join(' ') === 'true true' && waiting.focused && waiting.shares === 0, JSON.stringify(waiting))
  }
  const marks = await page.$$eval(SHARES.map((each) => `${state(each)} a svg`).join(', '), (drawn) => drawn.map((svg) => svg.innerHTML))
  check('the share control draws the share mark where it shares and another, the new tab\'s, where it opens one, the same with words or without',
    marks.length === 4 && marks[0] === marks[2] && marks[1] === marks[3] && marks[0] !== marks[1], JSON.stringify(marks.map((mark) => mark.length)))

  // The switch: drawn otherwise when on, and turned on and off.
  const off = await switchState(page, state('switch-off'))
  const on = await switchState(page, state('switch-on'))
  check('a switch on is drawn otherwise than one off, its track and its thumb',
    off.checked === 'false' && on.checked === 'true' && off.track !== on.track && off.thumb !== on.thumb && off.offset < on.offset,
    `off ${JSON.stringify(off)}, on ${JSON.stringify(on)}`)
  for (const [each, look] of [['switch-off', 'off'], ['switch-on', 'on'], ['switch-held', 'held']]) {
    const drawn = await page.$eval(state(each), switchLook, look)
    check(`${each}: drawn ${look} as A draws it, its words in the base size`, drawn.length === 0, drawn.join(' | '))
  }
  const heldOff = await switchState(page, state('switch-held'))
  const heldOn = await switchState(page, state('switch-held-on'))
  check('a held switch on is drawn otherwise than one off', heldOff.offset < heldOn.offset, `off ${JSON.stringify(heldOff)}, on ${JSON.stringify(heldOn)}`)
  const toggle = `${state('switch-off')} [role=switch]`
  await press(toggle)
  const pressedOn = await switchState(page, state('switch-off'))
  await press(toggle)
  const pressedOff = await switchState(page, state('switch-off'))
  check('a press turns the switch on, drawn as on, and off again',
    pressedOn.checked === 'true' && pressedOn.track === on.track && pressedOn.thumb === on.thumb && pressedOff.checked === 'false' && pressedOff.track === off.track,
    `on ${JSON.stringify(pressedOn)}, off ${JSON.stringify(pressedOff)}`)
  await focusByKeyboard(toggle, 'switch-off')
  await page.keyboard.press('Space')
  const spaceOn = await switchState(page, state('switch-off'))
  await page.keyboard.press('Enter')
  const enterOff = await switchState(page, state('switch-off'))
  check('Space turns the switch on and Enter off', spaceOn.checked === 'true' && enterOff.checked === 'false', `${spaceOn.checked}, then ${enterOff.checked}`)

  // The segments: the chosen one drawn otherwise, chosen by a press and by
  // the arrow keys.
  const radios = `${state('radio-group-rest')} [role=radio]`
  const looks = await page.$$eval(radios, (each) => each.map((radio) => {
    const style = getComputedStyle(radio)
    return { checked: radio.getAttribute('aria-checked'), look: `${style.backgroundColor} ${style.color} ${style.borderTopColor}` }
  }))
  const chosen = looks.filter((each) => each.checked === 'true')
  check('the chosen segment is drawn otherwise than the others',
    chosen.length === 1 && looks.filter((each) => each.checked === 'false').every((each) => each.look !== chosen[0].look), JSON.stringify(looks))
  await press(`${radios}:nth-child(3)`)
  const pressed = await chosenSegment(page, radios)
  await focusByKeyboard(radios, 'radio-group-rest')
  await page.keyboard.press('ArrowLeft')
  const left = await chosenSegment(page, radios)
  await page.keyboard.press('ArrowRight')
  const right = await chosenSegment(page, radios)
  check('a segment is chosen by a press, and by the arrow keys with the focus on it',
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
  check('the input takes words after a press and after Tab',
    afterPress.focused && afterPress.value === 'Pressed' && afterTab === 'Pressed and typed', `${JSON.stringify(afterPress)}, then "${afterTab}"`)
  await focusByKeyboard(`${state('field-rest')} input`, 'field-rest')
  await focusByKeyboard(`${state('field-error')} input`, 'field-error')

  // The textarea: words typed after a press, and after the keyboard's Tab;
  // at rest at the board's 5.5rem, with no words and with two lines; and
  // with twelve, stopped at eight lines with its padding and its edge, the
  // rest scrolled.
  const textarea = `${state('textarea-rest')} textarea`
  await press(textarea)
  await page.keyboard.type('Pressed')
  const pressedLines = await page.$eval(textarea, (field) => ({ value: field.value, focused: document.activeElement === field }))
  await page.evaluate(() => document.activeElement?.blur())
  await focusByKeyboard(textarea, 'textarea-rest')
  await page.keyboard.press('End')
  await page.keyboard.type(' and typed')
  const tabbedLines = await page.$eval(textarea, (field) => field.value)
  check('the textarea takes words after a press and after Tab',
    pressedLines.focused && pressedLines.value === 'Pressed' && tabbedLines === 'Pressed and typed', `${JSON.stringify(pressedLines)}, then "${tabbedLines}"`)
  await focusByKeyboard(`${state('textarea-error')} textarea`, 'textarea-error')

  // An input's and a textarea's words, set and their form sent in one
  // task, reach the form's owner.
  await page.$eval(state('textarea-form'), (form) => {
    for (const [field, words] of [['input', 'Set'], ['textarea', 'Set too']]) {
      const control = form.querySelector(field)
      control.value = words
      control.dispatchEvent(new Event('input'))
    }
    form.querySelector('form').requestSubmit()
  })
  await settle()
  const sentWords = await page.$eval(`${state('textarea-form')} output`, (output) => output.textContent)
  check('an input\'s and a textarea\'s words, set and their form sent in one task, reach the form\'s owner', sentWords === 'Set | Set too', `sent "${sentWords}"`)
  await page.evaluate(() => document.activeElement?.blur())
  const heights = await page.$eval(section, textareaHeights)
  check("the textarea rests at the board's 5.5rem, with no words and with two lines, and stops at eight lines with its padding and its edge, past which it scrolls; it has no grip",
    heights.rest === heights.resting && heights.filled === heights.resting && heights.tall === heights.stop && heights.scrolls && heights.grip === 'none', JSON.stringify(heights))

  // A held textarea of more lines than it shows still takes the pointer's
  // wheel, so that its lines can be read to their end.
  const heldTall = `${state('textarea-held-tall')} textarea`
  const middle = await page.$eval(heldTall, (field) => {
    field.scrollIntoView({ block: 'center' })
    field.scrollTop = 0
    const box = field.getBoundingClientRect()
    return { x: box.left + box.width / 2, y: box.top + box.height / 2 }
  })
  await page.mouse.move(middle.x, middle.y)
  await page.mouse.wheel({ deltaY: 120 })
  await page.waitForFunction((selector) => document.querySelector(selector).scrollTop > 0, { timeout: 2000 }, heldTall).catch(() => undefined)
  const wheeled = await page.$eval(heldTall, (field) => ({ held: field.disabled, below: field.scrollHeight - field.clientHeight, scrolled: field.scrollTop }))
  check('a held textarea of more lines than it shows scrolls them under the wheel', wheeled.held && wheeled.below > 0 && wheeled.scrolled > 0, JSON.stringify(wheeled))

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
  check('an option is chosen in the select by the keyboard, and after a press',
    typedChoice === 'Three' && pressedFocus && pressedChoice === 'Two', `typed "${typedChoice}", focused by the press ${pressedFocus}, then "${pressedChoice}"`)

  // A select whose owner takes no choice shows its owner's value again.
  const refusing = `${state('native-select-refused')} select`
  await tabTo(refusing)
  await page.keyboard.type('Th')
  await settle()
  const undone = await page.$eval(refusing, (field) => [field.value, field.dataset.refused])
  await page.evaluate(() => document.activeElement?.blur())
  check('native-select-refused: a choice its owner does not take is undone, and the select shows its owner\'s value', undone[0] === 'One' && undone[1] !== '0', JSON.stringify(undone))

  // Home and End on a segment choose the first and the last, as the
  // arrows choose the next, and the focus goes with the choice.
  const ends = `${state('radio-group-home-end')} [role=radio]`
  await tabTo(`${ends}[aria-checked=true]`)
  const at = () => page.$$eval(ends, (radios) => [radios.find((radio) => radio.getAttribute('aria-checked') === 'true')?.textContent.trim(), document.activeElement?.textContent.trim()])
  await page.keyboard.press('End')
  await settle()
  const atEnd = await at()
  await page.keyboard.press('Home')
  await settle()
  const atHome = await at()
  await page.evaluate(() => document.activeElement?.blur())
  check('radio-group-home-end: End chooses the last segment and Home the first, the focus on the one chosen', JSON.stringify([atEnd, atHome]) === JSON.stringify([['Three', 'Three'], ['One', 'One']]), JSON.stringify({ atEnd, atHome }))

  // A select given no value is the system's own: at rest its first option,
  // and a choice stays once the page draws it again.
  const plain = `${state('native-select-uncontrolled')} select`
  const atRest = await page.$eval(plain, (field) => field.value)
  await tabTo(plain)
  await page.keyboard.type('Th')
  await settle()
  const kept = await page.$eval(plain, (field) => [field.value, field.dataset.chosen])
  await page.evaluate(() => document.activeElement?.blur())
  check('native-select-uncontrolled: given no value, it shows its first option and keeps a choice once drawn again', atRest === 'One' && kept[0] === 'Three' && kept[1] !== '0', JSON.stringify({ atRest, kept }))

  // The menu: opened by a press, on top of the page, and a choice pressed;
  // then by Enter, and a choice made by the keys.
  const trigger = `${state('dropdown-menu-rest')} button`
  await page.keyboard.press('Escape')
  await focusByKeyboard(trigger, 'dropdown-menu-rest')
  await page.evaluate(() => document.activeElement?.blur())
  await press(trigger)
  await page.waitForSelector('[role=menu]', { visible: true })
  await settle()
  const opened = await page.evaluate(() => window.e2e.controls(document.querySelector('[role=menu]')).problems)
  check('every control of the open menu is 44 by 44 points at least', opened.length === 0, opened.join(' | '))
  const covered = await page.$$eval('[role=menu] [role=menuitemradio]', (items) => items.filter((item) => {
    const box = item.getBoundingClientRect()
    return !item.contains(document.elementFromPoint(box.left + box.width / 2, box.top + box.height / 2))
  }).map((item) => item.textContent.trim()))
  check('the open menu is drawn on top of the page', covered.length === 0, `covered: ${covered.join(', ')}`)
  await shootAround([state('dropdown-menu-rest'), OPENED], 'kit-dropdown-menu-opened')
  await press('[role=menu] [role=menuitemradio]::-p-text(Two)')
  await page.waitForSelector('[role=menu]', { hidden: true })
  const pressedItem = await page.$eval(trigger, (button) => button.textContent.trim())
  await tabTo(trigger)
  await page.keyboard.press('Enter')
  await page.waitForSelector('[role=menu]', { visible: true })
  await page.keyboard.press('End')
  await page.keyboard.press('Enter')
  await page.waitForSelector('[role=menu]', { hidden: true })
  const keyedItem = await page.$eval(trigger, (button) => button.textContent.trim())
  const focusBack = await page.$eval(trigger, (button) => document.activeElement === button)
  check('the menu opens by a press and by Enter, and takes a choice by a press and by the keys',
    pressedItem === 'Two' && keyedItem === 'Three' && focusBack, `pressed "${pressedItem}", keyed "${keyedItem}", focus back on its button ${focusBack}`)
  await press(trigger)
  await page.waitForSelector('[role=menu]', { visible: true })
  await settle()
  await shootAround([state('dropdown-menu-rest'), OPENED], 'kit-dropdown-menu-chosen')
  await page.keyboard.press('Escape')
  await page.waitForSelector('[role=menu]', { hidden: true })

  // The Settings index: each item a ghost pill of the index's width, 44
  // tall at least, its words at its start in the base size; the current one
  // marked, filled in the pale green, its words in the green and semibold;
  // a press marks the item pressed; and the keyboard's focus rings an item.
  const index = state('settings-index-rest')
  const marked = await page.$eval(index, indexLook, 'settings-index-first')
  check('settings-index-rest: ghost pills of the index\'s width, the current one marked and filled in the pale green, its words green and semibold', marked.length === 0, marked.join(' | '))
  await press(`${index} #settings-index-second`)
  const moved = await page.$eval(index, indexLook, 'settings-index-second')
  check('settings-index-rest: a press marks the item pressed as the current one, and it alone', moved.length === 0, moved.join(' | '))
  await press(`${index} #settings-index-first`)
  await focusByKeyboard(`${index} #settings-index-first`, 'settings-index-rest')
  await page.evaluate(() => document.activeElement?.blur())

  // On a phone, at twice the text size: no segment leaves its pill or the
  // window, and no chosen segment's fill crosses the pill's curved edge at
  // its corners.
  if (big) {
    await cdp.send('Page.setFontSizes', { fontSizes: { standard: 32, fixed: 26 } })
    await settle()
    const spilled = await page.$eval(section, (root) => {
      const found = []
      for (const group of root.querySelectorAll('[role=radiogroup]')) {
        const pill = group.getBoundingClientRect()
        const where = group.closest('[data-testid]')?.dataset.testid
        if (pill.left < -0.5 || pill.right > window.innerWidth + 0.5) found.push(`${where}: the pill runs from ${Math.round(pill.left)} to ${Math.round(pill.right)}`)
        for (const radio of group.querySelectorAll('[role=radio]')) {
          const box = radio.getBoundingClientRect()
          const words = radio.textContent.trim()
          if (box.left < pill.left - 0.5 || box.right > pill.right + 0.5) found.push(`${where}: "${words}" runs from ${Math.round(box.left)} to ${Math.round(box.right)} in a pill to ${Math.round(pill.right)}`)
          if (radio.scrollWidth > radio.clientWidth + 0.5) found.push(`${where}: "${words}" is wider than its segment`)
        }
      }
      return { found, root: getComputedStyle(document.documentElement).fontSize }
    })
    check('at twice the text size, no segment leaves its pill or the window', spilled.root === '32px' && spilled.found.length === 0, JSON.stringify(spilled))
    const crossing = []
    for (const group of await page.$$(`${section} [role=radiogroup]`)) crossing.push(...(await group.evaluate(chosenOutsideCurve)))
    check('at twice the text size, no chosen segment\'s fill crosses its pill\'s edge at the corners', crossing.length === 0, crossing.join(' | '))
    await shoot(state('radio-group-rest'), 'kit-radio-group-rest-large')
    await shoot(state('field-set-label'), 'kit-field-set-label-large')
    await cdp.send('Page.setFontSizes', { fontSizes: { standard: 16, fixed: 13 } })
    await settle()
  }
  await cdp.detach()
}

// The Settings index, under the element given, with the item of the id
// given as the current one: each item a ghost pill of the index's width,
// 44 tall at least, its words at its start, 16 in, in the base size; the current
// one marked, filled in the pale green, its words green and semibold; the
// others bare, their words in the text's colour.
export function indexLook(root, current) {
  const { colour, themed } = window.e2e
  const problems = []
  const nav = root.matches('nav') ? root : root.querySelector('nav')
  const width = nav.getBoundingClientRect().width
  const base = getComputedStyle(document.documentElement).fontSize
  for (const item of nav.querySelectorAll('button')) {
    const style = getComputedStyle(item)
    const box = item.getBoundingClientRect()
    const name = item.textContent.trim()
    const now = item.id === current
    if ((item.getAttribute('aria-current') === 'location') !== now) problems.push(`${name} ${now ? 'not marked' : 'marked'} current`)
    if (item.dataset.variant !== 'ghost') problems.push(`${name} of the variant ${item.dataset.variant}`)
    if (box.height < 44 || Math.abs(box.width - width) > 0.5) problems.push(`${name} ${box.width} by ${box.height} in an index ${width} wide`)
    const range = document.createRange()
    range.selectNodeContents(item)
    const start = range.getBoundingClientRect().left - box.left
    if (Math.abs(start - parseFloat(style.paddingLeft) - parseFloat(style.borderLeftWidth)) > 0.5 || style.paddingLeft !== `${4 * parseFloat(themed('width', '--spacing'))}px` || style.fontSize !== base) problems.push(`${name}'s words ${start} from its start, padded ${style.paddingLeft}, at ${style.fontSize}`)
    const meant = now ? [colour('primary-subtle'), colour('primary-text'), '600'] : ['rgba(0, 0, 0, 0)', colour('foreground'), '500']
    const drawn = [style.backgroundColor, style.color, style.fontWeight]
    if (drawn.join() !== meant.join()) problems.push(`${name} filled ${drawn[0]}, its words ${drawn[1]} at ${drawn[2]}, where the theme gives ${meant.join(', ')}`)
    if (style.borderTopColor !== 'rgba(0, 0, 0, 0)') problems.push(`${name} edged ${style.borderTopColor}`)
  }
  return problems
}

// Runs in the page, on a switch or what holds one, for the kit's page and
// the App's screens alike, by the look given: off, its track the muted
// fill in the control's edge and its thumb grey; on, its track her green
// in the green's edge and its thumb light; held, its track dashed and bare,
// its thumb in the control's edge and its words grey; focused, the theme's
// ring round the row. Its words are the base size, its state word, where
// it has one, grey, and the row a target tall, or as tall as its words
// where they wrap.
export function switchLook(root, look) {
  const { colour, themed } = window.e2e
  const problems = []
  const row = root.matches('[role=switch]') ? root : root.querySelector('[role=switch]')
  const style = getComputedStyle(row)
  if (look === 'focused') {
    const ring = `${style.outlineWidth} ${style.outlineStyle} ${style.outlineColor}`
    if (document.activeElement !== row || ring !== `3px solid ${colour('ring')}`) problems.push(`the switch, focused: ${document.activeElement === row ? ring : 'not focused'}`)
    return problems
  }
  const track = getComputedStyle(row.querySelector('[data-slot=switch-track]'))
  const thumb = getComputedStyle(row.querySelector('[data-slot=switch-thumb]'))
  const words = getComputedStyle(row.querySelector('[data-slot=switch-label]'))
  const said = row.querySelector('[data-slot=switch-state]')
  const found = {
    checked: row.getAttribute('aria-checked'),
    track: [track.backgroundColor, `${track.borderTopWidth} ${track.borderTopStyle} ${track.borderTopColor}`],
    thumb: thumb.backgroundColor,
    words: [words.fontSize, words.color],
    state: said ? getComputedStyle(said).color : null,
    height: style.height,
  }
  const base = getComputedStyle(document.documentElement).fontSize
  const grey = said ? colour('muted-foreground') : null
  // A target tall, or as tall as its words where they wrap.
  const target = `${Math.max(parseFloat(themed('height', '--spacing-target')), row.querySelector('[data-slot=switch-label]').getBoundingClientRect().height)}px`
  const wanted = {
    off: { checked: 'false', track: [colour('muted'), `1px solid ${colour('input')}`], thumb: colour('muted-foreground'), words: [base, colour('foreground')], state: grey, height: target },
    on: { checked: 'true', track: [colour('primary'), `1px solid ${colour('primary-edge')}`], thumb: colour('primary-foreground'), words: [base, colour('foreground')], state: grey, height: target },
    held: { checked: 'false', track: ['rgba(0, 0, 0, 0)', `1px dashed ${colour('input')}`], thumb: colour('input'), words: [base, colour('muted-foreground')], state: grey, height: target },
  }
  if (JSON.stringify(found) !== JSON.stringify(wanted[look])) problems.push(`the switch, ${look}: ${JSON.stringify(found)}, where A gives ${JSON.stringify(wanted[look])}`)
  return problems
}

// Runs in the page, on a system select, for the kit's page and the App's
// screens alike, by the look given: at rest, the card's fill in the
// control's plain edge with no ring, a field's corner and its height, a
// target's where it is small, and its words 16 or more; focused by the
// keyboard, the theme's ring round it.
export function selectLook(select, look) {
  const { colour, themed } = window.e2e
  const style = getComputedStyle(select)
  if (look === 'focused') {
    const ring = `${style.outlineWidth} ${style.outlineStyle} ${style.outlineColor}`
    return document.activeElement === select && ring === `3px solid ${colour('ring')}` ? [] : [`${select.id || 'a select'}, focused: ${document.activeElement === select ? ring : 'not focused'}`]
  }
  const found = [style.backgroundColor, `${style.borderTopWidth} ${style.borderTopStyle} ${style.borderTopColor}`, style.boxShadow, style.borderTopLeftRadius, style.height, parseFloat(style.fontSize) >= 16]
  const wanted = [colour('card'), `1px solid ${colour('input')}`, 'none', themed('border-top-left-radius', '--radius-field'), themed('height', select.dataset.size === 'sm' ? '--spacing-target' : '--spacing-field'), true]
  return JSON.stringify(found) === JSON.stringify(wanted) ? [] : [`${select.id || 'a select'} at rest: ${JSON.stringify(found)}, where A gives ${JSON.stringify(wanted)}`]
}

// Runs in the page, on a field's error, for the kit's page and the App's
// screens alike: its sentence in red and medium, after its icon in red at
// A's stroke of 1.75.
export function fieldErrorLook(error) {
  const { colour } = window.e2e
  const red = colour('destructive')
  const icon = getComputedStyle(error.querySelector('svg'))
  const found = [getComputedStyle(error).color, getComputedStyle(error).fontWeight, icon.color, icon.strokeWidth]
  return JSON.stringify(found) === JSON.stringify([red, '500', red, '1.75px']) ? [] : [`a field's error: ${JSON.stringify(found)}`]
}

// Runs in the page: counts each press of a share control's link, as
// window.kitShares, and stops the link.
function countShares() {
  window.kitShares = 0
  document.addEventListener('click', (event) => {
    if (!(event.target instanceof Element) || !event.target.closest('[data-testid^=kit-share] a')) return
    event.preventDefault()
    window.kitShares += 1
  })
}

// Runs in the page, on a share control: what is not drawn as a link to a
// new tab with no opener and no referrer, its mark hidden; round, as the
// target of 44 with the round outline's face of 36 and a mark of 20; or as
// the outline pill, 44 high at the least, with its mark of 16 before its
// words.
function shareLook(link, round) {
  const kit = window.kit
  const problems = []
  if (!link.getAttribute('href') || link.getAttribute('target') !== '_blank' || link.getAttribute('rel') !== 'noopener noreferrer') problems.push(`its link ${link.getAttribute('href')} ${link.getAttribute('target')} ${link.getAttribute('rel')}`)
  const mark = link.querySelector('svg')
  if (mark.getAttribute('aria-hidden') !== 'true') problems.push('its mark is heard')
  const box = link.getBoundingClientRect()
  const icon = mark.getBoundingClientRect()
  if (round) {
    const face = getComputedStyle(link, '::before')
    if (Math.abs(box.width - 44) > 0.5 || Math.abs(box.height - 44) > 0.5) problems.push(`its target ${box.width} by ${box.height}`)
    if (Math.abs(parseFloat(face.width) - 36) > 0.5 || Math.abs(parseFloat(face.height) - 36) > 0.5 || face.top !== '4px' || face.left !== '4px') problems.push(`its face ${face.width} by ${face.height} at ${face.left}, ${face.top}`)
    if (face.backgroundColor !== kit.token('card') || face.borderTopColor !== kit.token('border')) problems.push(`its face ${face.backgroundColor} under ${face.borderTopColor}`)
    if (Math.abs(icon.width - 20) > 0.5) problems.push(`its mark ${icon.width} across`)
  } else {
    const style = getComputedStyle(link)
    const said = [...link.childNodes].find((node) => node.nodeType === Node.TEXT_NODE && node.textContent.trim())
    const words = document.createRange()
    if (said) words.selectNodeContents(said)
    if (box.height < 43.5) problems.push(`its height ${box.height}`)
    if (style.backgroundColor !== kit.token('card') || style.borderTopColor !== kit.token('input')) problems.push(`its fill ${style.backgroundColor} in ${style.borderTopColor}`)
    if (Math.abs(icon.width - 16) > 0.5) problems.push(`its mark ${icon.width} across`)
    if (!said || words.getBoundingClientRect().left < icon.right) problems.push('its words not after its mark')
  }
  return problems
}

// Runs in the page: counts each press that reaches the page from a button,
// as window.kitPresses.
function countPresses() {
  window.kitPresses = 0
  document.addEventListener('click', (event) => {
    if (event.target instanceof Element && event.target.closest('button')) window.kitPresses += 1
  })
}

// Runs in the page, on a held control: what is not drawn as a held control
// of its kind is drawn.
function heldLook(control, look) {
  const kit = window.kit
  const grey = kit.token('muted-foreground')
  const edge = kit.token('input')
  const fill = kit.token('muted')
  const clear = (colour) => kit.parse(colour).a === 0
  const problems = kit.faded(control)
  const style = getComputedStyle(control)
  const face = getComputedStyle(control, '::before')
  const words = getComputedStyle(look === 'track' ? control.querySelector('[data-slot=switch-label]') : control).color
  if (words !== grey) problems.push(`its words in ${words}, not ${grey}`)
  if (look === 'edge') {
    if (style.borderTopStyle !== 'dashed' || style.borderTopColor !== edge) problems.push(`its edge ${style.borderTopStyle} ${style.borderTopColor}`)
    if (!clear(style.backgroundColor)) problems.push(`its fill ${style.backgroundColor}`)
  }
  if (look === 'muted face' && (face.backgroundColor !== fill || !clear(face.borderTopColor))) problems.push(`its face ${face.backgroundColor}, edged ${face.borderTopColor}`)
  if (look.endsWith('face') && kit.shadowed(face.boxShadow)) problems.push(`its face shadowed ${face.boxShadow}`)
  if (look === 'dashed face' && (face.borderTopStyle !== 'dashed' || face.borderTopColor !== edge || !clear(face.backgroundColor))) {
    problems.push(`its face ${face.backgroundColor}, edged ${face.borderTopStyle} ${face.borderTopColor}`)
  }
  if (look === 'track') {
    const track = getComputedStyle(control.querySelector('[data-slot=switch-track]'))
    const thumb = getComputedStyle(control.querySelector('[data-slot=switch-thumb]')).backgroundColor
    if (track.borderTopStyle !== 'dashed' || !clear(track.backgroundColor)) problems.push(`its track ${track.backgroundColor}, edged ${track.borderTopStyle}`)
    if (thumb !== edge) problems.push(`its thumb ${thumb}, not ${edge}`)
  }
  return problems
}

// Runs in the page, on the held segments' state: what is not drawn as held
// segments are is drawn.
function heldSegments(state) {
  const kit = window.kit
  const grey = kit.token('muted-foreground')
  const fill = kit.token('muted')
  const clear = (colour) => kit.parse(colour).a === 0
  const group = state.querySelector('[role=radiogroup]')
  const radios = [...group.querySelectorAll('[role=radio]')]
  const problems = [...kit.faded(group)]
  if (getComputedStyle(group).borderTopStyle !== 'dashed') problems.push(`the pill edged ${getComputedStyle(group).borderTopStyle}`)
  const chosen = radios.filter((radio) => radio.getAttribute('aria-checked') === 'true')
  if (chosen.length !== 1) problems.push(`${chosen.length} chosen`)
  for (const radio of radios) {
    const style = getComputedStyle(radio)
    const words = radio.textContent.trim()
    problems.push(...kit.faded(radio).map((each) => `${words}: ${each}`))
    if (style.color !== grey) problems.push(`${words} in ${style.color}`)
    if (!clear(style.borderTopColor)) problems.push(`${words} edged ${style.borderTopColor}`)
    const meant = chosen.includes(radio) ? fill : null
    if (meant ? style.backgroundColor !== meant : !clear(style.backgroundColor)) problems.push(`${words} filled ${style.backgroundColor}`)
  }
  return problems
}

// Runs in the page, on a radio group: each chosen segment whose fill
// crosses the pill's curved edge, read from their boxes and their corners'
// radii. A point on the segment's corner arc must lie inside the pill's
// inner corner: the pill's box less its edge, with its radius less its
// edge.
function chosenOutsideCurve(group) {
  const pill = group.getBoundingClientRect()
  const style = getComputedStyle(group)
  const edge = parseFloat(style.borderTopWidth)
  const inner = { left: pill.left + edge, top: pill.top + edge, right: pill.right - edge, bottom: pill.bottom - edge }
  const curve = Math.max(0, Math.min(parseFloat(style.borderTopLeftRadius), pill.height / 2, pill.width / 2) - edge)
  const inside = (x, y) => {
    const cx = Math.min(Math.max(x, inner.left + curve), inner.right - curve)
    const cy = Math.min(Math.max(y, inner.top + curve), inner.bottom - curve)
    return Math.hypot(x - cx, y - cy) <= curve + 0.5 && x >= inner.left - 0.5 && x <= inner.right + 0.5 && y >= inner.top - 0.5 && y <= inner.bottom + 0.5
  }
  const found = []
  for (const radio of group.querySelectorAll('[role=radio][aria-checked=true]')) {
    const box = radio.getBoundingClientRect()
    const radius = Math.min(parseFloat(getComputedStyle(radio).borderTopLeftRadius), box.height / 2, box.width / 2)
    const corners = [
      [box.left + radius, box.top + radius, Math.PI, 1.5 * Math.PI],
      [box.right - radius, box.top + radius, 1.5 * Math.PI, 2 * Math.PI],
      [box.right - radius, box.bottom - radius, 0, 0.5 * Math.PI],
      [box.left + radius, box.bottom - radius, 0.5 * Math.PI, Math.PI],
    ]
    for (const [cx, cy, from, to] of corners) {
      for (let step = 0; step <= 8; step += 1) {
        const angle = from + ((to - from) * step) / 8
        const x = cx + radius * Math.cos(angle)
        const y = cy + radius * Math.sin(angle)
        if (!inside(x, y)) {
          found.push(`${group.closest('[data-testid]')?.dataset.testid}: "${radio.textContent.trim()}" at ${Math.round(x)}, ${Math.round(y)}`)
          break
        }
      }
    }
  }
  return found
}

// Runs in the page, on the controls' section: the height of each textarea
// that the check of its heights reads, and the heights the theme gives, at
// rest, 22 of its steps, and at its stop, eight lines of the field's words,
// its padding and its edge.
function textareaHeights(root) {
  const field = (name) => root.querySelector(`[data-testid=kit-textarea-${name}] textarea`)
  const step = parseFloat(window.e2e.themed('height', '--spacing'))
  const tall = field('tall')
  const style = getComputedStyle(tall)
  const stop = 8 * parseFloat(style.lineHeight) + parseFloat(style.paddingTop) + parseFloat(style.paddingBottom) + parseFloat(style.borderTopWidth) + parseFloat(style.borderBottomWidth)
  return {
    rest: field('rest').offsetHeight,
    filled: field('filled').offsetHeight,
    tall: tall.offsetHeight,
    resting: Math.round(22 * step),
    stop: Math.round(stop),
    scrolls: tall.scrollHeight > tall.clientHeight,
    grip: style.resize,
  }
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

// Each place the keyboard stops, Tab after Tab from the start of the
// section to past its end: the state it is in, and whether it is held by
// disabled.
async function tabStops(page, section) {
  await page.$eval(section, (root) => {
    root.tabIndex = -1
    root.focus({ preventScroll: true })
  })
  const stops = []
  for (let step = 0; step < 120; step += 1) {
    await page.keyboard.press('Tab')
    const stop = await page.$eval(section, (root) => {
      const at = document.activeElement
      if (!at || !root.contains(at) || at === root) return null
      return { state: at.closest('[data-testid^=kit-]')?.dataset.testid ?? null, what: at.tagName.toLowerCase(), held: at.matches(':disabled') }
    })
    if (!stop) break
    stops.push(stop)
  }
  await page.$eval(section, (root) => root.removeAttribute('tabindex'))
  return stops
}

// How a switch is drawn, once settled: whether it is checked, its track's
// fill and edge, its thumb's fill, and how far the thumb sits from the
// track's start.
async function switchState(page, where) {
  await page.evaluate(() => window.kit.settle())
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
  await page.evaluate(() => window.kit.settle())
  return page.$$eval(radios, (each) => ({
    chosen: each.find((radio) => radio.getAttribute('aria-checked') === 'true')?.textContent.trim() ?? null,
    focused: each.find((radio) => radio === document.activeElement)?.textContent.trim() ?? null,
  }))
}

// Runs in the page, on a ghost button for a Bubble: what is not drawn as a
// target of 44 with a face of 36, its ::before where it is round and what
// its clear edge leaves of it where it is slim, with no ground and no edge.
function ghostLook(button) {
  const problems = []
  const clear = 'rgba(0, 0, 0, 0)'
  const own = getComputedStyle(button)
  const before = getComputedStyle(button, '::before')
  const round = button.dataset.size === 'round'
  const face = round ? before : own
  const height = round ? parseFloat(before.height) : button.clientHeight
  if (Math.abs(button.getBoundingClientRect().height - 44) > 0.5) problems.push(`its target ${button.getBoundingClientRect().height} high`)
  if (Math.abs(height - 36) > 0.5) problems.push(`its face ${height} high`)
  if (own.backgroundColor !== clear || face.backgroundColor !== clear || face.borderTopColor !== clear) problems.push(`its face ${own.backgroundColor} ${face.backgroundColor} under ${face.borderTopColor}`)
  if (!round && own.backgroundClip !== 'padding-box') problems.push(`its ground over its ${own.backgroundClip}`)
  return problems
}

// The colour drawn in the gap between a figure and its button's ring, half
// a point inside the button's side, at its middle.
async function gapPixel(page, selector) {
  const box = await (await page.$(selector)).boundingBox()
  const data = await page.screenshot({ encoding: 'base64', clip: { x: box.x + 0.5, y: box.y + box.height / 2, width: 1, height: 1 } })
  return page.evaluate(async (data) => {
    const bytes = Uint8Array.from(atob(data), (letter) => letter.charCodeAt(0))
    const image = await createImageBitmap(new Blob([bytes], { type: 'image/png' }))
    const canvas = new OffscreenCanvas(image.width, image.height)
    const drawing = canvas.getContext('2d')
    drawing.drawImage(image, 0, 0)
    const [r, g, b] = drawing.getImageData(0, 0, 1, 1).data
    return { r, g, b }
  }, data)
}

// Runs in the page, on the button round a figure: what it draws of its
// own, and where its figure stands in it.
function figureLook(button) {
  const problems = []
  const style = getComputedStyle(button)
  const box = button.getBoundingClientRect()
  const held = button.firstElementChild.getBoundingClientRect()
  if (box.width !== 44 || box.height !== 44) problems.push(`${box.width} by ${box.height}`)
  if (style.borderTopWidth !== '0px') problems.push(`an edge of ${style.borderTopWidth}`)
  if (window.kit.parse(style.backgroundColor).a !== 0) problems.push(`filled ${style.backgroundColor}`)
  if (window.kit.shadowed(style.boxShadow)) problems.push(`shadowed ${style.boxShadow}`)
  if (getComputedStyle(button, '::before').content !== 'none') problems.push('a face of its own')
  if (held.left - box.left !== 2 || box.right - held.right !== 2 || held.top - box.top !== 2 || box.bottom - held.bottom !== 2) problems.push('its figure is not in its middle')
  return problems
}

// Runs in the page, on the small round button: what is not drawn as its
// target of 44 and its face of 24, the round outline's, in its middle.
function smallRoundLook(button) {
  const kit = window.kit
  const problems = []
  const box = button.getBoundingClientRect()
  const face = getComputedStyle(button, '::before')
  const icon = button.querySelector('svg').getBoundingClientRect()
  if (Math.abs(box.width - 44) > 0.5 || Math.abs(box.height - 44) > 0.5) problems.push(`its target ${box.width} by ${box.height}`)
  if (Math.abs(parseFloat(face.width) - 24) > 0.5 || Math.abs(parseFloat(face.height) - 24) > 0.5 || face.top !== '10px' || face.left !== '10px') problems.push(`its face ${face.width} by ${face.height} at ${face.left}, ${face.top}`)
  if (face.backgroundColor !== kit.token('card') || face.borderTopColor !== kit.token('border')) problems.push(`its face ${face.backgroundColor} under ${face.borderTopColor}`)
  if (Math.abs(icon.width - 14) > 0.5) problems.push(`its icon ${icon.width} across`)
  return problems
}
