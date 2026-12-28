// What a drive reads of a page from its pixels, where computed style cannot
// say what is seen: the words and the marks of a part, a round part of it
// and the ring round its focused control, each against whatever is drawn
// beneath them; how sharp the letters in a place are; and a picture row by
// row. The page itself decodes the pictures taken of it, and every place is
// read by where it stands in the page and not in the window, since a picture
// taken of a page that scrolls may move its window.

// Takes the words and the marks of what `selector` finds off the page, and
// gives each with its box, its ink and the least contrast it is held to:
// each line of words, 4.5 to 1, a field's own or its placeholder among them, by
// all the room that they have in it, and each icon, 3 to 1. An ink is [red,
// green, blue, its share], as it is drawn. inksBack() puts them back.
export const inksOff = (page, selector) => page.$eval(selector, (root) => {
  const inkOf = (element, part = null) => {
    const { r, g, b, a } = window.e2e.parse(getComputedStyle(element, part).color)
    return [r, g, b, a]
  }
  const drawn = (element) => element && !window.e2e.unseen(element)
  // A box, less what a part that cuts its words short cuts off.
  const seen = (box, element) => {
    let { left, top, right, bottom } = box
    for (let at = element; at && root.contains(at); at = at.parentElement) {
      if (getComputedStyle(at).overflowX === 'visible') continue
      const cut = at.getBoundingClientRect()
      left = Math.max(left, cut.left)
      right = Math.min(right, cut.right)
    }
    return { x: left + window.scrollX, y: top + window.scrollY, width: right - left, height: bottom - top }
  }
  const inks = []
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT)
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    if (!node.textContent.trim() || !drawn(node.parentElement)) continue
    const range = document.createRange()
    range.selectNodeContents(node)
    for (const box of range.getClientRects()) inks.push({ name: `“${node.textContent.trim()}”`, ...seen(box, node.parentElement), ink: inkOf(node.parentElement), held: 4.5 })
  }
  for (const field of root.querySelectorAll('textarea')) {
    const says = field.value || field.placeholder
    if (!says.trim() || !drawn(field)) continue
    const { paddingLeft, paddingTop, paddingRight, paddingBottom } = getComputedStyle(field)
    const { left, top, right, bottom } = field.getBoundingClientRect()
    const room = { left: left + parseFloat(paddingLeft), top: top + parseFloat(paddingTop), right: right - parseFloat(paddingRight), bottom: bottom - parseFloat(paddingBottom) }
    inks.push({ name: `“${says.trim()}”`, ...seen(room, field), ink: inkOf(field, field.value ? null : '::placeholder'), held: 4.5 })
  }
  for (const icon of root.querySelectorAll('svg')) {
    if (!drawn(icon.parentElement)) continue
    const control = icon.closest('button, a')
    inks.push({ name: `the mark of ${control?.id || control?.getAttribute('aria-label') || control?.textContent.trim() || 'the line'}`, ...seen(icon.getBoundingClientRect(), icon), ink: inkOf(icon), held: 3 })
  }
  for (const element of root.querySelectorAll('*')) {
    element.style.transition = 'none'
    element.style.color = 'transparent'
  }
  // A placeholder has a colour of its own, which no style of its field's reaches.
  const none = new CSSStyleSheet()
  none.replaceSync('textarea::placeholder { color: transparent !important }')
  window.__placeholdersOff = none
  document.adoptedStyleSheets = [...document.adoptedStyleSheets, none]
  return inks.filter((each) => each.width > 0 && each.height > 0)
})
export const inksBack = (page, selector) => page.$eval(selector, (root) => {
  document.adoptedStyleSheets = document.adoptedStyleSheets.filter((sheet) => sheet !== window.__placeholdersOff)
  const elements = [...root.querySelectorAll('*')]
  for (const element of elements) element.style.removeProperty('color')
  // Drawn once in their own colours before a transition could draw them so.
  root.getBoundingClientRect()
  for (const element of elements) element.style.removeProperty('transition')
})

// A picture of `clip`, a place in the page, in base64: within the window
// wherever the place is whole in it. For one that goes past the window Chrome
// lays the page out again, in a window of another size, and takes it as that
// stands: the pointer is on nothing until it has told the page where it is once
// more, and on a machine that is slow a part may not be drawn yet, so that what
// is behind it is read in its place.
export async function pictureAt(page, clip) {
  const isInWindow = await page.evaluate(({ x, y, width, height }) => {
    const past = Math.max(scrollX - x, scrollY - y, x + width - scrollX - innerWidth, y + height - scrollY - innerHeight)
    return past < 0.01
  }, clip)
  return page.screenshot({ clip, encoding: 'base64', captureBeyondViewport: !isInWindow })
}

// The least contrast each of `inks`, off the page, would have on what is
// now drawn in its box: each with its `ratio`.
export async function leastUnder(page, inks) {
  const x = Math.floor(Math.min(...inks.map((each) => each.x)))
  const y = Math.floor(Math.min(...inks.map((each) => each.y)))
  const clip = {
    x,
    y,
    width: Math.ceil(Math.max(...inks.map((each) => each.x + each.width))) - x,
    height: Math.ceil(Math.max(...inks.map((each) => each.y + each.height))) - y,
  }
  const picture = await pictureAt(page, clip)
  const ratios = await page.evaluate(leastIn, picture, clip, inks)
  return inks.map((each, index) => ({ ...each, ratio: ratios[index] }))
}

// The view that `scroller` finds made one colour edge to edge while `read`
// runs, its content hidden but what `kept` finds among it, and given back as
// it was: what `read` gives.
export async function overColour(page, scroller, colour, read, kept = null) {
  // Until what is hidden or shown again is drawn so: a control whose looks
  // pass one into another takes the focus only from the frame after.
  const drawn = () => page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
  await page.$eval(scroller, (view, colour, kept) => {
    view.style.backgroundColor = colour
    view.style.backgroundImage = 'none'
    for (const child of view.children) if (!kept || !(child.matches(kept) || child.querySelector(kept))) child.style.visibility = 'hidden'
  }, colour, kept)
  await drawn()
  try {
    return await read()
  } finally {
    await page.$eval(scroller, (view) => {
      view.style.removeProperty('background-color')
      view.style.removeProperty('background-image')
      for (const child of view.children) child.style.removeProperty('visibility')
    })
    await drawn()
  }
}

// The colours drawn at `points` of the page, each as [red, green, blue].
export async function drawnAt(page, points) {
  const found = []
  for (const { x, y } of points) {
    const picture = await pictureAt(page, { x, y, width: 1, height: 1 })
    found.push((await page.evaluate(rowsOf, picture))[0].map(Math.round))
  }
  return found
}

// The contrast of two colours, each as [red, green, blue], as WCAG counts it.
export function ratioOf(one, other) {
  const luminance = (colour) => {
    const [r, g, b] = colour.map((value) => {
      value /= 255
      return value <= 0.03928 ? value / 12.92 : Math.pow((value + 0.055) / 1.055, 2.4)
    })
    return 0.2126 * r + 0.7152 * g + 0.0722 * b
  }
  const [high, low] = [luminance(one), luminance(other)].sort((a, b) => b - a)
  return (high + 0.05) / (low + 0.05)
}

// How the edge of a capsule is drawn, read across the middle of each of its
// sides, in lightness, of 255: how much darker the darkest point within 1.5
// outside it is than what lies 3 outside, at the side where that is least;
// and how much lighter the lightest point within 1.5 inside its upper edge
// is than what lies 4 inside.
export async function edgeDrawn(page, selector) {
  const { left, top, right, bottom } = await page.$eval(selector, (part) => {
    const box = part.getBoundingClientRect()
    return { left: box.left + window.scrollX, top: box.top + window.scrollY, right: box.right + window.scrollX, bottom: box.bottom + window.scrollY }
  })
  const [x, y] = [(left + right) / 2, (top + bottom) / 2]
  // Each side's points from 5 inside to 4 outside, a row or a column 1 wide.
  const sides = [{ x, y: top - 4, width: 1, height: 9 }, { x, y: bottom - 5, width: 1, height: 9 }, { x: left - 4, y, width: 9, height: 1 }, { x: right - 5, y, width: 9, height: 1 }]
  const read = []
  for (const clip of sides) {
    const picture = await pictureAt(page, clip)
    read.push(await page.evaluate(async (picture, across) => {
      const bytes = Uint8Array.from(atob(picture), (char) => char.charCodeAt(0))
      const image = await createImageBitmap(new Blob([bytes], { type: 'image/png' }))
      const g = new OffscreenCanvas(image.width, image.height).getContext('2d', { willReadFrequently: true })
      g.drawImage(image, 0, 0)
      const count = across ? image.width : image.height
      return Array.from({ length: count }, (_, at) => {
        const [r, green, b] = g.getImageData(across ? at : 0, across ? 0 : at, 1, 1).data
        return 0.2126 * r + 0.7152 * green + 0.0722 * b
      })
    }, picture, clip.width > clip.height))
  }
  // The points of a side from its edge outwards: the second and the fourth
  // side are read from the inside out, and the others from the outside in.
  const scale = read[0].length / 9
  const outwards = read.map((points, at) => (at % 2 ? points.slice(5 * scale) : points.slice(0, 4 * scale).reverse()))
  const dark = Math.min(...outwards.map((points) => points[3 * scale] - Math.min(...points.slice(0, Math.ceil(1.5 * scale)))))
  const inwards = read[0].slice(4 * scale)
  const bright = Math.max(...inwards.slice(0, Math.ceil(1.5 * scale))) - inwards[4 * scale]
  return { dark: Math.round(dark), bright: Math.round(bright) }
}

// How well a line round a part is seen: the least contrast that it has with
// what lies 4 outside it and with what lies 4 inside, read across the middle
// of the part's upper edge and of its lower one, where the line is the point
// between the two that stands out most from both; or with what lies inside
// alone, for `inside`, where that is what the line is drawn on and anything at
// all may pass outside it.
export async function lineSeen(page, selector, { inside = false } = {}) {
  const { x, top, bottom } = await page.$eval(selector, (part) => {
    const box = part.getBoundingClientRect()
    return { x: Math.round((box.left + box.right) / 2 + window.scrollX), top: box.top + window.scrollY, bottom: box.bottom + window.scrollY }
  })
  const seen = []
  for (const [y, isUpper] of [[top - 4, true], [bottom - 5, false]]) {
    const rows = await page.evaluate(rowsOf, await pictureAt(page, { x, y, width: 1, height: 9 }))
    const beside = inside ? [rows.at(isUpper ? -1 : 0)] : [rows[0], rows.at(-1)]
    const between = !inside ? rows.slice(1, -1) : isUpper ? rows.slice(Math.ceil((rows.length * 4) / 9), -1) : rows.slice(1, Math.floor((rows.length * 5) / 9))
    seen.push(Math.max(...between.map((row) => Math.min(...beside.map((each) => ratioOf(row, each))))))
  }
  return Math.round(Math.min(...seen) * 100) / 100
}

// The least contrast a round part has with what it lies on: at each of its
// four sides, the colour drawn 2 inside its edge against the colour drawn 2
// outside it.
export async function leastRound(page, selector) {
  const { left, top, right, bottom } = await page.$eval(selector, (part) => {
    const box = part.getBoundingClientRect()
    return { left: box.left + window.scrollX, top: box.top + window.scrollY, right: box.right + window.scrollX, bottom: box.bottom + window.scrollY }
  })
  const [x, y] = [(left + right) / 2, (top + bottom) / 2]
  const pairs = [[{ x: left + 2, y }, { x: left - 3, y }], [{ x: right - 3, y }, { x: right + 2, y }], [{ x, y: top + 2 }, { x, y: top - 3 }], [{ x, y: bottom - 3 }, { x, y: bottom + 2 }]]
  const colours = await drawnAt(page, pairs.flat())
  return Math.min(...pairs.map((_, at) => ratioOf(colours[2 * at], colours[2 * at + 1])))
}

// How the focused control's ring is seen: how it is drawn, on the control's
// own box or on its ::before, and its contrast with the colour drawn a point
// inside it, at its left, half way down, and that colour.
export async function ringSeen(page) {
  const ring = await page.evaluate(() => {
    const at = document.activeElement
    const face = getComputedStyle(at, '::before')
    const onFace = face.content !== 'none' && face.outlineStyle !== 'none'
    const drawn = onFace ? face : getComputedStyle(at)
    const box = at.getBoundingClientRect()
    const x = box.left + (onFace ? parseFloat(face.left) : 0) - parseFloat(drawn.outlineOffset)
    return { drawn: `${drawn.outlineWidth} ${drawn.outlineStyle} ${drawn.outlineColor}`, wanted: `3px solid ${window.e2e.colour('ring')}`, ground: window.e2e.colour('background'), ink: drawn.outlineColor, inside: { x: x + window.scrollX, y: Math.floor(box.top + box.height / 2) + window.scrollY } }
  })
  const [inside] = await drawnAt(page, [ring.inside])
  const parse = (colour) => colour.match(/[\d.]+/g).slice(0, 3).map(Number)
  return { drawn: ring.drawn === ring.wanted ? 'the theme\'s' : ring.drawn, onGround: inside.every((value, at) => Math.abs(value - parse(ring.ground)[at]) <= 2), inside, ratio: Math.round(ratioOf(parse(ring.ink), inside) * 100) / 100 }
}

// How sharp what is drawn in `clip`, a place in the page, is, by the letters
// in it: the greatest
// difference in lightness, of 255, between two points of a row 2 apart, as
// far as a letter's stroke is from the room beside it.
export async function sharpest(page, clip) {
  const picture = await pictureAt(page, clip)
  return page.evaluate(async (picture, width) => {
    const bytes = Uint8Array.from(atob(picture), (char) => char.charCodeAt(0))
    const image = await createImageBitmap(new Blob([bytes], { type: 'image/png' }))
    const g = new OffscreenCanvas(image.width, image.height).getContext('2d', { willReadFrequently: true })
    g.drawImage(image, 0, 0)
    const { data } = g.getImageData(0, 0, image.width, image.height)
    const light = (at) => 0.2126 * data[at] + 0.7152 * data[at + 1] + 0.0722 * data[at + 2]
    const apart = Math.round((2 * image.width) / width)
    let most = 0
    for (let y = 0; y < image.height; y += 1) {
      for (let x = 0; x + apart < image.width; x += 1) {
        const at = (y * image.width + x) * 4
        most = Math.max(most, Math.abs(light(at) - light(at + apart * 4)))
      }
    }
    return Math.round(most * 10) / 10
  }, picture, clip.width)
}

// A picture of one colour edge to edge, as the bytes of a PNG, drawn by a
// page of `browser`.
export async function pictureOf(browser, colour, width, height) {
  const page = await browser.newPage()
  try {
    const bytes = await page.evaluate(async (colour, width, height) => {
      const canvas = new OffscreenCanvas(width, height)
      const g = canvas.getContext('2d')
      g.fillStyle = colour
      g.fillRect(0, 0, width, height)
      return [...new Uint8Array(await (await canvas.convertToBlob({ type: 'image/png' })).arrayBuffer())]
    }, colour, width, height)
    return Buffer.from(bytes)
  } finally {
    await page.close()
  }
}

// Runs in the page: the least contrast each of `inks` has in a picture of
// the page given as a PNG in base64 over `clip`: every pixel of its box
// against its own ink, as WCAG counts it.
async function leastIn(picture, clip, inks) {
  const bytes = Uint8Array.from(atob(picture), (char) => char.charCodeAt(0))
  const image = await createImageBitmap(new Blob([bytes], { type: 'image/png' }))
  const canvas = new OffscreenCanvas(image.width, image.height).getContext('2d', { willReadFrequently: true })
  canvas.drawImage(image, 0, 0)
  const { data } = canvas.getImageData(0, 0, image.width, image.height)
  const scale = image.width / clip.width
  const linear = (value) => {
    value /= 255
    return value <= 0.03928 ? value / 12.92 : Math.pow((value + 0.055) / 1.055, 2.4)
  }
  const luminance = ([r, g, b]) => 0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b)
  return inks.map((each) => {
    const share = each.ink[3]
    let least = Infinity
    for (let y = Math.ceil((each.y - clip.y) * scale); y < Math.floor((each.y + each.height - clip.y) * scale); y += 1) {
      for (let x = Math.ceil((each.x - clip.x) * scale); x < Math.floor((each.x + each.width - clip.x) * scale); x += 1) {
        const at = (y * image.width + x) * 4
        const found = luminance([data[at], data[at + 1], data[at + 2]])
        // An ink let through is drawn mixed with what is beneath it.
        const ink = luminance([0, 1, 2].map((channel) => each.ink[channel] * share + data[at + channel] * (1 - share)))
        least = Math.min(least, (Math.max(found, ink) + 0.05) / (Math.min(found, ink) + 0.05))
      }
    }
    return least
  })
}

// Runs in the page: each row of a picture given as a PNG in base64, as the
// mean of its pixels' red, green and blue.
export async function rowsOf(picture) {
  const bytes = Uint8Array.from(atob(picture), (char) => char.charCodeAt(0))
  const image = await createImageBitmap(new Blob([bytes], { type: 'image/png' }))
  const g = new OffscreenCanvas(image.width, image.height).getContext('2d', { willReadFrequently: true })
  g.drawImage(image, 0, 0)
  const { data } = g.getImageData(0, 0, image.width, image.height)
  return Array.from({ length: image.height }, (_, y) => [0, 1, 2].map((channel) => {
    let sum = 0
    for (let x = 0; x < image.width; x += 1) sum += data[(y * image.width + x) * 4 + channel]
    return sum / image.width
  }))
}
