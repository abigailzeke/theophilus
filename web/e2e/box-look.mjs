// What more than one drive reads of the message box's look, from computed style
// and from what is drawn, against the theme: files.mjs, stop.mjs,
// top-and-box-edges.mjs and under-the-box.mjs. The pane that the box stands on is the kit's, and is read by
// paneLook (kit/glass.mjs).

import { drawnAt, ratioOf } from './pixels.mjs'

// Runs in the page, on the band that says what went wrong: the kit's red band,
// with its mark in the red and its words in the ink, small, its corner 8 inside
// the box's, as tall as a control's target at the least, heard as an alert, and
// its words inside it.
export function bandLook(band) {
  const { colour, themed } = window.e2e
  const problems = []
  const want = (what, found, meant) => {
    if (found !== meant) problems.push(`the band "${band.textContent.trim().slice(0, 30)}", ${what}: ${found}, where ${meant} is meant`)
  }
  const [own, mark] = [band, band.querySelector('svg')].map((each) => getComputedStyle(each))
  const words = band.querySelector('[data-slot=alert-description]')
  const said = getComputedStyle(words)
  want('its part and its role', `${band.dataset.slot} ${band.getAttribute('role')}`, 'alert alert')
  want('its ground', own.backgroundColor, colour('destructive-subtle'))
  want('its mark', mark.color, colour('destructive'))
  want('its words', `${said.color} at ${said.fontSize}`, `${colour('foreground')} at ${themed('font-size', '--text-sm')}`)
  want('its corner', parseFloat(own.borderTopLeftRadius), parseFloat(themed('border-top-left-radius', '--radius-composer')) - 2 * parseFloat(themed('width', '--spacing')))
  if (band.getBoundingClientRect().height < 43.5) problems.push(`the band is ${band.getBoundingClientRect().height} tall`)
  if (words.scrollWidth > words.clientWidth + 1) problems.push('the band\'s words run past it')
  return problems
}

// The edge of Stop's disc, which is as pale as the glass, against that 3 outside it,
// at each of its four sides, from pixels: the least of the four. Null where the
// control is not Stop, or is held, and has no edge.
export async function stopEdge(page) {
  const button = await page.$eval('[data-testid=composer-send]', (button) => {
    const { x, y, width } = button.getBoundingClientRect()
    return button.dataset.state === 'stop' ? [Math.round(x + scrollX), Math.round(y + scrollY), width] : null
  })
  if (!button) return null
  // The edge is 1 wide, and 4 inside the button.
  const [x, y, width] = button
  const [middle, far] = [width / 2, width - 5]
  const sides = [[[4, middle], [1, middle]], [[far, middle], [far + 3, middle]], [[middle, 4], [middle, 1]], [[middle, far], [middle, far + 3]]]
  const colours = await drawnAt(page, sides.flat().map(([across, down]) => ({ x: x + across, y: y + down })))
  return Math.min(...sides.map((_, at) => ratioOf(colours[2 * at], colours[2 * at + 1])))
}

// The box's marks, as inksOff gives them, and the ring that turns round Stop's
// square while a reply is being stopped, apart from them: it is as wide as the whole
// button, or wider as it turns, and so is held by the two sides of its line alone.
export const apart = (inks) => ({ marks: inks.filter(({ held, width }) => held !== 3 || width < 40), ring: inks.find(({ held, width }) => held === 3 && width >= 40) })
// That ring, against the disc inside it and the glass outside it, at sixteen points
// of its round, from pixels: the least of them. Its line lies from 15 to 18 from the
// middle of the 44 that it is across.
export async function stopRing(page, ring) {
  const round = [13, 20].flatMap((radius) => Array.from({ length: 16 }, (_, at) => (at * Math.PI) / 8).map((turn) => ({ x: Math.round(ring.x + ring.width / 2 - 0.5 + radius * Math.cos(turn)), y: Math.round(ring.y + ring.height / 2 - 0.5 + radius * Math.sin(turn)) })))
  return Math.min(...(await drawnAt(page, round)).map((under) => ratioOf(ring.ink.slice(0, 3), under)))
}

// Runs in the page: what of the sentences of the bands named, of the row and of the
// line with the caret is out of view in the box, over a keyboard or in a low window.
export function outOfView(bands) {
  const boxOf = (name) => document.querySelector(`[data-testid=${name}]`).getBoundingClientRect()
  const [above, row, top] = ['composer-above', 'composer-row', 'top'].map(boxOf)
  const at = document.activeElement
  const field = at.getBoundingClientRect()
  const [line, padding] = ['lineHeight', 'paddingTop'].map((name) => parseFloat(getComputedStyle(at)[name]))
  const caret = field.top + padding + (at.value.slice(0, at.selectionStart).split('\n').length - 1) * line - at.scrollTop
  // The browser leaves a little of a line's leading below.
  const seen = Math.min(caret + line, field.bottom, above.bottom) - Math.max(caret, field.top, above.top)
  const upper = Math.max(above.top, top.bottom)
  return [
    ...bands.map((name) => [name, boxOf(name)]).filter(([, band]) => band.top < upper - 0.5 || band.bottom > above.bottom + 0.5).map(([name, band]) => `${name} from ${band.top} to ${band.bottom}, in view from ${upper} to ${above.bottom}`),
    ...(row.bottom > window.innerHeight + 0.5 || row.top < above.bottom - 0.5 ? [`the row from ${row.top} to ${row.bottom} of ${window.innerHeight}`] : []),
    ...(seen < line * 0.75 ? [`the line with the caret from ${caret}, ${seen} of it in view`] : []),
  ]
}
