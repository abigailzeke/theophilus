// What the drives of the top read of it, over whatever view stands under
// it: under-the-top.mjs, reader.mjs and files-view.mjs. Each view passes
// beneath the App's translucent top, and nothing of it is hidden by the top
// at rest or by the focus. A drive reads each of these over its own view, by
// the view's selector, and says itself what it found.
//
// A page read here has drive.mjs's measure() in it, and counts the scroll
// positions its scripts set in window.__scrolled, where tabBack() is asked.

import { bubblesLook } from './kit/bubble.mjs'
import { FIGURE, inksBack, inksOff, leastUnder, rowsOf } from './pixels.mjs'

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
// Its ground is a layer of its own over the whole of the top and beneath
// its words, as the browser stacks them at the first of them, and neither
// blurs what passes nor is masked: that is left to the bubbles, so that
// what passes between them is seen sharp. Every word and every control
// stands in a bubble of the kit's, or in the band of an alert, but a button
// round a `figure`, the agent's portrait, which is its own face. Its memory
// line, where it has one, is in the ink.
export function topStyle(figure) {
  const { colour } = window.e2e
  const header = document.querySelector('[data-testid=top]')
  const top = getComputedStyle(header)
  const problems = []
  const want = (label, found, meant) => {
    if (found !== meant) problems.push(`${label}: ${found}, where the theme gives ${meant}`)
  }
  want('the top\'s own ground', `${top.backgroundColor} ${top.backgroundImage}`, 'rgba(0, 0, 0, 0) none')
  want('the top\'s edges', [top.borderTopWidth, top.borderRightWidth, top.borderBottomWidth, top.borderLeftWidth].join(' '), '0px 0px 0px 0px')
  want('the top\'s own filter', top.backdropFilter, 'none')
  // The first of the words: the agent's name, or the way back.
  const words = header.querySelector('[data-testid=who-name], #back-to-conversation')
  for (let at = words; at && at !== header.parentElement; at = at.parentElement) want(`the mask on ${at.dataset.testid || at.localName}`, getComputedStyle(at).maskImage, 'none')
  const ground = header.querySelector(':scope > [data-testid=top-ground]')
  if (!ground) return [...problems, 'the top has no ground of its own']
  const box = (element) => {
    const { top, left, width, height } = element.getBoundingClientRect()
    return [top, left, width, height].map((each) => Math.round(each * 10) / 10).join(' ')
  }
  want('the ground\'s box', box(ground), box(header))
  const middle = words.getBoundingClientRect()
  const stack = document.elementsFromPoint(middle.left + Math.min(middle.width / 2, 12), middle.top + middle.height / 2)
  const wordsAt = stack.findIndex((each) => words.contains(each))
  want('the ground beneath the words', wordsAt >= 0 && stack.indexOf(ground) > wordsAt, true)
  want('the ground\'s own filter and mask', `${getComputedStyle(ground).backdropFilter} ${getComputedStyle(ground).maskImage}`, 'none none')
  for (const element of [...window.e2e.texts(header), ...header.querySelectorAll('button, a')]) {
    if (!element.closest(`${figure}, [data-slot=bubble], [data-slot=alert]`)) problems.push(`in no bubble: ${element.id || element.textContent.trim()}`)
  }
  const line = header.querySelector('[data-testid=who-text] p')
  if (line) want('the memory line', getComputedStyle(line).color, colour('foreground'))
  return problems
}

const TOP = '[data-testid=top]'

// The top as it is drawn over the least favourable view there is, read
// from pixels. The view under the top is made one colour, black in light
// and white in dark, its content hidden, and the top's words and marks are
// taken off it. A column at its left edge, where it holds nothing, is read
// a row for each of the device's pixels: the share of the page's ground in
// each row, and the first row's colour, with the theme-color for the
// scheme and the strength the theme gives the ground. And each word and
// each mark has its least contrast on what is drawn in its place. All is
// then given back as it was.
async function drawnOver(page, scroller) {
  const given = await page.$eval(scroller, (view) => {
    const dark = matchMedia('(prefers-color-scheme: dark)').matches
    view.style.backgroundColor = dark ? 'rgb(255, 255, 255)' : 'rgb(0, 0, 0)'
    for (const child of view.children) child.style.visibility = 'hidden'
    const top = document.querySelector('[data-testid=top]').getBoundingClientRect()
    const meta = [...document.querySelectorAll('meta[name=theme-color]')].find((each) => !each.media || matchMedia(each.media).matches)
    const strength = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--opacity-top-ground')) / 100
    return { dark, y: top.top, height: top.height, ground: window.e2e.colour('background'), themeColour: meta?.content ?? '', strength }
  })
  const off = await inksOff(page, TOP)
  await frames(page)
  const inks = await leastUnder(page, off)
  const picture = await page.screenshot({ clip: { x: 1, y: given.y, width: 4, height: given.height }, encoding: 'base64' })
  await inksBack(page, TOP)
  await page.$eval(scroller, (view) => {
    view.style.removeProperty('background-color')
    for (const child of view.children) child.style.removeProperty('visibility')
  })
  const rows = await page.evaluate(rowsOf, picture)
  const mean = (colour) => (colour[0] + colour[1] + colour[2]) / 3
  const ground = mean(given.ground.match(/\d+/g).map(Number))
  // Over black a row is its share of the ground; over white, it is as far
  // from white as its share of the ground's own distance from it.
  const alpha = rows.map((row) => (given.dark ? (255 - mean(row)) / (255 - ground) : mean(row) / ground))
  const themeColour = given.themeColour.match(/^#(..)(..)(..)$/)?.slice(1).map((each) => parseInt(each, 16)) ?? null
  return { alpha, edge: rows[0], themeColour, strength: given.strength, inks }
}

// The top's look over `scroller`, a line for each thing found wrong: its
// style, as topStyle reads it, each of its bubbles, as the kit's page reads
// one, and the top as drawn. At the top's upper edge the ground is at full
// strength, to within 0.02, in the theme-color to within 2 in each channel,
// so that a phone's status area, which the system paints in it, and the top
// read as one surface. Down the top it falls without a step, rising by no
// more than 0.02 from one row to the next and falling by no more than 0.1:
// to the theme's strength at the middle, to within 0.03, no stronger than
// that anywhere below, so that what passes is seen, and at the foot at most
// 0.08, with no line there. And over a view black in light and white in
// dark every word of the top holds 4.5 to 1 and every mark 3 to 1.
export async function topLook(page, scroller) {
  const problems = await page.evaluate(topStyle, FIGURE)
  problems.push(...(await page.$$eval(`${TOP} [data-slot=bubble]`, bubblesLook)))
  const { alpha, edge, themeColour, strength, inks } = await drawnOver(page, scroller)
  const at = (value) => Math.round(value * 1000) / 1000
  if (alpha[0] < 0.98) problems.push(`the ground at the top's upper edge is ${at(alpha[0])} of its strength`)
  if (!themeColour || edge.some((value, index) => Math.abs(value - themeColour[index]) > 2)) problems.push(`the top's upper edge is ${edge.map(Math.round).join(', ')}, where the theme-color is ${themeColour}`)
  const step = alpha.findIndex((value, row) => row > 0 && (value > alpha[row - 1] + 0.02 || alpha[row - 1] - value > 0.1))
  if (step > 0) problems.push(`the ground steps at row ${step} of ${alpha.length}, from ${at(alpha[step - 1])} to ${at(alpha[step])}`)
  const middle = Math.floor(alpha.length / 2)
  if (!(Math.abs(alpha[middle] - strength) <= 0.03)) problems.push(`the ground at the top's middle is ${at(alpha[middle])}, where the theme gives ${strength}`)
  const strongest = Math.max(...alpha.slice(middle))
  if (!(strongest <= strength + 0.03)) problems.push(`the ground below the top's middle is up to ${at(strongest)}, where the theme gives ${strength} at the middle`)
  if (alpha.at(-1) > 0.08) problems.push(`the ground at the top's foot is ${at(alpha.at(-1))}, where it is at most 0.08`)
  if (!inks.length) problems.push('the top has no words')
  for (const { name, ratio, held } of inks) if (!(ratio >= held)) problems.push(`${name} is ${at(ratio)} to 1 at the least, where it holds ${held}`)
  return problems
}

// Presses Shift+Tab, from `from` where it is given and otherwise from where
// the focus is, until the focus leaves `selector` past its start, and gives
// how many stops it made inside it, and those of them not wholly in view,
// two frames after the press, by the focused control's box from the top's
// lower edge and from the scroller's foot; the least of the first; how many
// scroll positions the App set on the way; and what the focus left it for.
export async function tabBack(page, selector, from = null) {
  if (from) await page.$eval(from, (element) => element.focus())
  await frames(page)
  const before = await scrolled(page)
  const stops = []
  for (let press = 0; press < 600; press += 1) {
    await page.keyboard.down('Shift')
    await page.keyboard.press('Tab')
    await page.keyboard.up('Shift')
    await frames(page)
    const stop = await page.evaluate((selector) => {
      const focused = document.activeElement
      const scroller = document.querySelector(selector)
      if (!focused || !scroller.contains(focused)) return null
      const box = focused.getBoundingClientRect()
      const edge = window.e2e.topEdge()
      return { name: focused.id || focused.dataset.testid || focused.getAttribute('aria-label') || focused.textContent.trim().slice(0, 24), below: Math.round((box.top - edge) * 10) / 10, foot: Math.round((scroller.getBoundingClientRect().bottom - box.bottom) * 10) / 10 }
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
