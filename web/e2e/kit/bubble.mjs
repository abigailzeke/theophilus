// The kit's bubble page, kit/pages/bubble.vue, driven by e2e/kit.mjs in
// each of its modes. A bubble's look is read from computed style against
// the theme, and it takes no room: what it holds is as large with it as
// without. Its words hold 4.5 to 1, and a control's mark 3 to 1, in amber
// and held as well, over black and over white, read from pixels with the
// words and the marks taken off. A control in one is a target of 44 whose
// focus is drawn round the bubble's own face. bubblesLook is exported, and
// the drives of the App's top read its bubbles by it.

import { inksBack, inksOff, leastUnder } from '../pixels.mjs'

const STATES = ['bubble-words', 'bubble-words-long', 'bubble-control', 'bubble-control-words']

export default async function bubble(kit) {
  const { page, check, state, tabTo, settle, shoot } = kit

  for (const each of STATES) {
    const look = await page.$$eval(`${state(each)} [data-slot=bubble]`, bubblesLook)
    check(`${each}: a face of the card at the bubble's strength, blurring what is beneath, in the theme's edge and the control's elevation, round what it holds and taking no room`, look.length === 0, look.join(' | '))

    // Over black and over white, whichever the theme's inks bear less well.
    const place = `${state(each)} div:has(> [data-testid=under])`
    const lay = (over) => page.$eval(`${place} > [data-testid=under]`, (under, over) => (over ? under.style.setProperty('background-color', over) : under.style.removeProperty('background-color')), over)
    await page.$eval(place, (element) => element.scrollIntoView({ block: 'center' }))
    const inks = await inksOff(page, place)
    const least = []
    for (const over of ['black', 'white']) {
      await lay(over)
      least.push(...(await leastUnder(page, inks)).map((ink) => ({ ...ink, over })))
    }
    await lay(null)
    await inksBack(page, place)
    const short = least.filter((ink) => !(ink.ratio >= ink.held))
    check(`${each}: over black and over white, its words hold 4.5 to 1 and its marks 3 to 1`, least.length >= 4 && short.length === 0, `${least.length} read; ${short.map((ink) => `${ink.name} ${ink.ratio.toFixed(2)} over ${ink.over}`).join(' | ')}`)
  }

  // A long name is cut and a long line wraps, neither past its place.
  const long = await page.$eval(`${state('bubble-words-long')} [data-slot=bubble]`, (words) => {
    const place = words.parentElement
    const style = getComputedStyle(place)
    const [name, line] = words.children
    return { room: place.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight), width: words.getBoundingClientRect().width, cut: name.scrollWidth > name.clientWidth, wraps: line.getBoundingClientRect().height > parseFloat(getComputedStyle(line).lineHeight) }
  })
  check('bubble-words-long: no wider than its place, its long name cut and its long line wrapped', long.width <= long.room + 0.5 && long.cut && long.wraps, JSON.stringify(long))

  // Each control, focused by the keyboard, draws the theme's ring 2 off the
  // bubble's face.
  for (const each of ['bubble-control', 'bubble-control-words']) {
    const control = `${state(each)} [data-slot=button]`
    await tabTo(control)
    await settle()
    const ring = await page.evaluate(() => {
      const at = document.activeElement
      const face = getComputedStyle(at, '::before')
      const onFace = face.content !== 'none' && face.outlineStyle !== 'none'
      const drawn = onFace ? face : getComputedStyle(at)
      const inset = onFace ? parseFloat(face.top) : 0
      const bubble = parseFloat(getComputedStyle(at.closest('[data-slot=bubble]'), '::before').top)
      return { style: drawn.outlineStyle, colour: drawn.outlineColor, ring: window.kit.token('ring'), off: bubble - inset + parseFloat(drawn.outlineOffset) }
    })
    check(`${each}: focused by the keyboard, it draws the theme's ring 2 off the bubble's face`, ring.style !== 'none' && ring.colour === ring.ring && ring.off === 2, JSON.stringify(ring))
    await shoot(state(each), `kit-${each}-focused`)
  }
}

// Runs in the page: each of the bubbles given, against the theme. Its face
// is its ::before, drawn beneath what it holds: the card at the bubble's
// strength, in the theme's edge and the control's elevation, blurring what
// passes under it; round words by 8 at each side and 4 above and below,
// with a tile's corner, and inside a control's target by 4, with the
// control's. The bubble itself draws nothing and takes no room.
export function bubblesLook(bubbles) {
  const { colour, mixed, themed } = window.e2e
  const problems = []
  for (const bubble of bubbles) {
    const holds = bubble.dataset.holds
    const want = (what, found, wanted) => {
      if (found !== wanted) problems.push(`the bubble round ${bubble.querySelector('[id]')?.id || bubble.textContent.trim().slice(0, 20) || holds}, ${what}: ${found}, where the theme gives ${wanted}`)
    }
    const own = getComputedStyle(bubble)
    want('its own ground, edge and room', `${own.backgroundColor} ${own.borderTopWidth} ${own.padding} ${own.margin}`, 'rgba(0, 0, 0, 0) 0px 0px 0px')
    const face = getComputedStyle(bubble, '::before')
    const words = holds === 'words'
    want('its face', face.backgroundColor, mixed('card', 'bubble'))
    want('its edge', `${face.borderTopStyle} ${face.borderTopWidth} ${face.borderTopColor}`, `solid 1px ${colour('border')}`)
    want('what is beneath it', face.backdropFilter, 'blur(16px) saturate(1.4)')
    want('its corner', face.borderTopLeftRadius, themed('border-top-left-radius', words ? '--radius-tile' : '--radius-control'))
    want('its room round what it holds', [face.top, face.right, face.bottom, face.left].join(' '), words ? '-4px -8px -4px -8px' : '4px 4px 4px 4px')
    want('its place', `${own.isolation} ${face.zIndex}`, 'isolate -1')
    if (!face.boxShadow.includes(themed('box-shadow', '--elevation-xs'))) problems.push(`the bubble round ${holds}, its elevation: ${face.boxShadow}`)
    // A control is as large in its bubble as out of it: the target of 44.
    if (!words) {
      const [box, control] = [bubble, bubble.firstElementChild].map((each) => each.getBoundingClientRect())
      want('its size', `${box.width} by ${box.height}`, `${control.width} by ${control.height}`)
      want('its height', box.height, parseFloat(themed('width', '--spacing-target')))
    }
  }
  return problems
}
