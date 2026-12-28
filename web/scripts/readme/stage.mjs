// A picture of the readme: screens of the App on a ground of the App's own green.
// The ground, the doorway and the words beside it are all that is drawn here; a
// screen is laid down as it was photographed. GitHub draws a readme's picture on
// white in light and on near black in dark, so the ground's corners are round and
// nothing is drawn outside them.
//
// A layout says, for a picture of a given width in points, how high it is, where
// each of its screens stands and what is drawn under them. There are two: row()
// sets screens side by side at one height, and doorway() stands one phone in the
// App's own mark, an arch within an arch, with the name and the line beside it.
//
// The words are set in Marcellus, by Astigmatic, under the SIL Open Font License
// (Marcellus-OFL.txt), which lets it stand in a public picture. A system's own
// typeface stands inside a screen and nowhere else.

import { readFile } from 'node:fs/promises'

const read = (where) => readFile(new URL(where, import.meta.url), 'utf8')

// The App's palette, by its names in src/theme.css; and its mark, by the paths of
// AppSeal.vue.
const PALETTE = Object.fromEntries([...(await read('../../src/theme.css')).matchAll(/--((?:bottle|night|stone)-\w+): (#[0-9a-f]{6});/g)].map(([, name, colour]) => [name, colour]))
const SEAL = [...(await read('../../src/components/AppSeal.vue')).matchAll(/<path d="[^"]+" \/>/g)].join('')
const FONT = (await readFile(new URL('./Marcellus-Regular.ttf', import.meta.url))).toString('base64')

const LOOKS = {
  light: { ground: 'bottle-700', far: 'bottle-600', near: 'bottle-300', words: 'bottle-on', quiet: 'bottle-200', edge: 'bottle-800', shadow: 0.36 },
  dark: { ground: 'bottle-800', far: 'bottle-700', near: 'bottle-500', words: 'night-ink', quiet: 'bottle-200', edge: 'night-700', shadow: 0.5 },
}
// How round the ground's corner is, and a window's, in points, and a phone's, as a
// share of its width.
const CORNER = { ground: 14, window: 12, phone: 0.12 }

const isWide = (width) => width > 600

// Screens side by side, all of one height, and together as wide as the room there
// is.
export const row = (...screens) => (width) => {
  const [room, gap] = [isWide(width) ? 40 : 20, 32]
  const shares = screens.map((screen) => screen.width / screen.height)
  const height = Math.round((width - 2 * room - gap * (screens.length - 1)) / shares.reduce((all, share) => all + share))
  let left = room
  const standing = screens.map((screen, index) => {
    const place = { screen, left, top: room, width: height * shares[index] }
    left += place.width + gap
    return place
  })
  return { height: height + 2 * room, standing, under: () => '' }
}

// One phone in a doorway, whose foot is the picture's, so that it is seen down to
// there; and the mark, the name and the line, beside it or, in a narrow picture,
// over it. An arch is [its radius, the height at which its curve begins].
const DOORWAYS = {
  wide: { height: 419, middle: 600, far: [216, 242], near: [162, 236], phone: [244, 125], mark: 'left: 42px; top: 92px', name: 'left: 46px; top: 144px; font-size: 64px', line: 'left: 47px; top: 232px; font-size: 25px' },
  narrow: { height: 646, middle: 195, far: [186, 398], near: [156, 390], phone: [264, 274], mark: 'left: 174px; top: 30px', name: 'inset: 80px 0 auto; font-size: 54px', line: 'inset: 148px 0 auto; font-size: 20px' },
}
export const doorway = (screen, name, lines) => (width) => {
  const { height, middle, far, near, phone: [wide, top], ...at } = DOORWAYS[isWide(width) ? 'wide' : 'narrow']
  const arch = ([radius, from], colour) => `<path fill="${colour}" d="M${middle - radius} ${height}V${from}a${radius} ${radius} 0 0 1 ${2 * radius} 0V${height}Z" />`
  const under = (colours) => `
    <svg width="${width}" height="${height}">${arch(far, colours.far)}${arch(near, colours.near)}</svg>
    <svg style="${at.mark}" width="42" height="42" viewBox="0 0 24 24" fill="none" stroke="${colours.quiet}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">${SEAL}</svg>
    <p style="${at.name}; line-height: 1.1; color: ${colours.words}">${name}</p>
    <p style="${at.line}; line-height: 1.36; color: ${colours.quiet}">${lines[isWide(width) ? 'wide' : 'narrow'].join('<br />')}</p>`
  return { height, standing: [{ screen, left: middle - wide / 2, top, width: wide }], under }
}

// A picture of `width` points in a theme, at `scale` pixels to the point.
// `photograph` gives a screen's PNG at a scale, and each is taken at the one at
// which it stands. The picture is a WebP, at a quality at which its words are a
// PNG's to the eye, and a quarter of the size.
export async function drawn(browser, photograph, layout, width, theme, scale) {
  const { shadow, ...names } = LOOKS[theme]
  const colours = Object.fromEntries(Object.entries(names).map(([part, name]) => [part, PALETTE[name]]))
  const { height, standing, under } = layout(width)
  const screens = []
  for (const { screen, left, top, width: wide } of standing) {
    const shot = await photograph(screen, theme, (scale * wide) / screen.width)
    const corner = screen.isPhone ? wide * CORNER.phone : CORNER.window
    screens.push(`<img src="data:image/png;base64,${shot.toString('base64')}" style="left: ${left}px; top: ${top}px; width: ${wide}px; height: ${(wide * screen.height) / screen.width}px; border-radius: ${corner}px" />`)
  }
  const page = await browser.newPage()
  try {
    await page.setViewport({ width, height, deviceScaleFactor: scale })
    await page.setContent(`<!doctype html><style>
      @font-face { font-family: Marcellus; src: url(data:font/ttf;base64,${FONT}) }
      body { margin: 0; background: transparent }
      main { position: relative; height: ${height}px; overflow: hidden; border-radius: ${CORNER.ground}px; background: ${colours.ground}; font-family: Marcellus; text-align: ${isWide(width) ? 'left' : 'center'} }
      main > * { position: absolute; margin: 0 }
      main > svg:first-child { inset: 0 }
      img { box-shadow: 0 0 0 1px ${colours.edge}, 0 24px 48px rgb(0 0 0 / ${shadow}) }
    </style><main>${under(colours)}${screens.join('')}</main>`)
    await page.evaluate(() => Promise.all([document.fonts.ready, ...[...document.images].map((image) => image.decode())]))
    return Buffer.from(await page.screenshot({ type: 'webp', quality: 95, omitBackground: true }))
  } finally {
    await page.close()
  }
}
