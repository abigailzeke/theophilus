// What the drive of a panel's tile reads, on the kit's page of it
// (kit/pages/panel-tile.vue).

import { fileURLToPath } from 'node:url'

// The picture the page's panels lead by, served at the route the App makes
// its address of.
export const fixtures = {
  files: {
    '/api/outputs/block-picture.svg': { type: 'image/svg+xml', path: fileURLToPath(new URL('./block-picture.svg', import.meta.url)) },
  },
}

// The widths a phone may have, the narrowest first.
export const WIDTHS = [320, 360, 390, 430]

// Runs `look` with the page at each width in turn, then gives the page its
// own again; and returns what each found, a line for each problem, by its
// width.
export async function atWidths({ page, mode, settle }, look) {
  const found = []
  for (const width of WIDTHS) {
    await page.setViewport({ ...mode.viewport, width })
    await settle()
    found.push(...(await look(width)).map((problem) => `at ${width}, ${problem}`))
  }
  await page.setViewport(mode.viewport)
  await settle()
  return found
}

// The least contrast, from pixels, of every word and every mark drawn in
// what `selector` finds, against what is behind it: each word at 4.5 to 1,
// and each icon and each share's ring or bar at 3 to 1. The words and the
// marks are hidden, a picture is read, and every pixel of the box each had is
// held against its ink, so that a ground that is a gradient, or a mark laid
// faint behind the words, counts as it is drawn. With `isShaded` something is
// laid over the words too, as the pointer's shade is, and each one's ink is
// read from a second picture, in which its box is filled with it; without,
// it is the ink the page computes. For a picture that goes past the window
// Chrome lays the page out again, and takes it as that stands: the pointer is
// on nothing until it has told the page where it is once more, and a part of
// an opened dialog may not be drawn yet, so that the page behind it is read in
// its place. So a picture keeps to the window wherever what is read is whole
// in it, as a dialog is, and as pointedAt() has put it.
async function fromPixels(page, selector, isShaded) {
  const { items, clip, isInWindow } = await page.$eval(selector, hide)
  const picture = () => page.screenshot({ clip, encoding: 'base64', captureBeyondViewport: !isInWindow })
  const behind = await picture()
  if (isShaded) await page.$eval(selector, fill)
  const filled = isShaded ? await picture() : null
  const least = await page.evaluate(leastOf, behind, filled, clip, items)
  await page.$eval(selector, show)
  const words = least.filter((each) => each.meant === 4.5)
  const marks = least.filter((each) => each.meant === 3)
  const lowest = (some) => Math.min(...some.map((each) => each.least))
  return { problems: least.filter((each) => !(each.least >= each.meant)).map((each) => `${each.least.toFixed(2)}: ${each.what}`), words: lowest(words), marks: lowest(marks), read: least.length }
}

// The least contrast, so, of what each of `selectors` finds, one after
// another: the lowest of the words and of the marks, and a line for each
// problem, by the state it is of. `at`, where it is given, puts the pointer
// where it is to be before each is read, and gives what says whether it was
// there to the end.
export async function lowestOf(page, selectors, { at = null } = {}) {
  const found = { words: Infinity, marks: Infinity, problems: [] }
  for (const selector of selectors) {
    const what = selector.replace(/^.*kit-([a-z-]+).*$/, '$1')
    const isThere = await at?.(selector)
    const { words, marks, problems, read } = await fromPixels(page, selector, at !== null)
    if (at && !(await isThere())) found.problems.push(`${what}: the pointer is not on it`)
    if (!read) found.problems.push(`${what}: nothing read`)
    found.problems.push(...problems.map((problem) => `${what}, ${problem}`))
    found.words = Math.min(found.words, words)
    found.marks = Math.min(found.marks, marks)
  }
  return found
}

// Puts what a selector finds whole in the window, and the mouse on the
// control that `control` finds in it, and gives what says whether it is
// there still.
export const pointedAt = ({ page, settle }, control) => async (selector) => {
  const isWhole = await page.$eval(selector, (root) => {
    root.scrollIntoView({ block: 'center' })
    const { top, bottom } = root.getBoundingClientRect()
    return top >= 0 && bottom <= window.innerHeight
  })
  if (!isWhole) throw new Error(`${selector} is not whole in the window`)
  await page.hover(`${selector} ${control}`)
  await settle()
  return () => page.$eval(`${selector} ${control}`, (element) => element.matches(':hover'))
}

// Runs in the page: what is drawn of each word and each mark, with its ink,
// and then neither.
function hide(root) {
  const items = []
  const shownOf = (rect, from) => {
    let { left, top, right, bottom } = rect
    for (let at = from; at && at !== root.parentElement; at = at.parentElement) {
      if (getComputedStyle(at).overflow === 'visible') continue
      const clip = at.getBoundingClientRect()
      left = Math.max(left, clip.left)
      top = Math.max(top, clip.top)
      right = Math.min(right, clip.right)
      bottom = Math.min(bottom, clip.bottom)
    }
    return right - left > 1 && bottom - top > 1 ? { x: left + scrollX, y: top + scrollY, width: right - left, height: bottom - top } : null
  }
  const add = (what, meant, rects, element, ink) => {
    const boxes = rects.map((rect) => shownOf(rect, element)).filter(Boolean)
    if (boxes.length) element.dataset.ink = ink
    items.push(...boxes.map((box) => ({ what, meant, ink, ...box })))
  }
  for (const element of window.e2e.texts(root, { anywhere: true })) {
    for (const node of element.childNodes) {
      if (node.nodeType !== Node.TEXT_NODE || !node.textContent.trim()) continue
      const range = document.createRange()
      range.selectNodeContents(node)
      add(`"${node.textContent.trim().slice(0, 30)}"`, 4.5, [...range.getClientRects()], element, getComputedStyle(element).color)
    }
  }
  const marks = [...root.querySelectorAll('svg')].filter((svg) => !window.e2e.unseen(svg) && getComputedStyle(svg.parentElement).opacity === '1' && getComputedStyle(svg).opacity === '1')
  for (const svg of marks) {
    if (svg.closest('[data-slot=spinner]')) continue
    const share = svg.closest('[data-slot=progress], [data-testid=meter-bar]') && svg.querySelector('circle:last-of-type, rect:last-of-type')
    const { stroke, fill, color } = getComputedStyle(share || svg)
    add(share ? 'a share’s ring or bar' : `the icon ${svg.closest('[data-testid]')?.dataset.testid}`, 3, [svg.getBoundingClientRect()], svg, [stroke, share ? fill : color].find((ink) => ink !== 'none'))
    svg.dataset.hidden = svg.style.visibility
    svg.style.visibility = 'hidden'
  }
  root.style.setProperty('-webkit-text-fill-color', 'transparent')
  const box = root.getBoundingClientRect()
  const isInWindow = box.left >= 0 && box.top >= 0 && box.right <= window.innerWidth && box.bottom <= window.innerHeight
  return { items, isInWindow, clip: { x: box.left + scrollX, y: box.top + scrollY, width: box.width, height: box.height } }
}

// Runs in the page, after hide(): each word and each mark as a box of its
// ink, where it stands among what is over it and under it.
function fill(root) {
  for (const element of root.querySelectorAll('[data-ink]')) {
    element.style.backgroundColor = element.dataset.ink
    if (element.dataset.hidden === undefined) continue
    element.style.visibility = element.dataset.hidden
    for (const part of element.children) part.style.visibility = 'hidden'
  }
}

function show(root) {
  root.style.removeProperty('-webkit-text-fill-color')
  for (const element of root.querySelectorAll('[data-ink]')) {
    element.style.removeProperty('background-color')
    delete element.dataset.ink
  }
  for (const svg of root.querySelectorAll('svg[data-hidden]')) {
    svg.style.visibility = svg.dataset.hidden
    for (const part of svg.children) part.style.removeProperty('visibility')
    delete svg.dataset.hidden
  }
}

// Runs in the page: the least contrast of each item, its ink that in the
// middle of its box in the second picture, where there is one, and mixed with
// what is behind it where it lets that through.
async function leastOf(behind, filled, clip, items) {
  const read = async (picture) => {
    const bytes = Uint8Array.from(atob(picture), (char) => char.charCodeAt(0))
    const image = await createImageBitmap(new Blob([bytes], { type: 'image/png' }))
    const canvas = new OffscreenCanvas(image.width, image.height).getContext('2d', { willReadFrequently: true })
    canvas.drawImage(image, 0, 0)
    const { data } = canvas.getImageData(0, 0, image.width, image.height)
    const at = (column, row) => {
      const first = (row * image.width + column) * 4
      return { r: data[first], g: data[first + 1], b: data[first + 2] }
    }
    return { scale: image.width / clip.width, at }
  }
  const { scale, at } = await read(behind)
  const inks = filled && await read(filled)
  // A colour as it is drawn, however it is written, with its share.
  const g = new OffscreenCanvas(1, 1).getContext('2d', { willReadFrequently: true })
  const inkOf = (colour) => {
    g.clearRect(0, 0, 1, 1)
    g.fillStyle = colour
    g.fillRect(0, 0, 1, 1)
    const [r, green, b, a] = g.getImageData(0, 0, 1, 1).data
    return { r, g: green, b, a: a / 255 }
  }
  // An ink let through is drawn mixed with what is beneath it.
  const drawnOver = (ink, under) => Object.fromEntries(['r', 'g', 'b'].map((channel) => [channel, ink[channel] * ink.a + under[channel] * (1 - ink.a)]))
  return items.map(({ what, meant, ink, x, y, width, height }) => {
    const [left, top] = [(x - clip.x) * scale, (y - clip.y) * scale]
    const [right, bottom] = [left + width * scale, top + height * scale]
    const drawn = inks ? { ...inks.at(Math.floor((left + right) / 2), Math.floor((top + bottom) / 2)), a: 1 } : inkOf(ink)
    let least = Infinity
    for (let row = Math.ceil(top); row < Math.floor(bottom); row += 1) {
      for (let column = Math.ceil(left); column < Math.floor(right); column += 1) least = Math.min(least, window.kit.ratio(drawnOver(drawn, at(column, row)), at(column, row)))
    }
    return { what, meant, least }
  })
}

// Runs in the page, on tiles: every line of words that goes on past the side
// of what cuts it there ends in an ellipsis, so that none is cut through a
// letter from the side either.
export function endedLines(root) {
  const problems = []
  for (const element of window.e2e.texts(root, { anywhere: true })) {
    if (window.kit.cutAway(element)) continue
    const range = document.createRange()
    range.selectNodeContents(element)
    const words = range.getBoundingClientRect()
    let [right, isEnded] = [Infinity, false]
    for (let at = element; at && at !== root; at = at.parentElement) {
      const { overflow, textOverflow, webkitLineClamp } = getComputedStyle(at)
      if (overflow === 'visible') continue
      const clip = at.getBoundingClientRect()
      if (clip.right < right - 0.5) [right, isEnded] = [clip.right, false]
      if (clip.right < right + 0.5) isEnded ||= textOverflow === 'ellipsis' || webkitLineClamp !== 'none'
    }
    if (words.right > right + 0.5 && !isEnded) problems.push(`"${element.textContent.trim().slice(0, 24)}" goes on ${(words.right - right).toFixed(1)} past what cuts it`)
  }
  return problems
}

// Runs in the page, on tiles that show rows: all that is drawn of a row, its
// words, its picture and the circle at its end, stands inside it, so that no
// hairline runs through any of it.
export function keptToRows(root) {
  const problems = []
  for (const row of root.querySelectorAll('[data-testid=tile-rows] li')) {
    const box = row.getBoundingClientRect()
    for (const part of row.querySelectorAll('h3 bdi, p, [data-slot=item-content] > *, [data-slot=block-reply], [data-slot=block-tone], [data-slot=picture]')) {
      if (window.e2e.unseen(part)) continue
      const { top, bottom } = part.getBoundingClientRect()
      if (top < box.top - 0.5 || bottom > box.top + row.clientHeight + 0.5) problems.push(`"${(part.textContent.trim() || part.dataset.slot).slice(0, 24)}" from ${(top - box.top).toFixed(1)} to ${(bottom - box.top).toFixed(1)}, in a row ${row.clientHeight} high`)
    }
  }
  return problems
}

// Runs in the page, on tiles: what a title of two lines and the words that run
// on under it, those that lead or the first of each row, owe each other. Where
// a title has two lines, none of those words would have more lines with it at
// one; and where one has a line alone for their sake, they would have fewer
// with it at two. A title over its age has one all the same, and so has one
// over one row of more.
export function givesWay(root) {
  const problems = []
  for (const tile of root.querySelectorAll('[data-testid=panel-tile]:not([data-brief])')) {
    const title = tile.querySelector('[data-testid=tile-title] bdi')
    const words = [...tile.querySelectorAll('[class*=line-clamp-room]')]
    if (!words.length) continue
    const drawn = () => words.reduce((sum, each) => sum + each.clientHeight, 0)
    const lines = () => Math.round(title.clientHeight / parseFloat(getComputedStyle(title).lineHeight))
    const inLines = (count) => {
      title.style.webkitLineClamp = count
      const found = [lines(), drawn()]
      title.style.removeProperty('-webkit-line-clamp')
      return found
    }
    const [has, isCut, now] = [lines(), words.some((each) => each.scrollHeight > each.clientHeight + 1), drawn()]
    const said = `"${words[0].textContent.trim().slice(0, 24)}" under "${title.textContent.trim().slice(0, 24)}"`
    if (has === 2 && isCut && inLines('1')[1] > now) problems.push(`${said} is cut to ${now} for a second line of the title's, of ${inLines('1')[1]}`)
    const isHeld = tile.querySelector('[data-testid=tile-age]') || (tile.querySelector('[data-slot=block-more]') && tile.querySelectorAll('li').length === 1)
    if (has === 1 && !isHeld && inLines('2')[0] === 2 && inLines('2')[1] >= now) problems.push(`${said} gains nothing by the title's second line, which is not drawn`)
  }
  return problems
}

// Runs in the page, on tiles: draws them as an older browser does, which
// cannot divide one length by another and so cannot count the lines a room
// has, or, by `isOlder` false, as this one does again. Such a browser drops
// the one declaration of the theme's `line-clamp-room` that it cannot read,
// and keeps the rest.
export function asOlder(root, isOlder) {
  for (const words of root.querySelectorAll('[class*=line-clamp-room]')) words.style.webkitLineClamp = isOlder ? 'none' : ''
}

// Runs in the page, on tiles: the cause of each that could not be read, by the
// tile's number on its wall or the name of its state. It is `drawn`, all of its
// words within the room it stands in, where that has the height for it under
// what comes before it, and `gone`, none of them, where it has not; and its
// words are those the title is heard by, with no end of their own.
export function causes(root) {
  const found = { problems: [], drawn: [], gone: [] }
  for (const cause of root.querySelectorAll('[data-testid=tile-cause]')) {
    const tile = cause.closest('[data-testid=panel-tile]')
    const name = tile.dataset.panel ?? cause.closest('[data-testid^=kit-tile-]').dataset.testid.replace('kit-tile-', '')
    const said = (problem) => found.problems.push(`${name}, "${cause.textContent.slice(0, 40)}": ${problem}`)
    const room = cause.parentElement
    const box = room.getBoundingClientRect()
    const range = document.createRange()
    range.selectNodeContents(cause)
    const lines = [...range.getClientRects()]
    const isIn = ({ left, right, top, bottom }) => left > box.left - 0.5 && right < box.right + 0.5 && top > box.top - 1.5 && bottom < box.bottom + 1.5
    const isOut = ({ left, right, top, bottom }) => left > box.right - 0.5 || right < box.left + 0.5 || top > box.bottom - 0.5 || bottom < box.top + 0.5
    const before = [...room.children].slice(0, [...room.children].indexOf(cause))
    const high = [...before, cause].reduce((sum, part) => sum + part.getBoundingClientRect().height, 0)
    const hasRoom = high < box.height + 0.5
    if (lines.length && lines.every(isIn)) found.drawn.push(name)
    else if (lines.every(isOut)) found.gone.push(name)
    else said(`${lines.filter(isIn).length} of its ${lines.length} lines are drawn`)
    if (hasRoom !== found.drawn.includes(name)) said(`it is ${hasRoom ? 'not drawn' : 'drawn'}, ${high.toFixed(1)} high with what is before it in a room of ${box.height.toFixed(1)}`)
    const { webkitLineClamp, textOverflow } = getComputedStyle(cause)
    if (webkitLineClamp !== 'none' || textOverflow !== 'clip' || cause.scrollHeight > cause.clientHeight + 1) said('it is ended before its end')
    if (!tile.querySelector('[data-testid=tile-title]').getAttribute('aria-label').endsWith(cause.textContent)) said('the title is heard by other words')
  }
  return found
}

// Runs in the page, on a tile's state: every line of words that is drawn is
// drawn whole, neither its top nor its foot cut away; and, where `unbroken`,
// no word of them goes on in the line below.
export function wholeWords(root, unbroken = true) {
  const problems = []
  for (const element of window.e2e.texts(root, { anywhere: true })) {
    for (const node of element.childNodes) {
      if (node.nodeType !== Node.TEXT_NODE || !node.textContent.trim()) continue
      const words = node.textContent
      let clip = { left: -Infinity, top: -Infinity, right: Infinity, bottom: Infinity }
      for (let at = element; at && at !== root; at = at.parentElement) {
        if (getComputedStyle(at).overflow === 'visible') continue
        const box = at.getBoundingClientRect()
        clip = { left: Math.max(clip.left, box.left), top: Math.max(clip.top, box.top), right: Math.min(clip.right, box.right), bottom: Math.min(clip.bottom, box.bottom) }
      }
      const range = document.createRange()
      range.selectNodeContents(node)
      for (const line of range.getClientRects()) {
        const isOut = line.left >= clip.right - 0.5 || line.right <= clip.left + 0.5 || line.top >= clip.bottom - 1.5 || line.bottom <= clip.top + 1.5
        // A line's box may stand a point past what cuts it, its letters not.
        if (!isOut && (line.top < clip.top - 1.5 || line.bottom > clip.bottom + 1.5)) problems.push(`a line of "${words.trim().slice(0, 24)}" from ${line.top.toFixed(1)} to ${line.bottom.toFixed(1)}, drawn from ${clip.top.toFixed(1)} to ${clip.bottom.toFixed(1)}`)
      }
      if (!unbroken) continue
      for (const found of words.matchAll(/[\p{L}\p{N}:%£,.’]+/gu)) {
        range.setStart(node, found.index)
        range.setEnd(node, found.index + found[0].length)
        const tops = new Set([...range.getClientRects()].filter((box) => box.width > 0).map((box) => Math.round(box.top)))
        if (tops.size > 1) problems.push(`"${found[0]}" broken over ${tops.size} lines`)
      }
    }
  }
  return problems
}
