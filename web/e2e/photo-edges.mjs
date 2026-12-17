// The agent's photo at its edges, end to end, against
// the built App served by the real API server with the real photo's check
// behind it (e2e/photo_server.py), in headless Chrome with a profile of its
// own. Every picture is drawn here, of nobody. Each check prints passed or
// FAILED with what it found; the run ends 1 when any failed.
//
// What is checked: what the App really sends for a photograph whose Exif
// holds a location, a date, a camera and an orientation of 6, read segment
// by segment, and that it is turned upright; the controls at 320, 390 and
// 430 points, in light and dark, measured; that the arch does not move when
// the photo arrives late; a file that is not a picture; pictures far wider
// than high, far higher than wide, smaller than the arch, and of forty
// megapixels; a second picture chosen while the first is being sent; the
// first start left without confirming the names; the initial standing when
// the photo kept is gone; and the photo's own address opened as a page, and
// put in a frame, an img, a script and an object from the App's own page.

import { spawn } from 'node:child_process'
import { mkdir, mkdtemp, readFile, rm, unlink, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import readline from 'node:readline'
import { fileURLToPath } from 'node:url'
import puppeteer from 'puppeteer-core'
import { failedLoad, listen } from './drive.mjs'
import { python } from './python.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const ROOT = path.resolve(HERE, '../..')
const CHROME = process.env.CHROME_PATH ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const PYTHON = python()
const SHOTS = process.env.E2E_SHOTS ? path.resolve(process.env.E2E_SHOTS) : null

const scratch = await mkdtemp(path.join(tmpdir(), 'theophilus-photo-edges-'))
const profile = path.join(scratch, 'chrome')
await mkdir(profile)
if (SHOTS) await mkdir(SHOTS, { recursive: true })

const browser = await puppeteer.launch({
  executablePath: CHROME,
  protocolTimeout: 120000,
  headless: true,
  userDataDir: profile,
  args: ['--headless=new', '--use-mock-keychain', '--password-store=basic', '--no-first-run', '--no-default-browser-check',
    '--disable-background-networking', '--disable-component-update', '--disable-sync', '--disable-default-apps',
    '--disable-extensions', '--disable-domain-reliability', '--metrics-recording-only', '--no-pings'],
})

const urls = new WeakMap()
const results = []
// What every page of the App heard.
const heard = []
// What the drive provokes on purpose, which the browser logs: a load the
// server refuses, and the photo refused as a script and as a frame.
const provoked = (message) => failedLoad(message) || /^(Refused to execute script from|Framing) '/.test(message.text())
function check(name, ok, found) {
  results.push({ name, ok })
  console.log(`${ok ? 'passed' : 'FAILED'}: ${name}${found === undefined ? '' : ` | ${typeof found === 'string' ? found : JSON.stringify(found)}`}`)
}

try {
  await main()
  check('no page of the App wrote to the console or broke the content security policy', heard.length === 0, heard)
} catch (error) {
  console.error(error)
  results.push({ name: 'the run', ok: false })
} finally {
  await browser.close()
  await rm(scratch, { recursive: true, force: true })
}
const failed = results.filter((r) => !r.ok).length
console.log(`${results.length - failed} passed, ${failed} failed`)
process.exit(failed ? 1 : 0)

async function main() {
  const drawn = await drawAll()

  // 1. What the App sends for a photograph with a location, a date, a camera
  // and an orientation of 6 in its Exif, and whether it is turned upright.
  {
    const server = await startServer()
    const { page, context, bodies } = await device(server, { width: 390, height: 844 }, 'light')
    try {
      await firstStart(page)
      const field = await page.$('[data-testid=names-figure] input[type=file]')
      await field.uploadFile(drawn.rotated.file)
      await waitLoaded(page, '[data-testid=names-form] [data-testid=portrait-photo]')
      const sent = Buffer.from(await page.evaluate(() => window.__sent ?? ''), 'base64')
      const kept = await readFile(server.kept)
      check('the body sent is the file the server keeps', sent.length > 0 && sent.equals(kept), { sent: sent.length, kept: kept.length, puts: bodies.length })
      const segments = jpegSegments(kept)
      check('what is sent holds no segment but the JFIF header, a colour profile, tables, frame and scan', segments.every((s) => ['APP0 JFIF', 'APP2 ICC_', 'DQT', 'SOF0', 'DHT', 'SOS', 'EOI'].includes(s)), segments)
      // The colour profile is the browser's own, the one any canvas of it
      // writes, and not the original's.
      const profileOf = (data) => { const at = data.indexOf(Buffer.from('ICC_PROFILE\0', 'latin1')); return at < 0 ? null : data.subarray(at - 4, at - 4 + 2 + data.readUInt16BE(at - 2)) }
      const blank = profileOf(drawn.dawnPrepared)
      check("what is sent holds a colour profile, the browser's own, byte for byte that of a canvas drawn here", Boolean(profileOf(kept)) && blank && profileOf(kept).equals(blank), { sent: profileOf(kept)?.length ?? null, canvas: blank?.length ?? null })
      for (const [what, bytes] of Object.entries(drawn.rotated.secrets)) check(`what is sent holds nothing of the original's ${what}`, !kept.includes(bytes))
      const size = await page.$eval('[data-testid=names-form] [data-testid=portrait-photo]', (img) => [img.naturalWidth, img.naturalHeight])
      // The round frame's square.
      check('the photograph turned by its orientation is kept at 768 by 768', size[0] === 768 && size[1] === 768, size)
      // Drawn: the top half red and the bottom half blue, stored lying on its
      // side with an orientation of 6, so that upright the left is blue and
      // the right is red.
      const colours = await page.$eval('[data-testid=names-form] [data-testid=portrait-photo]', (img) => {
        const c = document.createElement('canvas')
        c.width = img.naturalWidth
        c.height = img.naturalHeight
        const g = c.getContext('2d', { willReadFrequently: true })
        g.drawImage(img, 0, 0)
        const at = (x, y) => Array.from(g.getImageData(x, y, 1, 1).data.slice(0, 3))
        return { left: at(40, 384), right: at(588, 384), top: at(314, 40), bottom: at(314, 728) }
      })
      const blue = (p) => p[2] > 150 && p[0] < 100
      const red = (p) => p[0] > 150 && p[2] < 100
      check('the photograph is turned upright: blue at the left, red at the right', blue(colours.left) && red(colours.right), colours)

      // The first start left without confirming the names: the photo is
      // still the agent's on a reload.
      await page.reload({ waitUntil: 'load' })
      await page.waitForSelector('#name-user')
      await waitLoaded(page, '[data-testid=names-form] [data-testid=portrait-photo]').catch(() => undefined)
      check('after a reload at the first start, the photo sent is shown and can be changed or removed',
        JSON.stringify(await buttons(page, '[data-testid=names-figure]')) === JSON.stringify(['Change photo', 'Remove photo']), await buttons(page, '[data-testid=names-figure]'))
    } finally {
      await context.close()
      await server.stop()
    }
  }

  // 2. Pictures of every shape, a file that is not one, and forty megapixels.
  {
    const server = await startServer()
    const { page, context, bodies } = await device(server, { width: 390, height: 844 }, 'light')
    try {
      await firstStart(page)
      // Each cropped to the round frame's square.
      for (const [name, expected] of [['wide', [10, 10]], ['tall', [10, 10]], ['tiny', [20, 20]], ['huge', [768, 768]]]) {
        const before = bodies.filter((b) => b.method === 'PUT').length
        const field = await page.$('[data-testid=names-figure] input[type=file]')
        const started = Date.now()
        await field.uploadFile(drawn[name].file)
        await page.waitForFunction((n) => window.__puts >= n, { timeout: 60000 }, before + 1).catch(() => undefined)
        await page.waitForFunction(() => !document.querySelector('[data-testid=photo-choose][aria-busy=true]'), { timeout: 60000 })
        const took = Date.now() - started
        await waitLoaded(page, '[data-testid=names-form] [data-testid=portrait-photo]').catch(() => undefined)
        const size = await page.$eval('[data-testid=names-form] [data-testid=portrait-photo]', (img) => [img.naturalWidth, img.naturalHeight]).catch(() => null)
        const error = await page.$eval('[data-testid=names-figure] [role=alert]', (p) => p.textContent).catch(() => null)
        check(`a picture ${drawn[name].what} is kept at ${expected.join(' by ')}`, size && size[0] === expected[0] && size[1] === expected[1], { size, error, took })
      }
      const puts = bodies.filter((b) => b.method === 'PUT').length
      const field = await page.$('[data-testid=names-figure] input[type=file]')
      await field.uploadFile(drawn.text.file)
      await page.waitForSelector('[data-testid=names-figure] [role=alert]', { timeout: 10000 }).catch(() => undefined)
      const said = await page.$eval('[data-testid=names-figure] [role=alert]', (p) => p.textContent).catch(() => null)
      check('a file that is not a picture is said in a sentence, and nothing is sent', said === 'Could not read this image. Choose another.' && bodies.filter((b) => b.method === 'PUT').length === puts, said)
    } finally {
      await context.close()
      await server.stop()
    }
  }

  // 3. A second picture chosen while the first is being sent.
  {
    const server = await startServer()
    const { page, context, bodies } = await device(server, { width: 390, height: 844 }, 'light', { holdPut: true })
    try {
      await firstStart(page)
      const field = await page.$('[data-testid=names-figure] input[type=file]')
      await field.uploadFile(drawn.tiny.file)
      await page.waitForFunction(() => window.__held === 1, { timeout: 10000 })
      const busyWords = await buttons(page, '[data-testid=names-figure]')
      await (await page.$('[data-testid=names-figure] input[type=file]')).uploadFile(drawn.wide.file)
      await sleep(800)
      await page.evaluate(() => window.__release())
      await page.waitForFunction(() => !document.querySelector('[data-testid=photo-choose][aria-busy=true]'), { timeout: 10000 })
      await waitLoaded(page, '[data-testid=names-form] [data-testid=portrait-photo]')
      const size = await page.$eval('[data-testid=names-form] [data-testid=portrait-photo]', (img) => [img.naturalWidth, img.naturalHeight])
      const puts = bodies.filter((b) => b.method === 'PUT').length
      check('a second picture chosen while the first is sent is not sent, and the first stands', puts === 1 && size[0] === 20 && size[1] === 20, { puts, size, busyWords })
    } finally {
      await context.close()
      await server.stop()
    }
  }

  // 4. The screens at 320, 390 and 430 points, light and dark, measured; and
  // the arch, at the top and at the opening, that does not move when the
  // photo arrives late.
  for (const width of [320, 390, 430]) {
    for (const theme of ['light', 'dark']) {
      const server = await startServer()
      const { page, context } = await device(server, { width, height: 844 }, theme)
      try {
        await firstStart(page)
        let found = await page.evaluate(audit)
        check(`${width} ${theme}: the first start with no photo measures`, !found.problems.length, found)
        await (await page.$('[data-testid=names-figure] input[type=file]')).uploadFile(drawn.dawn.file)
        await waitLoaded(page, '[data-testid=names-form] [data-testid=portrait-photo]')
        await sleep(200)
        found = await page.evaluate(audit)
        check(`${width} ${theme}: the first start with a photo measures`, !found.problems.length, found)
        if (SHOTS) await page.screenshot({ path: path.join(SHOTS, `photo-edges-names-${width}-${theme}.png`) })
        await page.click('[data-testid=names-form] button[type=submit]')
        await page.waitForSelector('#composer-text')
        await page.click('#open-settings')
        await page.waitForSelector('[data-testid=settings-panel] [data-testid=grant], [data-testid=settings-panel] [data-testid=settings-says]')
        await waitLoaded(page, '[data-testid=profile] [data-testid=portrait-photo]')
        await sleep(200)
        found = await page.evaluate(audit)
        check(`${width} ${theme}: Settings with a photo measures`, !found.problems.length, found)
        const sizes = await page.$$eval('[data-testid=photo-control] button', (each) => each.map((b) => { const r = b.getBoundingClientRect(); return [b.textContent.trim(), Math.round(r.width), Math.round(r.height), Math.round(r.left), Math.round(r.top)] }))
        check(`${width} ${theme}: the photo's controls in Settings`, sizes.every(([, w, h]) => w >= 44 && h >= 44), sizes)
        if (SHOTS) await page.screenshot({ path: path.join(SHOTS, `photo-edges-settings-${width}-${theme}.png`) })
      } finally {
        await context.close()
      }

      // A second device whose photo arrives two seconds late.
      const late = await device(server, { width, height: 844 }, theme, { delayPhoto: 2000 })
      try {
        await late.page.goto(server.url)
        await late.page.waitForSelector('#composer-text')
        await late.page.waitForSelector('[data-testid=top] [data-testid=portrait-photo]')
        const where = () => late.page.evaluate(() => ['[data-testid=top] [data-testid=agent-portrait]', '[data-testid=who-name]', '[data-testid=opening] [data-testid=agent-portrait]', '#composer-text'].map((s) => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect(); return [s, Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)] }))
        const before = await where()
        const loadedBefore = await late.page.$eval('[data-testid=top] [data-testid=portrait-photo]', (img) => img.complete && img.naturalWidth > 0)
        await waitLoaded(late.page, '[data-testid=top] [data-testid=portrait-photo]', 10000)
        await sleep(200)
        const after = await where()
        check(`${width} ${theme}: nothing moves when the photo arrives late`, !loadedBefore && JSON.stringify(before) === JSON.stringify(after), { loadedBefore, before, after })
      } finally {
        await late.context.close()
      }

      // The photo kept gone from the disk while the names still carry it:
      // the initial stands.
      if (width === 390 && theme === 'light') {
        const version = (await (await fetch(`${server.url}/api/names`)).json()).photo
        await unlink(server.kept)
        const gone = await device(server, { width, height: 844 }, theme)
        try {
          await gone.page.evaluateOnNewDocument((v) => {
            const real = window.fetch
            window.fetch = async (...args) => {
              const response = await real(...args)
              if (String(args[0]).startsWith('/api/names')) {
                const data = await response.clone().json()
                data.photo = v
                return new Response(JSON.stringify(data), { status: 200, headers: { 'Content-Type': 'application/json' } })
              }
              return response
            }
          }, version)
          await gone.page.goto(server.url, { waitUntil: 'load' })
          await gone.page.waitForSelector('[data-testid=top] [data-testid=agent-portrait]')
          await sleep(500)
          const shown = await gone.page.evaluate(() => [Boolean(document.querySelector('[data-testid=top] [data-testid=portrait-photo]')), document.querySelector('[data-testid=top] [data-testid=portrait-initial]')?.textContent])
          check('a photo the server no longer has leaves the initial standing', shown[0] === false && shown[1] === 'R', shown)
        } finally {
          await gone.context.close()
        }
      }
      await server.stop()
    }
  }

  // 5. The photo's own address: opened as a page, and put in a frame, an
  // img, a script and an object from the App's own page.
  {
    const server = await startServer()
    const { page, context } = await device(server, { width: 390, height: 844 }, 'light')
    try {
      const jpeg = await (await fetch(`${server.url}/api/names`)).json()
      void jpeg
      const base = drawn.dawnPrepared
      const script = Buffer.from('*/window.ranAsScript=true;/*<html><body><script>window.ranAsPage=true;parent.ranInFrame=true</script></body></html>', 'latin1')
      const comment = Buffer.concat([Buffer.from([0xff, 0xfe, (script.length + 2) >> 8, (script.length + 2) & 0xff]), script])
      const polyglot = Buffer.concat([base.subarray(0, 2), comment, base.subarray(2)])
      const sent = await fetch(`${server.url}/api/agent-photo`, { method: 'PUT', body: polyglot, headers: { 'Content-Type': 'text/html' } })
      const version = (await sent.json()).photo
      check('a JPEG holding a page and a script in a comment is kept', sent.status === 200)
      const appPolicy = (await fetch(`${server.url}/`)).headers.get('content-security-policy')
      check("the App's page's own policy", true, appPolicy)
      await page.goto(server.url, { waitUntil: 'load' })
      const url = `/api/agent-photo?v=${version}`
      const found = await page.evaluate(async (url) => {
        const out = {}
        const wait = (ms) => new Promise((r) => setTimeout(r, ms))
        const img = new Image()
        out.img = await new Promise((resolve) => { img.onload = () => resolve(`loaded ${img.naturalWidth}x${img.naturalHeight}`); img.onerror = () => resolve('error'); img.src = url })
        const s = document.createElement('script')
        out.script = await new Promise((resolve) => { s.onload = () => resolve('loaded'); s.onerror = () => resolve('error'); s.src = url; document.head.appendChild(s) })
        out.ranAsScript = window.ranAsScript ?? null
        const f = document.createElement('iframe')
        f.src = url
        document.body.appendChild(f)
        await new Promise((resolve) => { f.onload = resolve; setTimeout(resolve, 3000) })
        try { out.frame = f.contentDocument ? f.contentDocument.contentType : 'opaque' } catch (e) { out.frame = `opaque: ${e.name}` }
        out.ranInFrame = window.ranInFrame ?? null
        const o = document.createElement('object')
        o.data = url
        o.type = 'text/html'
        document.body.appendChild(o)
        await wait(1500)
        try { out.object = o.contentDocument ? o.contentDocument.contentType : 'none' } catch (e) { out.object = `opaque: ${e.name}` }
        out.ranInObject = window.ranInFrame ?? null
        return out
      }, url)
      check('from the App\'s page, the photo shows as an img and runs as nothing', found.img.startsWith('loaded') && found.script === 'error' && found.ranAsScript === null && found.ranInFrame === null && found.ranInObject === null, found)
      const alone = await context.newPage()
      let dialog = null
      alone.on('dialog', async (d) => { dialog = d.message(); await d.dismiss() })
      const opened = await alone.goto(`${server.url}${url}`, { waitUntil: 'load' })
      const state = await alone.evaluate(() => [document.contentType, window.ranAsPage ?? null, document.scripts.length])
      check('opened as a page, the photo is an image and runs nothing', state[0] === 'image/jpeg' && state[1] === null && dialog === null, { state, headers: opened.headers() })
    } finally {
      await context.close()
      await server.stop()
    }
  }
}

// The pictures, each drawn here, of nobody.
async function drawAll() {
  const context = await browser.createBrowserContext()
  const page = await context.newPage()
  const draw = async (kind, width, height, type = 'image/jpeg') => {
    const base64 = await page.evaluate(async (kind, width, height, type) => {
      const canvas = document.createElement('canvas')
      canvas.width = width
      canvas.height = height
      const g = canvas.getContext('2d')
      if (kind === 'halves') {
        g.fillStyle = '#d01010'
        g.fillRect(0, 0, width, height / 2)
        g.fillStyle = '#1010d0'
        g.fillRect(0, height / 2, width, height / 2)
      } else {
        const sky = g.createLinearGradient(0, 0, 0, height)
        sky.addColorStop(0, '#f3d6c4')
        sky.addColorStop(1, '#3f6550')
        g.fillStyle = sky
        g.fillRect(0, 0, width, height)
        g.fillStyle = '#f7efe2'
        g.beginPath()
        g.arc(width * 0.5, height * 0.4, Math.min(width, height) * 0.2, 0, Math.PI * 2)
        g.fill()
      }
      const blob = await new Promise((resolve) => canvas.toBlob(resolve, type, 0.9))
      const bytes = new Uint8Array(await blob.arrayBuffer())
      let text = ''
      for (let i = 0; i < bytes.length; i += 1) text += String.fromCharCode(bytes[i])
      return btoa(text)
    }, kind, width, height, type)
    return Buffer.from(base64, 'base64')
  }
  const save = async (name, bytes) => {
    const file = path.join(scratch, name)
    await writeFile(file, bytes)
    return file
  }
  const halves = await draw('halves', 1600, 1200)
  const { segment, secrets } = exif(6)
  const rotatedBytes = Buffer.concat([halves.subarray(0, 2), segment, halves.subarray(2)])
  const dawn = await draw('dawn', 1600, 1200)
  const out = {
    rotated: { file: await save('rotated.jpg', rotatedBytes), secrets },
    dawn: { file: await save('dawn.jpg', dawn) },
    wide: { file: await save('wide.png', await draw('dawn', 4000, 10, 'image/png')), what: 'of 4,000 by 10' },
    tall: { file: await save('tall.png', await draw('dawn', 10, 4000, 'image/png')), what: 'of 10 by 4,000' },
    tiny: { file: await save('tiny.png', await draw('dawn', 20, 20, 'image/png')), what: 'of 20 by 20, smaller than the frame' },
    huge: { file: await save('huge.jpg', await draw('dawn', 8000, 5000)), what: 'of 8,000 by 5,000, forty megapixels' },
    text: { file: await save('notes.jpg', Buffer.from('These are notes, and no picture at all.\n', 'utf8')) },
  }
  // A small JPEG as the App would prepare it, for the polyglot.
  out.dawnPrepared = await draw('dawn', 90, 110)
  await context.close()
  return out
}

// An Exif segment, little-endian: a camera, a date, an orientation, and a
// GPS IFD with a latitude and a longitude.
function exif(orientationValue) {
  const entries = (list) => {
    const out = Buffer.alloc(2 + list.length * 12 + 4)
    out.writeUInt16LE(list.length, 0)
    list.forEach(([tag, type, count, value], index) => {
      const at = 2 + index * 12
      out.writeUInt16LE(tag, at)
      out.writeUInt16LE(type, at + 2)
      out.writeUInt32LE(count, at + 4)
      if (Buffer.isBuffer(value)) value.copy(out, at + 8)
      else out.writeUInt32LE(value, at + 8)
    })
    return out
  }
  const make = Buffer.from('MARKED-CAMERA-ONLY\0', 'latin1')
  const date = Buffer.from('2026:12:12 09:41:07\0', 'latin1')
  const latitude = Buffer.alloc(24)
  ;[51, 1, 45, 1, 7, 1].forEach((v, i) => latitude.writeUInt32LE(v, i * 4))
  const longitude = Buffer.alloc(24)
  ;[1, 1, 15, 1, 29, 1].forEach((v, i) => longitude.writeUInt32LE(v, i * 4))
  const ifd0At = 8
  const dataAt = ifd0At + 2 + 4 * 12 + 4
  const makeAt = dataAt
  const dateAt = makeAt + make.length
  const gpsAt = dateAt + date.length
  const latitudeAt = gpsAt + 2 + 4 * 12 + 4
  const longitudeAt = latitudeAt + 24
  const orientation = Buffer.alloc(4)
  orientation.writeUInt16LE(orientationValue, 0)
  const ifd0 = entries([[0x010f, 2, make.length, makeAt], [0x0112, 3, 1, orientation], [0x0132, 2, date.length, dateAt], [0x8825, 4, 1, gpsAt]])
  const gps = entries([[0x0001, 2, 2, Buffer.from('N\0\0\0', 'latin1')], [0x0002, 5, 3, latitudeAt], [0x0003, 2, 2, Buffer.from('W\0\0\0', 'latin1')], [0x0004, 5, 3, longitudeAt]])
  const tiff = Buffer.concat([Buffer.from('II*\0', 'latin1'), Buffer.from([8, 0, 0, 0]), ifd0, make, date, gps, latitude, longitude])
  const body = Buffer.concat([Buffer.from('Exif\0\0', 'latin1'), tiff])
  const length = Buffer.alloc(2)
  length.writeUInt16BE(body.length + 2, 0)
  return {
    segment: Buffer.concat([Buffer.from([0xff, 0xe1]), length, body]),
    secrets: { Exif: Buffer.from('Exif\0\0', 'latin1'), camera: Buffer.from('MARKED-CAMERA-ONLY', 'latin1'), date: Buffer.from('2026:12:12 09:41:07', 'latin1'), latitude, longitude },
  }
}

// The segments of a JPEG, by name, in order.
function jpegSegments(data) {
  const names = { 0xc0: 'SOF0', 0xc2: 'SOF2', 0xc4: 'DHT', 0xda: 'SOS', 0xdb: 'DQT', 0xdd: 'DRI', 0xfe: 'COM', 0xd9: 'EOI' }
  const out = []
  let at = 2
  while (at < data.length) {
    if (data[at] !== 0xff) return [...out, `junk at ${at}`]
    const code = data[at + 1]
    if (code === 0xd9) { out.push('EOI'); break }
    const length = data.readUInt16BE(at + 2)
    let name = names[code] ?? `0x${code.toString(16)}`
    if (code >= 0xe0 && code <= 0xef) name = `APP${code - 0xe0} ${data.subarray(at + 4, at + 4 + 4).toString('latin1').replace(/[^ -~]/g, '')}`
    out.push(name)
    at += 2 + length
    if (code === 0xda) {
      while (at < data.length && !(data[at] === 0xff && data[at + 1] !== 0 && !(data[at + 1] >= 0xd0 && data[at + 1] <= 0xd7))) at += 1
    }
  }
  return out
}

async function startServer() {
  const folder = await mkdtemp(path.join(scratch, 'server-'))
  const child = spawn(PYTHON, [path.join(HERE, 'photo_server.py'), folder], {
    stdio: ['pipe', 'pipe', 'pipe'],
    env: { ...process.env, PYTHONPATH: [path.join(ROOT, 'src'), path.join(ROOT, 'tests', 'theophilus')].join(path.delimiter), PYTHONDONTWRITEBYTECODE: '1' },
  })
  const lines = readline.createInterface({ input: child.stdout })
  const queue = []
  let waiting = null
  lines.on('line', (line) => { if (waiting) { const r = waiting; waiting = null; r(line) } else queue.push(line) })
  const next = () => new Promise((resolve) => { if (queue.length) return resolve(queue.shift()); waiting = resolve })
  const [host, port] = JSON.parse(await next()).address
  return {
    url: `http://${host}:${port}`,
    kept: path.join(folder, 'settings', 'agent-photo'),
    async stop() {
      child.stdin.end()
      await next()
      await new Promise((resolve) => (child.exitCode !== null ? resolve() : child.once('exit', resolve)))
    },
  }
}

async function device(server, size, theme, options = {}) {
  const context = await browser.createBrowserContext()
  const page = await context.newPage()
  await listen(page, heard, { expected: provoked })
  urls.set(page, server.url)
  await page.emulate({ viewport: { ...size, deviceScaleFactor: 2, isMobile: true, hasTouch: true }, userAgent: await browser.userAgent() })
  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
  const bodies = []
  await page.evaluateOnNewDocument((hold) => {
    window.__puts = 0
    window.__held = 0
    const real = window.fetch
    window.fetch = async (input, init) => {
      if (init && init.method === 'PUT' && String(input).startsWith('/api/agent-photo')) {
        window.__puts += 1
        if (init.body instanceof Blob) {
          const bytes = new Uint8Array(await init.body.arrayBuffer())
          let text = ''
          for (let i = 0; i < bytes.length; i += 1) text += String.fromCharCode(bytes[i])
          window.__sent = btoa(text)
          window.__sentType = init.body.type
        }
        if (hold) {
          window.__held += 1
          await new Promise((resolve) => { window.__release = resolve })
        }
      }
      return real(input, init)
    }
  }, Boolean(options.holdPut))
  if (options.delayPhoto) {
    await page.setRequestInterception(true)
    page.on('request', (request) => {
      if (new URL(request.url()).pathname === '/api/agent-photo' && request.method() === 'GET') setTimeout(() => request.continue(), options.delayPhoto)
      else request.continue()
    })
  }
  page.on('request', (request) => {
    if (request.method() === 'PUT' && new URL(request.url()).pathname === '/api/agent-photo') {
      const data = request.postData()
      bodies.push({ method: 'PUT', body: data === undefined ? null : Buffer.from(data, 'latin1') })
    }
  })
  return { page, context, bodies }
}

// The stream of notices is held open, so the network is never idle: each
// page is taken as loaded, and then waited on for what it shows.
async function firstStart(page) {
  await page.goto(urls.get(page), { waitUntil: 'load' })
  await page.waitForSelector('#name-user')
  await page.$eval('#name-agent', (input) => { input.value = '' })
  await page.type('#name-agent', 'Rowan')
  await page.type('#name-user', 'Ines')
}

async function buttons(page, within) {
  return page.$$eval(`${within} button`, (each) => each.map((button) => button.textContent.trim()))
}

async function waitLoaded(page, selector, timeout = 15000) {
  await page.waitForFunction((where) => {
    const img = document.querySelector(where)
    return img && img.complete && img.naturalWidth > 0
  }, { timeout, polling: 100 }, selector)
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

// The measure of a screen, as photo.mjs measures it.
function audit() {
  const problems = []
  const width = window.innerWidth
  if (document.documentElement.scrollWidth > width) problems.push(`the page is ${document.documentElement.scrollWidth} wide`)
  const parse = (colour) => {
    const found = colour.match(/rgba?\(([^)]+)\)/)
    if (!found) return null
    const parts = found[1].split(/[ ,/]+/).filter(Boolean).map(Number)
    return { r: parts[0], g: parts[1], b: parts[2], a: parts.length > 3 ? parts[3] : 1 }
  }
  const lum = ({ r, g, b }) => {
    const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4) }
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)
  }
  const blend = (top, under) => ({ r: top.r * top.a + under.r * (1 - top.a), g: top.g * top.a + under.g * (1 - top.a), b: top.b * top.a + under.b * (1 - top.a), a: 1 })
  const behind = (element) => {
    const layers = []
    for (let at = element; at; at = at.parentElement) {
      const background = parse(getComputedStyle(at).backgroundColor)
      if (background && background.a > 0) layers.push(background)
      if (background && background.a === 1) break
    }
    let colour = parse(getComputedStyle(document.body).backgroundColor) ?? { r: 255, g: 255, b: 255, a: 1 }
    for (let index = layers.length - 1; index >= 0; index -= 1) colour = blend(layers[index], colour)
    return colour
  }
  const opacity = (element) => { let found = 1; for (let at = element; at; at = at.parentElement) found *= Number(getComputedStyle(at).opacity); return found }
  const { unseen } = window.e2e
  const ratio = (a, b) => { const [high, low] = [lum(a), lum(b)].sort((x, y) => y - x); return (high + 0.05) / (low + 0.05) }
  let lowest = 99
  let lowestWhere = ''
  const seen = new Set()
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT)
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    if (!node.textContent.trim()) continue
    const element = node.parentElement
    if (!element || seen.has(element) || unseen(element)) continue
    seen.add(element)
    const box = element.getBoundingClientRect()
    if (!box.width || !box.height || box.bottom < 0 || box.top > window.innerHeight) continue
    const under = behind(element)
    const fg = parse(getComputedStyle(element).color)
    const shown = blend({ ...fg, a: fg.a * opacity(element) }, under)
    const found = ratio(shown, under)
    if (found < lowest) { lowest = found; lowestWhere = `"${node.textContent.trim().slice(0, 30)}"` }
    if (found < 4.5) problems.push(`contrast ${found.toFixed(2)}: "${node.textContent.trim().slice(0, 40)}"`)
  }
  const { problems: small, smallest } = window.e2e.controls()
  problems.push(...small)
  for (const element of document.querySelectorAll('body *')) {
    if (unseen(element)) continue
    const box = element.getBoundingClientRect()
    if (!box.width || !box.height) continue
    let left = box.left
    let right = box.right
    for (let at = element.parentElement; at; at = at.parentElement) {
      if (getComputedStyle(at).overflowX !== 'visible') { const clip = at.getBoundingClientRect(); left = Math.max(left, clip.left); right = Math.min(right, clip.right) }
    }
    if (right > left && (left < -0.5 || right > width + 0.5)) problems.push(`past the side: ${element.tagName}.${element.className?.baseVal ?? element.className}`)
  }
  return { problems, lowest: Number(lowest.toFixed(2)), lowestWhere, smallest }
}
