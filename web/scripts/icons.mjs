// Draws the App's icons from its seal, AppSeal.vue: the seal's paths, read
// from the component, stroked at its own weight in the App's light ink on
// the bottle green, centred, the seal's box of 24 half the icon's width.
// One SVG is the source, with rounded corners or none, and headless Chrome
// renders it to each PNG. It writes into public/: the SVG the page uses as
// its icon; the PNG files the manifest names, the maskable one full bleed
// with the seal inside its middle 60%; the Apple touch icon under both
// names iOS Safari asks for at the site's root, apple-touch-icon.png and
// apple-touch-icon-precomposed.png, square and opaque, since iOS rounds
// the corners itself and draws a transparent pixel black; and favicon.ico,
// which a browser asks for by itself, with a 16 and a 32 pixel PNG in it.
// At 16 pixels the inner arch would fill in, so the 16 draws the outer
// arch and the ground line alone, at a weight of a pixel and a half. Run
// with `npm run icons`; the files it writes are committed.
//
// Chrome is the one on this machine (CHROME_PATH), started headless with a
// profile of its own in a temporary folder; it opens no window.

import assert from 'node:assert/strict'
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import puppeteer from 'puppeteer-core'

const OUT = fileURLToPath(new URL('../public/', import.meta.url))
const SEAL = fileURLToPath(new URL('../src/components/AppSeal.vue', import.meta.url))
const CHROME = process.env.CHROME_PATH ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'

// The seal as AppSeal.vue draws it: in a box of 24, its outer arch, its
// inner arch and its ground line, in that order, and its weight.
const seal = await readFile(SEAL, 'utf8')
const PATHS = [...seal.matchAll(/<path d="([^"]+)" \/>/g)].map((found) => found[1])
const WEIGHT = Number(/stroke-width="([\d.]+)"/.exec(seal)?.[1])
assert.ok(seal.includes('viewBox="0 0 24 24"'), 'AppSeal.vue draws the seal in a box of 24')
assert.equal(PATHS.length, 3, 'AppSeal.vue draws the seal in three paths')
const [OUTER, , GROUND_LINE] = PATHS

// The ground the icons have always had, and the App's light ink.
const GREEN = '#1d3d30'
const INK = '#f3f5f4'
const SIZE = 512

// The icon in a box of 512: the ground, with rounded corners or none, and
// the seal's paths in a box of 256 at its middle, at the weight given in
// the seal's units.
function iconSvg({ corner, paths = PATHS, weight = WEIGHT }) {
  const mark = SIZE / 2
  const at = (SIZE - mark) / 2
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${SIZE} ${SIZE}">
<rect width="${SIZE}" height="${SIZE}"${corner ? ` rx="${(SIZE * corner).toFixed(2)}"` : ''} fill="${GREEN}"/>
<svg x="${at}" y="${at}" width="${mark}" height="${mark}" viewBox="0 0 24 24" fill="none" stroke="${INK}" stroke-width="${weight}" stroke-linecap="round" stroke-linejoin="round">
${paths.map((d) => `<path d="${d}"/>`).join('\n')}
</svg>
</svg>
`
}

// The page's own icon and the manifest's, with rounded corners; the
// maskable one and the Apple touch icon square, full bleed and opaque.
const ROUNDED = { corner: 0.22 }
const SQUARE = { corner: 0 }
// The 16 pixel favicon: the outer arch and the ground line, each a pixel
// and a half wide. The seal's box is 8 pixels there, so a pixel is 3 of
// its units.
const SIXTEEN = { ...ROUNDED, paths: [OUTER, GROUND_LINE], weight: 1.5 * (24 / 8) }

// An ICO file that holds PNG images, each with its size.
function ico(images) {
  const header = Buffer.alloc(6)
  header.writeUInt16LE(0, 0)
  header.writeUInt16LE(1, 2)
  header.writeUInt16LE(images.length, 4)
  const entries = []
  let offset = 6 + 16 * images.length
  for (const { size, data } of images) {
    const entry = Buffer.alloc(16)
    entry.writeUInt8(size >= 256 ? 0 : size, 0)
    entry.writeUInt8(size >= 256 ? 0 : size, 1)
    entry.writeUInt16LE(1, 4)
    entry.writeUInt16LE(32, 6)
    entry.writeUInt32LE(data.length, 8)
    entry.writeUInt32LE(offset, 12)
    offset += data.length
    entries.push(entry)
  }
  return Buffer.concat([header, ...entries, ...images.map((image) => image.data)])
}

const profile = await mkdtemp(path.join(tmpdir(), 'theophilus-icons-'))
const browser = await puppeteer.launch({
  executablePath: CHROME,
  headless: true,
  userDataDir: profile,
  args: ['--headless=new', '--use-mock-keychain', '--password-store=basic', '--no-first-run', '--no-default-browser-check', '--disable-background-networking', '--disable-component-update', '--disable-sync', '--disable-extensions'],
})
try {
  const page = await browser.newPage()
  // The SVG at size pixels square, transparent where it draws nothing.
  const render = async (shape, size) => {
    await page.setViewport({ width: size, height: size, deviceScaleFactor: 1 })
    const markup = iconSvg(shape).replace('<svg ', `<svg width="${size}" height="${size}" `)
    await page.setContent(`<!doctype html><html><head><style>html,body{margin:0;background:transparent}svg{display:block}</style></head><body>${markup}</body></html>`)
    return Buffer.from(await page.screenshot({ type: 'png', omitBackground: true, clip: { x: 0, y: 0, width: size, height: size } }))
  }
  await writeFile(path.join(OUT, 'icon.svg'), iconSvg(ROUNDED))
  await writeFile(path.join(OUT, 'icon-192.png'), await render(ROUNDED, 192))
  await writeFile(path.join(OUT, 'icon-512.png'), await render(ROUNDED, 512))
  await writeFile(path.join(OUT, 'icon-maskable-512.png'), await render(SQUARE, 512))
  const touch = await render(SQUARE, 180)
  await writeFile(path.join(OUT, 'apple-touch-icon.png'), touch)
  await writeFile(path.join(OUT, 'apple-touch-icon-precomposed.png'), touch)
  await writeFile(path.join(OUT, 'favicon.ico'), ico([{ size: 16, data: await render(SIXTEEN, 16) }, { size: 32, data: await render(ROUNDED, 32) }]))
} finally {
  await browser.close()
  await rm(profile, { recursive: true, force: true })
}
