// What a drive reads of a page from its pixels, where computed style cannot
// say what is seen: the words and the marks of a part against whatever is
// drawn beneath them, and a picture row by row. The page itself decodes the
// pictures taken of it.

// The kit's button round a figure that is its own face, as the agent's
// portrait at the top is. What it holds is a picture, with its own ground,
// and neither words nor a mark on another's.
export const FIGURE = '[data-slot=button][data-size=figure]'

// Takes the words and the marks of what `selector` finds off the page, and
// gives each with its box, its ink and the least contrast it is held to:
// each line of words, 4.5 to 1, and each icon, 3 to 1, but what a FIGURE
// holds. inksBack() puts them back.
export const inksOff = (page, selector) => page.$eval(selector, (root, figure) => {
  const drawn = (element) => element && !window.e2e.unseen(element) && !element.closest(figure)
  // A box, less what a part that cuts its words short cuts off.
  const seen = (box, element) => {
    let { left, top, right, bottom } = box
    for (let at = element; at && root.contains(at); at = at.parentElement) {
      if (getComputedStyle(at).overflowX === 'visible') continue
      const cut = at.getBoundingClientRect()
      left = Math.max(left, cut.left)
      right = Math.min(right, cut.right)
    }
    return { x: left, y: top, width: right - left, height: bottom - top }
  }
  const inks = []
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT)
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    if (!node.textContent.trim() || !drawn(node.parentElement)) continue
    const range = document.createRange()
    range.selectNodeContents(node)
    for (const box of range.getClientRects()) inks.push({ name: `“${node.textContent.trim()}”`, ...seen(box, node.parentElement), ink: getComputedStyle(node.parentElement).color, held: 4.5 })
  }
  for (const icon of root.querySelectorAll('svg')) {
    if (!drawn(icon.parentElement)) continue
    const control = icon.closest('button, a')
    inks.push({ name: `the mark of ${control?.id || control?.getAttribute('aria-label') || control?.textContent.trim() || 'the line'}`, ...seen(icon.getBoundingClientRect(), icon), ink: getComputedStyle(icon).color, held: 3 })
  }
  for (const element of root.querySelectorAll('*')) {
    element.style.transition = 'none'
    element.style.color = 'transparent'
  }
  return inks.filter((each) => each.width > 0 && each.height > 0)
}, FIGURE)
export const inksBack = (page, selector) => page.$eval(selector, (root) => {
  const elements = [...root.querySelectorAll('*')]
  for (const element of elements) element.style.removeProperty('color')
  // Drawn once in their own colours before a transition could draw them so.
  root.getBoundingClientRect()
  for (const element of elements) element.style.removeProperty('transition')
})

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
  // A picture is taken by where a thing stands in the page, and a box is
  // read by where it stands in the window.
  const [left, top] = await page.evaluate(() => [window.scrollX, window.scrollY])
  const picture = await page.screenshot({ clip: { ...clip, x: clip.x + left, y: clip.y + top }, encoding: 'base64' })
  const ratios = await page.evaluate(leastIn, picture, clip, inks)
  return inks.map((each, index) => ({ ...each, ratio: ratios[index] }))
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
    const ink = luminance(each.ink.match(/[\d.]+/g).slice(0, 3).map(Number))
    let least = Infinity
    for (let y = Math.ceil((each.y - clip.y) * scale); y < Math.floor((each.y + each.height - clip.y) * scale); y += 1) {
      for (let x = Math.ceil((each.x - clip.x) * scale); x < Math.floor((each.x + each.width - clip.x) * scale); x += 1) {
        const at = (y * image.width + x) * 4
        const found = luminance([data[at], data[at + 1], data[at + 2]])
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
