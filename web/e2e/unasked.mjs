// What a drive cannot ask of the browser it runs in, by what that browser
// says of itself, and never by the machine's name: what is not asked prints
// a line that says so and why, and the rest is held there as anywhere.

// What of a glass, read from its pixels, is not what a person sees where
// Chrome draws without a GPU, as it does on GitHub's runners: each with why,
// and the pages it is so on, by their scale and their theme.
const WITHOUT_GPU = {
  'the ground inside a ring': { why: 'which leaves the tint of the glass on the ground inside a ring', on: () => true },
  'the letters beneath an edge': { why: 'which softens nothing beneath the scroll edge at a scale above 1', on: ({ scale }) => scale > 1 },
  'the shadow at an edge': { why: 'which draws the faint shadow of a light glass in whole steps at a scale of 1', on: ({ scale, dark }) => scale === 1 && !dark },
}

// `record`, which takes a check's name, whether it holds and its detail, for
// a check of `what` on `page`; or, where the page's browser cannot be asked
// it, what skips the check in its place.
export async function askedOfGlass(page, what, record) {
  const { why, on } = WITHOUT_GPU[what]
  const drawn = await page.evaluate(() => ({ scale: devicePixelRatio, dark: matchMedia('(prefers-color-scheme: dark)').matches }))
  if (!on(drawn) || (await hasGpu(page.browser()))) return record
  return (name) => skipped(name, `Chrome draws without a GPU here, ${why}`)
}

// Whether the words of what `selector` finds on `page`, or of the parts
// right inside it, are drawn in San Francisco, the typeface of macOS, for
// `name`, a part of a check that knows its widths alone.
export async function inSanFrancisco(page, selector, name) {
  const faces = await facesOf(page, selector)
  if (!faces.length) throw new Error(`no words are drawn in ${selector}`)
  if (faces.every((face) => face.startsWith('.SF '))) return true
  skipped(name, `the widths are those of San Francisco, the typeface of macOS, and the words are drawn in ${faces.join(' and ')} here`)
  return false
}

const skipped = (name, why) => console.log(`skipped: ${name}: ${why}`)

async function hasGpu(browser) {
  const session = await browser.target().createCDPSession()
  try {
    return (await session.send('SystemInfo.getInfo')).gpu.featureStatus.gpu_compositing === 'enabled'
  } finally {
    await session.detach()
  }
}

async function facesOf(page, selector) {
  const session = await page.createCDPSession()
  try {
    await session.send('DOM.enable')
    await session.send('CSS.enable')
    const { root } = await session.send('DOM.getDocument')
    const { nodeId } = await session.send('DOM.querySelector', { nodeId: root.nodeId, selector })
    return (await session.send('CSS.getPlatformFontsForNode', { nodeId })).fonts.map((font) => font.familyName)
  } finally {
    await session.detach()
  }
}
