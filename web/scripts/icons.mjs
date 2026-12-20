// Draws the App's icons from Loggia's own look: the portrait's arch, lit
// as its niche is, on the App's bottle green, with no letter and no logo
// of anyone's. One SVG is the source, and headless Chrome renders it to
// each PNG. It writes into public/: the SVG the page uses as its icon; the
// PNG files the manifest names; the Apple touch icon under both names iOS
// Safari asks for at the site's root, apple-touch-icon.png and
// apple-touch-icon-precomposed.png, square and opaque, since iOS rounds
// the corners itself and draws a transparent pixel black; and
// favicon.ico, which a browser asks for by itself, with a 16 and a 32
// pixel PNG in it. Run with `npm run icons`; the files it writes are
// committed.
//
// Chrome is the one on this machine (CHROME_PATH), started headless with a
// profile of its own in a temporary folder; it opens no window.

import { mkdtemp, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import puppeteer from 'puppeteer-core'

const OUT = fileURLToPath(new URL('../public/', import.meta.url))
const CHROME = process.env.CHROME_PATH ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'

// Loggia's bottle green, and the rose niche the icons were drawn with, as
// the App's stylesheet before direction A gave them in light.
const GREEN = '#1d3d30'
const NICHE_TOP = '#f8eef0'
const NICHE_BOTTOM = '#ead6da'

// The icon in a square of 512: the ground, with rounded corners or none,
// and the arch, as wide as the share of the square given, in the
// portrait's proportions, 36 by 44, its foot's corners as the portrait's.
function iconSvg({ corner, width }) {
  const size = 512
  const w = size * width
  const h = (w * 44) / 36
  const half = w / 2
  const foot = (w * 3) / 36
  const left = (size - w) / 2
  const right = left + w
  const top = (size - h) / 2
  const shoulder = top + half
  const bottom = top + h
  const f = (n) => n.toFixed(2)
  const arch = [
    `M${f(left)} ${f(shoulder)}`,
    `A${f(half)} ${f(half)} 0 0 1 ${f(right)} ${f(shoulder)}`,
    `V${f(bottom - foot)}`,
    `A${f(foot)} ${f(foot)} 0 0 1 ${f(right - foot)} ${f(bottom)}`,
    `H${f(left + foot)}`,
    `A${f(foot)} ${f(foot)} 0 0 1 ${f(left)} ${f(bottom - foot)}`,
    'Z',
  ].join(' ')
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${size} ${size}">
<defs><linearGradient id="niche" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${NICHE_TOP}"/><stop offset="1" stop-color="${NICHE_BOTTOM}"/></linearGradient></defs>
<rect width="${size}" height="${size}"${corner ? ` rx="${f(size * corner)}"` : ''} fill="${GREEN}"/>
<path d="${arch}" fill="url(#niche)"/>
</svg>
`
}

// The page's own icon and the manifest's, with rounded corners; the
// maskable one full bleed, with the arch inside the safe circle; and the
// Apple touch icon square and opaque.
const ROUNDED = { corner: 0.22, width: 0.42 }
const SQUARE = { corner: 0, width: 0.42 }
const MASKABLE = { corner: 0, width: 0.34 }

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
  await writeFile(path.join(OUT, 'icon-maskable-512.png'), await render(MASKABLE, 512))
  const touch = await render(SQUARE, 180)
  await writeFile(path.join(OUT, 'apple-touch-icon.png'), touch)
  await writeFile(path.join(OUT, 'apple-touch-icon-precomposed.png'), touch)
  await writeFile(path.join(OUT, 'favicon.ico'), ico([{ size: 16, data: await render(ROUNDED, 16) }, { size: 32, data: await render(ROUNDED, 32) }]))
} finally {
  await browser.close()
  await rm(profile, { recursive: true, force: true })
}
