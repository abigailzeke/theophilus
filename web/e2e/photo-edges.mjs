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
// the photo kept is gone; the photo's own address opened as a page, and
// put in a frame, an img, a script and an object from the App's own page;
// and the looks of the first start and of the photo's control that a user
// would notice gone, read from computed style against the theme's tokens.

import { spawn } from 'node:child_process'
import { mkdir, mkdtemp, readFile, rm, unlink, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import readline from 'node:readline'
import { fileURLToPath } from 'node:url'
import puppeteer from 'puppeteer-core'
import { QUIET, listen, measure, openSections, quiet, refuse } from './drive.mjs'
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
function check(name, ok, found) {
  results.push({ name, ok })
  console.log(`${ok ? 'passed' : 'FAILED'}: ${name}${found === undefined ? '' : ` | ${typeof found === 'string' ? found : JSON.stringify(found)}`}`)
}

try {
  await main()
  check(QUIET, quiet().length === 0, quiet())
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
    const { page, context, bodies } = await device(server, { width: 390, height: 844 }, 'light', { hold: '/api/agent-photo' })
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
        let found = await page.evaluate(() => window.e2e.audit())
        check(`${width} ${theme}: the first start with no photo measures`, !found.problems.length, found)
        await (await page.$('[data-testid=names-figure] input[type=file]')).uploadFile(drawn.dawn.file)
        await waitLoaded(page, '[data-testid=names-form] [data-testid=portrait-photo]')
        await sleep(200)
        found = await page.evaluate(() => window.e2e.audit())
        check(`${width} ${theme}: the first start with a photo measures`, !found.problems.length, found)
        if (SHOTS) await page.screenshot({ path: path.join(SHOTS, `photo-edges-names-${width}-${theme}.png`) })
        await page.click('[data-testid=names-form] button[type=submit]')
        await page.waitForSelector('#composer-text')
        await page.click('#open-settings')
        await page.waitForSelector('[data-testid=settings-panel] [data-testid=grant], [data-testid=settings-panel] [data-testid=settings-says]')
        await openSections(page, 'agent')
        await waitLoaded(page, '[data-testid=profile] [data-testid=portrait-photo]')
        await sleep(200)
        found = await page.evaluate(() => window.e2e.audit())
        check(`${width} ${theme}: Settings with a photo measures`, !found.problems.length, found)
        if (SHOTS) await page.screenshot({ path: path.join(SHOTS, `photo-edges-settings-${width}-${theme}.png`) })
        await page.click('#back-to-conversation')
        await page.waitForSelector('#open-agent')
        await openAgent(page)
        found = await page.evaluate(() => window.e2e.audit())
        check(`${width} ${theme}: the agent's dialog with a photo measures`, !found.problems.length, found)
        const sizes = await page.$$eval('[data-testid=photo-control] button', (each) => each.map((b) => { const r = b.getBoundingClientRect(); return [b.textContent.trim(), Math.round(r.width), Math.round(r.height), Math.round(r.left), Math.round(r.top)] }))
        check(`${width} ${theme}: the photo's controls in the dialog`, sizes.length === 2 && sizes.every(([, w, h]) => w >= 44 && h >= 44), sizes)
        if (SHOTS) await page.screenshot({ path: path.join(SHOTS, `photo-edges-dialog-${width}-${theme}.png`) })
      } finally {
        await context.close()
      }

      // A second device whose photo arrives two seconds late.
      const late = await device(server, { width, height: 844 }, theme, { delayPhoto: 2000 })
      try {
        await late.page.goto(server.url)
        await late.page.waitForSelector('#composer-text')
        await late.page.waitForSelector('[data-testid=top] [data-testid=portrait-photo]')
        // The box's row takes a second line at 320 once the week's usage is
        // read, which is no work of the photo's.
        await late.page.waitForSelector('[data-testid=usage-ring]')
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
          // Both answers that carry the photo's version still carry it, each
          // the server's own in everything else, its notice's number among
          // its headers: with one of them, or that number, left out, the App
          // would take the photo away and ask for it again.
          await gone.page.evaluateOnNewDocument((photo) => {
            const real = window.fetch
            window.fetch = async (...args) => {
              const response = await real(...args)
              if (!['/api/names', '/api/permissions'].includes(args[0])) return response
              return new Response(JSON.stringify({ ...(await response.json()), photo }), { status: response.status, headers: response.headers })
            }
          }, version)
          // The server answers 404 for the photo that is gone, as it should.
          refuse(404, '/api/agent-photo')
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
      // The photo refused as a script, for its type, and as a frame, twice.
      refuse('script', '/api/agent-photo')
      refuse('frame', '/')
      refuse('frame', '/')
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

  // 6. The looks a user would notice gone.
  await looks(drawn)
}

// The looks of the first start and of the photo's control that a user
// would notice gone, on a phone, a phone on its side and a desktop, light
// and dark: each field at rest, focused by the keyboard and in error;
// Continue at rest, focused and held while the names are saved; the
// photo's frame, and its pills, their height among their looks; the
// sentence when a picture cannot be read; the product's name in the
// text's colour, with the card a desktop draws round the form, or in flow
// above the column a phone keeps, on its side as well; and the photo's
// pills in the agent's dialog, about the middle of his name.
async function looks(drawn) {
  const modes = [
    ['phone', { width: 390, height: 844 }, false],
    ['phone on its side', { width: 844, height: 390 }, false],
    ['desktop', { width: 1280, height: 800 }, true],
  ]
  for (const [name, size, desktop] of modes) {
    for (const theme of ['light', 'dark']) {
      const mode = `${name} ${theme}`
      const server = await startServer()
      const { page, context } = await device(server, size, theme, { desktop, hold: '/api/names' })
      // The pointer off every control, and past the kit's transitions, the
      // longest of which is the theme's base.
      const look = async (what) => {
        if (desktop) await page.mouse.move(1, 1)
        await sleep(300)
        return page.evaluate(looksOf, what)
      }
      const expect = async (label, what) => {
        const problems = await look(what)
        check(`${mode}: ${label}`, !problems.length, problems)
      }
      try {
        await page.goto(server.url, { waitUntil: 'load' })
        await page.waitForSelector('#name-user')
        await sleep(300)
        await expect(desktop ? 'the form a card in the middle, the name fixed at the top left' : 'the form a column under the name, which stands in flow, no card', desktop ? 'card' : 'column')
        await expect('the photo\'s frame 112 across, round, with its hairline; Add photo an outline pill 44 tall; the hint small and grey', 'figure')
        await expect('each field at rest: its fill, its edge, its corner, its height and its words', 'fields')
        await expect('Continue at rest: her green, a pill 48 tall and the form\'s width', 'continue')
        // Every control in turn, focused by the keyboard.
        const reached = []
        for (let press = 0; press < 4; press += 1) {
          await page.keyboard.press('Tab')
          reached.push(await page.evaluate(() => document.activeElement?.id || document.activeElement?.dataset.testid || document.activeElement?.textContent.trim()))
          const problems = await look('focused')
          check(`${mode}: ${reached.at(-1)}, focused by the keyboard, draws the theme's ring`, !problems.length, problems)
        }
        check(`${mode}: the keyboard reaches Add photo, the two fields and Continue, in order`, JSON.stringify(reached) === JSON.stringify(['photo-choose', 'name-agent', 'name-user', 'Continue']), reached)
        // Continue with both fields empty: each field in error.
        await page.click('[data-testid=names-form] button[type=submit]')
        await page.waitForSelector('#name-user-error')
        await expect('each field in error: edged twice in red, its sentence red with its icon, after it', 'errors')
        await expect('the field in error, focused, draws the theme\'s ring', 'focused')
        // A file that is not a picture.
        await page.type('#name-agent', 'Rowan')
        await page.type('#name-user', 'Ines')
        await (await page.$('[data-testid=names-figure] input[type=file]')).uploadFile(drawn.text.file)
        await page.waitForSelector('[data-testid=names-figure] [role=alert]')
        await expect('a picture that cannot be read: its sentence an alert, red with its icon, centred under the hint', 'unreadable')
        // A photo: Change photo and Remove photo, side by side.
        await (await page.$('[data-testid=names-figure] input[type=file]')).uploadFile(drawn.dawn.file)
        await waitLoaded(page, '[data-testid=names-form] [data-testid=portrait-photo]')
        await expect('with a photo: the photo in the round frame, Change photo and Remove photo outline pills 44 tall, side by side', 'photo')
        // Continue pressed: held while the names are saved.
        await page.click('[data-testid=names-form] button[type=submit]')
        await page.waitForFunction(() => window.__held === 1)
        await expect('Continue held while the names are saved: dashed, empty, its words grey', 'held')
        await page.evaluate(() => window.__release())
        await page.waitForSelector('#composer-text')
        // The photo's pills in the agent's dialog.
        await openAgent(page)
        await expect('in the agent\'s dialog: Change photo and Remove photo outline pills 44 tall, side by side about the name\'s middle, 12 under it', 'dialog')
      } finally {
        await context.close()
        await server.stop()
      }
    }
  }
}

// In the page: what differs from the look `what` names, read from computed
// style against the theme's tokens.
function looksOf(what) {
  const { colour, themed, hairline } = window.e2e
  const problems = []
  const want = (label, found, meant) => {
    if (found !== meant) problems.push(`${label}: ${found}, where the theme gives ${meant}`)
  }
  const near = (label, found, meant) => {
    if (Math.abs(found - meant) > 0.5) problems.push(`${label}: ${found.toFixed(2)}, where A draws ${meant.toFixed(2)}`)
  }
  const one = (selector) => document.querySelector(selector)
  const box = (element) => element.getBoundingClientRect()
  const edge = (style) => `${style.borderTopStyle} ${style.borderTopWidth} ${style.borderTopColor}`
  // Whether a shadow draws anything: a part of it in a colour not wholly
  // clear.
  const shadowed = (shadow) =>
    shadow !== 'none' &&
    shadow.split(/,(?![^(]*\))/).some((part) => {
      const found = part.match(/rgba?\(([^)]*)\)/)
      const parts = found ? found[1].split(/[ ,/]+/).filter(Boolean).map(Number) : []
      return parts.length === 3 || parts[3] > 0
    })
  // A pill: its variant's fill, edge and words, its corner, and its height,
  // the target's unless `height` names another token.
  const pill = (button, variant, label, height = '--spacing-target') => {
    const style = getComputedStyle(button)
    const filled = variant === 'default'
    want(`${label}'s variant`, button.dataset.variant, variant)
    want(`${label}'s height`, style.height, themed('height', height))
    want(`${label}'s fill`, style.backgroundColor, colour(filled ? 'primary' : 'card'))
    want(`${label}'s edge`, edge(style), `solid 1px ${colour(filled ? 'primary-edge' : 'input')}`)
    want(`${label}'s words`, style.color, colour(filled ? 'primary-foreground' : 'foreground'))
    want(`${label}'s corner`, style.borderTopLeftRadius, themed('border-top-left-radius', '--radius-control'))
  }
  // A sentence of the App's in red, with its role: an alert, or none for
  // the sentence of a field left empty, which the field names as its
  // description as the focus comes to it.
  const sentence = (alert, label, role = 'alert') => {
    const style = getComputedStyle(alert)
    const icon = alert.querySelector('svg')
    const drawn = icon && getComputedStyle(icon)
    want(`${label}'s role`, alert.getAttribute('role'), role)
    want(`${label}'s words`, `${style.color} ${style.fontSize} ${style.fontWeight}`, `${colour('destructive')} ${themed('font-size', '--text-sm')} 500`)
    want(`${label}'s icon`, drawn && `${drawn.width} ${drawn.height} ${drawn.color} ${drawn.strokeWidth}`, `16px 16px ${colour('destructive')} 1.75px`)
    if (icon && box(icon).right > box(alert.querySelector('span')).left) problems.push(`${label}'s icon is not before its words`)
  }
  const form = one('[data-testid=names-form] form')
  const brand = one('[data-testid=names-brand]')
  if (what === 'card' || what === 'column') {
    const style = getComputedStyle(form)
    const named = getComputedStyle(brand)
    want('the product\'s name', `${brand.textContent} ${named.color} ${named.fontWeight} ${named.fontSize}`, `Theophilus ${colour('foreground')} 600 ${themed('font-size', '--text-sm')}`)
    want('the seal beside it', getComputedStyle(brand.querySelector('svg')).color, colour('app-mark'))
    if (what === 'card') {
      want('the card\'s fill', style.backgroundColor, colour('card'))
      want('the card\'s edge', edge(style), `solid 1px ${colour('border-subtle')}`)
      want('the card\'s corner', style.borderTopLeftRadius, themed('border-top-left-radius', '--radius-xl'))
      if (!style.boxShadow.includes(themed('box-shadow', '--elevation-md'))) problems.push(`the card's elevation: ${style.boxShadow}`)
      want('the card\'s padding', style.paddingTop, `${parseFloat(themed('padding-top', '--spacing')) * 10}px`)
      near('the card\'s middle across', box(form).left + box(form).width / 2, window.innerWidth / 2)
      want('the name fixed', named.position, 'fixed')
      near('the name\'s top', box(brand).top, 24)
      near('the name\'s left', box(brand).left, 32)
    } else {
      want('the column\'s fill', style.backgroundColor, 'rgba(0, 0, 0, 0)')
      want('the column\'s edge', style.borderTopWidth, '0px')
      want('the name in flow', named.position, 'static')
      near('the name\'s middle across', box(brand).left + box(brand).width / 2, window.innerWidth / 2)
      if (box(brand).bottom > box(form).top) problems.push('the name is not above the form')
    }
    want('the title', `${getComputedStyle(one('[data-testid=names-title]')).fontSize} ${getComputedStyle(one('[data-testid=names-title]')).fontWeight}`, `${themed('font-size', '--text-2xl')} 600`)
    want('the line under it', getComputedStyle(one('#names-intro')).color, colour('muted-foreground'))
  }
  if (what === 'figure' || what === 'photo') {
    const frame = one('[data-testid=names-form] [data-testid=agent-portrait]')
    const style = getComputedStyle(frame)
    want('the frame', `${style.width} by ${style.height}`, `${themed('width', '--spacing-portrait-names')} by ${themed('width', '--spacing-portrait-names')}`)
    want('the frame\'s corner', style.borderTopLeftRadius, '50%')
    if (!hairline(frame)) problems.push('the frame has no hairline')
    near('the frame\'s middle across', box(frame).left + box(frame).width / 2, box(form).left + box(form).width / 2)
    const pills = [...document.querySelectorAll('[data-testid=names-figure] button')]
    for (const button of pills) pill(button, 'outline', button.textContent.trim())
    if (what === 'figure') {
      const hint = getComputedStyle(one('[data-testid=names-hint]'))
      want('the hint', `${hint.fontSize} ${hint.color} ${hint.textAlign}`, `${themed('font-size', '--text-xs')} ${colour('muted-foreground')} center`)
    } else {
      want('the pills', pills.map((button) => button.textContent.trim()).join(', '), 'Change photo, Remove photo')
      if (pills.length === 2) near('the pills side by side', box(pills[1]).top, box(pills[0]).top)
      if (!one('[data-testid=names-form] [data-testid=portrait-photo]')) problems.push('no photo in the frame')
    }
  }
  if (what === 'fields' || what === 'errors') {
    for (const id of ['name-agent', 'name-user']) {
      const field = one(`#${id}`)
      const style = getComputedStyle(field)
      const error = what === 'errors'
      want(`#${id}'s fill`, style.backgroundColor, colour('card'))
      want(`#${id}'s edge`, edge(style), `solid 1px ${colour(error ? 'destructive' : 'input')}`)
      if (error !== style.boxShadow.includes(`${colour('destructive')} 0px 0px 0px 1px`) || (!error && shadowed(style.boxShadow))) problems.push(`#${id}'s second edge: ${style.boxShadow}`)
      want(`#${id}'s corner`, style.borderTopLeftRadius, themed('border-top-left-radius', '--radius-field'))
      want(`#${id}'s height`, style.height, themed('height', '--spacing-field'))
      if (parseFloat(style.fontSize) < 16) problems.push(`#${id}'s words: ${style.fontSize}, under 16`)
      const label = getComputedStyle(one(`label[for=${id}]`))
      want(`#${id}'s label`, `${label.color} ${label.fontSize} ${label.fontWeight}`, `${colour('foreground')} ${themed('font-size', '--text-label')} 500`)
      if (error) {
        const said = one(`#${id}-error`)
        sentence(said, `#${id}'s sentence`, null)
        want(`#${id}'s description`, field.getAttribute('aria-describedby'), `${id}-error`)
        if (box(said).top < box(field).bottom) problems.push(`#${id}'s sentence is not under it`)
      }
    }
  }
  if (what === 'unreadable') {
    const alert = one('[data-testid=names-figure] [role=alert]')
    sentence(alert, 'the sentence')
    near('the sentence\'s middle across', box(alert).left + box(alert).width / 2, box(form).left + box(form).width / 2)
    if (box(alert).top < box(one('[data-testid=names-hint]')).bottom) problems.push('the sentence is not under the hint')
  }
  if (what === 'continue' || what === 'held') {
    const button = one('[data-testid=names-form] button[type=submit]')
    const style = getComputedStyle(button)
    near('Continue\'s width', box(button).width, form.clientWidth - parseFloat(getComputedStyle(form).paddingLeft) - parseFloat(getComputedStyle(form).paddingRight))
    if (what === 'continue') pill(button, 'default', 'Continue', '--spacing-field')
    else {
      want('Continue held', `${button.disabled} ${button.textContent.trim()}`, 'true Saving…')
      want('Continue\'s height, held', style.height, themed('height', '--spacing-field'))
      want('Continue\'s fill, held', style.backgroundColor, 'rgba(0, 0, 0, 0)')
      want('Continue\'s edge, held', edge(style), `dashed 1px ${colour('input')}`)
      want('Continue\'s words, held', style.color, colour('muted-foreground'))
    }
  }
  if (what === 'focused') {
    const style = getComputedStyle(document.activeElement)
    want(`${document.activeElement.id || document.activeElement.textContent.trim()}'s ring`, `${style.outlineStyle} ${style.outlineWidth} ${style.outlineColor} ${style.outlineOffset}`, `solid 3px ${colour('ring')} 2px`)
  }
  if (what === 'dialog') {
    const pills = [...document.querySelectorAll('[data-testid=agent-dialog] [data-testid=photo-control] button')]
    want('the pills', pills.map((button) => button.textContent.trim()).join(', '), 'Change photo, Remove photo')
    for (const button of pills) pill(button, 'outline', `the dialog's ${button.textContent.trim()}`)
    const name = one('[data-testid=agent-name]')
    near('the pills\' middle, against the name\'s', (box(pills[0]).left + box(pills[1]).right) / 2, box(name).left + box(name).width / 2)
    near('the pills side by side', box(pills[1]).top, box(pills[0]).top)
    near('the pills under the name', box(pills[0]).top, box(name).bottom + 12)
  }
  return problems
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

// A device: a phone, or with `desktop` a window with a fine pointer, in
// the theme. `hold` names a path whose writes wait for window.__release().
async function device(server, size, theme, options = {}) {
  const context = await browser.createBrowserContext()
  const page = await context.newPage()
  await listen(page)
  await measure(page)
  urls.set(page, server.url)
  const kind = options.desktop ? { deviceScaleFactor: 1, isMobile: false, hasTouch: false } : { deviceScaleFactor: 2, isMobile: true, hasTouch: true }
  await page.emulate({ viewport: { ...size, ...kind }, userAgent: await browser.userAgent() })
  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
  const bodies = []
  await page.evaluateOnNewDocument((hold) => {
    window.__puts = 0
    window.__held = 0
    const real = window.fetch
    window.fetch = async (input, init) => {
      const put = init && init.method === 'PUT'
      if (put && String(input).startsWith('/api/agent-photo')) {
        window.__puts += 1
        if (init.body instanceof Blob) {
          const bytes = new Uint8Array(await init.body.arrayBuffer())
          let text = ''
          for (let i = 0; i < bytes.length; i += 1) text += String.fromCharCode(bytes[i])
          window.__sent = btoa(text)
          window.__sentType = init.body.type
        }
      }
      if (put && hold && String(input).startsWith(hold)) {
        window.__held += 1
        await new Promise((resolve) => { window.__release = resolve })
      }
      return real(input, init)
    }
  }, options.hold ?? null)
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

// Opens the agent's dialog from the agent at the top, its photo loaded and
// its entrance over.
async function openAgent(page) {
  await page.click('#open-agent')
  await waitLoaded(page, '[data-testid=agent-dialog][open] [data-testid=portrait-photo]')
  await sleep(300)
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

