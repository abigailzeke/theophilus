// The kit's bubble page, kit/pages/bubble.vue, driven by e2e/kit.mjs in
// each of its modes. A bubble's look is read from computed style against
// the theme, and it takes no room: what it holds is as large with it as
// without. Its words hold 4.5 to 1, and a control's mark 3 to 1, in amber
// and held as well, over black and over white, read from pixels with the
// words and the marks taken off; and so do those of each control under the
// pointer, where the device has one. A control in one is a target of 44
// whose focus is drawn round the bubble's own face, the gap between the two
// the page's ground, read from pixels over black and over white, on which
// the ring holds 3 to 1 whatever passes. bubblesLook is exported, and the
// drives of the App's top read its bubbles by it.

import { inksBack, inksOff, leastUnder, rowsOf } from '../pixels.mjs'

const STATES = ['bubble-words', 'bubble-words-long', 'bubble-control', 'bubble-control-words']

export default async function bubble(kit) {
  const { page, check, state, tabTo, settle, shoot } = kit

  // What `read` gives over black and then over white, laid beneath the
  // bubbles of a state, in one list.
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
  // The words and the marks of what `selector` finds, less than they are
  // held to over either.
  async function short(each, selector) {
    await page.$eval(selector, (element) => element.scrollIntoView({ block: 'center' }))
    const inks = await inksOff(page, selector)
    const least = await overBoth(each, () => leastUnder(page, inks))
    await inksBack(page, selector)
    return { read: least.length, short: least.filter((ink) => !(ink.ratio >= ink.held)).map((ink) => `${ink.name} ${ink.ratio.toFixed(2)} over ${ink.over}`), least }
  }

  for (const each of STATES) {
    const look = await page.$$eval(`${state(each)} [data-slot=bubble]`, bubblesLook)
    check(`${each}: a face of the card at the bubble's strength, blurring what is beneath, in the theme's edge and the control's elevation, round what it holds and taking no room`, look.length === 0, look.join(' | '))

    // Over black and over white, whichever the theme's inks bear less well.
    const found = await short(each, `${state(each)} div:has(> [data-testid=under])`)
    check(`${each}: over black and over white, its words hold 4.5 to 1 and its marks 3 to 1`, found.read >= 4 && found.short.length === 0, `${found.read} read; ${found.short.join(' | ')}`)
  }

  // Each control under the pointer, whose hover is laid over the bubble's
  // face, the amber among them.
  if (await page.evaluate(() => matchMedia('(hover: hover)').matches)) {
    for (const each of ['bubble-control', 'bubble-control-words']) {
      const count = await page.$$eval(`${state(each)} [data-slot=bubble]`, (bubbles) => bubbles.length)
      const hovered = []
      for (let at = 1; at <= count; at += 1) {
        const bubble = `${state(each)} [data-slot=bubble]:nth-of-type(${at + 1})`
        await page.$eval(bubble, (element) => element.scrollIntoView({ block: 'center' }))
        await page.hover(`${bubble} [data-slot=button]`)
        await settle()
        hovered.push(await short(each, bubble))
        if (at === 2) await shoot(state(each), `kit-${each}-hovered`)
      }
      await page.mouse.move(0, 0)
      await settle()
      const least = hovered.flatMap((one) => one.least)
      check(`${each}: under the pointer, over black and over white, its words hold 4.5 to 1 and its marks 3 to 1`, hovered.every((one) => one.read > 0 && one.short.length === 0), hovered.flatMap((one) => one.short).join(' | '))
      console.log(`  ${kit.mode.name}: ${each} under the pointer, ${least.map((ink) => `${ink.name} ${ink.ratio.toFixed(2)} over ${ink.over}`).join(', ')}`)
    }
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
  // bubble's face, and the bubble fills those 2 with the page's ground, so
  // that the ring's inner side is seen whatever passes.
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
    const gaps = await overBoth(each, async () => [{ colour: await gapDrawn(page) }])
    const held = await page.evaluate((colours) => {
      const { parse, ratio, token } = window.kit
      const near = (one, other) => ['r', 'g', 'b'].every((channel) => Math.abs(one[channel] - other[channel]) <= 1)
      return colours.map((colour) => ({ colour, ground: near(parse(colour), parse(token('background'))), ring: Math.round(ratio(parse(token('ring')), parse(colour)) * 100) / 100 }))
    }, gaps.map((gap) => gap.colour))
    check(`${each}: over black and over white, the gap between the ring and the bubble's face is the page's ground, on which the ring holds 3 to 1`, held.every((gap) => gap.ground && gap.ring >= 3), JSON.stringify(held))
    await shoot(state(each), `kit-${each}-focused`)
  }
}

// The colour drawn in the gap between the bubble's face and the ring of the
// focused control, a point out from the face's left edge, half way down it.
async function gapDrawn(page) {
  const at = await page.evaluate(() => {
    const bubble = document.activeElement.closest('[data-slot=bubble]').getBoundingClientRect()
    const face = getComputedStyle(document.activeElement.closest('[data-slot=bubble]'), '::before')
    return { x: bubble.left + parseFloat(face.left) - 1.5 + window.scrollX, y: Math.floor(bubble.top + bubble.height / 2) + window.scrollY }
  })
  const picture = await page.screenshot({ clip: { ...at, width: 1, height: 1 }, encoding: 'base64' })
  const [[r, g, b]] = await page.evaluate(rowsOf, picture)
  return `rgb(${Math.round(r)}, ${Math.round(g)}, ${Math.round(b)})`
}

// Runs in the page: each of the bubbles given, against the theme. Its face
// is its ::before, drawn beneath what it holds: the card at the bubble's
// strength, in the theme's edge and the control's elevation, blurring what
// passes under it; round words by 6 at each side and 4 above and below,
// with a card's corner, and inside a control's target by 4, with the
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
    want('its corner', face.borderTopLeftRadius, themed('border-top-left-radius', words ? '--radius-card' : '--radius-control'))
    want('its room round what it holds', [face.top, face.right, face.bottom, face.left].join(' '), words ? '-4px -6px -4px -6px' : '4px 4px 4px 4px')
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
