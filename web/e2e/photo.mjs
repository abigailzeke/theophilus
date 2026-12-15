// The end-to-end test of the agent's photo: the built App,
// served by the real API server with the real photo's check behind it
// (e2e/photo_server.py), driven in headless Chrome at a phone's size, 390
// by 844 points at a scale of 2, in light and in dark.
//
// A new user chooses a photo at the first start: a picture drawn here, of
// nobody, as a JPEG that carries a location, a date and a camera in its
// Exif, as a phone's photo does. The App prepares it on a canvas, and what
// the server keeps is checked: a JPEG of the round frame's square,
// at most 768 pixels a side, holding nothing of the file chosen.
// The frame shows it at the first start, at the top of the conversation, at its
// opening and in Settings. In Settings the photo is changed for a second
// picture, in the App's words, side by side, and a second device
// opened then shows the new one at once; a third, whose every request for
// the photo fails, keeps the initial standing, and tries once more at its
// next refresh; a photo set by hand is shown by the second, kept in view
// with its stream of notices never answered, within seconds, by the
// reading it already makes; then the photo is
// removed, and the second device, waking, shows the initial again. On the way: the photo's controls are reached by
// the keyboard and named for a screen reader; a JPEG holding a page in a
// comment, sent by hand, is shown as a picture and runs nothing; and an
// SVG sent by hand is refused. Each screen is measured as loggia.mjs
// measures it, and fails below 4.5 to 1 or 44 by 44 points, past the
// window's side, or on any message in the browser's console. A picture of
// each screen goes to PHOTO_SHOTS, or to e2e/shots.
//
// Chrome is the one on this machine (CHROME_PATH), started headless with a
// profile of its own in a temporary folder; it opens no window. The server
// is started with PYTHON, with PYTHONPATH set here to the repository's src
// and tests/theophilus, and writes no bytecode.

import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import readline from 'node:readline'
import { fileURLToPath } from 'node:url'
import puppeteer from 'puppeteer-core'
import { python } from './python.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const ROOT = path.resolve(HERE, '../..')
const SHOTS = path.resolve(process.env.PHOTO_SHOTS ?? path.join(HERE, 'shots'))
const CHROME = process.env.CHROME_PATH ?? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const PYTHON = python()
const PHONE = { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
const THEMES = ['light', 'dark']

// What the chosen file carries that the photo kept must not: its Exif
// segment's name, its camera, its date, and its latitude, 43° 46′ 1″ north,
// as the Exif's three rationals.
const LATITUDE = Buffer.alloc(24)
;[43, 1, 46, 1, 1, 1].forEach((value, index) => LATITUDE.writeUInt32LE(value, index * 4))
const ORIGINAL = [Buffer.from('Exif\0\0', 'latin1'), Buffer.from('ORIGINAL-FILE-ONLY', 'latin1'), Buffer.from('2026:12:12 08:30:00', 'latin1'), LATITUDE]

const scratch = await mkdtemp(path.join(tmpdir(), 'theophilus-photo-e2e-'))
const profile = path.join(scratch, 'chrome')
await mkdir(profile)
await mkdir(SHOTS, { recursive: true })

const browser = await puppeteer.launch({
  executablePath: CHROME,
  protocolTimeout: 60000,
  headless: true,
  userDataDir: profile,
  args: [
    '--headless=new',
    '--use-mock-keychain',
    '--password-store=basic',
    '--no-first-run',
    '--no-default-browser-check',
    '--disable-background-networking',
    '--disable-component-update',
    '--disable-sync',
    '--disable-default-apps',
    '--disable-extensions',
    '--disable-domain-reliability',
    '--disable-client-side-phishing-detection',
    '--metrics-recording-only',
    '--no-pings',
    '--disable-features=Translate,OptimizationHints,MediaRouter,AutofillServerCommunication',
  ],
})

let failed = false
try {
  const pictures = await drawPictures()
  for (const theme of THEMES) {
    const found = await run(theme, pictures)
    console.log(`passed: the agent's photo, ${theme}; lowest contrast ${found.contrast.toFixed(2)} (${found.contrastWhere}); smallest control ${found.control}`)
  }
} catch (error) {
  failed = true
  console.error(error)
} finally {
  await browser.close()
  await rm(scratch, { recursive: true, force: true })
}
process.exit(failed ? 1 : 0)

// The two pictures, drawn here, of nobody: a hill town at dawn, wider than
// high, and a sea under the moon, higher than wide. Each is a JPEG from a
// canvas, with an Exif segment put in after its SOI that holds a location,
// a date and a camera, as a phone's photo would.
async function drawPictures() {
  const context = await browser.createBrowserContext()
  const page = await context.newPage()
  try {
    const draw = async (kind, width, height) => {
      const base64 = await page.evaluate(
        async (kind, width, height) => {
          const canvas = document.createElement('canvas')
          canvas.width = width
          canvas.height = height
          const g = canvas.getContext('2d')
          if (kind === 'dawn') {
            const sky = g.createLinearGradient(0, 0, 0, height)
            sky.addColorStop(0, '#f3d6c4')
            sky.addColorStop(0.55, '#e9b7a1')
            sky.addColorStop(1, '#a6cdb8')
            g.fillStyle = sky
            g.fillRect(0, 0, width, height)
            g.fillStyle = '#f7efe2'
            g.beginPath()
            g.arc(width * 0.5, height * 0.42, height * 0.12, 0, Math.PI * 2)
            g.fill()
            for (const [y, colour] of [
              [0.62, '#6f8f76'],
              [0.72, '#3f6550'],
              [0.84, '#1d3d30'],
            ]) {
              g.fillStyle = colour
              g.beginPath()
              g.moveTo(0, height)
              for (let x = 0; x <= width; x += width / 12) g.lineTo(x, height * y + Math.sin(x / width * Math.PI * 3 + y * 9) * height * 0.04)
              g.lineTo(width, height)
              g.fill()
            }
            g.fillStyle = '#12261d'
            for (const x of [0.42, 0.5, 0.58]) {
              g.beginPath()
              g.ellipse(width * x, height * 0.6, width * 0.018, height * 0.16, 0, 0, Math.PI * 2)
              g.fill()
            }
          } else {
            const sky = g.createLinearGradient(0, 0, 0, height)
            sky.addColorStop(0, '#08130d')
            sky.addColorStop(0.6, '#1d3d30')
            sky.addColorStop(1, '#0b1f2a')
            g.fillStyle = sky
            g.fillRect(0, 0, width, height)
            g.fillStyle = '#f2ead8'
            g.beginPath()
            g.arc(width * 0.62, height * 0.3, width * 0.12, 0, Math.PI * 2)
            g.fill()
            g.fillStyle = 'rgba(242, 234, 216, 0.85)'
            for (let star = 0; star < 60; star += 1) g.fillRect((star * 97) % width, (star * 53) % (height * 0.5), 3, 3)
            g.fillStyle = 'rgba(242, 234, 216, 0.35)'
            for (let line = 0; line < 14; line += 1) g.fillRect(width * 0.5, height * 0.62 + line * height * 0.025, width * 0.24 - line * 6, 4)
          }
          const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.9))
          const bytes = new Uint8Array(await blob.arrayBuffer())
          let text = ''
          for (const byte of bytes) text += String.fromCharCode(byte)
          return btoa(text)
        },
        kind,
        width,
        height,
      )
      const jpeg = Buffer.from(base64, 'base64')
      const file = path.join(scratch, `${kind}.jpg`)
      const chosen = Buffer.concat([jpeg.subarray(0, 2), exif(), jpeg.subarray(2)])
      await writeFile(file, chosen)
      return { file, bytes: chosen }
    }
    return { dawn: await draw('dawn', 1600, 1200), moon: await draw('moon', 900, 1400) }
  } finally {
    await page.close()
    await context.close()
  }
}

// An Exif segment, little-endian: the camera, the date, and a GPS IFD with
// a latitude of 43 degrees north.
function exif() {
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
  const make = Buffer.from('ORIGINAL-FILE-ONLY\0', 'latin1')
  const date = Buffer.from('2026:12:12 08:30:00\0', 'latin1')
  const latitude = LATITUDE
  // IFD0 at 8: four entries, 54 bytes; then its data; then the GPS IFD.
  const ifd0At = 8
  const dataAt = ifd0At + 2 + 4 * 12 + 4
  const makeAt = dataAt
  const dateAt = makeAt + make.length
  const gpsAt = dateAt + date.length
  const latitudeAt = gpsAt + 2 + 2 * 12 + 4
  const orientation = Buffer.alloc(4)
  orientation.writeUInt16LE(1, 0)
  const ifd0 = entries([
    [0x010f, 2, make.length, makeAt],
    [0x0112, 3, 1, orientation],
    [0x0132, 2, date.length, dateAt],
    [0x8825, 4, 1, gpsAt],
  ])
  const gps = entries([
    [0x0001, 2, 2, Buffer.from('N\0\0\0', 'latin1')],
    [0x0002, 5, 3, latitudeAt],
  ])
  const tiff = Buffer.concat([Buffer.from('II*\0', 'latin1'), Buffer.from([8, 0, 0, 0]), ifd0, make, date, gps, latitude])
  const body = Buffer.concat([Buffer.from('Exif\0\0', 'latin1'), tiff])
  const length = Buffer.alloc(2)
  length.writeUInt16BE(body.length + 2, 0)
  return Buffer.concat([Buffer.from([0xff, 0xe1]), length, body])
}

// The real API server, in a folder of its own.
async function startServer() {
  const folder = await mkdtemp(path.join(scratch, 'server-'))
  const child = spawn(PYTHON, [path.join(HERE, 'photo_server.py'), folder], {
    stdio: ['pipe', 'pipe', 'pipe'],
    env: {
      ...process.env,
      PYTHONPATH: [path.join(ROOT, 'src'), path.join(ROOT, 'tests', 'theophilus')].join(path.delimiter),
      PYTHONDONTWRITEBYTECODE: '1',
    },
  })
  const errors = []
  readline.createInterface({ input: child.stderr }).on('line', (line) => errors.push(line))
  const lines = readline.createInterface({ input: child.stdout })
  const queue = []
  let waiting = null
  lines.on('line', (line) => {
    if (waiting) {
      const resolve = waiting
      waiting = null
      resolve(line)
    } else queue.push(line)
  })
  const next = () =>
    new Promise((resolve, reject) => {
      if (queue.length) return resolve(queue.shift())
      waiting = resolve
      child.once('exit', (code) => reject(new Error(`the server ended with ${code}: ${errors.join('\n')}`)))
    })
  const [host, port] = JSON.parse(await next()).address
  return {
    url: `http://${host}:${port}`,
    kept: path.join(folder, 'settings', 'agent-photo'),
    async stop() {
      child.stdin.end()
      const last = JSON.parse(await next())
      await new Promise((resolve) => (child.exitCode !== null ? resolve() : child.once('exit', resolve)))
      return last
    },
  }
}

async function run(theme, pictures) {
  const lowest = { contrast: 99, contrastWhere: '', control: '', controlArea: Infinity }
  const server = await startServer()
  const contexts = []
  const problems = []

  // A device: a context of its own, at the phone's size, in the theme, with
  // every message of its console and every write it sends kept.
  async function device(name) {
    const context = await browser.createBrowserContext()
    contexts.push(context)
    const page = await context.newPage()
    await page.emulate({ viewport: PHONE, userAgent: await browser.userAgent() })
    await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
    await page.evaluateOnNewDocument(() => {
      document.addEventListener('securitypolicyviolation', (event) => {
        console.error(`Content Security Policy refused ${event.blockedURI || 'inline'} under ${event.violatedDirective}`)
      })
    })
    page.on('console', (message) => problems.push(`${theme}, ${name}, console ${message.type()}: ${message.text()}`))
    page.on('pageerror', (error) => problems.push(`${theme}, ${name}, page error: ${error.message}`))
    page.on('response', (response) => {
      if (response.status() >= 400) problems.push(`${theme}, ${name}, ${response.status()} for ${response.request().method()} ${new URL(response.url()).pathname}`)
    })
    const writes = []
    const requests = []
    page.on('request', (request) => {
      const line = `${request.method()} ${new URL(request.url()).pathname}`
      requests.push(line)
      if (request.method() !== 'GET') writes.push(line)
    })
    return { page, writes, requests }
  }

  async function screen(page, name, step) {
    if (name) await sleep(300)
    const found = await page.evaluate(audit)
    assert.deepEqual(found.problems, [], `${theme}, ${step}`)
    assert.deepEqual(problems, [], `${theme}, ${step}: messages in the console`)
    if (found.lowest < lowest.contrast) {
      lowest.contrast = found.lowest
      lowest.contrastWhere = `${step}: ${found.lowestWhere}`
    }
    if (found.smallest && found.smallest.area < lowest.controlArea) {
      lowest.controlArea = found.smallest.area
      lowest.control = `${found.smallest.size} (${step}: ${found.smallest.what})`
    }
    if (name) await page.screenshot({ path: path.join(SHOTS, `photo-${name}-${theme}.png`) })
  }

  const names = async () => (await fetch(`${server.url}/api/names`)).json()
  let ended = null

  try {
    const { page, writes } = await device('the first phone')
    // The stream of notices is held open, so the network is never idle.
    await page.goto(server.url, { waitUntil: 'load' })

    // The first start: the initial stands in, with the App's words.
    await page.waitForSelector('#name-user')
    await page.$eval('#name-agent', (input) => {
      input.value = ''
    })
    await page.type('#name-agent', 'Rowan')
    await page.type('#name-user', 'Ines')
    assert.deepEqual(await buttons(page, '.names-figure'), ['Add photo'])
    assert.equal(await page.$eval('.names-hint', (hint) => hint.textContent), 'Optional. Until you add one, Rowan’s initial is shown.')
    assert.equal(await page.$eval('.names-intro', (intro) => intro.textContent), 'Choose a name for your agent, and the name it should call you. Names can’t be changed later.')
    assert.equal(await page.$('.names .portrait-photo'), null)
    await screen(page, '00-first-start', 'the first start')

    // A photo chosen: the file goes to the App alone, and the server is
    // sent what the App prepared, once.
    const field = await page.$('.names-figure input[type=file]')
    await field.uploadFile(pictures.dawn.file)
    await waitLoaded(page, '.names .portrait-photo')
    assert.deepEqual(writes, ['PUT /api/agent-photo'])
    const kept = await readFile(server.kept)
    assert.equal(kept.subarray(0, 3).toString('hex'), 'ffd8ff', 'a JPEG is kept')
    assert.ok(!kept.equals(pictures.dawn.bytes), 'the file chosen is never what is kept')
    for (const original of ORIGINAL) {
      assert.ok(pictures.dawn.bytes.includes(original), `the file chosen holds ${original.toString('hex')}`)
      assert.ok(!kept.includes(original), `the photo kept holds nothing of the file chosen: ${original.toString('hex')}`)
    }
    const first = (await names()).photo
    assert.match(first, /^[0-9a-f]{32}$/)
    // Cropped to the round frame's square.
    assert.deepEqual(await page.$eval('.names .portrait-photo', (img) => [img.naturalWidth, img.naturalHeight, new URL(img.src).search]), [768, 768, `?v=${first}`])
    assert.deepEqual(await buttons(page, '.names-figure'), ['Change photo', 'Remove photo'])
    assert.equal(await page.$('.names-hint'), null)
    await screen(page, '01-first-start-with-photo', 'the first start, with a photo')

    // The names confirmed: the photo is in the arch at the top and at the
    // opening of the conversation.
    await page.click('.names-form button[type=submit]')
    await page.waitForSelector('.composer-text')
    await waitLoaded(page, '.top .portrait-photo')
    await waitLoaded(page, '.opening .portrait-photo')
    for (const where of ['.top', '.opening']) {
      assert.equal(await page.$eval(`${where} .portrait-photo`, (img) => new URL(img.src).search), `?v=${first}`)
    }
    await screen(page, '02-conversation', 'the conversation, with the photo')

    // Settings: the photo, and its controls, reached by the keyboard and
    // named for a screen reader.
    await page.click('#open-settings')
    await page.waitForSelector('.settings .grant, .settings .settings-says')
    await waitLoaded(page, '.profile .portrait-photo')
    // The App's words, one under the other on a phone, as Settings draws
    // them beside the portrait.
    assert.deepEqual(await buttons(page, '.profile'), ['Change photo', 'Remove photo'])
    const boxes = await page.$$eval('.profile .photo-control button', (each) => each.map((button) => button.getBoundingClientRect()).map((box) => [Math.round(box.top), Math.round(box.left)]))
    assert.ok(boxes[1][0] > boxes[0][0] && boxes[1][1] === boxes[0][1], `one under the other: ${JSON.stringify(boxes)}`)
    const tree = await page.accessibility.snapshot()
    const named = []
    const walk = (node) => {
      if (node.role === 'button') named.push(node.name)
      for (const child of node.children ?? []) walk(child)
    }
    walk(tree)
    assert.ok(named.includes('Change photo') && named.includes('Remove photo'), `named for a screen reader: ${named.join(', ')}`)
    await page.focus('#back-to-conversation')
    const reached = []
    for (let press = 0; press < 6 && !reached.includes('Remove photo'); press += 1) {
      await page.keyboard.press('Tab')
      reached.push(await page.evaluate(() => document.activeElement?.textContent?.trim() ?? ''))
    }
    assert.deepEqual(reached.slice(0, 2), ['Change photo', 'Remove photo'], 'reached by the keyboard, in order, the file’s own field never in the way')
    await screen(page, '03-settings', 'Settings, with the photo')

    // The photo changed in Settings, by the keyboard.
    await page.focus('.profile .photo-choose')
    // Settings is longer by the Connections group, and an Enter
    // sent the moment the focus is moved was, now and then, not taken as
    // the user's own press, so no file chooser opened: the drive waits for
    // the focus to be in place, as a user does.
    await page.waitForFunction(() => document.activeElement?.classList.contains('photo-choose'))
    const [chooser] = await Promise.all([page.waitForFileChooser(), page.keyboard.press('Enter')])
    await chooser.accept([pictures.moon.file])
    await page.waitForFunction((before) => document.querySelector('.profile .portrait-photo')?.src.endsWith(before) === false, {}, first)
    await waitLoaded(page, '.profile .portrait-photo')
    const second = (await names()).photo
    assert.notEqual(second, first)
    assert.equal(await page.$eval('.profile .portrait-photo', (img) => new URL(img.src).search), `?v=${second}`)
    assert.equal(await page.evaluate(() => document.activeElement?.textContent?.trim()), 'Change photo', 'the focus stays on the control')
    assert.equal(await page.$eval('.photo-control [role=status]', (status) => status.textContent), 'Photo updated.')
    const changed = await readFile(server.kept)
    for (const original of ORIGINAL) {
      assert.ok(pictures.moon.bytes.includes(original), `the file chosen holds ${original.toString('hex')}`)
      assert.ok(!changed.includes(original), `the changed photo holds nothing of the file chosen: ${original.toString('hex')}`)
    }
    await screen(page, '04-settings-changed', 'Settings, the photo changed')

    // Another phone, opened now, shows the new photo at once. Its stream of
    // notices is never answered, as when it has lost the stream, so that a
    // photo set later reaches it only by the readings it makes itself.
    const other = await device('the second phone')
    await other.page.setRequestInterception(true)
    other.page.on('request', (request) => (new URL(request.url()).pathname === '/api/notices' ? undefined : request.continue()))
    await other.page.goto(server.url, { waitUntil: 'load' })
    await waitLoaded(other.page, '.top .portrait-photo')
    assert.equal(await other.page.$eval('.top .portrait-photo', (img) => new URL(img.src).search), `?v=${second}`)

    // A third, whose requests for the photo all fail, keeps the initial;
    // at its next refresh, its requests let through, it tries once more.
    const failing = await device('the third phone')
    let refusing = true
    await failing.page.setRequestInterception(true)
    failing.page.on('request', (request) => (refusing && new URL(request.url()).pathname === '/api/agent-photo' ? request.abort() : request.continue()))
    const before = problems.length
    await failing.page.goto(server.url, { waitUntil: 'load' })
    await failing.page.waitForSelector('.top .portrait')
    await failing.page.waitForFunction(() => !document.querySelector('.portrait-photo'))
    assert.equal(await failing.page.$eval('.top .portrait-initial', (initial) => initial.textContent), 'R', 'the initial stands when the photo fails to load')
    // Chrome says the failed loads in the console: the step's own doing.
    problems.splice(before)
    refusing = false
    await sleep(3500)
    assert.equal(await failing.page.$('.top .portrait-photo'), null, 'a reading of the waiting requests is no refresh')
    await failing.page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')))
    await waitLoaded(failing.page, '.top .portrait-photo')
    assert.equal(await failing.page.$eval('.top .portrait-photo', (img) => new URL(img.src).search), `?v=${second}`)

    // A JPEG that holds a page in a comment, sent by hand: the second
    // phone, kept in view and doing nothing, shows it within seconds, by
    // the reading of the waiting requests it already makes, and asks for
    // the names no more.
    const jpeg = await readFile(server.kept)
    const script = Buffer.from('<html><script>window.ran = true; alert(1)</script></html>', 'latin1')
    const comment = Buffer.concat([Buffer.from([0xff, 0xfe, 0, script.length + 2]), script])
    const polyglot = Buffer.concat([jpeg.subarray(0, 2), comment, jpeg.subarray(2)])
    const asked = other.requests.length
    const sentAt = Date.now()
    let sent = await fetch(`${server.url}/api/agent-photo`, { method: 'PUT', body: polyglot, headers: { 'Content-Type': 'text/html' } })
    assert.equal(sent.status, 200)
    const third = (await sent.json()).photo
    await other.page.waitForFunction((version) => document.querySelector('.top .portrait-photo')?.src.endsWith(`?v=${version}`), { timeout: 8000, polling: 100 }, third)
    await waitLoaded(other.page, '.top .portrait-photo')
    const since = other.requests.slice(asked)
    assert.ok(Date.now() - sentAt < 8000)
    assert.ok(since.includes('GET /api/permissions'), JSON.stringify(since))
    assert.deepEqual(since.filter((line) => !['GET /api/permissions', 'GET /api/agent-photo'].includes(line)), [], 'no request added')

    // The same JPEG opened as a page is a picture, and runs nothing; an
    // SVG sent by hand is refused.
    const page2 = await other.page.browserContext().newPage()
    let dialog = null
    page2.on('dialog', async (opened) => {
      dialog = opened.message()
      await opened.dismiss()
    })
    const opened = await page2.goto(`${server.url}/api/agent-photo?v=${third}`, { waitUntil: 'load' })
    assert.equal(opened.headers()['content-type'], 'image/jpeg')
    assert.deepEqual(await page2.evaluate(() => [document.contentType, window.ran ?? null, document.scripts.length]), ['image/jpeg', null, 0])
    assert.equal(dialog, null, 'nothing in the photo ran')
    await page2.close()
    sent = await fetch(`${server.url}/api/agent-photo`, {
      method: 'PUT',
      body: '<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
      headers: { 'Content-Type': 'image/svg+xml' },
    })
    assert.deepEqual([sent.status, (await sent.json()).error], [415, 'not_a_photo'])
    assert.ok((await readFile(server.kept)).equals(polyglot), 'nothing refused is written')

    // The first phone removes the photo: its arch shows the initial, and
    // the focus goes to the control that chooses another.
    await page.click('.profile .photo-remove')
    await page.waitForFunction(() => !document.querySelector('.profile .portrait-photo'))
    assert.deepEqual(await buttons(page, '.profile'), ['Add photo'])
    assert.equal(await page.evaluate(() => document.activeElement?.textContent?.trim()), 'Add photo')
    assert.equal(await page.$eval('.profile .portrait-initial', (initial) => initial.textContent), 'R')
    assert.equal((await names()).photo, null)
    await screen(page, '05-settings-removed', 'Settings, the photo removed')

    // The second phone, waking, shows the initial again.
    await other.page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')))
    await other.page.waitForFunction(() => !document.querySelector('.portrait-photo'))
    assert.equal(await other.page.$eval('.top .portrait-initial', (initial) => initial.textContent), 'R')

    assert.deepEqual(problems, [], `${theme}: messages in the console`)
  } finally {
    for (const context of contexts) await context.close().catch(() => undefined)
    ended = await server.stop()
  }
  // The log kept each photo set and removed, by its size and its type.
  {
    assert.equal(ended.refused, 0, 'no entry the Log port refuses')
    const saves = ended.entries.filter((entry) => entry.name === 'agent_photo.save' && entry.outcome === 'ok')
    assert.ok(saves.length >= 3, JSON.stringify(ended.entries))
    for (const save of saves.slice(0, 2)) {
      // The round frame's square.
      assert.deepEqual([save.fields.image_type, save.fields.width, save.fields.height], ['image/jpeg', 768, 768])
      assert.ok(save.fields.bytes > 0 && save.fields.bytes < 200000, `a small picture: ${save.fields.bytes} bytes`)
    }
    assert.ok(ended.entries.some((entry) => entry.name === 'agent_photo.save' && entry.fields.reason === 'not_a_photo'))
    assert.ok(ended.entries.some((entry) => entry.name === 'agent_photo.remove' && entry.fields.removed === true))
  }
  return lowest
}

async function buttons(page, within) {
  return page.$$eval(`${within} button`, (each) => each.map((button) => button.textContent.trim()))
}

async function waitLoaded(page, selector, timeout = 10000) {
  await page.waitForFunction((where) => {
    const img = document.querySelector(where)
    return img && img.complete && img.naturalWidth > 0
  }, { timeout, polling: 100 }, selector)
}

function sleep(milliseconds) {
  return new Promise((resolve) => setTimeout(resolve, milliseconds))
}

// The measure of a screen, run in the page, as loggia.mjs measures it: its
// width; every piece of text against what is behind it, the placeholder of
// an empty box among it; and every control's size.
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
    const f = (v) => {
      v /= 255
      return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4)
    }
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
  const opacity = (element) => {
    let found = 1
    for (let at = element; at; at = at.parentElement) found *= Number(getComputedStyle(at).opacity)
    return found
  }
  const unseen = (element) => {
    for (let at = element; at; at = at.parentElement) {
      const style = getComputedStyle(at)
      if (style.visibility === 'hidden' || style.display === 'none') return true
      if (at.classList?.contains('visually-hidden') || at.classList?.contains('message-more')) return true
    }
    return false
  }
  const ratio = (a, b) => {
    const [high, low] = [lum(a), lum(b)].sort((x, y) => y - x)
    return (high + 0.05) / (low + 0.05)
  }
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
    if (found < lowest) {
      lowest = found
      lowestWhere = `"${node.textContent.trim().slice(0, 30)}" (${element.className || element.tagName})`
    }
    if (found < 4.5) problems.push(`contrast ${found.toFixed(2)}: "${node.textContent.trim().slice(0, 40)}" (${element.className || element.tagName})`)
  }
  for (const box of document.querySelectorAll('textarea, input')) {
    if (unseen(box) || box.value || !box.placeholder) continue
    const under = behind(box)
    const found = ratio(blend(parse(getComputedStyle(box, '::placeholder').color), under), under)
    if (found < lowest) {
      lowest = found
      lowestWhere = `the placeholder "${box.placeholder}"`
    }
    if (found < 4.5) problems.push(`contrast ${found.toFixed(2)}: the placeholder "${box.placeholder}"`)
  }
  let smallest = null
  for (const control of document.querySelectorAll('button, input, textarea, summary, select')) {
    if (unseen(control)) continue
    const box = control.getBoundingClientRect()
    if (!box.width) continue
    const what = (control.getAttribute('aria-label') || control.textContent || control.placeholder || control.value || control.tagName).trim().slice(0, 30)
    if (!smallest || box.width * box.height < smallest.area) smallest = { area: box.width * box.height, size: `${Math.round(box.width)} by ${Math.round(box.height)}`, what }
    if (box.width < 44 - 0.5 || box.height < 44 - 0.5) problems.push(`a control of ${Math.round(box.width)} by ${Math.round(box.height)}: "${what}"`)
  }
  for (const element of document.querySelectorAll('body *')) {
    if (unseen(element)) continue
    const box = element.getBoundingClientRect()
    if (!box.width || !box.height) continue
    let left = box.left
    let right = box.right
    for (let at = element.parentElement; at; at = at.parentElement) {
      if (getComputedStyle(at).overflowX !== 'visible') {
        const clip = at.getBoundingClientRect()
        left = Math.max(left, clip.left)
        right = Math.min(right, clip.right)
      }
    }
    if (right > left && (left < -0.5 || right > width + 0.5)) problems.push(`past the side: ${element.tagName}.${element.className?.baseVal ?? element.className}`)
  }
  return { problems, lowest, lowestWhere, smallest }
}
