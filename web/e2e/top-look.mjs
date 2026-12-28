// What the drives of the top read of it, over whatever view stands under
// it: under-the-top.mjs, reader.mjs and files-view.mjs; and what is read of the
// foot in the same manner, by under-the-box.mjs. Each view passes
// beneath the App's translucent top, and nothing of it is hidden by the top
// at rest or by the focus. A drive reads each of these over its own view, by
// the view's selector, and says itself what it found.
//
// A page read here has drive.mjs's measure() in it, and counts the scroll
// positions its scripts set in window.__scrolled, where tabThrough() is asked.

import { glassLook } from './kit/glass.mjs'
import { inksBack, inksOff, leastRound, leastUnder, overColour, rowsOf, sharpest } from './pixels.mjs'
import { askedOfGlass } from './unasked.mjs'

// Two frames, so that what follows a move of the focus by a frame has run.
export const frames = (page) => page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
// How many scroll positions the page's scripts have set so far.
export const scrolled = (page) => page.evaluate(() => window.__scrolled)

// Runs in the page: the scroller at its start, how far up beneath the top
// it reaches, and where its first drawn content stands from the top's
// lower edge.
export function atStart(selector) {
  const scroller = document.querySelector(selector)
  scroller.scrollTop = 0
  const top = document.querySelector('[data-testid=top]').getBoundingClientRect()
  let first = { gap: Infinity, name: null }
  for (const element of scroller.querySelectorAll('*')) {
    if (window.e2e.unseen(element)) continue
    const box = element.getBoundingClientRect()
    if (!box.width || !box.height) continue
    if (box.top - top.bottom < first.gap) first = { gap: box.top - top.bottom, name: element.dataset.testid || element.id || element.localName }
  }
  return { reach: Math.round((scroller.getBoundingClientRect().top - top.top) * 10) / 10, gap: Math.round(first.gap * 10) / 10, first: first.name }
}

// Runs in the page: scrolls the `at`th of the `items` in the scroller, the
// first unless told, and from its end where `at` is below 0, so that it
// crosses the top's lower edge, half above it and half below, and says
// whether it does, and whether it is stacked beneath the top there: at a
// point of it under the top, the top comes first and the item after it, as
// the browser hits them. That the top lets it show through is topLook's,
// from the top's ground.
export function underTheTop(selector, items, at = 0) {
  const scroller = document.querySelector(selector)
  const header = document.querySelector('[data-testid=top]')
  const element = [...scroller.querySelectorAll(items)].at(at)
  const edge = header.getBoundingClientRect()
  let box = element.getBoundingClientRect()
  scroller.scrollTop += box.top - (edge.bottom - Math.min(box.height, edge.height) / 2)
  box = element.getBoundingClientRect()
  const x = box.left + Math.min(box.width / 2, 24)
  const y = (Math.max(box.top, edge.top) + edge.bottom) / 2
  const stack = document.elementsFromPoint(x, y)
  const topAt = stack.findIndex((each) => header.contains(each))
  const itemAt = stack.findIndex((each) => element.contains(each))
  return { crosses: box.top < edge.bottom - 1 && box.bottom > edge.bottom + 1, stacked: topAt >= 0 && itemAt > topAt, topAt, itemAt, box: [Math.round(box.top), Math.round(box.bottom)], edge: Math.round(edge.bottom) }
}

// Runs in the page: the top's look from computed style, against the theme.
// The top draws no ground, no edge and no filter of its own, and no mask
// lies on its words or on what holds them, so that no fade reaches them.
// Its ground is the kit's scroll edge, a layer of its own over the whole of
// the top and beneath its words, as the browser stacks them at the first of
// them, which blurs nothing, since a blur would hide what passes as well at
// the foot as at the edge. Every word and every control stands on a glass of
// the kit's, or in the band of an alert, and the glasses stand on one row,
// each inside the top's room, none over another. The top is as tall in every
// view: its row of 44, 8 above it and the theme's foot below. Its memory
// line, where it has one, is in the ink.
export function topStyle() {
  const { colour, themed } = window.e2e
  const header = document.querySelector('[data-testid=top]')
  const top = getComputedStyle(header)
  const problems = []
  const want = (label, found, meant) => {
    if (found !== meant) problems.push(`${label}: ${found}, where the theme gives ${meant}`)
  }
  want('the top\'s own ground', `${top.backgroundColor} ${top.backgroundImage}`, 'rgba(0, 0, 0, 0) none')
  want('the top\'s edges', [top.borderTopWidth, top.borderRightWidth, top.borderBottomWidth, top.borderLeftWidth].join(' '), '0px 0px 0px 0px')
  want('the top\'s own filter', top.backdropFilter, 'none')
  const row = parseFloat(themed('width', '--spacing-target'))
  want('the top\'s height', header.getBoundingClientRect().height, 8 + row + parseFloat(themed('width', '--spacing-top-foot')))
  // The first of the words: the agent's name, or the way back.
  const words = header.querySelector('[data-testid=who-name], #back-to-conversation')
  for (let at = words; at && at !== header.parentElement; at = at.parentElement) want(`the mask on ${at.dataset.testid || at.localName}`, getComputedStyle(at).maskImage, 'none')
  const ground = header.querySelector(':scope > [data-slot=scroll-edge]')
  if (!ground) return [...problems, 'the top has no ground of its own']
  const box = (element) => {
    const { top, left, width, height } = element.getBoundingClientRect()
    return [top, left, width, height].map((each) => Math.round(each * 10) / 10).join(' ')
  }
  want('the ground\'s box', box(ground), box(header))
  const middle = words.getBoundingClientRect()
  // The ground takes no press, and so is hit only where it is made to.
  ground.style.pointerEvents = 'auto'
  const stack = document.elementsFromPoint(middle.left + Math.min(middle.width / 2, 12), middle.top + middle.height / 2)
  ground.style.removeProperty('pointer-events')
  const wordsAt = stack.findIndex((each) => words.contains(each))
  want('the ground beneath the words', wordsAt >= 0 && stack.findIndex((each) => ground.contains(each)) > wordsAt, true)
  want('what the ground does to what passes', [ground, ...ground.querySelectorAll('*')].map((layer) => getComputedStyle(layer).backdropFilter).join(' '), 'none')
  for (const element of [...window.e2e.texts(header), ...header.querySelectorAll('button, a')]) {
    if (!element.closest('[data-slot=glass], [data-slot=alert]')) problems.push(`on no glass: ${element.id || element.textContent.trim()}`)
  }
  const glasses = [...header.querySelectorAll('[data-slot=glass]')].map((glass) => glass.getBoundingClientRect()).sort((one, other) => one.left - other.left)
  const room = header.getBoundingClientRect()
  // The sides are those of the part that holds them, the one after the ground.
  const sides = getComputedStyle(ground.nextElementSibling)
  glasses.forEach((glass, at) => {
    if (Math.abs(glass.top - room.top - 8) > 0.5) problems.push(`a glass ${glass.top - room.top} below the top's upper edge, where the row stands 8 below it`)
    if (glass.left < room.left + parseFloat(sides.paddingLeft) - 0.5 || glass.right > room.right - parseFloat(sides.paddingRight) + 0.5) problems.push(`a glass from ${glass.left} to ${glass.right}, past the top's room`)
    if (at && glass.left - glasses[at - 1].right < 4) problems.push(`a glass ${glass.left - glasses[at - 1].right} from the one before it, where they stand 4 apart at the least`)
  })
  const line = header.querySelector('[data-testid=memory-line]')
  if (line) want('the memory line', getComputedStyle(line).color, colour('foreground'))
  return problems
}

const TOP = '[data-testid=top]'
// The agent's initial's circle at the top, where the view has one and no
// photo stands in it.
const INITIAL = `${TOP} [data-testid=agent-portrait]:not(:has(img))`

// The top as it is drawn over a view made one colour, `over`, read from
// pixels with the top's words and marks taken off it: each word and each
// mark with its least contrast on what is drawn in its place, and the
// circle of the agent's initial, where there is one, with its least against
// the glass round it.
export function heldOver(page, scroller, over) {
  return overColour(page, scroller, over, async () => {
    const inks = await leastUnder(page, await inksOff(page, TOP))
    const circle = (await page.$(INITIAL)) ? [{ name: 'the circle of the initial', ratio: await leastRound(page, INITIAL), held: 3 }] : []
    await inksBack(page, TOP)
    return [...inks, ...circle].map((each) => ({ ...each, over }))
  })
}

// The top's ground, or that of the `part` which lies there in its place,
// read from pixels over the view made the colour it is furthest from, black
// in light and white in dark. A column at the top's left edge, where it holds
// nothing, is read a row for each of the device's pixels: the share of the
// page's ground in each row, or of the token `drawn` where the ground there is
// another, and the first row's colour, with that ground's and the theme-color
// for the scheme.
export async function groundDrawn(page, scroller, part = TOP, drawn = 'background') {
  const given = await page.evaluate((part, drawn) => {
    const top = document.querySelector(part).getBoundingClientRect()
    const paint = document.createElement('canvas').getContext('2d')
    paint.fillStyle = window.e2e.colour(drawn)
    paint.fillRect(0, 0, 1, 1)
    const meta = [...document.querySelectorAll('meta[name=theme-color]')].find((each) => !each.media || matchMedia(each.media).matches)
    return { dark: matchMedia('(prefers-color-scheme: dark)').matches, y: top.top, height: top.height, ground: [...paint.getImageData(0, 0, 1, 1).data].slice(0, 3), themeColour: meta?.content ?? '' }
  }, part, drawn)
  const picture = await overColour(page, scroller, given.dark ? 'white' : 'black', () => page.screenshot({ clip: { x: 1, y: given.y, width: 2, height: given.height }, encoding: 'base64' }))
  const rows = await page.evaluate(rowsOf, picture)
  const mean = (colour) => (colour[0] + colour[1] + colour[2]) / 3
  const ground = mean(given.ground)
  // Over black a row is its share of the ground; over white, it is as far
  // from white as its share of the ground's own distance from it.
  const alpha = rows.map((row) => (given.dark ? (255 - mean(row)) / (255 - ground) : mean(row) / ground))
  const themeColour = given.themeColour.match(/^#(..)(..)(..)$/)?.slice(1).map((each) => parseInt(each, 16)) ?? null
  return { alpha, edge: rows[0], ground: given.ground, themeColour }
}

// The row of `alpha`, the ground's share row by row, that is furthest from
// an even fade, from whole at the first to none at the last: how far off it
// is, which it is and what it is there.
export function furthestFromEven(alpha) {
  return alpha.reduce((most, value, row) => {
    const even = 1 - (row + 0.5) / alpha.length
    return Math.abs(value - even) > most.off ? { off: Math.abs(value - even), row, value, even } : most
  }, { off: 0, row: 0, value: alpha[0], even: 1 })
}

// How dark the shadow of the top's first glass is, of 255, in the row just
// above the top's foot and in the one just below it, read from pixels over a
// view all white, under the middle of the glass.
async function shadowAtFoot(page, scroller) {
  const clip = await page.$eval(`${TOP} [data-slot=glass]`, (glass) => {
    const { left, width } = glass.getBoundingClientRect()
    return { x: Math.round(left + width / 2) - 4, y: document.querySelector('[data-testid=top]').getBoundingClientRect().bottom - 2, width: 8, height: 4 }
  })
  const rows = await page.evaluate(rowsOf, await overColour(page, scroller, 'white', () => page.screenshot({ clip, encoding: 'base64' })))
  const [above, below] = [rows[rows.length / 2 - 1], rows[rows.length / 2]].map(([r, g, b]) => 255 - (r + g + b) / 3)
  return { above, below }
}

// The top's look over `scroller`, a line for each thing found wrong: its
// style, as topStyle reads it, each of its glasses, as the kit's page reads
// one, and the top as drawn. At the top's upper edge the ground is at full
// strength, to within 0.02, in the theme-color to within 2 in each channel,
// so that a status area above the page, which a phone's system paints in it,
// and the top read as one surface. From there it falls evenly to nothing at
// the foot: in every row it is within 0.02 of a fade that loses the same in
// each, so that it has one strength over no stretch and ends in no line, nor
// in one where the shadow of a glass would be cut: that runs on below the
// foot, at half its strength just above it at the least. And over a view all
// black and all white, in either theme, every word of the top holds 4.5 to 1,
// and every mark and the circle of the initial 3 to 1.
export async function topLook(page, scroller) {
  const problems = await page.evaluate(topStyle)
  problems.push(...(await page.$$eval(`${TOP} [data-slot=glass]`, glassLook)))
  const { alpha, edge, themeColour } = await groundDrawn(page, scroller)
  const at = (value) => Math.round(value * 1000) / 1000
  if (alpha[0] < 0.98) problems.push(`the ground at the top's upper edge is ${at(alpha[0])} of its strength`)
  if (!themeColour || edge.some((value, index) => Math.abs(value - themeColour[index]) > 2)) problems.push(`the top's upper edge is ${edge.map(Math.round).join(', ')}, where the theme-color is ${themeColour}`)
  const furthest = furthestFromEven(alpha)
  if (!(furthest.off <= 0.02)) problems.push(`the ground is ${at(furthest.value)} in row ${furthest.row} of ${alpha.length}, where an even fade is ${at(furthest.even)}`)
  const shadow = await shadowAtFoot(page, scroller)
  const uncut = await askedOfGlass(page, 'the shadow at an edge', (_what, ok, detail) => ok || problems.push(detail))
  uncut("the top's foot cuts no shadow of a glass", shadow.above >= 1 && shadow.below * 2 >= shadow.above, `the shadow of a glass is ${at(shadow.above)} of 255 just above the top's foot and ${at(shadow.below)} just below it, where it is not cut`)
  for (const over of ['black', 'white']) {
    const inks = await heldOver(page, scroller, over)
    if (!inks.length) problems.push('the top has no words')
    for (const { name, ratio, held } of inks) if (!(ratio >= held)) problems.push(`${name} is ${at(ratio)} to 1 at the least over ${over}, where it holds ${held}`)
  }
  return problems
}

// What of `items`, the `at`th in `scroller`, is read between the top's
// glasses as it passes beneath them: moved from wholly above the row to
// wholly below the top, 3 points at a time, how sharp its letters are at
// the most between two glasses, from the row's upper edge to its foot, and
// how sharp the same letters are in as much room below the top. Its own
// sides, 16 round its words, are left out where they fall there.
export async function lettersBetween(page, scroller, items, at) {
  const place = await page.$eval(scroller, (view, items, at) => {
    const glasses = [...document.querySelectorAll('[data-testid=top] [data-slot=glass]')].map((glass) => glass.getBoundingClientRect()).sort((one, other) => one.left - other.left)
    const item = [...view.querySelectorAll(items)].at(at).getBoundingClientRect()
    const x = Math.max(glasses[0].right + 1, item.left + 16)
    return { x, y: glasses[0].top, width: Math.min(glasses[1].left - 1, item.right - 16) - x, height: glasses[0].height, foot: document.querySelector('[data-testid=top]').getBoundingClientRect().bottom }
  }, items, at)
  const height = await page.$eval(scroller, (view, items, at) => [...view.querySelectorAll(items)].at(at).getBoundingClientRect().height, items, at)
  const most = { between: 0, below: 0, room: Math.round(place.width) }
  const clip = { x: place.x, y: place.y, width: place.width, height: place.height }
  for (let start = place.y - height; start <= place.foot; start += 3) {
    await page.$eval(scroller, (view, items, at, start) => {
      view.scrollTop += [...view.querySelectorAll(items)].at(at).getBoundingClientRect().top - start
    }, items, at, start)
    await frames(page)
    most.between = Math.max(most.between, await sharpest(page, clip))
    most.below = Math.max(most.below, await sharpest(page, { ...clip, y: place.foot }))
  }
  return most
}
// How sharp the same letters are at the most through the glass that `glass`
// finds, its own words and marks taken off, as they pass beneath it, 3
// points at a time: in the room inside it, 8 from its edge, where its round
// ends are not, and after the portrait where it holds one.
export async function lettersThrough(page, scroller, items, at, glass) {
  await inksOff(page, glass)
  const place = await page.$eval(glass, (glass) => {
    const box = glass.getBoundingClientRect()
    const portrait = glass.querySelector('[data-testid=agent-portrait]')?.getBoundingClientRect()
    const x = Math.max(box.left + 8, (portrait?.right ?? 0) + 3)
    return { x, y: box.top + 8, width: box.right - 8 - x, height: box.height - 16 }
  })
  const height = await page.$eval(scroller, (view, items, at) => [...view.querySelectorAll(items)].at(at).getBoundingClientRect().height, items, at)
  let most = 0
  for (let start = place.y - height; start <= place.y + place.height; start += 3) {
    await page.$eval(scroller, (view, items, at, start) => {
      view.scrollTop += [...view.querySelectorAll(items)].at(at).getBoundingClientRect().top - start
    }, items, at, start)
    await frames(page)
    most = Math.max(most, await sharpest(page, place))
  }
  await inksBack(page, glass)
  return most
}
// How much of the letters of `items`, the `at`th in `scroller`, the top's
// ground lets be seen between its first two glasses, a quarter, half and
// three quarters of the way down the top: moved from wholly above the row to
// wholly below the top, 4 points at a time, how sharp they are at the most
// there, as a share of how sharp the same letters are in the same places
// with the ground taken off.
export async function lettersSeen(page, scroller, items, at) {
  const place = await page.$eval(scroller, (view, items, at) => {
    const top = document.querySelector('[data-testid=top]').getBoundingClientRect()
    const glasses = [...document.querySelectorAll('[data-testid=top] [data-slot=glass]')].map((glass) => glass.getBoundingClientRect()).sort((one, other) => one.left - other.left)
    const item = [...view.querySelectorAll(items)].at(at).getBoundingClientRect()
    const x = Math.max(glasses[0].right + 1, item.left + 16)
    return { x, width: Math.min(glasses[1].left - 1, item.right - 16) - x, y: top.top, foot: top.bottom, item: item.height }
  }, items, at)
  const shares = [0.25, 0.5, 0.75]
  const clips = shares.map((share) => ({ x: place.x, y: Math.round(place.y + (place.foot - place.y) * share), width: place.width, height: 1 }))
  const most = clips.map(() => ({ seen: 0, whole: 0 }))
  const ground = (shown) => page.$eval('[data-testid=top] > [data-slot=scroll-edge]', (edge, shown) => (edge.style.visibility = shown ? '' : 'hidden'), shown)
  for (let start = place.y - place.item; start <= place.foot; start += 4) {
    await page.$eval(scroller, (view, items, at, start) => {
      view.scrollTop += [...view.querySelectorAll(items)].at(at).getBoundingClientRect().top - start
    }, items, at, start)
    for (const which of ['seen', 'whole']) {
      await ground(which === 'seen')
      await frames(page)
      for (const [index, clip] of clips.entries()) most[index][which] = Math.max(most[index][which], await sharpest(page, clip))
    }
    await ground(true)
  }
  return most.map(({ seen, whole }, index) => ({ down: shares[index], whole, share: Math.round((seen / whole) * 100) / 100 }))
}
// Whether they fade evenly: at each height as much of them is seen as the
// height's own share of the top, to within 0.05.
export const evenly = (letters) => letters.every(({ down, whole, share }) => whole > 60 && Math.abs(share - down) <= 0.05)

// Presses Tab, or Shift+Tab for `isBack`, from `from` where it is given and
// otherwise from where the focus is, until the focus has been in `selector` and
// leaves it past its end, or its start, and gives
// how many stops it made inside it, and those of them not wholly in view,
// two frames after the press, by the focused control's box from the top's
// lower edge and from the foot's upper one; the least of the first; how many
// scroll positions the App set on the way; and what the focus left it for.
export const tabBack = (page, selector, from = null) => tabThrough(page, selector, from, true)
export async function tabThrough(page, selector, from = null, isBack = false) {
  if (from) await page.$eval(from, (element) => element.focus())
  await frames(page)
  const before = await scrolled(page)
  const stops = []
  for (let press = 0; press < 600; press += 1) {
    if (isBack) await page.keyboard.down('Shift')
    await page.keyboard.press('Tab')
    if (isBack) await page.keyboard.up('Shift')
    await frames(page)
    const stop = await page.evaluate((selector) => {
      const focused = document.activeElement
      const scroller = document.querySelector(selector)
      if (!focused || !scroller.contains(focused)) return null
      const box = focused.getBoundingClientRect()
      const edge = window.e2e.topEdge()
      return { name: focused.id || focused.dataset.testid || focused.getAttribute('aria-label') || focused.textContent.trim().slice(0, 24), below: Math.round((box.top - edge) * 10) / 10, foot: Math.round((window.e2e.footEdge() - box.bottom) * 10) / 10 }
    }, selector)
    if (!stop) {
      if (stops.length) break
      continue
    }
    stops.push(stop)
  }
  const hidden = stops.filter((stop) => stop.below < -0.5 || stop.foot < -0.5)
  const least = stops.reduce((low, stop) => Math.min(low, stop.below), Infinity)
  const left = await page.evaluate(() => document.activeElement?.dataset.testid ?? document.activeElement?.id ?? null)
  return { stops: stops.length, hidden, least, last: stops.at(-1)?.name, moved: (await scrolled(page)) - before, left }
}
