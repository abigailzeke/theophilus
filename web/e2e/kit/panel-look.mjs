// What the drives of a panel's tile and of its capsule both read, on the
// kit's pages of the two (kit/pages/panel-tile.vue, panel-capsule.vue).

import { fileURLToPath } from 'node:url'

// The picture both pages' panels lead by, served at the route the App makes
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
// and each icon and each ring's share at 3 to 1. The words and the marks are
// hidden, a picture is read, and every pixel of the box each had is held
// against its own ink, so that a ground that is a gradient, a fill let
// through, or a mark laid faint behind the words counts as it is drawn.
// `over` is a colour put behind the whole of it meanwhile.
export async function fromPixels(page, selector, over = null) {
  const { items, clip } = await page.$eval(selector, hide, over)
  const picture = await page.screenshot({ clip, encoding: 'base64', captureBeyondViewport: true })
  const least = await page.evaluate(leastOf, picture, clip, items)
  await page.$eval(selector, show)
  const words = least.filter((each) => each.meant === 4.5)
  const marks = least.filter((each) => each.meant === 3)
  const lowest = (some) => Math.min(...some.map((each) => each.least))
  return { problems: least.filter((each) => each.least < each.meant).map((each) => `${each.least.toFixed(2)}: ${each.what}`), words: lowest(words), marks: lowest(marks), read: least.length }
}

// Runs in the page: what is drawn of each word and each mark, with its ink,
// and then neither.
function hide(root, over) {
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
  const add = (what, ink, meant, rects, from) => items.push(...rects.map((rect) => shownOf(rect, from)).filter(Boolean).map((box) => ({ what, ink, meant, ...box })))
  for (const element of window.e2e.texts(root, { anywhere: true })) {
    for (const node of element.childNodes) {
      if (node.nodeType !== Node.TEXT_NODE || !node.textContent.trim()) continue
      const range = document.createRange()
      range.selectNodeContents(node)
      add(`"${node.textContent.trim().slice(0, 30)}"`, getComputedStyle(element).color, 4.5, [...range.getClientRects()], element)
    }
  }
  const marks = [...root.querySelectorAll('svg')].filter((svg) => !window.e2e.unseen(svg) && getComputedStyle(svg.parentElement).opacity === '1' && getComputedStyle(svg).opacity === '1')
  for (const svg of marks) {
    const ring = svg.closest('[data-slot=progress], [data-slot=spinner]') && svg.querySelector('circle:last-of-type')
    if (svg.closest('[data-slot=spinner]')) continue
    add(ring ? 'a ring’s share' : `the icon ${svg.closest('[data-testid]')?.dataset.testid}`, getComputedStyle(ring || svg).stroke.startsWith('rgb') ? getComputedStyle(ring || svg).stroke : getComputedStyle(svg).color, 3, [svg.getBoundingClientRect()], svg)
    svg.dataset.hidden = svg.style.visibility
    svg.style.visibility = 'hidden'
  }
  root.style.setProperty('-webkit-text-fill-color', 'transparent')
  if (over) root.style.backgroundColor = over
  const box = root.getBoundingClientRect()
  return { items, clip: { x: box.left + scrollX, y: box.top + scrollY, width: box.width, height: box.height } }
}

function show(root) {
  root.style.removeProperty('-webkit-text-fill-color')
  root.style.removeProperty('background-color')
  for (const svg of root.querySelectorAll('svg[data-hidden]')) {
    svg.style.visibility = svg.dataset.hidden
    delete svg.dataset.hidden
  }
}

// Runs in the page: the least contrast of each item in the picture.
async function leastOf(picture, clip, items) {
  const bytes = Uint8Array.from(atob(picture), (char) => char.charCodeAt(0))
  const image = await createImageBitmap(new Blob([bytes], { type: 'image/png' }))
  const canvas = new OffscreenCanvas(image.width, image.height).getContext('2d', { willReadFrequently: true })
  canvas.drawImage(image, 0, 0)
  const { data } = canvas.getImageData(0, 0, image.width, image.height)
  const scale = image.width / clip.width
  return items.map(({ what, ink, meant, x, y, width, height }) => {
    const [r, g, b] = ink.match(/[\d.]+/g).map(Number)
    let least = Infinity
    for (let row = Math.ceil((y - clip.y) * scale); row < Math.floor((y + height - clip.y) * scale); row += 1) {
      for (let column = Math.ceil((x - clip.x) * scale); column < Math.floor((x + width - clip.x) * scale); column += 1) {
        const at = (row * image.width + column) * 4
        least = Math.min(least, window.kit.ratio({ r, g, b }, { r: data[at], g: data[at + 1], b: data[at + 2] }))
      }
    }
    return { what, meant, least }
  })
}

// Runs in the page, on a tile's or a capsule's state: every line of words
// that is drawn is drawn whole, neither its top nor its foot cut away; and,
// where `unbroken`, no word of them goes on in the line below.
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
