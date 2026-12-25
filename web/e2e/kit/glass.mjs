// The kit's glass page, kit/pages/glass.vue, driven by e2e/kit.mjs in each of
// its modes. A glass's look is read from computed style against the theme:
// its tint, what it does to what passes beneath it, its edge and its
// corners, as tall as a control's target and no wider than what it holds.
// Its words hold 4.5 to 1, and a control's mark 3 to 1, on a fill of amber
// and held as well, over black and over white, read from pixels with the
// words and the marks taken off; so do those of each control under the
// pointer, where the device has one, and of each while it is pressed, the
// one filled with amber keeping its fill, while one held lights for neither;
// and the circle of an initial holds
// 3 to 1 against the glass it lies on. Its edge is seen, a dark line all
// round and a bright one along the top, over grey and over the page itself,
// and where more contrast is asked for it is a line in the text's colour,
// which holds 3 to 1 there. A control in one draws nothing of its own
// at rest, and focused it is filled with the page's ground, on which its
// ring holds 3 to 1 over black and over white. The scroll edge lets no
// letter of what passes be read, but in the theme's top-foot at its foot, of
// whatever size that is. glassLook is
// exported, and the drives of the App read its glasses by it.

import { edgeDrawn, inksBack, inksOff, leastRound, leastUnder, lineSeen, ringSeen, sharpest } from '../pixels.mjs'
import { askedOfGlass } from '../unasked.mjs'

const STATES = ['glass-named', 'glass-named-long', 'glass-controls', 'glass-control', 'glass-words', 'glass-spinner']
const two = (value) => Math.round(value * 100) / 100

export default async function glass(kit) {
  const { page, check, state, tabTo, settle, shoot } = kit

  // What `read` gives over black and then over white, laid beneath the
  // glass of a state, in one list.
  async function overBoth(each, read) {
    const under = `${state(each)} [data-testid=under]`
    const found = []
    for (const over of ['black', 'white']) {
      await page.$eval(under, (ground, over) => ground.style.setProperty('background-color', over), over)
      found.push(...(await read()).map((one) => ({ ...one, over })))
    }
    await page.$eval(under, (ground) => ground.style.removeProperty('background-color'))
    return found
  }
  // The words and the marks of a state's glass, less than they are held to
  // over either.
  async function short(each) {
    const selector = `${state(each)} [data-slot=glass]`
    await page.$eval(selector, (element) => element.scrollIntoView({ block: 'center' }))
    const inks = await inksOff(page, selector)
    const least = await overBoth(each, () => leastUnder(page, inks))
    await inksBack(page, selector)
    return { read: least.length, short: least.filter((ink) => !(ink.ratio >= ink.held)).map((ink) => `${ink.name} ${ink.ratio.toFixed(2)} over ${ink.over}`), least }
  }
  const say = (each, how, least) => console.log(`  ${kit.mode.name}: ${each}${how}, ${least.map((ink) => `${ink.name} ${ink.ratio.toFixed(2)} over ${ink.over}`).join(', ')}`)

  for (const each of STATES) {
    const look = await page.$$eval(`${state(each)} [data-slot=glass]`, glassLook)
    check(`${each}: the theme's tint at the glass's strength over what is beneath it, softened, in the glass's edge, round at its ends, as tall as a target and as wide as what it holds, each control in it drawing nothing of its own at rest`, look.length === 0, look.join(' | '))

    const found = await short(each)
    check(`${each}: over black and over white, its words hold 4.5 to 1 and its marks 3 to 1`, found.read >= 2 && found.short.length === 0, `${found.read} read; ${found.short.join(' | ')}`)
    say(each, '', found.least)
  }

  // The circle of an initial, against the glass round it.
  const circle = `${state('glass-named')} [data-testid=agent-portrait]`
  await page.$eval(circle, (part) => part.scrollIntoView({ block: 'center' }))
  const circles = await overBoth('glass-named', async () => [{ ratio: two(await leastRound(page, circle)) }])
  check('glass-named: over black and over white, the circle of an initial holds 3 to 1 against the glass', circles.length === 2 && circles.every(({ ratio }) => ratio >= 3), JSON.stringify(circles))
  console.log(`  ${kit.mode.name}: the circle of an initial, ${circles.map(({ ratio, over }) => `${ratio} over ${over}`).join(', ')}`)

  // The edge, over the page's own ground and over a grey half way between
  // black and white.
  const edges = {}
  for (const [over, colour] of [['the page', 'var(--color-background)'], ['grey', '#808080']]) {
    await page.$eval(`${state('glass-words')} [data-testid=under]`, (ground, colour) => ground.style.setProperty('background-color', colour), colour)
    await page.$eval(state('glass-words'), (element) => element.scrollIntoView({ block: 'center' }))
    edges[over] = await edgeDrawn(page, `${state('glass-words')} [data-slot=glass]`)
  }
  await page.$eval(`${state('glass-words')} [data-testid=under]`, (ground) => ground.style.removeProperty('background-color'))
  check('the edge: a dark line all round, and a bright one along the upper edge, over grey, and one of the two seen as well over the page\'s own ground', edges.grey.dark >= 15 && edges.grey.bright >= 50 && Math.max(edges['the page'].dark, edges['the page'].bright) >= 30, JSON.stringify(edges))
  console.log(`  ${kit.mode.name}: the edge, in lightness of 255, ${Object.entries(edges).map(([over, { dark, bright }]) => `over ${over} ${dark} darker all round and ${bright} lighter along the top`).join('; ')}`)

  // The same where the glass is to hide what passes by its strength alone,
  // as the user asks for less transparency or for more contrast.
  const scheme = { name: 'prefers-color-scheme', value: kit.mode.scheme }
  const strengths = () => page.evaluate(() => ['glass', 'scroll-edge'].map((name) => parseFloat(getComputedStyle(document.documentElement).getPropertyValue(`--opacity-${name}`))))
  const rest = await strengths()
  for (const asked of [{ name: 'prefers-reduced-transparency', value: 'reduce' }, { name: 'prefers-contrast', value: 'more' }]) {
    await page.emulateMediaFeatures([scheme, asked])
    await settle()
    const strong = await strengths()
    const drawn = []
    for (const each of STATES) {
      const look = await page.$$eval(`${state(each)} [data-slot=glass]`, glassLook)
      const found = await short(each)
      drawn.push(...look, ...found.short.map((ink) => `${each}: ${ink}`), ...(found.read >= 2 ? [] : [`${each}: ${found.read} read`]))
    }
    const round = await overBoth('glass-named', async () => [{ ratio: two(await leastRound(page, circle)) }])
    check(`with ${asked.name}: ${asked.value}, the glass and the scroll edge are stronger, and over black and over white the words of every state hold 4.5 to 1, and the marks and the circle of an initial 3 to 1`,
      strong.every((strength, at) => strength > rest[at]) && drawn.length === 0 && round.every(({ ratio }) => ratio >= 3), `${rest} to ${strong}; ${drawn.join(' | ')}; ${JSON.stringify(round)}`)
  }

  // Where more contrast is asked for, the glass has the colour of the page's
  // own ground, and a line round it, in the text's colour, tells the two
  // apart.
  await page.emulateMediaFeatures([scheme, { name: 'prefers-contrast', value: 'more' }])
  await page.$eval(`${state('glass-words')} [data-testid=under]`, (ground) => ground.style.setProperty('background-color', 'var(--color-background)'))
  await page.$eval(state('glass-words'), (element) => element.scrollIntoView({ block: 'center' }))
  await settle()
  const lines = await page.$$eval(STATES.map((each) => `${state(each)} [data-slot=glass]`).join(), (glasses) => glasses.map((glass) => {
    const drawn = getComputedStyle(glass)
    return [`${drawn.outlineWidth} ${drawn.outlineStyle} ${drawn.outlineColor} at ${drawn.outlineOffset}`, `1px solid ${window.e2e.colour('foreground')} at -1px`]
  }))
  const seen = await lineSeen(page, `${state('glass-words')} [data-slot=glass]`)
  await shoot(state('glass-words'), 'kit-glass-words-more-contrast')
  await page.$eval(`${state('glass-words')} [data-testid=under]`, (ground) => ground.style.removeProperty('background-color'))
  check('with prefers-contrast: more, a line in the text\'s colour stands round every glass, just inside its edge, and over the page\'s own ground holds 3 to 1 against it and against the glass', lines.length === STATES.length && lines.every(([drawn, meant]) => drawn === meant) && seen >= 3, JSON.stringify({ lines: lines.filter(([drawn, meant]) => drawn !== meant), seen }))
  console.log(`  ${kit.mode.name}: with more contrast, the line round the glass ${seen} to 1 over the page`)
  await page.emulateMediaFeatures([scheme])
  await settle()

  // Each control under the pointer, whose hover is laid over the glass.
  if (await page.evaluate(() => matchMedia('(hover: hover)').matches)) {
    for (const each of STATES) {
      const controls = `${state(each)} [data-slot=glass] > [data-slot=button]`
      const count = (await page.$$(controls)).length
      const hovered = []
      for (let at = 1; at <= count; at += 1) {
        await page.$eval(state(each), (element) => element.scrollIntoView({ block: 'center' }))
        await page.hover(`${controls}:nth-child(${at})`)
        await settle()
        hovered.push(await short(each))
        if (at === 1) await shoot(state(each), `kit-${each}-hovered`)
      }
      await page.mouse.move(0, 0)
      await settle()
      check(`${each}: with each control under the pointer in turn, over black and over white, its words hold 4.5 to 1 and its marks 3 to 1`, count > 0 && hovered.every((one) => one.read > 0 && one.short.length === 0), hovered.flatMap((one) => one.short).join(' | '))
      const least = hovered.flatMap((one) => one.least).sort((one, other) => one.ratio / one.held - other.ratio / other.held)
      say(each, ' under the pointer, the least', least.slice(0, 1))
    }
  }

  // One held is no brighter under the pointer, nor for a press.
  const waiting = await page.$(`${state('glass-controls')} [aria-disabled=true]`)
  const faceOf = () => waiting.evaluate((button) => getComputedStyle(button, '::before').backgroundColor)
  await page.$eval(state('glass-controls'), (element) => element.scrollIntoView({ block: 'center' }))
  const faces = { rest: await faceOf() }
  const place = await waiting.boundingBox()
  await page.mouse.move(place.x + place.width / 2, place.y + place.height / 2)
  await settle()
  faces.over = await faceOf()
  await page.mouse.down()
  await settle()
  faces.pressed = await faceOf()
  await page.mouse.move(0, 0)
  await page.mouse.up()
  await settle()
  check('glass-controls: a held control draws nothing of its own under the pointer, nor pressed, as at rest', Object.values(faces).every((face) => face === 'rgba(0, 0, 0, 0)'), JSON.stringify(faces))

  // Each control while it is pressed, and let go of where it presses
  // nothing: what a press draws is laid over the glass too, but on a fill
  // of amber, which stays.
  for (const each of STATES) {
    const controls = `${state(each)} [data-slot=glass] > [data-slot=button]`
    const held = await page.$$(controls)
    const pressed = []
    for (const control of held) {
      const fill = () => control.evaluate((button) => getComputedStyle(button, '::before').backgroundColor)
      await page.$eval(state(each), (element) => element.scrollIntoView({ block: 'center' }))
      const amber = await page.evaluate(() => window.e2e.colour('warning-fill'))
      const filled = (await fill()) === amber
      const box = await control.boundingBox()
      await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2)
      await page.mouse.down()
      await settle()
      const active = await control.evaluate((button) => button.matches(':active'))
      pressed.push({ ...(await short(each)), active, kept: !filled || (await fill()) === amber, filled })
      await page.mouse.move(0, 0)
      await page.mouse.up()
      await settle()
    }
    check(`${each}: with each control pressed in turn, over black and over white, its words hold 4.5 to 1 and its marks 3 to 1, and a fill of amber stays`,
      pressed.length > 0 && pressed.every((one) => one.active && one.read > 0 && one.short.length === 0 && one.kept) && (each !== 'glass-controls' || pressed.some((one) => one.filled)), pressed.flatMap((one) => [...one.short, ...(one.kept ? [] : ['the amber went']), ...(one.active ? [] : ['not pressed'])]).join(' | '))
  }

  // Words of more letters than their place holds are cut, and the glass is
  // no wider than its place.
  const long = await page.$eval(`${state('glass-named-long')} [data-slot=glass]`, (glass) => {
    const place = glass.parentElement
    const style = getComputedStyle(place)
    const lines = [...glass.querySelectorAll('.truncate')]
    return { room: place.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight), width: glass.getBoundingClientRect().width, cut: lines.length === 2 && lines.every((line) => line.scrollWidth > line.clientWidth) }
  })
  check('glass-named-long: no wider than its place, its long name and its long line cut', long.width <= long.room + 0.5 && long.cut, JSON.stringify(long))

  // Each control in turn, focused by the keyboard: the ring is the theme's,
  // and the control's own ground inside it the page's, whatever passes.
  for (const each of STATES) {
    await tabTo(`${state(each)} [data-slot=button]`)
    const controls = (await page.$$(`${state(each)} [data-slot=button]`)).length
    const seen = []
    for (let at = 0; at < controls; at += 1) {
      if (at) await page.keyboard.press('Tab')
      await settle()
      seen.push(...(await overBoth(each, async () => [await ringSeen(page)])))
      if (!at) await shoot(state(each), `kit-${each}-focused`)
    }
    check(`${each}: each control, focused by the keyboard, draws the theme's ring, which holds 3 to 1 against what is on its inner side over black and over white`,
      seen.length === 2 * controls && seen.every((ring) => ring.drawn === 'the theme\'s' && ring.ratio >= 3), JSON.stringify(seen))
    const ground = await askedOfGlass(page, 'the ground inside a ring', check)
    ground(`${each}: on the inner side of each control's ring is the page's ground, over black and over white`, seen.filter((ring) => ring.onGround).length === 2 * controls, JSON.stringify(seen))
  }
  await page.evaluate(() => document.activeElement?.blur())

  // The scroll edge: words moved beneath it, a few points at a time, by a
  // line's height. Above the theme's top-foot, its last 9 points, no letter
  // is a tenth as sharp as it is below its foot, and so where that is given
  // other sizes, since the edge gives way by shares of it.
  const edge = await page.$eval(state('scroll-edge'), (holder) => {
    holder.scrollIntoView({ block: 'center' })
    const box = holder.querySelector('[data-testid=edge]').getBoundingClientRect()
    return { x: box.left + 24 + window.scrollX, y: box.top + window.scrollY, width: Math.min(box.width - 48, 280), height: box.height }
  })
  async function lettersOver(foot) {
    const letters = { foot, edge: 0, below: 0 }
    for (let up = 0; up < 24; up += 3) {
      await page.$eval(`${state('scroll-edge')} [data-testid=passing]`, (words, up) => (words.style.marginTop = `${-up}px`), up)
      letters.edge = Math.max(letters.edge, await sharpest(page, { ...edge, height: edge.height - foot }))
      letters.below = Math.max(letters.below, await sharpest(page, { ...edge, y: edge.y + edge.height, height: 48 }))
    }
    await page.$eval(`${state('scroll-edge')} [data-testid=passing]`, (words) => words.style.removeProperty('margin-top'))
    return letters
  }
  const unread = ({ edge, below }) => below > 100 && edge * 10 <= below
  const letters = await lettersOver(await page.evaluate(() => parseFloat(window.e2e.themed('width', '--spacing-top-foot'))))
  const noLetter = await askedOfGlass(page, 'the letters beneath an edge', check)
  noLetter('scroll-edge: no letter of what passes beneath it is a tenth as sharp, above its last 9 points, as it is below its foot', letters.foot === 9 && unread(letters), JSON.stringify(letters))
  console.log(`  ${kit.mode.name}: scroll-edge, a letter's sharpness ${letters.edge} above its last 9 points, ${letters.below} below its foot`)
  const others = []
  for (const foot of [4, 16]) {
    await page.evaluate((foot) => document.documentElement.style.setProperty('--spacing-top-foot', `${foot}px`), foot)
    others.push(await lettersOver(foot))
  }
  await page.evaluate(() => document.documentElement.style.removeProperty('--spacing-top-foot'))
  noLetter('scroll-edge: with a top-foot of 4 and of 16, no letter is a tenth as sharp above it either', others.every(unread), JSON.stringify(others))
}

// Runs in the page: each of the glasses given, against the theme: its tint
// at the glass's strength, over what passes beneath it, softened; the
// glass's edge and shadow, with no border; the control's corner; as tall as
// a control's target, and as wide as what it holds. Each control in it
// stands on it: of its variant, as tall as it is, and with no ground, no
// edge and no shadow of its own at rest, on its box or on its face, but a
// fill of the warning's amber.
export function glassLook(glasses) {
  const { colour, mixed, themed } = window.e2e
  const CLEAR = 'rgba(0, 0, 0, 0)'
  const problems = []
  for (const glass of glasses) {
    const named = [...glass.querySelectorAll('button, a')].map((control) => control.id || control.getAttribute('aria-label') || control.textContent.trim().slice(0, 20)).join(', ')
    const want = (what, found, wanted) => {
      if (found !== wanted) problems.push(`the glass round ${named}, ${what}: ${found}, where the theme gives ${wanted}`)
    }
    const own = getComputedStyle(glass)
    const box = glass.getBoundingClientRect()
    want('its tint', own.backgroundColor, mixed('glass', 'glass'))
    want('what is beneath it', own.backdropFilter, `blur(${themed('width', '--blur-glass')}) saturate(1.8)`)
    want('its border and its room', `${own.borderTopWidth} ${own.padding}`, '0px 0px')
    want('its corner', own.borderTopLeftRadius, themed('border-top-left-radius', '--radius-control'))
    if (!own.boxShadow.includes(themed('box-shadow', '--elevation-glass'))) problems.push(`the glass round ${named}, its edge: ${own.boxShadow}`)
    want('its height', box.height, parseFloat(themed('width', '--spacing-target')))
    const controls = [...glass.children]
    want('its width, less what it holds', Math.round((box.width - controls.reduce((sum, control) => sum + control.getBoundingClientRect().width, 0)) * 10) / 10, 0)
    for (const control of controls) {
      const on = getComputedStyle(control)
      const face = getComputedStyle(control, '::before')
      const round = face.content !== 'none'
      const filled = round && face.backgroundColor === colour('warning-fill')
      want('its control\'s variant', control.dataset.variant, 'glass')
      want('its control\'s height', control.getBoundingClientRect().height, box.height)
      want('its control\'s ground', on.backgroundColor, CLEAR)
      want('its control\'s border', on.borderTopWidth, '0px')
      if (round && !filled) want('its control\'s face', `${face.backgroundColor} under ${face.borderTopColor}`, `${CLEAR} under ${CLEAR}`)
    }
  }
  return problems
}
