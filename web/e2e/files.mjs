// The end-to-end test of a message's files, the App's side of v0.2.0's
// files both ways: the built App, against each server of servers.mjs, the
// stub and then the real server, in headless Chrome, at a phone's size, 390
// by 844 points at a scale of 3, and at a desktop's, 1280 by 800, each in
// light and in dark. Every file is made here for the purpose: pictures
// drawn on a canvas, of nobody, and documents of a few words. Each journey
// runs against every server that can make it happen; one that needs the
// stub's script runs on the stub alone, and JOURNEYS says why.
//
// 1. From the picker to the message and the viewer. The box's control,
//    named and of the kit's round outline, opens the browser's picker,
//    which is given a picture and a PDF. The tray above the box holds them:
//    the picture's preview, prepared and arriving under a slowed upload,
//    its progress a progress bar, and the PDF's card; Send held until both
//    have arrived. On the stub alone, the PDF's upload fails instead,
//    marked, a button that retries it, with its sentence under the tray,
//    and a tap retries it. The picture is removed by its control, and the
//    PDF sent with words; then one picture alone; then
//    four, as a grid. Each message names its files in order, as uploaded.
//    The picture opens full screen, zooms by a double tap and by a pinch,
//    or a double click and a trackpad's pinch on a desktop, closes by
//    Escape and by its control, and gives the focus back to its tile. The
//    PDF goes to the share sheet, where the browser can share a file, and
//    to a new tab otherwise, served as itself with no sandbox.
// 1c. A message of a picture, a Markdown file and a PDF, sent, and read
//    again from the server after a reload: drawn as it was sent, its
//    picture loaded from the server, and its Markdown opened in the reader
//    from the bytes the server keeps.
// 2. What the agent presented, read with the conversation: a reply of a
//    Markdown file's card and no words, drawn with no empty tile, which
//    opens in the reader (e2e/reader.mjs drives it), its bytes served as
//    text under the sandbox; and an earlier session's files, quiet, among
//    the earlier messages.
// 3. Every refusal: a file over 20 MiB, an eleventh, and a picture the
//    browser cannot decode, refused in the App before any upload, each
//    with its sentence; and each of the server's, bad_name,
//    unsupported_type, too_large, unreadable and too_many_pixels, each
//    from bytes that earn it, and an upload that never reaches it, each
//    marked with its sentence, retried by a tap only where an upload again
//    could pass.
// 4. A message whose file the server no longer has, a day having passed,
//    goes back to the box, its words in it and its files uploaded again,
//    and is then sent. A message whose reply failed, Claude Code
//    unreachable, is sent again naming the same files, and kept once; and
//    one whose ID another device took first is sent as new, its files
//    uploaded again, so that no file is named by two messages.
// 5. On a desktop, files dropped on the conversation and pasted into the
//    box go to the tray.
// 6. The rules of under-the-top.mjs over a conversation of files: its
//    first content wholly below the top at its start; a picture's tile
//    crossing the top's lower edge stacked beneath it; and Tab backwards
//    from the box to the start leaving every stop, each picture's and
//    each card's among them, wholly below the top, placed by the browser
//    with no view moved by the App.
// 7. The routes' rules, as the baseline settles them, of each server, and
//    a message refused as wrapping up while a wrap-up holds the turn, before
//    its file is judged.
// 8. The stub's answers about files, the same exchanges of both servers,
//    are the real server's.
//
// Each new state is measured by audit(): the contrast of every word
// against what is behind it, 4.5 to 1 at the least, every control 44 by
// 44 points at the least, and nothing past the window's side; and its look
// is read from computed style against the theme. What the App sent and was
// answered is heard from the browser's side, by exchanges(), whichever
// server answered. Nothing may be written to the console or break the
// page's policy but what a step declares. The pictures of each state,
// named by what they show, the size and the theme, go to E2E_SHOTS, or
// to e2e/shots, the real server's to its folder `real` there: every state
// at a phone's width, and the tray and four pictures at a desktop's, in
// light.
//
// Chrome is the one on this machine (CHROME_PATH), started headless with a
// profile of its own in a temporary folder; it opens no window. The real
// server is started with PYTHON, as servers.mjs says. Run after `npm run
// build`: node e2e/files.mjs.

import { randomBytes } from 'node:crypto'
import { mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import zlib from 'node:zlib'
import { bandLook } from './box-look.mjs'
import { launchChrome } from './chrome.mjs'
import { QUIET, goBack, listen, measure, openSections, pressSend, quiet, refuse } from './drive.mjs'
import { SERVERS, exchanged, exchanges, fileObject, runJourneys, whereOf } from './servers.mjs'
import { SHOTS } from './shots.mjs'
import { FILE_ID } from './stub.mjs'


const PHONE = { width: 390, height: 844, deviceScaleFactor: 3, isMobile: true, hasTouch: true }
const DESKTOP = { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false, hasTouch: false }
const MODES = [
  { size: 'phone', viewport: PHONE, theme: 'light' },
  { size: 'phone', viewport: PHONE, theme: 'dark' },
  { size: 'desktop', viewport: DESKTOP, theme: 'light' },
  { size: 'desktop', viewport: DESKTOP, theme: 'dark' },
]
const CONVERSATION = 'main[data-testid=conversation-view]'
// Past the kit's transitions, the longest of which is the theme's base.
const SETTLED = 350

// A file's name as the App isolates it, between U+2068 and U+2069.
const I = (name) => `\u2068${name}\u2069`

// The App's words this drive reads, as lib/words.ts writes them.
const WORDS = {
  attach: 'Attach files',
  notUploaded: (name) => `Could not upload ${I(name)}.`,
  unreachable: (name) => `Could not upload ${I(name)}. The server is not responding.`,
  tooLarge: (name) => `${I(name)} is over 20 MB, the limit for a file.`,
  tooMany: 'A message can have at most 10 files.',
  undecodable: (name) => `Could not read ${I(name)} as an image.`,
  bad_name: (name) => `The server does not accept the name ${I(name)}.`,
  too_large: (name) => `${I(name)} is too large to send.`,
  unsupported_type: (name) => `${I(name)} cannot be sent. Only images, PDFs and text files can.`,
  unreadable: (name) => `The server could not read ${I(name)}.`,
  too_many_pixels: (name) => `${I(name)} has more than 4,096 pixels on a side.`,
  notOpened: (name) => `Could not open ${I(name)}.`,
  expired: 'The message was not sent because one of its files had expired. Its files are uploading again.',
  view: (name) => `View ${I(name)}`,
  retry: (name) => `Retry ${I(name)}`,
  remove: (name) => `Remove ${I(name)}`,
  close: 'Close',
  sendAgain: 'Resend',
  sendAsNew: 'Send as new message',
}

// The names of samples that hold what a name can hold: over 240
// characters, and U+202E, which turns what follows it right to left.
const LONG_NAME = `${'The itinerary for the whole week in Florence and Pisa, '.repeat(5).slice(0, 228)} with notes.zip`
const TURNED_NAME = 'report\u202etxt.exe'
const NOTE_10 = 'note-10, with a name long enough to run past its card in the tray.txt'

const scratch = await mkdtemp(path.join(tmpdir(), 'theophilus-files-e2e-'))
const chrome = await launchChrome('theophilus-files')

const results = []
function record(name, ok, detail) {
  results.push({ name, ok, detail })
  console.log(`${ok ? 'pass' : 'FAIL'}: ${name}${detail && !ok ? ` (${detail})` : ''}`)
}
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))


// The files the drive gives the App, made here, each written to the
// scratch folder: four pictures drawn on a canvas, a landscape, a sea, a
// field and a dawn, of nobody, and a tall screenshot of a made-up screen;
// a PDF of one page and a Markdown note; a file over 20 MiB; a picture no
// browser can decode; bytes that are no type the server takes, under a
// plain name, under a name of over 240 characters, and under one that
// holds U+202E; and eleven notes, the tenth with a long name. And a
// picture of noise, which no encoder compresses, so that its prepared JPEG
// runs to megabytes; and, in base64, the bytes of two pictures the server
// refuses: a PNG cut short, and one a pixel wider than the server takes.
async function makeSamples() {
  const page = await chrome.browser.newPage()
  const at = (name) => path.join(scratch, name)
  try {
    const draw = (scene, width, height, type) =>
      page.evaluate(
        (scene, width, height, type) => {
          const canvas = document.createElement('canvas')
          canvas.width = width
          canvas.height = height
          const g = canvas.getContext('2d')
          const sky = g.createLinearGradient(0, 0, 0, height)
          const colours = { hill: ['#f3d6c4', '#a6cdb8', '#1d3d30'], sea: ['#1c2f4a', '#6e8fb3', '#0e2238'], fields: ['#e9f2c4', '#b9d48a', '#5b8a3a'], dawn: ['#f7c9a6', '#f2b84b', '#3a2d12'] }[scene]
          sky.addColorStop(0, colours[0])
          sky.addColorStop(1, colours[1])
          g.fillStyle = sky
          g.fillRect(0, 0, width, height)
          g.fillStyle = '#f7efe2'
          g.beginPath()
          g.arc(width * 0.7, height * 0.3, Math.min(width, height) * 0.08, 0, Math.PI * 2)
          g.fill()
          g.fillStyle = colours[2]
          g.beginPath()
          g.moveTo(0, height)
          for (let x = 0; x <= width; x += width / 16) g.lineTo(x, height * 0.68 + Math.sin((x / width) * Math.PI * 3) * height * 0.06)
          g.lineTo(width, height)
          g.fill()
          return canvas.toDataURL(type, 0.92).split(',')[1]
        },
        scene,
        width,
        height,
        type,
      )
    const files = {}
    for (const [name, scene, width, height, type] of [
      ['hill.png', 'hill', 1600, 1000, 'image/png'],
      ['sea.jpg', 'sea', 1000, 1500, 'image/jpeg'],
      ['fields.png', 'fields', 1200, 1200, 'image/png'],
      ['dawn.jpg', 'dawn', 1800, 1200, 'image/jpeg'],
    ]) {
      files[name] = at(name)
      await writeFile(files[name], Buffer.from(await draw(scene, width, height, type), 'base64'))
    }
    files['screenshot.png'] = at('screenshot.png')
    const screen = await page.evaluate(() => {
      const canvas = document.createElement('canvas')
      canvas.width = 1170
      canvas.height = 2532
      const g = canvas.getContext('2d')
      g.fillStyle = '#f3f5f4'
      g.fillRect(0, 0, 1170, 2532)
      g.fillStyle = '#1d3d30'
      g.fillRect(0, 0, 1170, 260)
      for (let row = 0; row < 14; row += 1) {
        g.fillStyle = row % 2 ? '#ffffff' : '#e8edeb'
        g.fillRect(60, 320 + row * 150, 1050, 120)
        g.fillStyle = '#4f5c57'
        g.fillRect(100, 350 + row * 150, 300 + ((row * 97) % 500), 24)
        g.fillRect(100, 392 + row * 150, 200 + ((row * 53) % 300), 18)
      }
      return canvas.toDataURL('image/png').split(',')[1]
    })
    await writeFile(files['screenshot.png'], Buffer.from(screen, 'base64'))
    files['itinerary.pdf'] = at('itinerary.pdf')
    await writeFile(files['itinerary.pdf'], pdfOf('Itinerary: Florence, Monday to Friday.'))
    files['plan.md'] = at('plan.md')
    await writeFile(files['plan.md'], '# The week\n\n- Monday: the Uffizi at 8:15.\n- Tuesday: the train to Pisa.\n')
    files['scan.tiff'] = at('scan.tiff')
    await writeFile(files['scan.tiff'], Buffer.alloc(20 * 1024 * 1024 + 1))
    files['broken.png'] = at('broken.png')
    await writeFile(files['broken.png'], Buffer.from('These bytes are no picture at all.'))
    const binary = Buffer.from([0x50, 0x4b, 0x03, 0x04, 0x00, 0xff, 0xfe, 0x00, 0x81])
    files['archive.zip'] = at('archive.zip')
    await writeFile(files['archive.zip'], binary)
    files.long = at(LONG_NAME)
    await writeFile(files.long, binary)
    files.turned = at(TURNED_NAME)
    await writeFile(files.turned, binary)
    files.notes = []
    for (let index = 1; index <= 11; index += 1) {
      const name = at(index === 10 ? NOTE_10 : `note-${index}.txt`)
      await writeFile(name, `Note ${index}.\n`)
      files.notes.push(name)
    }
    files['noise.png'] = at('noise.png')
    await writeFile(files['noise.png'], png(1600, 1000, { noise: true }))
    files.refused = { cut: png(64, 48).subarray(0, 40).toString('base64'), wide: png(4097, 1).toString('base64') }
    return files
  } finally {
    await page.close()
  }
}

// A PNG of `width` by `height` pixels of one grey, or of noise, whole: its
// signature, its header, its pixels and its end, each chunk with its CRC.
function png(width, height, { noise = false } = {}) {
  const chunk = (type, data) => {
    const length = Buffer.alloc(4)
    length.writeUInt32BE(data.length)
    const typed = Buffer.concat([Buffer.from(type, 'latin1'), data])
    const crc = Buffer.alloc(4)
    crc.writeUInt32BE(zlib.crc32(typed))
    return Buffer.concat([length, typed, crc])
  }
  const header = Buffer.alloc(13)
  header.writeUInt32BE(width, 0)
  header.writeUInt32BE(height, 4)
  header[8] = 8
  header[9] = 2
  const row = () => {
    const each = noise ? randomBytes(1 + width * 3) : Buffer.alloc(1 + width * 3, 0x80)
    each[0] = 0
    return each
  }
  const pixels = zlib.deflateSync(Buffer.concat(Array.from({ length: height }, row)))
  return Buffer.concat([Buffer.from('\x89PNG\r\n\x1a\n', 'latin1'), chunk('IHDR', header), chunk('IDAT', pixels), chunk('IEND', Buffer.alloc(0))])
}

// A PDF of one page that says `words`, its cross-reference table at the
// offsets it names.
function pdfOf(words) {
  const stream = `BT /F1 18 Tf 72 720 Td (${words}) Tj ET`
  const objects = [
    '<< /Type /Catalog /Pages 2 0 R >>',
    '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
    '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>',
    `<< /Length ${stream.length} >>\nstream\n${stream}\nendstream`,
    '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
  ]
  let body = '%PDF-1.4\n'
  const offsets = []
  objects.forEach((object, index) => {
    offsets.push(body.length)
    body += `${index + 1} 0 obj\n${object}\nendobj\n`
  })
  const xref = body.length
  body += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n${offsets.map((offset) => `${String(offset).padStart(10, '0')} 00000 n \n`).join('')}`
  body += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`
  return Buffer.from(body, 'latin1')
}

// The App over a conversation, against a server of its own, begun with
// its names confirmed: `messages`, the open session's, `earlier`, the pages
// before it, and `files`, by each file's ID, where its bytes lie. What the
// App asks of it is heard (`heard`), by exchanges(). In every mode the
// browser can share a PDF, through a sheet of the drive's, which keeps what
// it was given, in place of headless Chrome's own, which would answer
// nothing; the App uses it on a phone's coarse pointer alone. Where
// anything after the server's beginning throws, the server is ended, and
// the error thrown on.
async function open(server, { size, viewport, theme }, { messages = conversation(), earlier = [], files = {} } = {}) {
  const served = await server.begin({ messages, earlier, files })
  let context
  try {
    context = await chrome.browser.createBrowserContext()
    return await openedIn(context, served, server, { size, viewport, theme }, messages.length + earlier.length)
  } catch (error) {
    await context?.close().catch(() => {})
    await served.end().catch(() => {})
    throw error
  }
}

// The App opened in `context`, over `served`, once it shows `count`
// messages: see open().
async function openedIn(context, served, server, { size, viewport, theme }, count) {
  const page = await context.newPage()
  const heard = await exchanges(page)
  await listen(page, { label: whereOf(server, { size, theme }) })
  await measure(page)
  await page.emulate({ viewport, userAgent: await chrome.browser.userAgent() })
  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
  await page.evaluateOnNewDocument(() => {
    // Every scroll position the page's scripts set, counted, so that a Tab
    // walk can say whether the App moved a view itself.
    window.__scrolled = 0
    const native = Object.getOwnPropertyDescriptor(Element.prototype, 'scrollTop')
    Object.defineProperty(Element.prototype, 'scrollTop', {
      configurable: true,
      get() {
        return native.get.call(this)
      },
      set(value) {
        window.__scrolled += 1
        native.set.call(this, value)
      },
    })
    window.__shared = []
    Object.defineProperty(navigator, 'canShare', { configurable: true, value: (data) => Array.isArray(data?.files) && data.files.every((file) => file.type === 'application/pdf') })
    Object.defineProperty(navigator, 'share', { configurable: true, value: async (data) => void window.__shared.push(data.files.map((file) => ({ name: file.name, type: file.type, size: file.size }))) })
  })
  await page.goto(served.url, { waitUntil: 'load' })
  await page.waitForSelector('#composer-text')
  await page.waitForFunction((count) => document.querySelectorAll('[data-testid=user-message], [data-testid=agent-message]').length >= count, {}, count)
  await sleep(SETTLED)
  const touch = viewport.hasTouch
  return {
    page,
    served,
    heard,
    context,
    server,
    // A press on what the selector finds, brought into view, as the mode
    // presses: a tap, or a click and the pointer away.
    press: async (selector) => {
      const element = await page.waitForSelector(selector)
      await element.scrollIntoView()
      const box = await element.boundingBox()
      if (touch) await page.touchscreen.tap(box.x + box.width / 2, box.y + box.height / 2)
      else {
        await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2)
        await page.mouse.move(0, 0)
      }
    },
    close: async () => {
      try {
        await context.close()
      } finally {
        await served.end()
      }
    },
  }
}

// A short conversation, her message and his reply.
function conversation() {
  const t = Date.now()
  return [
    { id: 'm1', sender: 'user', text: 'Plan the week in Florence, please.', time: new Date(t - 5 * 60000).toISOString() },
    { id: null, sender: 'agent', text: 'Gladly. Send me what you have, and I will plan around it.', time: new Date(t - 4 * 60000).toISOString() },
  ]
}

// A picture of the window of `app`, named by what it shows, the size and
// the theme, in its server's folder; at a desktop's size, only those the
// brief asks for, in light; and some at a phone's size in light alone.
async function shoot(app, { size, theme }, what, { desktop = false, light = false } = {}) {
  if (size === 'desktop' && (!desktop || theme !== 'light')) return
  if (light && theme !== 'light') return
  await app.page.screenshot({ path: path.join(SHOTS, app.server.pictures, `${what}-${size}-${theme}.png`) })
}

// The screen of `app` as audit() measures it, as a check of the state
// named.
async function audited(app, mode, state) {
  const found = await app.page.evaluate(() => window.e2e.audit())
  record(`${whereOf(app.server, mode)}: ${state}: every word holds 4.5 to 1 against what is behind it, every control is 44 by 44 points at the least, and nothing runs past the window's side`,
    found.problems.length === 0, found.problems.join(' | '))
}

// Chooses files through the browser's picker, opened by the box's control.
async function choose(app, paths) {
  const chooser = app.page.waitForFileChooser()
  await app.press('[data-testid=composer-attach]')
  await (await chooser).accept(paths)
}

// Waits until every item of the tray is in the state given.
const trayIs = (page, ...states) =>
  page.waitForFunction((states) => {
    const items = [...document.querySelectorAll('[data-testid=tray-item]')]
    return items.length === states.length && items.every((item, index) => item.dataset.state === states[index])
  }, { timeout: 15000 }, states)

// Waits until no item of the tray is still prepared or uploaded.
const traySettled = (page) =>
  page.waitForFunction(() => [...document.querySelectorAll('[data-testid=tray-item]')].every((item) => item.dataset.state === 'arrived' || item.dataset.state === 'failed'), { timeout: 15000 })

// What the tray holds: each item's name, state, face, progress and marks,
// and the tray's sentences.
const trayHolds = (page) =>
  page.evaluate(() => ({
    items: [...document.querySelectorAll('[data-testid=tray-item]')].map((item) => ({
      state: item.dataset.state,
      face: item.querySelector('[data-testid=tray-face]').localName,
      named: item.querySelector('[data-testid=tray-face]').getAttribute('aria-label'),
      progress: item.querySelector('[data-testid=tray-progress]')?.getAttribute('aria-valuenow') ?? null,
      mark: Boolean(item.querySelector('[data-testid=tray-mark]')),
      remove: item.querySelector('[data-testid=tray-remove]')?.getAttribute('aria-label'),
    })),
    said: [...document.querySelectorAll('[data-testid=tray-sentences] li')].map((line) => line.textContent.trim()).concat(
      document.querySelector('[data-testid=tray-sentences] li') ? [] : [document.querySelector('[data-testid=tray-sentences]')?.textContent.trim()].filter(Boolean),
    ),
    held: document.querySelector('[data-testid=composer-send]').getAttribute('aria-disabled') === 'true',
  }))

// What stands on the page while a message is on its way: that it is being
// sent, until the server has recorded it, and then its reply, being written.
const ON_ITS_WAY = '[data-testid=message-status], [data-testid=agent-message] [aria-busy=true]'

// Types words in the box, and sends them with what the tray holds.
async function send(app, words) {
  if (words) {
    await app.page.$eval('#composer-text', (box) => box.focus())
    await app.page.keyboard.type(words)
  }
  await pressSend(app.page, app.press)
  await app.page.waitForFunction((standing) => !document.querySelector(standing), { timeout: 15000 }, ON_ITS_WAY)
  await sleep(SETTLED)
}

// A message the App did not send again in time.
class NotSentAgain extends Error {
  name = 'NotSentAgain'
}

// Presses the control the selector finds, which sends a message again, and
// waits until it is sent and answered: the App takes its failure away at
// once, and sends it only once its files are uploaded again, where they
// are. Throws NotSentAgain where it is not sent within 15 s.
async function sentAgain(app, selector) {
  const before = app.heard.sent().length
  await app.press(selector)
  for (const started = Date.now(); app.heard.sent().length === before; await sleep(25)) {
    if (Date.now() - started >= 15000) throw new NotSentAgain('the App did not send the message again within 15000 ms')
  }
  await app.page.waitForFunction((standing) => !document.querySelector(standing), { timeout: 15000 }, `[data-testid=message-failure], ${ON_ITS_WAY}`)
}

// Runs in the page: the look of the box's control, from computed style
// against the theme: in the box's row, before its facts, a round button
// of the target's size on the box's glass, whose face, 36 across, draws
// nothing at rest, and its mark 20 of the target's 44.
function attachLook() {
  const control = document.querySelector('[data-testid=composer-attach]')
  const problems = []
  const box = control.getBoundingClientRect()
  const face = getComputedStyle(control, '::before')
  if (Math.abs(box.width - 44) > 0.5 || Math.abs(box.height - 44) > 0.5) problems.push(`its target ${box.width} by ${box.height}`)
  if (control.dataset.variant !== 'glass' || window.e2e.parse(face.backgroundColor).a || window.e2e.parse(face.borderTopColor).a || face.boxShadow !== 'none') problems.push(`its face ${face.backgroundColor} under ${face.borderTopColor}, with ${face.boxShadow}, of ${control.dataset.variant}`)
  if (Math.abs(parseFloat(face.width) - 36) > 0.5) problems.push(`its face ${face.width} across`)
  if (Math.abs(control.querySelector('svg').getBoundingClientRect().width - 20) > 0.5) problems.push(`its mark ${control.querySelector('svg').getBoundingClientRect().width} across`)
  const facts = document.querySelector('[data-testid=conversation-facts]')
  if (!(control.compareDocumentPosition(facts) & Node.DOCUMENT_POSITION_FOLLOWING) || control.parentElement !== facts.parentElement) problems.push('not in the row before its facts')
  const name = control.textContent.trim() || control.getAttribute('aria-label')
  return { problems, name, input: (({ type, multiple, accept }) => ({ type, multiple, accept }))(document.querySelector('[data-testid=composer-files]')) }
}

// Runs in the page: the tray's look, from computed style against the
// theme: in the box's card above the box to type in; a picture a square of
// 64 at the well's corner on the sunken fill, its mark on a card's disc;
// a document a card of 64 tall at the well's corner on the sunken fill;
// each card's words inside it, a long name cut on its one line; each
// remove control a target of 44 whose face is the kit's round outline of
// 24 on the item's upper right corner; a progress the meter's ring; and a
// failure's mark in red.
function trayLook() {
  const { colour, themed } = window.e2e
  const problems = []
  const tray = document.querySelector('[data-testid=file-tray]')
  const card = document.querySelector('[data-testid=composer-card]')
  const box = document.querySelector('#composer-text')
  if (!card.contains(tray) || !(tray.compareDocumentPosition(box) & Node.DOCUMENT_POSITION_FOLLOWING)) problems.push('the tray is not in the card above the box')
  const well = themed('border-top-left-radius', '--radius-well')
  for (const item of tray.querySelectorAll('[data-testid=tray-item]')) {
    const name = item.querySelector('[data-testid=tray-remove]').getAttribute('aria-label')
    const picture = item.querySelector('[data-testid=tray-picture]')
    const face = picture ?? item.querySelector('[data-testid=file-card]')
    const style = getComputedStyle(face)
    const drawn = face.getBoundingClientRect()
    if (style.borderTopLeftRadius !== well || style.backgroundColor !== colour('sunken')) problems.push(`${name}: its face ${style.borderTopLeftRadius} on ${style.backgroundColor}`)
    if (Math.abs(drawn.height - 64) > 0.5 || (picture && Math.abs(drawn.width - 64) > 0.5)) problems.push(`${name}: its face ${drawn.width} by ${drawn.height}`)
    for (const words of face.querySelectorAll('[data-testid=file-name], [data-testid=file-facts]')) {
      const held = words.getBoundingClientRect()
      if (held.bottom > drawn.bottom + 0.5 || held.right > drawn.right + 0.5 || words.scrollWidth > words.clientWidth + 1 && getComputedStyle(words).textOverflow !== 'ellipsis') problems.push(`${name}: its words "${words.textContent.slice(0, 20)}" run past its card`)
    }
    const remove = item.querySelector('[data-testid=tray-remove]')
    const target = remove.getBoundingClientRect()
    const disc = getComputedStyle(remove, '::before')
    if (Math.abs(target.width - 44) > 0.5 || Math.abs(target.height - 44) > 0.5) problems.push(`${name}: its target ${target.width} by ${target.height}`)
    if (Math.abs(parseFloat(disc.width) - 24) > 0.5 || disc.backgroundColor !== colour('card')) problems.push(`${name}: its face ${disc.width} on ${disc.backgroundColor}`)
    const centre = { x: target.left + target.width / 2, y: target.top + target.height / 2 }
    if (Math.abs(centre.x - (drawn.right - 16)) > 1 || Math.abs(centre.y - (drawn.top + 16)) > 1) problems.push(`${name}: its remove control's face at ${centre.x - drawn.right}, ${centre.y - drawn.top} from the corner`)
    const progress = item.querySelector('[data-testid=tray-progress] circle:last-child')
    if (progress && getComputedStyle(progress).stroke !== colour('meter')) problems.push(`${name}: its progress in ${getComputedStyle(progress).stroke}`)
    const mark = item.querySelector('[data-testid=tray-mark]')
    if (mark && getComputedStyle(mark).color !== colour('destructive')) problems.push(`${name}: its mark in ${getComputedStyle(mark).color}`)
  }
  return problems
}
// The same, and that its sentences, where it has any, stand on the red band.
async function trayLooks(page) {
  const band = '[data-testid=file-tray] > [data-testid=tray-sentences]'
  return [...(await page.evaluate(trayLook)), ...((await page.$('[data-testid=tray-sentences]')) ? await page.$eval(band, bandLook) : [])]
}

// Runs in the page: the look of the files of the `index`th message of the
// selector's, from computed style against the theme: a picture alone a
// tile at the tile's corner, at its own proportions, never cropped, as
// large as fits 256 wide and 320 tall; or a grid 256 wide of two to a row,
// 4 apart, of squares, the first across its row where they are odd in
// number, each with the tile's corner at each of the grid's outer corners
// it stands at and none inside; each card a tile 256 wide in its sender's
// tone, an earlier session's each side's own, its facts in the small
// words, its name isolated; and her files standing at her side, his at
// his.
function filesLook(selector, index) {
  const { colour, themed } = window.e2e
  const problems = []
  const message = [...document.querySelectorAll(selector)].at(index)
  const quiet = message.closest('[data-testid=earlier]') !== null
  const hers = message.matches('[data-testid=user-message]')
  const files = message.querySelector('[data-testid=message-files]')
  const tile = themed('border-top-left-radius', '--radius-tile')
  const corners = (element) => ['borderTopLeftRadius', 'borderTopRightRadius', 'borderBottomLeftRadius', 'borderBottomRightRadius'].map((corner) => getComputedStyle(element)[corner])
  const pictures = [...files.querySelectorAll('[data-testid=file-picture]')]
  if (pictures.length === 1) {
    const box = pictures[0].getBoundingClientRect()
    const img = pictures[0].querySelector('img')
    const shown = img.getBoundingClientRect()
    const scale = Math.min(256 / img.naturalWidth, 320 / img.naturalHeight)
    const meant = [Math.round(img.naturalWidth * scale), Math.round(img.naturalHeight * scale)]
    if (Math.abs(box.width - meant[0]) > 1 || Math.abs(box.height - meant[1]) > 1) problems.push(`its picture ${box.width} by ${box.height}, where it fits at ${meant.join(' by ')}`)
    if (Math.abs(shown.width - box.width) > 1 || Math.abs(shown.height - box.height) > 1 || Math.abs(shown.width / shown.height - img.naturalWidth / img.naturalHeight) > 0.01) problems.push(`its picture cropped: ${shown.width} by ${shown.height} of ${img.naturalWidth} by ${img.naturalHeight}`)
    if (corners(pictures[0]).some((corner) => corner !== tile)) problems.push(`its picture's corners ${corners(pictures[0]).join(' ')}`)
  } else if (pictures.length) {
    const holder = files.querySelector('[data-testid=file-pictures]')
    const grid = getComputedStyle(holder)
    if (grid.gridTemplateColumns.split(' ').length !== 2 || grid.columnGap !== themed('width', '--spacing') || grid.rowGap !== themed('width', '--spacing') || Math.abs(holder.getBoundingClientRect().width - 256) > 0.5) problems.push(`its grid ${grid.gridTemplateColumns}, ${grid.columnGap} by ${grid.rowGap}`)
    const odd = pictures.length % 2 === 1
    const last = odd ? (pictures.length - 1) / 2 : pictures.length / 2 - 1
    pictures.forEach((picture, at) => {
      const box = picture.getBoundingClientRect()
      const across = at === 0 && odd
      if (Math.abs(box.width - (across ? 2 * box.height + 4 : box.height)) > 1.5) problems.push(`picture ${at + 1} ${box.width} by ${box.height}`)
      const row = odd ? Math.floor((at + 1) / 2) : Math.floor(at / 2)
      const column = odd ? (at + 1) % 2 : at % 2
      const left = across || column === 0
      const right = across || column === 1
      const meant = [row === 0 && left, row === 0 && right, row === last && left, row === last && right].map((outer) => (outer ? tile : '0px'))
      if (JSON.stringify(corners(picture)) !== JSON.stringify(meant)) problems.push(`picture ${at + 1}'s corners ${corners(picture).join(' ')}, where the grid gives ${meant.join(' ')}`)
    })
  }
  const tone = quiet
    ? hers ? ['primary-subtle', 'primary-text', 'primary-text'] : ['muted', 'muted-foreground', 'muted-foreground']
    : hers ? ['user-tile', 'user-tile-foreground', 'user-tile-foreground'] : ['agent-tile', 'agent-tile-foreground', 'muted-foreground']
  for (const card of files.querySelectorAll('[data-testid=file-card]')) {
    const style = getComputedStyle(card)
    const box = card.getBoundingClientRect()
    if (style.backgroundColor !== colour(tone[0]) || style.color !== colour(tone[1]) || style.borderTopLeftRadius !== tile) problems.push(`a card ${style.backgroundColor}, ${style.color}, ${style.borderTopLeftRadius}, where its tone is ${tone[0]} and ${tone[1]}`)
    if (!quiet && !hers && style.borderTopColor !== colour('agent-tile-edge')) problems.push(`his card's edge ${style.borderTopColor}`)
    if (Math.abs(box.width - 256) > 0.5) problems.push(`a card ${box.width} wide`)
    const facts = getComputedStyle(card.querySelector('[data-testid=file-facts]'))
    if (facts.color !== colour(tone[2]) || facts.fontSize !== themed('font-size', '--text-xs')) problems.push(`a card's facts ${facts.color} at ${facts.fontSize}`)
    if (card.querySelector('[data-testid=file-name] > bdi') === null) problems.push("a card's name not isolated")
  }
  const column = message.parentElement.getBoundingClientRect()
  const side = files.getBoundingClientRect()
  const room = parseFloat(getComputedStyle(message.parentElement)[hers ? 'paddingRight' : 'paddingLeft'])
  if (hers ? Math.abs(column.right - room - side.right) > 1 : Math.abs(side.left - column.left - room) > 1) problems.push(`its files ${hers ? 'not at her side' : 'not at his side'}`)
  return problems
}

// The kit's focus ring on what the selector finds, focused by the keyboard
// from the control before it: the theme's ring, 3 wide and 2 out, as the
// kit's round button draws it on its face.
async function ringOf(page, selector) {
  await page.$eval(selector, (control) => {
    const all = [...document.querySelectorAll('button, [href], input, textarea, [tabindex]:not([tabindex="-1"])')].filter((each) => each === control || !window.e2e.unseen(each))
    all[all.indexOf(control) - 1]?.focus()
  })
  await page.keyboard.press('Tab')
  await sleep(SETTLED)
  return page.$eval(selector, (control) => {
    const style = getComputedStyle(control)
    return { focused: document.activeElement === control, ring: `${style.outlineWidth} ${style.outlineStyle} ${style.outlineColor}`, offset: style.outlineOffset, meant: `3px solid ${window.e2e.colour('ring')}` }
  })
}
const ringHeld = (ring) => ring.focused && ring.ring === ring.meant && ring.offset === '2px'

// A sentence's words held inside what holds them, however long a name in
// them: no line of it past `holder`'s right, and nothing of it scrolled.
function wrapsInside(sentence, holder) {
  const said = document.querySelector(sentence)
  const room = document.querySelector(holder).getBoundingClientRect()
  const range = document.createRange()
  range.selectNodeContents(said)
  const right = Math.max(...[...range.getClientRects()].map((rect) => rect.right))
  return { inside: right <= room.right + 0.5 && said.scrollWidth <= said.clientWidth + 1, right: Math.round(right), room: Math.round(room.right), lines: new Set([...range.getClientRects()].map((rect) => Math.round(rect.top))).size }
}

// Whether a sentence ends where its words do, its full stop the rightmost
// of its last line: so it does where a name in it is isolated, and so it
// would not where a mark in the name turned the words after it.
function endsAtItsEnd(sentence) {
  const said = document.querySelector(sentence)
  const walker = document.createTreeWalker(said, NodeFilter.SHOW_TEXT)
  let last = null
  for (let node = walker.nextNode(); node; node = walker.nextNode()) if (node.textContent.trim()) last = node
  const at = last.textContent.lastIndexOf('.')
  const range = document.createRange()
  range.setStart(last, at)
  range.setEnd(last, at + 1)
  const stop = range.getBoundingClientRect()
  const whole = document.createRange()
  whole.selectNodeContents(said)
  const line = [...whole.getClientRects()].filter((rect) => Math.abs(rect.top - stop.top) < 2)
  return { stop: Math.round(stop.right), line: Math.round(Math.max(...line.map((rect) => rect.right))) }
}

// A double tap, or a double click, on a point, each half of it stamped
// with its own time, a tenth of a second apart, so that how fast this
// machine is decides nothing.
async function twice(page, touch, { x, y }) {
  const cdp = await page.createCDPSession()
  const at = Date.now() / 1000
  for (const [count, start] of [[1, at], [2, at + 0.1]]) {
    if (touch) {
      await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y }], timestamp: start })
      await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [], timestamp: start + 0.03 })
    } else {
      await cdp.send('Input.dispatchMouseEvent', { type: 'mousePressed', x, y, button: 'left', clickCount: count, timestamp: start })
      await cdp.send('Input.dispatchMouseEvent', { type: 'mouseReleased', x, y, button: 'left', clickCount: count, timestamp: start + 0.03 })
    }
  }
  await cdp.detach()
  if (!touch) await page.mouse.move(0, 0)
}

// 1. From the picker to the message and the viewer.
async function pickerToViewer(server, mode, samples) {
  const where = whereOf(server, mode)
  const app = await open(server, mode)
  const { page, heard } = app
  try {
    // The box with its control.
    const attach = await page.evaluate(attachLook)
    record(`${where}: the box's control stands in its row before the facts, named "${WORDS.attach}", a round button of 44 with the box's glass for its ground and no face of its own at rest, and its input takes several files of any type`,
      attach.problems.length === 0 && attach.name === WORDS.attach && attach.input.type === 'file' && attach.input.multiple && attach.input.accept === '',
      JSON.stringify(attach))
    await audited(app, mode, 'the box with its control')
    await shoot(app, mode, 'box-with-control')

    // The picker gives a picture of noise and a PDF, every upload slowed to
    // 64 KiB a second: the PDF, of a few hundred bytes, arrives, and the
    // picture, whose prepared JPEG is over a megabyte, is still arriving for
    // ten seconds and more between a tenth of it and nine tenths, until the
    // drive lifts the throttle and the rest of it goes at once.
    const network = await page.createCDPSession()
    await network.send('Network.enable')
    const uploading = (bytes) => network.send('Network.emulateNetworkConditions', { offline: false, latency: 0, downloadThroughput: -1, uploadThroughput: bytes })
    await uploading(64 * 1024)
    await choose(app, [samples['noise.png'], samples['itinerary.pdf']])
    await trayIs(page, 'uploading', 'arrived')
    await page.waitForFunction(() => {
      const value = Number(document.querySelector('[data-testid=tray-progress]')?.getAttribute('aria-valuenow'))
      return value >= 10 && value <= 90
    }, { timeout: 30000, polling: 'raf' })
    const arriving = await trayHolds(page)
    record(`${where}: the tray holds the picture arriving, its progress a progress bar between a tenth and nine tenths, and the PDF arrived, each with its remove control, no sentence under the tray, and Send held`,
      JSON.stringify(arriving.items.map(({ progress, ...rest }) => ({ ...rest, progressing: progress !== null && Number(progress) >= 10 && Number(progress) <= 90 }))) === JSON.stringify([
        { state: 'uploading', face: 'div', named: null, mark: false, remove: WORDS.remove('noise.jpg'), progressing: true },
        { state: 'arrived', face: 'div', named: null, mark: false, remove: WORDS.remove('itinerary.pdf'), progressing: false },
      ]) && arriving.said.length === 0 && arriving.held,
      JSON.stringify(arriving))
    const look = await trayLooks(page)
    record(`${where}: the tray's look: in the box's card above the box, a picture's square and a document's card of 64 at the well's corner on the sunken fill, each remove control a target of 44 with a face of 24 on the item's corner, the progress in the meter's colour`,
      look.length === 0, look.join(' | '))
    await audited(app, mode, 'the tray with a picture arriving and a document arrived')
    await shoot(app, mode, 'tray-picture-arriving', { desktop: true })
    await uploading(-1)
    await network.detach()
    await trayIs(page, 'arrived', 'arrived')
    const arrived = await trayHolds(page)
    const noise = (await heard.uploads()).find((upload) => upload.name === 'noise.jpg')
    record(`${where}: once both have arrived, Send is free and no sentence stands, the picture's prepared JPEG over a megabyte, so that it was arriving for ten seconds and more`,
      !arrived.held && arrived.said.length === 0 && arrived.items.every((item) => !item.mark && item.progress === null) && noise?.bytes > 1024 * 1024, JSON.stringify({ arrived, noise }))

    // The picture removed by its control, by the keyboard: the focus goes on
    // to the next item's control, and nothing is sent. The PDF is then
    // sent with words.
    await page.$eval('[data-testid=tray-item]:first-child [data-testid=tray-remove]', (control) => control.focus())
    await page.keyboard.press('Enter')
    await trayIs(page, 'arrived')
    await sleep(SETTLED)
    const movedOn = await page.evaluate(() => document.activeElement?.getAttribute('aria-label'))
    record(`${where}: the picture removed by its control by the keyboard leaves the tray, the focus goes on to the next item's remove control, and nothing is sent`,
      movedOn === WORDS.remove('itinerary.pdf') && heard.sent().length === 0, JSON.stringify({ movedOn, sent: heard.sent().length }))
    const pdf = (await heard.uploads()).find((upload) => upload.name === 'itinerary.pdf' && upload.answered?.length === 16).answered
    await send(app, 'The itinerary for the week.')
    const withWords = heard.sent().at(-1)
    record(`${where}: the picture removed by its control leaves the tray, and the PDF is sent with the words, the message naming it alone`,
      JSON.stringify(withWords.files) === JSON.stringify([pdf]) && withWords.text === 'The itinerary for the week.', JSON.stringify(withWords))
    const documentLook = await page.evaluate(filesLook, '[data-testid=user-message]', -1)
    const documentDrawn = await page.evaluate(() => {
      const hers = [...document.querySelectorAll('[data-testid=user-message]')].at(-1)
      const after = hers.querySelector('[data-testid=message-files]').compareDocumentPosition(hers.querySelector('[data-testid=message-text]')) & Node.DOCUMENT_POSITION_FOLLOWING
      return { card: hers.querySelector('[data-testid=file-facts]')?.textContent, words: hers.querySelector('[data-testid=message-text]')?.textContent.trim(), after: Boolean(after) }
    })
    record(`${where}: her message draws the PDF as a card of her green, 256 wide, with its type and size, above her words`,
      documentLook.length === 0 && /^PDF · \d+ bytes$/.test(documentDrawn.card ?? '') && documentDrawn.words === 'The itinerary for the week.' && documentDrawn.after,
      JSON.stringify({ documentLook, documentDrawn }))
    await audited(app, mode, 'a message with a document and words')
    await shoot(app, mode, 'message-document-and-words')

    // One picture alone, then four.
    await choose(app, [samples['hill.png']])
    await trayIs(page, 'arrived')
    await send(app, '')
    const one = heard.sent().at(-1)
    record(`${where}: a picture alone is sent with no words, as a message of its file`, one.text === '' && one.files.length === 1, JSON.stringify(one))
    const oneLook = await page.evaluate(filesLook, '[data-testid=user-message]', -1)
    const oneTiles = await page.evaluate(() => [...document.querySelectorAll('[data-testid=user-message]')].at(-1).querySelectorAll('[data-testid=message-text]').length)
    record(`${where}: her message of one picture is a tile at its own proportions, uncropped, 256 wide, at the tile's corner, with no tile of words`, oneLook.length === 0 && oneTiles === 0, [...oneLook, `${oneTiles} tiles of words`].join(' | '))
    await audited(app, mode, 'a message with one picture')
    await shoot(app, mode, 'message-one-picture')
    // Its time, shown always, opens its time and its menu by a tap.
    const stamp = await page.evaluate(() => {
      const hers = [...document.querySelectorAll('[data-testid=user-message]')].at(-1)
      const time = hers.querySelector('[data-testid=stamp]')
      time?.setAttribute('data-chosen', 'stamp')
      return time?.textContent.trim() ?? null
    })
    await app.press('[data-chosen=stamp]')
    await sleep(SETTLED)
    const menu = await page.evaluate(() => {
      const hers = [...document.querySelectorAll('[data-testid=user-message]')].at(-1)
      const opened = hers.querySelector('[data-testid=message-menu]')
      return opened ? { time: opened.querySelector('time')?.textContent.trim(), log: opened.querySelector('button')?.textContent.trim() } : null
    })
    record(`${where}: a message of one picture alone shows its time, and a ${mode.size === 'phone' ? 'tap' : 'click'} on its time opens its time and its menu`,
      /^\d\d:\d\d$/.test(stamp ?? '') && menu?.time === stamp && menu?.log === 'View log', JSON.stringify({ stamp, menu }))
    await audited(app, mode, 'a message of files alone, its menu open')
    if (menu) {
      await page.$eval('[data-testid=message-menu] button', (control) => control.focus())
      await page.keyboard.press('Escape')
    }

    const four = [samples['hill.png'], samples['sea.jpg'], samples['fields.png'], samples['dawn.jpg']]
    // Prepared, each is named as a JPEG.
    const jpegs = ['hill.jpg', 'sea.jpg', 'fields.jpg', 'dawn.jpg']
    await choose(app, four)
    await trayIs(page, 'arrived', 'arrived', 'arrived', 'arrived')
    await send(app, '')
    const fourSent = heard.sent().at(-1)
    const named = (await heard.uploads()).filter((upload) => upload.answered?.length === 16).slice(-4)
    record(`${where}: four pictures are sent as one message, each named once in the order chosen, as prepared JPEGs under their names with .jpg for their extensions`,
      JSON.stringify(fourSent.files) === JSON.stringify(jpegs.map((name) => named.find((upload) => upload.name === name)?.answered)) && named.every((upload) => jpegs.includes(upload.name)),
      JSON.stringify({ fourSent, named }))
    const fourLook = await page.evaluate(filesLook, '[data-testid=user-message]', -1)
    record(`${where}: her message of four pictures is a grid 256 wide of two to a row, 4 apart, of squares, the grid's outer corners the tile's and none inside`, fourLook.length === 0, fourLook.join(' | '))
    const kept = await page.evaluate(async () => {
      const img = [...document.querySelectorAll('[data-testid=user-message]')].at(-1).querySelector('img')
      const response = await fetch(img.getAttribute('src'))
      const bytes = new Uint8Array(await response.arrayBuffer())
      return { type: response.headers.get('Content-Type'), jpeg: bytes[0] === 0xff && bytes[1] === 0xd8, sides: [img.naturalWidth, img.naturalHeight] }
    })
    record(`${where}: a picture kept is its prepared JPEG, whole and upright, its long edge within 2,576`, kept.type === 'image/jpeg' && kept.jpeg && kept.sides[0] === 1600 && kept.sides[1] === 1000, JSON.stringify(kept))
    await audited(app, mode, 'a message with four pictures')
    await shoot(app, mode, 'message-four-pictures', { desktop: true })
    await page.evaluate(() => [...document.querySelectorAll('[data-testid=user-message]')].at(-1).querySelectorAll('[data-testid=file-picture]')[1].setAttribute('data-chosen', 'grid'))
    const tileRing = await ringOf(page, '[data-chosen=grid]')
    record(`${where}: a picture's tile in the grid, focused by the keyboard, draws the kit's ring, 3 wide and 2 out`, ringHeld(tileRing), JSON.stringify(tileRing))

    await viewer(app, mode)
    await openDocument(app, mode, pdf)

    // A tall screenshot alone: never cropped, 320 tall and as wide as that
    // makes it.
    await choose(app, [samples['screenshot.png']])
    await trayIs(page, 'arrived')
    await send(app, '')
    await page.waitForFunction(() => [...document.querySelectorAll('[data-testid=user-message]')].at(-1).querySelector('img')?.complete)
    const tallLook = await page.evaluate(filesLook, '[data-testid=user-message]', -1)
    const tall = await page.evaluate(() => {
      const box = [...document.querySelectorAll('[data-testid=user-message]')].at(-1).querySelector('[data-testid=file-picture]').getBoundingClientRect()
      return [Math.round(box.width), Math.round(box.height)]
    })
    record(`${where}: her message of a tall screenshot alone is its tile at its own proportions, 148 by 320, never cropped`, tallLook.length === 0 && tall.join(' ') === '148 320', [...tallLook, tall.join(' by ')].join(' | '))
    await audited(app, mode, 'a message with a tall screenshot')
    await shoot(app, mode, 'message-tall-screenshot', { light: true })
  } catch (error) {
    record(`${where}: from the picker to the bubble and the viewer, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// 1b. An upload that fails, in the tray beside a picture arriving, and its
// retry by a tap.
async function failedUpload(server, mode, samples) {
  const where = whereOf(server, mode)
  const app = await open(server, mode)
  const { page } = app
  const { stub } = app.served
  try {
    // The picker gives a picture and a PDF: the picture's upload slowed and
    // held, the PDF's failing.
    let release
    const held = new Promise((resolve) => (release = resolve))
    const script = async (upload) => {
      if (upload.name === 'hill.jpg') {
        await held
        return upload.answer()
      }
      return upload.fail()
    }
    stub.upload(script)
    stub.upload(script)
    const network = await page.createCDPSession()
    await network.send('Network.enable')
    await network.send('Network.emulateNetworkConditions', { offline: false, latency: 0, downloadThroughput: -1, uploadThroughput: 24 * 1024 })
    refuse(500, '/api/files')
    await choose(app, [samples['hill.png'], samples['itinerary.pdf']])
    await trayIs(page, 'uploading', 'failed')
    await page.waitForFunction(() => {
      const value = Number(document.querySelector('[data-testid=tray-progress]')?.getAttribute('aria-valuenow'))
      return value >= 10 && value <= 90
    }, { timeout: 15000 })
    const arriving = await trayHolds(page)
    record(`${where}: the tray holds the picture arriving, its progress a progress bar, and the PDF failed, marked, a button named to retry it, each with its remove control, its sentence under the tray, and Send held`,
      JSON.stringify(arriving.items.map(({ progress, ...rest }) => ({ ...rest, progressing: progress !== null }))) === JSON.stringify([
        { state: 'uploading', face: 'div', named: null, mark: false, remove: WORDS.remove('hill.jpg'), progressing: true },
        { state: 'failed', face: 'button', named: WORDS.retry('itinerary.pdf'), mark: true, remove: WORDS.remove('itinerary.pdf'), progressing: false },
      ]) && JSON.stringify(arriving.said) === JSON.stringify([WORDS.notUploaded('itinerary.pdf')]) && arriving.held,
      JSON.stringify(arriving))
    const look = await trayLooks(page)
    record(`${where}: the tray's look: in the box's card above the box, a picture's square and a document's card of 64 at the well's corner on the sunken fill, each remove control a target of 44 with a face of 24 on the item's corner, the progress in the meter's colour, the failure's mark and the sentence in red`,
      look.length === 0, look.join(' | '))
    await audited(app, mode, 'the tray with a picture arriving and a document failed')
    await shoot(app, mode, 'tray-picture-arriving-document-failed', { desktop: true })
    const retryRing = await ringOf(page, '[data-testid=tray-item][data-state=failed] [data-testid=tray-face]')
    record(`${where}: the failed item's face, a button, focused by the keyboard, draws the kit's ring, 3 wide and 2 out`, ringHeld(retryRing), JSON.stringify(retryRing))
    await network.send('Network.emulateNetworkConditions', { offline: false, latency: 0, downloadThroughput: -1, uploadThroughput: -1 })
    await network.detach()

    // A tap retries the PDF, and both arrive.
    stub.upload((upload) => upload.answer())
    await app.press('[data-testid=tray-item][data-state=failed] [data-testid=tray-face]')
    release()
    await trayIs(page, 'arrived', 'arrived')
    const arrived = await trayHolds(page)
    record(`${where}: a tap retries the failed PDF, and once both have arrived, Send is free and no sentence stands`,
      !arrived.held && arrived.said.length === 0 && arrived.items.every((item) => !item.mark && item.progress === null), JSON.stringify(arrived))
  } catch (error) {
    record(`${where}: a failed upload and its retry, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// The viewer, from the last message's first picture.
async function viewer(app, mode) {
  const { page } = app
  const where = whereOf(app.server, mode)
  await page.$eval(CONVERSATION, (view) => (view.scrollTop = view.scrollHeight))
  await sleep(SETTLED)
  const first = await page.evaluate(() => {
    const picture = [...document.querySelectorAll('[data-testid=user-message]')].at(-1).querySelector('[data-testid=file-picture]')
    picture.dataset.chosen = 'yes'
    return picture.getAttribute('aria-label')
  })
  await app.press('[data-chosen=yes]')
  await page.waitForFunction(() => document.querySelector('[data-testid=picture-viewer]')?.open && document.querySelector('[data-testid=viewer-picture]')?.complete)
  await sleep(SETTLED)
  const opened = await page.evaluate(() => {
    const dialog = document.querySelector('[data-testid=picture-viewer]')
    const box = dialog.getBoundingClientRect()
    const picture = document.querySelector('[data-testid=viewer-picture]').getBoundingClientRect()
    const close = document.querySelector('[data-testid=viewer-close]').getBoundingClientRect()
    return {
      modal: dialog.matches(':modal'),
      named: document.getElementById(dialog.getAttribute('aria-labelledby') ?? '')?.querySelector('bdi')?.textContent ?? null,
      alt: document.querySelector('[data-testid=viewer-picture]').getAttribute('alt'),
      whole: [box.left, box.top, box.width, box.height].map(Math.round).join(' ') === `0 0 ${window.innerWidth} ${window.innerHeight}`,
      ground: getComputedStyle(dialog).backgroundColor === window.e2e.colour('background'),
      fitted: Math.round(picture.width) === Math.min(window.innerWidth, Math.round((window.innerHeight * 1600) / 1000)) || Math.round(picture.height) === window.innerHeight,
      focus: dialog.contains(document.activeElement),
      close: [Math.round(window.innerWidth - close.right), Math.round(close.top), Math.round(close.width)],
    }
  })
  record(`${where}: a ${mode.size === 'phone' ? 'tap' : 'click'} on the picture named "${WORDS.view('hill.jpg')}" opens it full screen in a modal dialog named by its file's name, isolated, which it draws nowhere, on the page's ground, fitted, with the focus inside and its close control of 44 at the upper right`,
    first === WORDS.view('hill.jpg') && opened.modal && opened.named === 'hill.jpg' && opened.alt === I('hill.jpg') && opened.whole && opened.ground && opened.fitted && opened.focus && opened.close.join(' ') === '8 8 44',
    JSON.stringify({ first, ...opened }))
  await audited(app, mode, 'the viewer')
  await shoot(app, mode, 'viewer')

  // Zoomed by a double tap, or a double click, about where it fell, and
  // fitted again by the next.
  const scale = () => page.$eval('[data-testid=viewer-picture]', (picture) => {
    const matrix = getComputedStyle(picture).transform
    return matrix === 'none' ? 1 : Math.round(Number(matrix.match(/matrix\(([^,]+)/)[1]) * 100) / 100
  })
  const frame = await (await page.$('[data-testid=viewer-frame]')).boundingBox()
  const middle = { x: frame.x + frame.width / 2, y: frame.y + frame.height / 2 }
  await twice(page, mode.size === 'phone', middle)
  await sleep(SETTLED)
  const doubled = await scale()
  await twice(page, mode.size === 'phone', middle)
  await sleep(SETTLED)
  const fitted = await scale()
  // A pinch: two fingers drawn apart, or a trackpad's pinch, as a wheel
  // with Control held.
  if (mode.size === 'phone') {
    const touch = await page.createCDPSession()
    const points = (apart) => [{ x: middle.x - apart / 2, y: middle.y, id: 1 }, { x: middle.x + apart / 2, y: middle.y, id: 2 }]
    await touch.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: points(60) })
    for (let apart = 80; apart <= 200; apart += 20) await touch.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: points(apart) })
    await touch.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] })
    await touch.detach()
  } else {
    await page.mouse.move(middle.x, middle.y)
    await page.keyboard.down('Control')
    for (let step = 0; step < 4; step += 1) await page.mouse.wheel({ deltaY: -30 })
    await page.keyboard.up('Control')
  }
  await sleep(SETTLED)
  const pinched = await scale()
  record(`${where}: the picture zooms to 2.5 by a ${mode.size === 'phone' ? 'double tap' : 'double click'} and is fitted again by the next, and zooms in by a ${mode.size === 'phone' ? 'pinch' : "trackpad's pinch"}`,
    doubled === 2.5 && fitted === 1 && pinched > 1.5 && pinched <= 4, JSON.stringify({ doubled, fitted, pinched }))

  // Escape closes it, and the focus goes back to its tile.
  await page.keyboard.press('Escape')
  await sleep(SETTLED)
  const escaped = await page.evaluate(() => ({ open: document.querySelector('[data-testid=picture-viewer]').open, focus: document.activeElement?.dataset.chosen ?? document.activeElement?.dataset.testid ?? document.activeElement?.localName }))
  // Opened by the keyboard, it closes by its control, and the focus goes
  // back to its tile.
  await page.$eval('[data-chosen=yes]', (picture) => picture.focus())
  await page.keyboard.press('Enter')
  await page.waitForFunction(() => document.querySelector('[data-testid=picture-viewer]')?.open)
  await sleep(SETTLED)
  const onControl = await page.evaluate(() => document.activeElement?.dataset.testid)
  await page.keyboard.press('Enter')
  await sleep(SETTLED)
  const byControl = await page.evaluate(() => ({ open: document.querySelector('[data-testid=picture-viewer]').open, focus: document.activeElement?.dataset.chosen ?? document.activeElement?.localName }))
  record(`${where}: the viewer closes by Escape, and, opened by the keyboard with the focus on its control, by that control, each time giving the focus back to the picture's tile`,
    !escaped.open && escaped.focus === 'yes' && onControl === 'viewer-close' && !byControl.open && byControl.focus === 'yes', JSON.stringify({ escaped, onControl, byControl }))
}

// A document opened: a PDF to the share sheet on a coarse pointer where
// the browser can share it, and in a new tab on a fine one, though it
// could; served with its name.
async function openDocument(app, mode, id) {
  const { page, context } = app
  const where = whereOf(app.server, mode)
  await page.evaluate((id) => document.querySelector(`[data-testid=file-document][href="/api/files/${id}"]`).setAttribute('data-chosen', 'pdf'), id)
  if (mode.size === 'phone') {
    await app.press('[data-chosen=pdf]')
    await page.waitForFunction(() => window.__shared.length === 1, { timeout: 5000 })
    const shared = await page.evaluate(() => window.__shared)
    const opened = context.targets().filter((target) => target.url().includes('/api/files/')).length
    record(`${where}: a tap on the PDF's card, on a coarse pointer, hands it to the share sheet, as a file of its name and type, and opens no tab`,
      JSON.stringify(shared) === JSON.stringify([[{ name: 'itinerary.pdf', type: 'application/pdf', size: shared[0][0].size }]]) && shared[0][0].size > 400 && opened === 0, JSON.stringify({ shared, opened }))
  } else {
    const tab = context.waitForTarget((target) => target.url().endsWith(`/api/files/${id}`), { timeout: 5000 })
    await app.press('[data-chosen=pdf]')
    const opened = await tab
    const served = await page.evaluate(async (id) => {
      const response = await fetch(`/api/files/${id}`)
      return ['Content-Type', 'Content-Security-Policy', 'X-Content-Type-Options', 'Cross-Origin-Resource-Policy', 'Cache-Control', 'Content-Disposition'].map((name) => response.headers.get(name))
    }, id)
    const page2 = await opened.page()
    await page2?.close()
    const shared = await page.evaluate(() => window.__shared.length)
    record(`${where}: a click on the PDF's card, on a fine pointer, though the browser could share it, opens it in a new tab, served as itself, framed by nothing and with no sandbox, kept as a sent file, and named inline`,
      shared === 0 && JSON.stringify(served) === JSON.stringify(['application/pdf', "frame-ancestors 'none'", 'nosniff', 'same-origin', 'private, max-age=31536000, immutable', "inline; filename*=UTF-8''itinerary.pdf"]), JSON.stringify({ served, shared }))
  }
}

// Runs in the page: her last message as it is drawn: its words, and each
// of its files, a picture by its name and where its bytes are, a card by
// its name, its facts and where its bytes are.
function herLast() {
  const hers = [...document.querySelectorAll('[data-testid=user-message]')].at(-1)
  return {
    words: hers.querySelector('[data-testid=message-text]')?.textContent.trim() ?? null,
    files: [...hers.querySelectorAll('[data-testid=file-picture], [data-testid=file-document]')].map((each) => (each.matches('[data-testid=file-picture]')
      ? { picture: each.getAttribute('aria-label'), at: each.querySelector('img').getAttribute('src'), loaded: each.querySelector('img').naturalWidth }
      : { card: each.querySelector('[data-testid=file-name]').textContent, facts: each.querySelector('[data-testid=file-facts]').textContent, at: each.getAttribute('href') })),
  }
}

// 1c. A message of a picture, a Markdown file and a PDF, sent and reloaded.
async function reloaded(server, mode, samples) {
  const where = whereOf(server, mode)
  const app = await open(server, mode)
  const { page, heard } = app
  try {
    await choose(app, [samples['hill.png'], samples['plan.md'], samples['itinerary.pdf']])
    await trayIs(page, 'arrived', 'arrived', 'arrived')
    await send(app, 'The hill, the plan and the itinerary.')
    const body = heard.sent().at(-1)
    const uploads = await heard.uploads()
    const named = ['hill.jpg', 'plan.md', 'itinerary.pdf'].map((name) => uploads.find((upload) => upload.name === name)?.answered)
    record(`${where}: a picture, a Markdown file and a PDF are sent with words as one message, naming each file once, in the order chosen`,
      JSON.stringify(body.files) === JSON.stringify(named) && named.every((id) => id?.length === 16), JSON.stringify({ body, uploads }))
    await page.waitForFunction(() => [...document.querySelectorAll('[data-testid=user-message]')].at(-1).querySelector('img')?.complete)
    const sent = await page.evaluate(herLast)
    await page.reload({ waitUntil: 'load' })
    await page.waitForSelector('#composer-text')
    await page.waitForFunction((words) => [...document.querySelectorAll('[data-testid=user-message]')].at(-1)?.querySelector('[data-testid=message-text]')?.textContent.trim() === words, { timeout: 15000 }, body.text)
    await page.waitForFunction(() => [...document.querySelectorAll('[data-testid=user-message]')].at(-1).querySelector('img')?.complete)
    await sleep(SETTLED)
    const read = await page.evaluate(herLast)
    const at = (id) => `/api/files/${id}`
    record(`${where}: after a reload her message is drawn from the server's conversation as it was sent: its words, its picture loaded from the server whole, and its Markdown's and its PDF's cards by their names, types and sizes, each where the server keeps its bytes`,
      JSON.stringify(read) === JSON.stringify(sent) && read.words === body.text &&
        JSON.stringify(read.files.map((file) => file.at).sort()) === JSON.stringify(named.map(at).sort()) &&
        read.files.some((file) => file.picture === WORDS.view('hill.jpg') && file.loaded === 1600) &&
        read.files.some((file) => file.card === 'plan.md' && /^Markdown · \d+ bytes$/.test(file.facts)) && read.files.some((file) => file.card === 'itinerary.pdf' && /^PDF · \d+ bytes$/.test(file.facts)),
      JSON.stringify({ sent, read }))
    await audited(app, mode, 'her message of three files, after a reload')

    // The Markdown, opened from her card, read from the server.
    await page.evaluate((href) => [...document.querySelectorAll('[data-testid=user-message]')].at(-1).querySelector(`[data-testid=file-document][href="${href}"]`).setAttribute('data-chosen', 'plan'), at(named[1]))
    await app.press('[data-chosen=plan]')
    await page.waitForSelector('[data-testid=reader-document]', { timeout: 15000 })
    await sleep(SETTLED)
    const drawn = await page.evaluate(() => ({ title: document.querySelector('[data-testid=reader-title]')?.textContent.trim(), heading: document.querySelector('[data-testid=reader-document] h1')?.textContent.trim(), items: [...document.querySelectorAll('[data-testid=reader-document] li')].map((item) => item.textContent.trim()) }))
    record(`${where}: her Markdown, opened from its card after the reload, is drawn in the reader from the bytes the server keeps`,
      drawn.title === 'plan.md' && drawn.heading === 'The week' && JSON.stringify(drawn.items) === JSON.stringify(['Monday: the Uffizi at 8:15.', 'Tuesday: the train to Pisa.']), JSON.stringify(drawn))
    await goBack(page, app.press)
    await page.waitForSelector(CONVERSATION)
  } catch (error) {
    record(`${where}: sent and reloaded, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// 2. What the agent presented, and an earlier session's files.
async function presented(server, mode, samples) {
  const where = whereOf(server, mode)
  const t = Date.now()
  const plan = fileObject('a1b2c3d4e5f60718', 'plan.md', 'text/markdown', (await readFile(samples['plan.md'])).length)
  const dawn = fileObject('0718f6e5d4c3b2a1', 'dawn.jpg', 'image/jpeg', (await readFile(samples['dawn.jpg'])).length, [1800, 1200], 'sent')
  const notes = fileObject('1122334455667788', 'itinerary.pdf', 'application/pdf', (await readFile(samples['itinerary.pdf'])).length)
  const tickets = fileObject('2233445566778899', 'tickets.pdf', 'application/pdf', (await readFile(samples['itinerary.pdf'])).length, null, 'sent')
  const app = await open(server, mode, {
    messages: [
      { id: 'm1', sender: 'user', text: 'Write the week up as a note.', time: new Date(t - 3 * 60000).toISOString() },
      { id: null, sender: 'agent', text: '', time: new Date(t - 2 * 60000).toISOString(), files: [plan] },
    ],
    earlier: [
      { session: 's0', sender: 'agent', text: 'Here is the itinerary.', time: new Date(t - 26 * 3600000).toISOString(), files: [notes] },
      { session: 's0', id: 'e1', sender: 'user', text: 'The view this morning, and the tickets.', time: new Date(t - 26 * 3600000 - 60000).toISOString(), files: [dawn, tickets] },
    ],
    files: {
      [plan.id]: samples['plan.md'],
      [dawn.id]: samples['dawn.jpg'],
      [notes.id]: samples['itinerary.pdf'],
      [tickets.id]: samples['itinerary.pdf'],
    },
  })
  const { page, context } = app
  try {
    await page.waitForFunction(() => [...document.querySelectorAll('img')].every((img) => img.complete && img.naturalWidth > 0))
    const reply = await page.evaluate(() => {
      const his = [...document.querySelectorAll('[data-testid=agent-message]')].at(-1)
      return {
        words: his.querySelectorAll('[data-testid=reply-tile]').length,
        empty: his.querySelectorAll('[data-testid=empty-reply]').length,
        cards: [...his.querySelectorAll('[data-testid=file-card]')].map((card) => [card.querySelector('[data-testid=file-name]').textContent, card.querySelector('[data-testid=file-facts]').textContent]),
      }
    })
    const replyLook = await page.evaluate(filesLook, '[data-testid=agent-message]', -1)
    record(`${where}: his reply of a Markdown file and no words, read with the conversation, draws its card, 256 wide on his tile with its hairline, its type and size, and no tile of words and no empty tile`,
      reply.words === 0 && reply.empty === 0 && JSON.stringify(reply.cards) === JSON.stringify([['plan.md', `Markdown · ${plan.bytes} bytes`]]) && replyLook.length === 0,
      JSON.stringify({ reply, replyLook }))
    const earlierLook = [...(await page.evaluate(filesLook, '[data-testid=earlier] [data-testid=user-message]', 0)), ...(await page.evaluate(filesLook, '[data-testid=earlier] [data-testid=agent-message]', 0))]
    record(`${where}: an earlier session's files are drawn among its messages, her picture as a tile, her card in her earlier tile's pale green and his in his pale grey`, earlierLook.length === 0, earlierLook.join(' | '))
    await page.$eval('[data-testid=earlier]', (earlier) => earlier.scrollIntoView({ block: 'end' }))
    await sleep(SETTLED)
    await audited(app, mode, "an earlier session's cards on each side")
    await shoot(app, mode, 'earlier-cards-each-side', { light: true })
    await audited(app, mode, 'his reply of a file and no words, under an earlier session\'s files')
    await page.$eval(CONVERSATION, (view) => (view.scrollTop = view.scrollHeight))
    await sleep(SETTLED)
    await shoot(app, mode, 'reply-file-card-no-words')

    // The Markdown opens in the reader, and no tab; its bytes are served as
    // text under the sandbox, and revalidated by its ETag.
    await page.evaluate(() => [...document.querySelectorAll('[data-testid=agent-message]')].at(-1).querySelector('[data-testid=file-document]').setAttribute('data-chosen', 'plan'))
    await app.press('[data-chosen=plan]')
    await page.waitForSelector('[data-testid=reader-document]', { timeout: 5000 })
    const tabs = context.targets().filter((target) => target.url().includes('/api/files/')).length
    await goBack(page, app.press)
    await page.waitForSelector(CONVERSATION)
    refuse(405, `/api/files/${plan.id}`)
    const served = await page.evaluate(async (id) => {
      const first = await fetch(`/api/files/${id}`, { cache: 'no-store' })
      const again = await fetch(`/api/files/${id}`, { cache: 'no-store', headers: { 'If-None-Match': first.headers.get('ETag') } })
      const head = await fetch(`/api/files/${id}`, { method: 'HEAD' })
      return {
        headers: ['Content-Type', 'Content-Security-Policy', 'X-Content-Type-Options', 'Cross-Origin-Resource-Policy', 'Cache-Control', 'Content-Disposition'].map((name) => first.headers.get(name)),
        tag: first.headers.get('ETag'),
        size: Number(first.headers.get('Content-Length')),
        again: [again.status, again.headers.get('Content-Disposition')],
        head: [head.status, head.headers.get('Allow')],
      }
    }, plan.id)
    const named = "inline; filename*=UTF-8''plan.md"
    record(`${where}: the Markdown's card opens it in the reader and no tab; it is served as text in UTF-8 under the sandbox, named inline, revalidated by its ETag, its size and its time in nanoseconds, with a 304 that names it too, and to GET alone, HEAD refused`,
      tabs === 0 && JSON.stringify(served.headers) === JSON.stringify(['text/plain; charset=utf-8', "default-src 'none'; sandbox; frame-ancestors 'none'", 'nosniff', 'same-origin', 'private, no-cache', named]) &&
        new RegExp(`^"${served.size}-\\d{18,}"$`).test(served.tag ?? '') && served.again.join(' ') === `304 ${named}` && served.head.join(' ') === '405 GET',
      JSON.stringify({ served, tabs }))
    // A file the server has no record of.
    refuse(404, '/api/files/0000000000000000')
    const missing = await page.evaluate(async () => {
      const none = await fetch('/api/files/0000000000000000')
      return [none.status, (await none.json()).error]
    })
    record(`${where}: a file the server holds no record of is 404 not_found`, missing.join(' ') === '404 not_found', JSON.stringify(missing))
  } catch (error) {
    record(`${where}: what the agent presented, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// 2b. A PDF of a long name whose bytes are gone, from his reply, on a
// phone, where its tap reads its bytes to share it: the sentence that it
// could not be opened wraps under it, inside the message's room.
async function goneUnderMessage(server, mode) {
  const where = whereOf(server, mode)
  const t = Date.now()
  const name = `${LONG_NAME.replace(/\.zip$/, '')}.pdf`
  const gone = fileObject('4455667788990011', name, 'application/pdf', 613)
  const app = await open(server, mode, {
    messages: [
      { id: 'm1', sender: 'user', text: 'The old itinerary, please.', time: new Date(t - 3 * 60000).toISOString() },
      { id: null, sender: 'agent', text: 'Here it is.', time: new Date(t - 2 * 60000).toISOString(), files: [gone] },
    ],
    files: { [gone.id]: null },
  })
  const { page } = app
  try {
    refuse(410, `/api/files/${gone.id}`)
    await app.press('[data-testid=agent-message] [data-testid=file-document]')
    await page.waitForSelector('[data-testid=file-unopened]')
    const said = await page.$eval('[data-testid=file-unopened]', (sentence) => sentence.textContent.trim())
    const wraps = await page.evaluate(wrapsInside, '[data-testid=file-unopened]', '[data-testid=agent-message] [data-testid=message-text]')
    record(`${where}: a PDF of a long name whose bytes are gone says under it that it could not be opened, its sentence wrapping inside his message`,
      said === WORDS.notOpened(name) && wraps.inside && wraps.lines > 1, JSON.stringify({ said: said.slice(0, 40), ...wraps }))
    await audited(app, mode, 'a sentence of a long name under a message')
  } catch (error) {
    record(`${where}: a long name under a message, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// 3. Every refusal, the App's and the server's.
async function refusals(server, mode, samples) {
  const where = whereOf(server, mode)
  // The App's own: a file over 20 MiB and a picture it cannot decode, then
  // an eleventh file; none of them reaches the server.
  const own = await open(server, mode)
  try {
    const { page, heard } = own
    await choose(own, [samples['scan.tiff'], samples['broken.png']])
    await page.waitForFunction(() => document.querySelectorAll('[data-testid=tray-sentences] li').length === 2 && !document.querySelector('[data-testid=tray-item]'))
    const first = await trayHolds(page)
    const none = await own.served.uploads(heard.posted())
    record(`${where}: a file over 20 MiB and a picture the browser cannot decode are refused before any upload, each with its sentence, and the server received none`,
      JSON.stringify(first.said) === JSON.stringify([WORDS.tooLarge('scan.tiff'), WORDS.undecodable('broken.png')]) && first.items.length === 0 && none === 0, JSON.stringify({ first, received: none }))
    await audited(own, mode, 'two files refused by the App')
    await choose(own, samples.notes)
    await page.waitForFunction(() => document.querySelectorAll('[data-testid=tray-item]').length > 0)
    await traySettled(page)
    const eleven = await trayHolds(page)
    const ten = await heard.uploads()
    const received = await own.served.uploads(heard.posted())
    record(`${where}: of eleven files chosen, ten are taken and uploaded, the server receiving ten, and the eleventh is refused with its sentence, its upload never made`,
      JSON.stringify(eleven.said) === JSON.stringify([WORDS.tooMany]) && eleven.items.length === 10 && received === 10 && ten.length === 10 && !ten.some((upload) => upload.name === 'note-11.txt'), JSON.stringify({ said: eleven.said, received, heard: ten.map((upload) => upload.name) }))
    const look = await trayLooks(page)
    record(`${where}: a full tray keeps the tray's look, its row scrolling sideways within the box's card`, look.length === 0 && (await page.$eval('[data-testid=file-tray] ul', (row) => row.scrollWidth > row.clientWidth && getComputedStyle(row).overflowX === 'auto')), look.join(' | '))
    await audited(own, mode, 'a full tray, and the eleventh refused')
  } catch (error) {
    record(`${where}: the App's own refusals, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await own.close()
  }

  // The server's, each from bytes that earn it, and an upload that never
  // reaches it.
  const theirs = await open(server, mode)
  try {
    const { page, heard } = theirs
    await page.setRequestInterception(true)
    const lost = (request) => (request.url().endsWith('/api/files') && request.headers()['x-file-name'] === 'note-4.txt' ? request.abort() : request.continue())
    page.on('request', lost)
    for (const [status] of [[415], [413], [422], [422], [400]]) refuse(status, '/api/files')
    refuse('net::ERR_FAILED', '/api/files')
    // The six pasted into the box at once, as files of the page's own, so
    // that no later choice clears a sentence an earlier one left: bytes of
    // no type the server takes; three notes whose bytes are a picture the
    // server refuses, as text sends them, whole: one past a picture's 8 MiB,
    // one cut short and one too wide; a note whose upload is lost; and a
    // name the server refuses, one holding a control character.
    await page.$eval('#composer-text', (box, refused) => {
      const bytes = (base64) => Uint8Array.from(atob(base64), (char) => char.charCodeAt(0))
      const large = new Uint8Array(8 * 1024 * 1024 + 1)
      large.set(bytes(refused.wide).subarray(0, 8))
      const given = new DataTransfer()
      given.items.add(new File([new Uint8Array([0x50, 0x4b, 0x03, 0x04, 0x00, 0xff, 0xfe, 0x00, 0x81])], 'archive.zip', { type: 'application/zip' }))
      given.items.add(new File([large], 'note-1.txt', { type: 'text/plain' }))
      given.items.add(new File([bytes(refused.cut)], 'note-2.txt', { type: 'text/plain' }))
      given.items.add(new File([bytes(refused.wide)], 'note-3.txt', { type: 'text/plain' }))
      given.items.add(new File(['Note 4.\n'], 'note-4.txt', { type: 'text/plain' }))
      given.items.add(new File(['A bell.'], 'bell\u0007.txt', { type: 'text/plain' }))
      box.dispatchEvent(new ClipboardEvent('paste', { clipboardData: given, bubbles: true, cancelable: true }))
    }, samples.refused)
    await page.waitForFunction(() => document.querySelectorAll('[data-testid=tray-sentences] li').length === 6, { timeout: 15000 })
    await trayIs(page, 'failed')
    const refused = await trayHolds(page)
    const meant = [
      WORDS.unsupported_type('archive.zip'),
      WORDS.too_large('note-1.txt'),
      WORDS.unreadable('note-2.txt'),
      WORDS.too_many_pixels('note-3.txt'),
      WORDS.unreachable('note-4.txt'),
      WORDS.bad_name('bell\u0007.txt'),
    ]
    record(`${where}: each of the server's refusals of a file's bytes, bad_name, unsupported_type, too_large, unreadable and too_many_pixels, takes its file from the tray and leaves its sentence under it; an upload that never reached the server stays, marked, a button that retries it, its sentence there too`,
      JSON.stringify([...refused.said].sort()) === JSON.stringify([...meant].sort()) && JSON.stringify(refused.items.map((item) => [item.face, item.mark, item.named])) === JSON.stringify([['button', true, WORDS.retry('note-4.txt')]]),
      JSON.stringify(refused))
    const look = await trayLooks(page)
    record(`${where}: a failed item keeps the tray's look, its mark in red, and the sentences are on the red band`, look.length === 0, look.join(' | '))
    await audited(theirs, mode, 'every refusal of the server\'s')
    page.off('request', lost)
    await page.setRequestInterception(false)
    await theirs.press('[data-testid=tray-item] [data-testid=tray-face]')
    await trayIs(page, 'arrived')
    await send(theirs, '')
    const body = heard.sent().at(-1)
    const uploads = await heard.uploads()
    record(`${where}: the upload that never reached the server, retried by a tap, arrives, and is sent alone, nothing refused holding it back`,
      body.files.length === 1 && body.files[0] === uploads.find((upload) => upload.name === 'note-4.txt')?.answered, JSON.stringify({ body, uploads }))

    // Names that hold what a name can hold, refused for their bytes: a
    // sentence with one of over 240 characters wraps inside the box's
    // card, and one with U+202E in its name ends where its words do, the
    // name isolated, as every name the tray speaks is.
    refuse(415, '/api/files')
    refuse(415, '/api/files')
    await choose(theirs, [samples.long, samples.turned])
    await page.waitForFunction(() => document.querySelectorAll('[data-testid=tray-sentences] li').length === 2 && !document.querySelector('[data-testid=tray-item]'), { timeout: 15000 })
    const lines = await page.evaluate((long, turned) => {
      const items = [...document.querySelectorAll('[data-testid=tray-sentences] li')]
      items.find((line) => line.textContent.includes(long))?.setAttribute('data-chosen', 'long')
      items.find((line) => line.textContent.includes(turned))?.setAttribute('data-chosen', 'turned')
      return items.map((line) => line.textContent.trim())
    }, LONG_NAME, TURNED_NAME)
    const wraps = await page.evaluate(wrapsInside, '[data-chosen=long]', '[data-testid=composer-card]')
    const ends = await page.evaluate(endsAtItsEnd, '[data-chosen=turned]')
    record(`${where}: a sentence with a name of over 240 characters wraps inside the box's card, and one with a name holding U+202E keeps its full stop at its end, each name isolated`,
      JSON.stringify([...lines].sort()) === JSON.stringify([WORDS.unsupported_type(LONG_NAME), WORDS.unsupported_type(TURNED_NAME)].sort()) && wraps.inside && wraps.lines > 1 && Math.abs(ends.stop - ends.line) <= 1,
      JSON.stringify({ wraps, ends }))
    await audited(theirs, mode, 'sentences of a long name and a turned one under the tray')
    await shoot(theirs, mode, 'tray-sentence-long-name', { light: true })
  } catch (error) {
    record(`${where}: the server's refusals, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await theirs.close()
  }
}

// 4. A message whose file the server no longer has, a day having passed.
async function expired(server, mode, samples) {
  const where = whereOf(server, mode)
  const app = await open(server, mode)
  const { page, heard } = app
  try {
    await choose(app, [samples['itinerary.pdf']])
    await trayIs(page, 'arrived')
    const forgotten = (await heard.uploads()).at(-1).answered
    await app.served.later()
    refuse(400, '/api/messages')
    await page.$eval('#composer-text', (box) => box.focus())
    await page.keyboard.type('The itinerary.')
    await pressSend(page, app.press)
    await page.waitForFunction(() => document.querySelector('#composer-text').value === 'The itinerary.' || document.querySelector('[data-testid=message-failure]'), { timeout: 15000 })
    await traySettled(page)
    const back = await page.evaluate(() => ({
      words: document.querySelector('#composer-text').value,
      said: document.querySelector('[data-testid=tray-sentences]')?.textContent.trim(),
      bubbles: [...document.querySelectorAll('[data-testid=user-message]')].length,
    }))
    const again = (await heard.uploads()).at(-1).answered
    record(`${where}: a message naming a file the server no longer has, a day having passed, is refused before its stream, and goes back to the box, its words in it, its file uploaded again under a new ID, and the sentence that says so`,
      back.words === 'The itinerary.' && back.said === WORDS.expired && back.bubbles === 1 && again !== forgotten && again?.length === 16, JSON.stringify({ back, forgotten, again }))
    await audited(app, mode, 'a message given back to the box')
    await send(app, '')
    const bodies = heard.sent()
    const kept = (await app.served.read()).messages
    record(`${where}: sent from the box again, it names its new file and is recorded`,
      JSON.stringify(bodies.map((body) => body.files)) === JSON.stringify([[forgotten], [again]]) && bodies[1].text === 'The itinerary.' && kept.some((message) => message.files[0]?.id === again), JSON.stringify(bodies))
  } catch (error) {
    record(`${where}: a file expired, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// Whether a request of the page's sends a message.
const sendsMessage = (request) => request.method() === 'POST' && new URL(request.url()).pathname === '/api/messages'

// 4b. A message sent again, and sent as new.
async function resends(server, mode, samples) {
  const where = whereOf(server, mode)
  const app = await open(server, mode)
  const { page, heard } = app
  try {
    // Sent again after its reply failed, Claude Code unreachable: the same
    // ID and the same files, which the server takes again.
    await app.served.unreachable()
    await choose(app, [samples['hill.png'], samples['plan.md']])
    await trayIs(page, 'arrived', 'arrived')
    await page.$eval('#composer-text', (box) => box.focus())
    await page.keyboard.type('The hill and the plan.')
    await pressSend(page, app.press)
    await page.waitForFunction((label) => [...document.querySelectorAll('[data-testid=message-failure] button')].some((button) => button.textContent.trim() === label), {}, WORDS.sendAgain)
    // Its request reaches the server a while after it is made, so that the
    // App says that it is being sent for longer than sentAgain() takes to
    // look, however fast the machine.
    const late = async (request) => {
      if (sendsMessage(request)) await sleep(SETTLED)
      await request.continue().catch(() => {})
    }
    await page.setRequestInterception(true)
    page.on('request', late)
    await sentAgain(app, '[data-testid=message-failure] button')
    page.off('request', late)
    await page.setRequestInterception(false)
    const resent = heard.sent().slice(-2)
    // Newest first: his answer, and hers right before it.
    const { messages } = await app.served.read()
    const kept = messages.filter((message) => message.id === resent[0].id)
    const answered = messages[0].sender === 'agent' && messages[1].id === resent[0].id
    record(`${where}: "${WORDS.sendAgain}" sends the message again with the same ID, words and files, in their order, and the server keeps it once, with its files, and answers it`,
      resent[0].id === resent[1].id && JSON.stringify(resent[0]) === JSON.stringify(resent[1]) && resent[0].files.length === 2 &&
        kept.length === 1 && JSON.stringify(kept[0].files.map((file) => file.id)) === JSON.stringify(resent[0].files) && answered && !(await page.$('[data-testid=message-failure]')),
      JSON.stringify({ resent, kept, answered }))

    // Sent as new, its ID taken first by another device, with other words:
    // a new ID, and its files uploaded again.
    await choose(app, [samples['sea.jpg']])
    await trayIs(page, 'arrived')
    // The App's request is let go whatever the other device's meets, and
    // what it meets, where it fails, fails the walk at once.
    let taken = null
    let failed
    const failing = new Promise((_, reject) => (failed = reject))
    failing.catch(() => {})
    const another = async (request) => {
      try {
        if (taken === null && sendsMessage(request)) {
          taken = JSON.parse(request.postData()).id
          await (await fetch(`${app.served.url}/api/messages`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: taken, text: 'Sent from another device.' }) })).text()
        }
      } catch (error) {
        failed(error)
      } finally {
        await request.continue().catch(() => {})
      }
    }
    await page.setRequestInterception(true)
    page.on('request', another)
    await pressSend(page, app.press)
    await Promise.race([failing, page.waitForFunction((label) => [...document.querySelectorAll('[data-testid=message-failure] button')].some((button) => button.textContent.trim() === label), { timeout: 15000 }, WORDS.sendAsNew)])
    // The conversation read again, as the App reads it on coming back
    // online, and as the real server's notices have it read: the other
    // device's message of that ID is drawn from the server, and hers stands
    // beside it, failed, with her picture, to be sent as new.
    await page.evaluate(() => window.dispatchEvent(new Event('online')))
    await page.waitForFunction(() => [...document.querySelectorAll('[data-testid=user-message]')].some((message) => message.textContent.includes('Sent from another device.')), { timeout: 15000 })
    await sleep(SETTLED)
    const beside = await page.evaluate((label) => {
      const users = [...document.querySelectorAll('[data-testid=user-message]')]
      const failed = users.filter((message) => [...message.querySelectorAll('[data-testid=message-failure] button')].some((button) => button.textContent.trim() === label))
      return { other: users.some((message) => message.textContent.includes('Sent from another device.')), failed: failed.length, picture: failed.length === 1 && failed[0].querySelector('[data-testid=file-picture]') !== null }
    }, WORDS.sendAsNew)
    record(`${where}: read again, the conversation draws the message another device sent under her message's ID, and hers stands beside it, failed, its picture with it, to be sent as new`,
      beside.other && beside.failed === 1 && beside.picture, JSON.stringify(beside))
    await sentAgain(app, '[data-testid=message-failure] button')
    page.off('request', another)
    await page.setRequestInterception(false)
    const asNew = heard.sent().slice(-2)
    const named = new Map()
    for (const body of heard.sent()) for (const file of body.files ?? []) named.set(file, new Set([...(named.get(file) ?? []), body.id]))
    const uploads = await heard.uploads()
    record(`${where}: a message whose ID another device took first is refused as taken, and "${WORDS.sendAsNew}" uploads its files again and sends a new ID naming them, so that no file is named by two messages`,
      asNew[0].id === taken && asNew[0].id !== asNew[1].id && asNew[0].files[0] !== asNew[1].files[0] && [...named.values()].every((ids) => ids.size === 1) && uploads.filter((upload) => upload.name === 'sea.jpg').length === 2,
      JSON.stringify({ asNew, uploads: uploads.map((upload) => upload.name) }))
  } catch (error) {
    record(`${where}: the resends, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// 5. Files dropped on the conversation, and pasted into the box.
async function dropAndPaste(server, mode) {
  const where = whereOf(server, mode)
  const app = await open(server, mode)
  const { page } = app
  try {
    const dropped = await page.$eval(CONVERSATION, async (view) => {
      const canvas = document.createElement('canvas')
      canvas.width = 640
      canvas.height = 400
      const g = canvas.getContext('2d')
      g.fillStyle = '#a6cdb8'
      g.fillRect(0, 0, 640, 400)
      const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/png'))
      const given = new DataTransfer()
      given.items.add(new File([blob], 'drawn.png', { type: 'image/png' }))
      const over = new DragEvent('dragover', { dataTransfer: given, bubbles: true, cancelable: true })
      view.dispatchEvent(over)
      const drop = new DragEvent('drop', { dataTransfer: given, bubbles: true, cancelable: true })
      view.dispatchEvent(drop)
      return { over: over.defaultPrevented, drop: drop.defaultPrevented }
    })
    const pasted = await page.$eval('#composer-text', (box) => {
      const given = new DataTransfer()
      given.items.add(new File(['# Packing\n\n- A coat.\n'], 'packing.md', { type: 'text/markdown' }))
      const paste = new ClipboardEvent('paste', { clipboardData: given, bubbles: true, cancelable: true })
      box.dispatchEvent(paste)
      return { taken: paste.defaultPrevented, words: box.value }
    })
    await trayIs(page, 'arrived', 'arrived')
    const names = (await trayHolds(page)).items.map((item) => item.remove)
    record(`${where}: a picture dropped on the conversation and a file pasted into the box go to the tray and arrive, the browser opening neither and the box writing nothing`,
      dropped.over && dropped.drop && pasted.taken && pasted.words === '' && JSON.stringify(names) === JSON.stringify([WORDS.remove('drawn.jpg'), WORDS.remove('packing.md')]),
      JSON.stringify({ dropped, pasted, names }))
    await audited(app, mode, 'files dropped and pasted')

    // A drop on the top, on Settings and on the log is refused, its drag
    // and its drop both, and nothing goes to the tray.
    const stray = (selector) =>
      page.$eval(selector, (target) => {
        const given = new DataTransfer()
        given.items.add(new File(['A stray note.'], 'stray.txt', { type: 'text/plain' }))
        const over = new DragEvent('dragover', { dataTransfer: given, bubbles: true, cancelable: true })
        target.dispatchEvent(over)
        const drop = new DragEvent('drop', { dataTransfer: given, bubbles: true, cancelable: true })
        target.dispatchEvent(drop)
        return { over: over.defaultPrevented, drop: drop.defaultPrevented, address: location.pathname }
      })
    const refused = { top: await stray('[data-testid=top]') }
    await app.press('#open-settings')
    await page.waitForSelector('[data-testid=settings-page]')
    refused.settings = await stray('[data-testid=settings-page]')
    await openSections(page, 'log')
    await app.press('#open-log')
    await page.waitForSelector('[data-testid=log-screen]')
    refused.log = await stray('[data-testid=log-screen]')
    const items = await page.evaluate(() => document.querySelectorAll('[data-testid=tray-item]').length)
    record(`${where}: a file dropped on the top, on Settings and on the log is refused, its drag and its drop, the App staying where it is and its tray as it was`,
      Object.values(refused).every((each) => each.over && each.drop && each.address === '/') && items === 2, JSON.stringify({ refused, items }))
  } catch (error) {
    record(`${where}: drop and paste, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// 7. The routes' rules, as the baseline settles them after slice B, held
// of each server, the stub as the real server is held to them: a file's
// name, in X-File-Name, refused as bad_name where it is missing, empty,
// not percent-encoded UTF-8, over 255 code points, or holds a C0 or C1
// control character, DEL, / or \, and taken with U+202E in it; a missing
// length 411, and one that is no number 400; HEAD refused on a file; every
// file named inline by RFC 5987; and a message refused as malformed, then
// busy, before its words or its files are judged.
async function routeRules(server) {
  const served = await server.begin()
  const { url } = served
  try {
    const upload = (header, body = 'A note.') => fetch(`${url}/api/files`, { method: 'POST', headers: header === null ? {} : { 'X-File-Name': header }, body }).then(async (response) => [response.status, (await response.json()).error ?? 'taken'])
    const names = {
      missing: await upload(null),
      empty: await upload(''),
      unencoded: await upload('%E0%A4%A.txt'),
      notUtf8: await upload('%FF.txt'),
      long255: await upload(encodeURIComponent(`${'é'.repeat(251)}.txt`)),
      long256: await upload(encodeURIComponent(`${'é'.repeat(252)}.txt`)),
      c0: await upload('%01note.txt'),
      del: await upload('%7Fnote.txt'),
      c1: await upload('%C2%85note.txt'),
      slash: await upload('a%2Fb.txt'),
      backslash: await upload('a%5Cb.txt'),
      turned: await upload(encodeURIComponent(TURNED_NAME.replace(/\.exe$/, '.txt'))),
    }
    const meant = { missing: 'bad_name', empty: 'bad_name', unencoded: 'bad_name', notUtf8: 'bad_name', long255: 'taken', long256: 'bad_name', c0: 'bad_name', del: 'bad_name', c1: 'bad_name', slash: 'bad_name', backslash: 'bad_name', turned: 'taken' }
    record(`${server.name}: the name rules: a name missing, empty, not percent-encoded UTF-8, over 255 code points, or holding a C0 or C1 control character, DEL, / or \\ is 400 bad_name; one of 255 code points, and one holding U+202E, is taken`,
      Object.entries(meant).every(([name, kind]) => names[name][1] === kind && names[name][0] === (kind === 'taken' ? 201 : 400)), JSON.stringify(names))

    // The length: none, its head alone saying its body is chunked, so that
    // no byte is left unread, and one that is no number.
    const raw = async (head) => {
      const answer = await exchanged(Number(new URL(url).port), head)
      return [answer.status, JSON.parse(answer.body.toString('utf8')).error]
    }
    const host = `Host: 127.0.0.1:${new URL(url).port}`
    const lengths = {
      missing: await raw(`POST /api/files HTTP/1.1\r\n${host}\r\nX-File-Name: a.txt\r\nTransfer-Encoding: chunked\r\nConnection: close\r\n\r\n`),
      notANumber: await raw(`POST /api/files HTTP/1.1\r\n${host}\r\nX-File-Name: a.txt\r\nContent-Length: abc\r\nConnection: close\r\n\r\n`),
    }
    record(`${server.name}: the length rules: an upload with no length is 411 length_required, and one whose length is no number 400 bad_request`,
      lengths.missing.join(' ') === '411 length_required' && lengths.notANumber.join(' ') === '400 bad_request', JSON.stringify(lengths))

    // A file's answer names it inline by RFC 5987, and HEAD is refused.
    const odd = "it's (a) *note* é.txt"
    const made = await (await fetch(`${url}/api/files`, { method: 'POST', headers: { 'X-File-Name': encodeURIComponent(odd) }, body: 'A note.' })).json()
    const got = await fetch(`${url}/api/files/${made.id}`)
    const head = await fetch(`${url}/api/files/${made.id}`, { method: 'HEAD' })
    record(`${server.name}: every file is named inline by RFC 5987, ' ( ) * escaped as well, and HEAD on a file is refused, 405 with GET allowed`,
      got.headers.get('Content-Disposition') === "inline; filename*=UTF-8''it%27s%20%28a%29%20%2Anote%2A%20%C3%A9.txt" && head.status === 405 && head.headers.get('Allow') === 'GET',
      JSON.stringify({ disposition: got.headers.get('Content-Disposition'), head: [head.status, head.headers.get('Allow')] }))

    // The order of a message's refusals: malformed and busy first; white
    // space alone and a file not nameable only once a turn would record
    // it.
    const message = (body) => fetch(`${url}/api/messages`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
    const kind = async (response) => [response.status, (await response.json()).error]
    // The turn held, its stream's first byte not yet written.
    const release = await served.held()
    const order = {
      malformedWhileBusy: await kind(await message({ id: 'x1', text: 'Hi', files: [] })),
      unknownWhileBusy: await kind(await message({ id: 'x2', text: 'Hi', files: ['0000000000000000'] })),
      spaceWhileBusy: await kind(await message({ id: 'x3', text: ' ' })),
    }
    await release()
    order.space = await kind(await message({ id: 'x5', text: ' ' }))
    order.unknown = await kind(await message({ id: 'x6', text: 'Hi', files: ['0000000000000000'] }))
    record(`${server.name}: the order of a message's refusals: malformed first, then busy, and only then white space alone with no files and a file it cannot name, each 400 before the stream`,
      JSON.stringify(order) === JSON.stringify({
        malformedWhileBusy: [400, 'bad_request'],
        unknownWhileBusy: [409, 'busy'],
        spaceWhileBusy: [409, 'busy'],
        space: [400, 'message_refused'],
        unknown: [400, 'unknown_file'],
      }),
      JSON.stringify(order))
  } catch (error) {
    record(`${server.name}: the routes' rules, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await served.end()
  }
}

// 7b. A message refused as wrapping up before its files are judged.
async function wrappingUp(server) {
  const served = await server.begin()
  try {
    const release = await served.wrapping()
    let refused
    try {
      const response = await fetch(`${served.url}/api/messages`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: 'x4', text: 'Hi', files: ['0000000000000000'] }) })
      refused = [response.status, (await response.json()).error]
    } finally {
      await release()
    }
    const after = await fetch(`${served.url}/api/messages`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: 'x5', text: 'Hi', files: ['0000000000000000'] }) })
    const then = [after.status, (await after.json()).error]
    record(`${server.name}: a message naming a file it cannot name, sent while a wrap-up holds the turn, is refused as wrapping up, and once the wrap-up has let go, as naming a file it cannot`,
      refused.join(' ') === '409 wrapping_up' && then.join(' ') === '400 unknown_file', JSON.stringify({ refused, then }))
  } catch (error) {
    record(`${server.name}: a message refused as wrapping up, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await served.end()
  }
}

// 6. The rules of under-the-top.mjs over a conversation of files.
async function underTheTop(server, mode, samples) {
  const where = whereOf(server, mode)
  const t = Date.now()
  const files = {}
  const picture = (id, name, sides) => {
    files[id] = samples[name]
    return fileObject(id, name, name.endsWith('.png') ? 'image/png' : 'image/jpeg', 100000, sides, 'sent')
  }
  const card = (id) => {
    files[id] = samples['itinerary.pdf']
    return fileObject(id, 'itinerary.pdf', 'application/pdf', 613)
  }
  const sides = { 'hill.png': [1600, 1000], 'sea.jpg': [1000, 1500], 'fields.png': [1200, 1200], 'dawn.jpg': [1800, 1200] }
  const names = Object.keys(sides)
  const messages = []
  for (let index = 0; index < 8; index += 1) {
    const four = index % 2 === 1
    const chosen = four ? names.map((name, at) => picture(`${index}${at}`.padStart(16, '0'), name, sides[name])) : [picture(`${index}9`.padStart(16, 'f'), names[index % 4], sides[names[index % 4]])]
    messages.push({ id: `m${index}`, sender: 'user', text: index % 3 ? '' : `Picture ${index}, with a line or two of words about it.`, time: new Date(t - (40 - index * 2) * 60000).toISOString(), files: chosen })
    messages.push({ id: null, sender: 'agent', text: `Reply ${index}: noted, and the plan is in the file.`, time: new Date(t - (39 - index * 2) * 60000).toISOString(), files: [card(`${index}`.padStart(16, 'c'))] })
  }
  const app = await open(server, mode, { messages, files })
  const { page } = app
  try {
    await page.waitForFunction(() => [...document.querySelectorAll('img')].every((img) => img.complete && img.naturalWidth > 0), { timeout: 15000 })
    const start = await page.$eval(CONVERSATION, (scroller) => {
      scroller.scrollTop = 0
      const top = document.querySelector('[data-testid=top]').getBoundingClientRect()
      let first = Infinity
      for (const element of scroller.querySelectorAll('*')) {
        if (window.e2e.unseen(element)) continue
        const box = element.getBoundingClientRect()
        if (box.width && box.height) first = Math.min(first, box.top - top.bottom)
      }
      return { reach: Math.round((scroller.getBoundingClientRect().top - top.top) * 10) / 10, gap: Math.round(first * 10) / 10 }
    })
    record(`${where}: at the start of a conversation of files, its first content stands wholly below the top, and its scroller reaches up beneath the top`, start.gap >= 0 && start.reach <= 0.5, JSON.stringify(start))
    const crossing = await page.$eval(CONVERSATION, (scroller) => {
      const header = document.querySelector('[data-testid=top]')
      const tiles = [...scroller.querySelectorAll('[data-testid=file-picture]')]
      const tile = tiles[Math.floor(tiles.length / 2)]
      const edge = header.getBoundingClientRect()
      let box = tile.getBoundingClientRect()
      scroller.scrollTop += box.top - (edge.bottom - Math.min(box.height, edge.height) / 2)
      box = tile.getBoundingClientRect()
      const stack = document.elementsFromPoint(box.left + Math.min(box.width / 2, 24), (Math.max(box.top, edge.top) + edge.bottom) / 2)
      const topAt = stack.findIndex((each) => header.contains(each))
      const tileAt = stack.findIndex((each) => tile.contains(each))
      return { crosses: box.top < edge.bottom - 1 && box.bottom > edge.bottom + 1, stacked: topAt >= 0 && tileAt > topAt }
    })
    record(`${where}: scrolled, a picture's tile crosses the top's lower edge and is stacked beneath the top there`, crossing.crosses && crossing.stacked, JSON.stringify(crossing))
    await page.$eval(CONVERSATION, (scroller) => (scroller.scrollTop = scroller.scrollHeight))
    await sleep(SETTLED)
    await audited(app, mode, 'a conversation of files')

    // Tab backwards from the box to the conversation's start.
    await page.$eval('#composer-text', (box) => box.focus())
    await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
    const before = await page.evaluate(() => window.__scrolled)
    const stops = []
    for (let press = 0; press < 400; press += 1) {
      await page.keyboard.down('Shift')
      await page.keyboard.press('Tab')
      await page.keyboard.up('Shift')
      await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
      const stop = await page.evaluate((selector) => {
        const focused = document.activeElement
        const scroller = document.querySelector(selector)
        if (!focused || !scroller.contains(focused)) return null
        const box = focused.getBoundingClientRect()
        return { name: focused.dataset.testid ?? focused.localName, below: Math.round((box.top - window.e2e.topEdge()) * 10) / 10, foot: Math.round((window.e2e.footEdge() - box.bottom) * 10) / 10 }
      }, CONVERSATION)
      if (!stop) {
        if (stops.length) break
        continue
      }
      stops.push(stop)
    }
    const moved = (await page.evaluate(() => window.__scrolled)) - before
    const hidden = stops.filter((stop) => stop.below < -0.5 || stop.foot < -0.5)
    const kinds = new Set(stops.map((stop) => stop.name))
    record(`${where}: Tab backwards from the box to the start of a conversation of files leaves every stop, each picture's and each card's among them, wholly below the top, placed by the browser with no view moved by the App`,
      stops.length > 40 && hidden.length === 0 && kinds.has('file-picture') && kinds.has('file-document') && moved === 0,
      JSON.stringify({ stops: stops.length, hidden: hidden.slice(0, 4), kinds: [...kinds], moved }))
  } catch (error) {
    record(`${where}: under the top, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// 8. The stub answers what the App asks about files as the real server
// does. Each server is begun with one conversation, an agent's reply of a
// presented Markdown file, one whose bytes are gone, and one recorded under
// an ID in capitals, which no file of the server's has; and each is asked
// the same, each on a socket of its own, by exchanged(): uploads, of a
// picture, a Markdown file, a PDF and a file of an odd name, and of every
// refusal; the reads of each, a presented file's 304 by its tag, weak or
// "*", a file gone, one unknown and IDs of other forms, one in capitals,
// one percent-encoded and one not UTF-8; the methods a route does not
// take; messages refused before their stream, then sent with files, then
// one whose reply presents a Markdown file and a picture, and the read of
// each, and the conversation read; and a day passing, then the read of a file no message
// named and a message naming it. Alike is the same status, every header
// with the same value, the connection ended alike, and the same body: the
// same bytes, or the same JSON, a file's ID the server made held to its
// form, or a reply's stream the same events, each file presented among
// them in its place and with its file object; and of the conversation, the
// same files on each message; but for the differences STANDING lets
// stand, each named. A JSON body's Content-Length is held to that body's
// own length, on each side.
async function alike(samples) {
  const plan = await readFile(samples['plan.md'])
  const conversation = {
    messages: [
      { id: 'm1', sender: 'user', text: 'Write it up.', time: new Date(Date.now() - 120000).toISOString() },
      { id: null, sender: 'agent', text: '', time: new Date(Date.now() - 60000).toISOString(), files: [fileObject('abcdefabcdef0001', 'plan.md', 'text/markdown', plan.length), fileObject('abcdefabcdef0002', 'gone.md', 'text/markdown', 20), fileObject('ABCDEFABCDEF0003', 'capitals.md', 'text/markdown', plan.length)] },
    ],
    files: { abcdefabcdef0001: samples['plan.md'], abcdefabcdef0002: null, ABCDEFABCDEF0003: samples['plan.md'] },
  }
  const picture = await readFile(samples['hill.png'])
  const bytes = (base64) => Buffer.from(base64, 'base64')
  const answers = {}
  for (const server of SERVERS) {
    const asked = (answers[server.name] = new Map())
    try {
      const served = await server.begin(conversation)
      try {
        await askedOf(served, asked, { picture, plan, bytes, samples })
      } finally {
        await served.end()
      }
    } catch (error) {
      record(`${server.name}: the exchanges of the comparison`, false, String(error.stack ?? error).split('\n').slice(0, 3).join(' '))
      return
    }
  }
  const [stub, real] = SERVERS.map((server) => answers[server.name])
  for (const [label, theirs] of real) {
    const ours = stub.get(label)
    let differences
    try {
      differences = 'value' in theirs ? (JSON.stringify(ours.value) === JSON.stringify(theirs.value) ? [] : [`${JSON.stringify(ours.value)} against ${JSON.stringify(theirs.value)}`]) : unlike(ours, theirs)
    } catch (error) {
      differences = [`${error.name}: ${error.message}`]
    }
    record(`the stub answers ${label} as the real server does`, differences.length === 0, differences.join(' | '))
  }
}

// What alike() asks of one server begun, each answer kept in `asked` by
// its label, and what is no answer kept as { value }.
async function askedOf(served, asked, { picture, plan, bytes, samples }) {
  const port = Number(new URL(served.url).port)
  const ask = async (label, method, route, headers = {}, body = null) => {
    const lines = [`${method} ${route} HTTP/1.1`, `Host: 127.0.0.1:${port}`, ...Object.entries(headers).map(([name, value]) => `${name}: ${value}`)]
    if (body !== null && !('Content-Length' in headers)) lines.push(`Content-Length: ${body.length}`)
    const answer = { ...(await exchanged(port, `${lines.join('\r\n')}\r\n\r\n`, body)), method, route }
    asked.set(label, answer)
    return answer
  }
  const upload = (label, name, data, headers = {}) => ask(label, 'POST', '/api/files', { 'X-File-Name': name, Origin: served.url, ...headers }, data)
  const id = async (label, ...given) => JSON.parse((await upload(label, ...given)).body).id
  const ids = {
    picture: await id('an upload of a picture', 'hill.png', picture),
    markdown: await id('an upload of a Markdown file', 'plan.md', plan),
    pdf: await id('an upload of a PDF', 'itinerary.pdf', await readFile(samples['itinerary.pdf'])),
    odd: await id('an upload of an odd name', encodeURIComponent("it's (a) *note* é.txt"), Buffer.from('A note.\n')),
  }
  await upload('an upload of nothing', 'empty.txt', Buffer.alloc(0))
  await ask('an upload with no name', 'POST', '/api/files', { Origin: served.url }, Buffer.from('A note.\n'))
  await upload('an upload of a name not percent-encoded', '%E0%A4%A.txt', Buffer.from('A note.\n'))
  await upload('an upload of no type the server takes', 'archive.zip', Buffer.from([0x50, 0x4b, 0x03, 0x04, 0x00, 0xff, 0xfe, 0x00, 0x81]))
  await upload('an upload of a picture cut short', 'cut.png', bytes(samples.refused.cut))
  await upload('an upload of a picture too wide', 'wide.png', bytes(samples.refused.wide))
  await ask('an upload past 20 MiB by its length', 'POST', '/api/files', { 'X-File-Name': 'big.txt', 'Content-Length': String(20 * 1024 * 1024 + 1), Origin: served.url })
  // Its head alone, saying its body is chunked, so that no byte is left
  // unread.
  await ask('an upload with no length', 'POST', '/api/files', { 'X-File-Name': 'a.txt', 'Transfer-Encoding': 'chunked', Origin: served.url })
  await ask('an upload whose length is no number', 'POST', '/api/files', { 'X-File-Name': 'a.txt', 'Content-Length': 'abc', Origin: served.url })
  const read = (label, id, headers) => ask(label, 'GET', `/api/files/${id}`, headers)
  for (const [kind, each] of Object.entries(ids)) await read(`a read of the ${kind} sent`, each)
  await read('a read of a sent file, with If-None-Match *', ids.picture, { 'If-None-Match': '*' })
  const tag = (await read('a read of a presented file', 'abcdefabcdef0001')).headers.etag
  await read('a read of a presented file by its tag', 'abcdefabcdef0001', { 'If-None-Match': tag })
  await read('a read of a presented file by its tag, weak', 'abcdefabcdef0001', { 'If-None-Match': `W/${tag}` })
  await read('a read of a presented file by "*"', 'abcdefabcdef0001', { 'If-None-Match': '*' })
  await read('a read of a file whose bytes are gone', 'abcdefabcdef0002')
  await read('a read of a file the server has no record of', '0000000000000000')
  await read('a read of a file recorded under an ID in capitals', 'ABCDEFABCDEF0003')
  await read('a read of a presented file by its ID percent-encoded', '%61bcdefabcdef0001')
  await read('a read of an ID not percent-encoded UTF-8', '%E0')
  await ask('HEAD of a file', 'HEAD', `/api/files/${ids.picture}`)
  await ask('DELETE of a file', 'DELETE', `/api/files/${ids.picture}`, { Origin: served.url })
  await ask('GET of the route of uploads', 'GET', '/api/files')
  const message = (label, body) => ask(label, 'POST', '/api/messages', { 'Content-Type': 'application/json', Origin: served.url }, Buffer.from(JSON.stringify(body)))
  await message('a message whose files are none', { id: 'b1', text: 'Hi', files: [] })
  await message('a message naming a file the server has not', { id: 'u1', text: 'Hi', files: ['0000000000000000'] })
  await message('a message naming a file by an ID of another form', { id: 'u2', text: 'Hi', files: ['XYZ'] })
  await message('a message of white space alone', { id: 's1', text: '  ' })
  await message('a message with files', { id: 'f1', text: 'The hill and the plan.', files: [ids.picture, ids.markdown] })
  await message('a message of files alone', { id: 'f2', text: ' ', files: [ids.pdf] })
  await message('a message naming a file another holds', { id: 'f3', text: 'Again', files: [ids.pdf] })
  const presenting = await served.presenting({ words: 'Here they are.', files: [samples['plan.md'], samples['hill.png']] })
  await message('a message whose reply presents a Markdown file and a picture', { id: 'p1', text: 'Write it up, with the view.' })
  const [markdown, view] = await presenting.presented()
  await read('a read of the Markdown file the reply presented', markdown.id)
  await read('a read of the picture the reply presented', view.id)
  await ask('the conversation, as it is read', 'GET', '/api/messages')
  asked.set('the conversation\'s files', { value: (await served.read()).messages.map((each) => [each.sender, each.text.length > 0, each.files.map(({ id, ...file }) => file)]) })
  // A day passing: the files no message named are forgotten, the one
  // uploaded last among them.
  const kept = await id('an upload no message names', 'kept.txt', Buffer.from('Kept a day.\n'))
  asked.set('a day passing', { value: await served.later() })
  await read('a read of a file no message named, a day on', kept)
  await message('a message naming a file no message named, a day on', { id: 'd1', text: 'A day on.', files: [kept] })
}

// The differences alike() lets stand between the stub's answers and the
// real server's, each named, by the route asked; anything else that
// differs fails, a header the real server gains among them.
// - On every route, five: the date's value; the status line's version,
//   HTTP/1.1 against HTTP/1.0, and its reason phrase, neither compared;
//   JSON's spacing, and so a JSON body's Content-Length, which each side
//   holds to its own body instead, but for HEAD, whose answer has none; and
//   Server's trailing space, read trimmed.
// - On the routes of files, `headers`: the stub's Connection: close, by
//   which its HTTP/1.1 ends the connection, as HTTP/1.0 ends it unsaid.
// - On the route of messages, which is no part of the stub's files and
//   answers as every route of the stub does: `headers`, the real server's
//   Server, X-Content-Type-Options and Theophilus-Notice, the stub's
//   Connection and Keep-Alive; `kept`, the stub's connection kept after a
//   JSON answer, where the real server ends it; `streamed`, in a reply's
//   stream, its `text` pieces and the reply's own words, which are each
//   provider's own, and the ID of each file presented, which each server
//   makes at random, held to its form instead: its events' names in order,
//   each error's kind, each file's object, field by field, and the reply's
//   keys held alike; and `read`, of the conversation read,
//   everything but its messages' files, which are compared apart: its
//   session, its times and its replies are each server's own.
const STANDING = {
  '/api/files': { headers: ['connection'] },
  '/api/messages': { headers: ['server', 'x-content-type-options', 'theophilus-notice', 'connection', 'keep-alive'], kept: true, streamed: true, read: true },
}

// A route alike() asked that STANDING has no entry for.
class RouteUnlisted extends Error {
  name = 'RouteUnlisted'
}

// A reply's stream as alike() compares it: its events in order, each by its
// name, a run of `text` pieces as one, an error by its kind, a file
// presented by its file object, its fields by name and its ID held to its
// form, and a reply by its keys; a comment, the keep-alive's, is no event.
function eventsOf(body) {
  const events = []
  for (const block of body.toString('utf8').split('\n\n')) {
    const lines = block.split('\n').filter((line) => line && !line.startsWith(':'))
    if (!lines.length) continue
    const name = lines.find((line) => line.startsWith('event: '))?.slice('event: '.length) ?? 'message'
    let data = null
    try {
      data = JSON.parse(lines.filter((line) => line.startsWith('data: ')).map((line) => line.slice('data: '.length)).join('\n'))
    } catch {
      // Not JSON: compared by its name alone.
    }
    if (name === 'text' && events.at(-1) === 'text') continue
    events.push(name === 'error' ? `error: ${data?.error}` : name === 'reply' ? `reply: ${Object.keys(data ?? {}).sort().join(', ')}` : name === 'file' ? `file: ${fieldsOf(data)}` : name)
  }
  return events
}

// A file object's fields, by name, each with its value, an ID of the
// server's form said as such.
const fieldsOf = (file) =>
  Object.entries(file ?? {})
    .map(([name, value]) => `${name} ${name === 'id' && FILE_ID.test(value) ? '<a file ID>' : JSON.stringify(value)}`)
    .sort()
    .join(', ')

// How the stub's answer differs from the real server's, as alike() reads
// them: each difference said.
function unlike(ours, theirs) {
  const standing = STANDING[Object.keys(STANDING).find((route) => theirs.route.startsWith(route))]
  if (!standing) throw new RouteUnlisted(`${theirs.method} ${theirs.route} has no entry in STANDING`)
  const differences = []
  if (ours.status !== theirs.status) differences.push(`status ${ours.status} against ${theirs.status}`)
  const isJson = (answer) => (answer.headers['content-type'] ?? '').startsWith('application/json')
  const streamed = (theirs.headers['content-type'] ?? '').startsWith('text/event-stream')
  for (const answer of [ours, theirs]) {
    if (isJson(answer) && answer.method !== 'HEAD' && Number(answer.headers['content-length']) !== answer.body.length) differences.push(`a JSON body of ${answer.body.length} bytes said to be ${answer.headers['content-length']}`)
  }
  if (ours.closed !== theirs.closed && !(standing.kept && !ours.closed && theirs.closed)) differences.push(`the connection ended by the server: ${ours.closed} against ${theirs.closed}`)
  const tagged = (value) => value?.replace(/^"(\d+)-\d{18,}"$/, '"$1-<time>"')
  const valueOf = (answer, name) => (name === 'etag' ? tagged(answer.headers[name]) : name === 'content-length' && isJson(answer) ? '<its body\'s>' : answer.headers[name])
  const names = new Set([...Object.keys(ours.headers), ...Object.keys(theirs.headers)])
  names.delete('date')
  const unalike = [...names].filter((name) => valueOf(ours, name) !== valueOf(theirs, name) && !standing.headers.includes(name)).sort()
  if (unalike.length) differences.push(`headers ${unalike.map((name) => `${name}: ${valueOf(ours, name) ?? 'none'} against ${valueOf(theirs, name) ?? 'none'}`).join('; ')}`)
  if (theirs.method === 'GET' && standing.read) return differences
  if (streamed && standing.streamed) {
    const [mine, yours] = [ours, theirs].map((answer) => JSON.stringify(eventsOf(answer.body)))
    if (mine !== yours) differences.push(`events ${mine} against ${yours}`)
    return differences
  }
  // A body as it is compared: its JSON, a file's ID the server made held to
  // its form, or its bytes.
  const compared = (answer) => {
    if (!isJson(answer) || !answer.body.length) return answer.body.toString('base64')
    const given = JSON.parse(answer.body.toString('utf8'))
    if (typeof given.id === 'string' && FILE_ID.test(given.id)) given.id = '<a file ID>'
    return given
  }
  if (JSON.stringify(compared(ours)) !== JSON.stringify(compared(theirs))) differences.push(`body ${ours.body.toString('utf8').slice(0, 160)} against ${theirs.body.toString('utf8').slice(0, 160)}`)
  return differences
}

// Each journey, at every size unless it names its own, and, for one the
// real server cannot make happen, why: it runs on the stub alone.
const JOURNEYS = [
  { run: routeRules, once: true },
  { run: wrappingUp, once: true },
  { run: pickerToViewer },
  { run: failedUpload, stubAlone: 'an upload answered 500 is a fault, which the real server gives only for an error of its own' },
  { run: reloaded },
  { run: presented },
  { run: goneUnderMessage, sizes: ['phone'] },
  { run: refusals },
  { run: expired },
  { run: resends },
  { run: dropAndPaste, sizes: ['desktop'] },
  { run: underTheTop },
]

// The run, once every step above is defined.
try {
  const samples = await makeSamples()
  for (const server of SERVERS) await mkdir(path.join(SHOTS, server.pictures), { recursive: true })
  await alike(samples)
  await runJourneys(JOURNEYS, MODES, record, samples)
  record(QUIET, quiet().length === 0, quiet().join(' | '))
} catch (error) {
  console.error(error)
  results.push({ name: 'the run itself', ok: false, detail: String(error) })
} finally {
  await chrome.close()
  await rm(scratch, { recursive: true, force: true })
}
const failedCount = results.filter((result) => !result.ok).length
console.log(`${results.length - failedCount} passed, ${failedCount} failed`)
process.exit(failedCount ? 1 : 0)
