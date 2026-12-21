// The end-to-end test of a message's files, the App's side of v0.2.0's
// files both ways: the built App, against the stub, in headless Chrome, at
// a phone's size, 390 by 844 points at a scale of 3, and at a desktop's,
// 1280 by 800, each in light and in dark. Every file is made here for the
// purpose: pictures drawn on a canvas, of nobody, and documents of a few
// words.
//
// 1. From the picker to the bubble and the viewer. The box's control,
//    named and of the kit's round outline, opens the browser's picker,
//    which is given a picture and a PDF. The tray above the box holds them:
//    the picture's preview, prepared and arriving under a slowed upload,
//    its progress a progress bar, and the PDF's card, failed, marked, a
//    button that retries it, with its sentence under the tray; Send held.
//    A tap retries it, and both arrive. The picture is removed by its
//    control, and the PDF sent with words; then one picture alone; then
//    four, as a grid. Each message names its files in order, as uploaded.
//    The picture opens full screen, zooms by a double tap and by a pinch,
//    or a double click and a trackpad's pinch on a desktop, closes by
//    Escape and by its control, and gives the focus back to its tile. The
//    PDF goes to the share sheet, where the browser can share a file, and
//    to a new tab otherwise, served as itself with no sandbox.
// 2. What the agent presented, read with the conversation: a reply of a
//    Markdown file's card and no words, drawn with no empty tile, which
//    opens in a new tab as text under the sandbox; and an earlier
//    session's files, quiet, among the earlier messages.
// 3. Every refusal: a file over 20 MiB, an eleventh, and a picture the
//    browser cannot decode, refused in the App before any upload, each
//    with its sentence; and each of the server's, bad_name,
//    unsupported_type, too_large, unreadable and too_many_pixels, and an
//    upload that never reaches it, each marked with its sentence, retried
//    by a tap only where an upload again could pass.
// 4. A message whose file the server no longer has goes back to the box,
//    its words in it and its files uploaded again, and is then sent; a
//    message sent again names the same files, and one sent as new uploads
//    them again, so that no file is named by two messages.
// 5. On a desktop, files dropped on the conversation and pasted into the
//    box go to the tray.
// 6. The rules of under-the-top.mjs over a conversation of files: its
//    first content wholly below the top at its start; a picture's tile
//    crossing the top's lower edge stacked beneath it; and Tab backwards
//    from the box to the start leaving every stop, each picture's and
//    each card's among them, wholly below the top, placed by the browser
//    with no view moved by the App.
//
// Each new state is measured by audit(): the contrast of every word
// against what is behind it, 4.5 to 1 at the least, every control 44 by
// 44 points at the least, and nothing past the window's side; and its look
// is read from computed style against the theme. Nothing may be written to
// the console or break the page's policy but what a step declares. The
// pictures of each state, named by what they show, the size and the
// theme, go to FILES_SHOTS, or to e2e/shots: every state at a phone's
// width, and the tray and four pictures at a desktop's, in light.
//
// Chrome is the one on this machine (CHROME_PATH), started headless with a
// profile of its own in a temporary folder; it opens no window. Run after
// `npm run build`: node e2e/files.mjs.

import { mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { launchChrome } from './chrome.mjs'
import { QUIET, listen, measure, openRefusals, quiet, refuse } from './drive.mjs'
import { createStub } from './stub.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const APP = path.resolve(HERE, '../../src/theophilus/app_files')
const SHOTS = path.resolve(process.env.FILES_SHOTS ?? path.join(HERE, 'shots'))
const fixtures = JSON.parse(await readFile(path.join(HERE, 'fixtures.json'), 'utf8'))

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

// The App's words this drive reads, as lib/words.ts writes them.
const WORDS = {
  attach: 'Attach files',
  notUploaded: (name) => `Could not upload ${name}.`,
  unreachable: (name) => `Could not upload ${name}. The server is not responding.`,
  tooLarge: (name) => `${name} is larger than 20 MB, the most a file can hold.`,
  tooMany: 'A message can carry at most 10 files.',
  undecodable: (name) => `Could not read ${name} as an image.`,
  bad_name: (name) => `The server rejected the name ${name}.`,
  too_large: (name) => `${name} is too large for the server.`,
  unsupported_type: (name) => `${name} is not an image, a PDF or a text file, so it cannot be sent.`,
  unreadable: (name) => `The server could not read ${name}.`,
  too_many_pixels: (name) => `${name} has more than 4,096 pixels on a side.`,
  expired: 'The message was not sent, because one of its files had expired on the server. Its files are being uploaded again.',
  view: (name) => `View ${name}`,
  retry: (name) => `Retry ${name}`,
  remove: (name) => `Remove ${name}`,
  close: 'Close',
  sendAgain: 'Resend',
  sendAsNew: 'Send as new message',
}

const scratch = await mkdtemp(path.join(tmpdir(), 'theophilus-files-e2e-'))
await mkdir(SHOTS, { recursive: true })
const chrome = await launchChrome('theophilus-files')

const results = []
function record(name, ok, detail) {
  results.push({ name, ok, detail })
  console.log(`${ok ? 'pass' : 'FAIL'}: ${name}${detail && !ok ? ` (${detail})` : ''}`)
}
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))


// The files the drive gives the App, made here, each written to the
// scratch folder: four pictures drawn on a canvas, a landscape, a sea, a
// field and a dawn, of nobody; a PDF of one page and a Markdown note; a
// file over 20 MiB; a picture no browser can decode; bytes that are no
// type the server takes; and eleven notes.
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
    files['itinerary.pdf'] = at('itinerary.pdf')
    await writeFile(files['itinerary.pdf'], pdfOf('Itinerary: Florence, Monday to Friday.'))
    files['plan.md'] = at('plan.md')
    await writeFile(files['plan.md'], '# The week\n\n- Monday: the Uffizi at 8:15.\n- Tuesday: the train to Pisa.\n')
    files['scan.tiff'] = at('scan.tiff')
    await writeFile(files['scan.tiff'], Buffer.alloc(20 * 1024 * 1024 + 1))
    files['broken.png'] = at('broken.png')
    await writeFile(files['broken.png'], Buffer.from('These bytes are no picture at all.'))
    files['archive.zip'] = at('archive.zip')
    await writeFile(files['archive.zip'], Buffer.from([0x50, 0x4b, 0x03, 0x04, 0x00, 0xff, 0xfe, 0x00, 0x81]))
    files.notes = []
    for (let index = 1; index <= 11; index += 1) {
      const name = at(index === 10 ? 'note-10, with a name long enough to run past its card in the tray.txt' : `note-${index}.txt`)
      await writeFile(name, `Note ${index}.\n`)
      files.notes.push(name)
    }
    return files
  } finally {
    await page.close()
  }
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

// The App over a conversation, against a stub of its own, with its names
// confirmed: `messages`, the open session's, `earlier`, the pages before
// it, and `files`, the files the stub serves at their paths. Where the
// browser can share a file is the mode's: a phone shares through a sheet
// of the drive's, which keeps what it was given; a desktop has none, as
// headless Chrome's own sheet would answer nothing.
async function open({ size, viewport, theme }, { messages = conversation(), earlier = [], files = {} } = {}) {
  const stub = createStub({ root: APP, fixtures: { ...fixtures, files } })
  stub.state.names = { confirmed: true, agent: 'Rowan', user: 'Ines' }
  stub.state.messages = messages
  stub.state.earlier = earlier
  stub.state.earlierSessions = Object.fromEntries(earlier.map((message) => [message.session, { consolidation: 'done', wrapped_up_at: null, wrapped_up_by: 'user' }]))
  const url = await stub.start()
  const context = await chrome.browser.createBrowserContext()
  const page = await context.newPage()
  await listen(page, { label: `${size}, ${theme}` })
  await measure(page)
  await page.emulate({ viewport, userAgent: await chrome.browser.userAgent() })
  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
  await page.evaluateOnNewDocument((shares) => {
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
    if (shares) {
      Object.defineProperty(navigator, 'canShare', { configurable: true, value: (data) => Array.isArray(data?.files) && data.files.every((file) => file.type === 'application/pdf') })
      Object.defineProperty(navigator, 'share', { configurable: true, value: async (data) => void window.__shared.push(data.files.map((file) => ({ name: file.name, type: file.type, size: file.size }))) })
    } else {
      Object.defineProperty(navigator, 'canShare', { configurable: true, value: undefined })
      Object.defineProperty(navigator, 'share', { configurable: true, value: undefined })
    }
  }, size === 'phone')
  await page.goto(url, { waitUntil: 'load' })
  await page.waitForSelector('#composer-text')
  await page.waitForFunction((count) => document.querySelectorAll('[data-testid=user-message], [data-testid=agent-message]').length >= count, {}, messages.length + earlier.length)
  await sleep(SETTLED)
  const touch = viewport.hasTouch
  return {
    page,
    stub,
    context,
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
      await context.close()
      await stub.stop()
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

// A picture of the window, named by what it shows, the size and the
// theme; at a desktop's size, only those the brief asks for, in light.
async function shoot(page, { size, theme }, what, { desktop = false } = {}) {
  if (size === 'desktop' && (!desktop || theme !== 'light')) return
  await page.screenshot({ path: path.join(SHOTS, `${what}-${size}-${theme}.png`) })
}

// The screen as audit() measures it, as a check of the state named.
async function audited(page, mode, state) {
  const found = await page.evaluate(() => window.e2e.audit())
  record(`${mode.size}, ${mode.theme}: ${state}: every word holds 4.5 to 1 against what is behind it, every control is 44 by 44 points at the least, and nothing runs past the window's side`,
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
    held: document.querySelector('[data-testid=composer-send]').disabled,
  }))

// The bodies of the messages sent, in order.
const sentBodies = (stub) => stub.log.filter((entry) => entry.method === 'POST' && entry.path === '/api/messages').map((entry) => entry.body)

// Types words in the box, and sends them with what the tray holds.
async function send(app, words) {
  if (words) {
    await app.page.$eval('#composer-text', (box) => box.focus())
    await app.page.keyboard.type(words)
  }
  await app.press('[data-testid=composer-send]')
  await app.page.waitForFunction(() => !document.querySelector('[data-testid=replying]') && !document.querySelector('[data-testid=message-status]'), { timeout: 15000 })
  await sleep(SETTLED)
}

// Runs in the page: the look of the box's control, from computed style
// against the theme: in the box's row, before its facts, a round button
// of the target's size whose face is the kit's round outline, the card
// under the theme's edge, 36 across.
function attachLook() {
  const { colour } = window.e2e
  const control = document.querySelector('[data-testid=composer-attach]')
  const problems = []
  const box = control.getBoundingClientRect()
  const face = getComputedStyle(control, '::before')
  if (Math.abs(box.width - 44) > 0.5 || Math.abs(box.height - 44) > 0.5) problems.push(`its target ${box.width} by ${box.height}`)
  if (face.backgroundColor !== colour('card') || face.borderTopColor !== colour('border')) problems.push(`its face ${face.backgroundColor} under ${face.borderTopColor}`)
  if (Math.abs(parseFloat(face.width) - 36) > 0.5) problems.push(`its face ${face.width} across`)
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
// 24 on the item's upper right corner; a progress the meter's ring; a
// failure's mark in red, and the sentences under the tray in red in the
// small words.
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
  const said = tray.querySelector('[data-testid=tray-sentences]')
  if (said && (getComputedStyle(said).color !== colour('destructive') || getComputedStyle(said).fontSize !== themed('font-size', '--text-sm'))) problems.push(`its sentences in ${getComputedStyle(said).color} at ${getComputedStyle(said).fontSize}`)
  return problems
}

// Runs in the page: the look of the files of the `index`th message of the
// selector's, from computed style against the theme: one picture a tile
// 256 wide at the tile's corner, as tall as its proportions make it; or a
// grid of two to a row, 4 apart, of squares at the well's corner; each
// card a tile 256 wide in its sender's tone, its facts in the small
// words; and her files standing at her side, his at his.
function filesLook(selector, index) {
  const { colour, themed } = window.e2e
  const problems = []
  const message = [...document.querySelectorAll(selector)].at(index)
  const quiet = message.closest('[data-testid=earlier]') !== null
  const hers = message.matches('[data-testid=user-message]')
  const files = message.querySelector('[data-testid=message-files]')
  const tile = themed('border-top-left-radius', '--radius-tile')
  const well = themed('border-top-left-radius', '--radius-well')
  const pictures = [...files.querySelectorAll('[data-testid=file-picture]')]
  if (pictures.length === 1) {
    const box = pictures[0].getBoundingClientRect()
    const img = pictures[0].querySelector('img')
    const ratio = img.naturalWidth ? img.naturalHeight / img.naturalWidth : Number(img.getAttribute('height')) / Number(img.getAttribute('width'))
    if (Math.abs(box.width - 256) > 0.5 || Math.abs(box.height - Math.min(320, 256 * ratio)) > 1) problems.push(`its picture ${box.width} by ${box.height}`)
    if (getComputedStyle(pictures[0]).borderTopLeftRadius !== tile) problems.push(`its picture's corner ${getComputedStyle(pictures[0]).borderTopLeftRadius}`)
  } else if (pictures.length) {
    const grid = getComputedStyle(files.querySelector('[data-testid=file-pictures]'))
    if (grid.gridTemplateColumns.split(' ').length !== 2 || grid.columnGap !== themed('width', '--spacing') || grid.rowGap !== themed('width', '--spacing')) problems.push(`its grid ${grid.gridTemplateColumns}, ${grid.columnGap} by ${grid.rowGap}`)
    pictures.forEach((picture, at) => {
      const box = picture.getBoundingClientRect()
      const across = at === 0 && pictures.length % 2 ? 2 : 1
      if (Math.abs(box.width - across * box.height) > 1) problems.push(`picture ${at + 1} ${box.width} by ${box.height}`)
      if (getComputedStyle(picture).borderTopLeftRadius !== well) problems.push(`picture ${at + 1}'s corner ${getComputedStyle(picture).borderTopLeftRadius}`)
    })
  }
  const tone = quiet ? ['muted', 'muted-foreground', 'muted-foreground'] : hers ? ['user-tile', 'user-tile-foreground', 'user-tile-foreground'] : ['agent-tile', 'agent-tile-foreground', 'muted-foreground']
  for (const card of files.querySelectorAll('[data-testid=file-card]')) {
    const style = getComputedStyle(card)
    const box = card.getBoundingClientRect()
    if (style.backgroundColor !== colour(tone[0]) || style.color !== colour(tone[1]) || style.borderTopLeftRadius !== tile) problems.push(`a card ${style.backgroundColor}, ${style.color}, ${style.borderTopLeftRadius}`)
    if (!quiet && !hers && style.borderTopColor !== colour('agent-tile-edge')) problems.push(`his card's edge ${style.borderTopColor}`)
    if (Math.abs(box.width - 256) > 0.5) problems.push(`a card ${box.width} wide`)
    const facts = getComputedStyle(card.querySelector('[data-testid=file-facts]'))
    if (facts.color !== colour(tone[2]) || facts.fontSize !== themed('font-size', '--text-xs')) problems.push(`a card's facts ${facts.color} at ${facts.fontSize}`)
  }
  const column = message.parentElement.getBoundingClientRect()
  const side = files.getBoundingClientRect()
  const room = parseFloat(getComputedStyle(message.parentElement)[hers ? 'paddingRight' : 'paddingLeft'])
  if (hers ? Math.abs(column.right - room - side.right) > 1 : Math.abs(side.left - column.left - room) > 1) problems.push(`its files ${hers ? 'not at her side' : 'not at his side'}`)
  return problems
}

// 1. From the picker to the bubble and the viewer.
async function pickerToViewer(mode, samples) {
  const where = `${mode.size}, ${mode.theme}`
  const app = await open(mode)
  const { page, stub } = app
  try {
    // The box with its control.
    const attach = await page.evaluate(attachLook)
    record(`${where}: the box's control stands in its row before the facts, named "${WORDS.attach}", a round button of 44 with the kit's round outline as its face, and its input takes several files of any type`,
      attach.problems.length === 0 && attach.name === WORDS.attach && attach.input.type === 'file' && attach.input.multiple && attach.input.accept === '',
      JSON.stringify(attach))
    await audited(page, mode, 'the box with its control')
    await shoot(page, mode, 'box-with-control')

    // The picker gives a picture and a PDF: the picture's upload slowed and
    // held, the PDF's failing.
    let release
    const held = new Promise((resolve) => (release = resolve))
    const script = async (upload) => {
      if (upload.name === 'hill.png') {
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
        { state: 'uploading', face: 'div', named: null, mark: false, remove: WORDS.remove('hill.png'), progressing: true },
        { state: 'failed', face: 'button', named: WORDS.retry('itinerary.pdf'), mark: true, remove: WORDS.remove('itinerary.pdf'), progressing: false },
      ]) && JSON.stringify(arriving.said) === JSON.stringify([WORDS.notUploaded('itinerary.pdf')]) && arriving.held,
      JSON.stringify(arriving))
    const look = await page.evaluate(trayLook)
    record(`${where}: the tray's look: in the box's card above the box, a picture's square and a document's card of 64 at the well's corner on the sunken fill, each remove control a target of 44 with a face of 24 on the item's corner, the progress in the meter's colour, the failure's mark and the sentence in red`,
      look.length === 0, look.join(' | '))
    await audited(page, mode, 'the tray with a picture arriving and a document failed')
    await shoot(page, mode, 'tray-picture-arriving-document-failed', { desktop: true })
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

    // The picture removed by its control; the PDF sent with words.
    await app.press('[data-testid=tray-item]:first-child [data-testid=tray-remove]')
    await trayIs(page, 'arrived')
    const pdf = stub.uploads.find((upload) => upload.name === 'itinerary.pdf' && upload.answered?.length === 16).answered
    await send(app, 'The itinerary for the week.')
    const withWords = sentBodies(stub).at(-1)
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
    await audited(page, mode, 'a message with a document and words')
    await shoot(page, mode, 'message-document-and-words')

    // One picture alone, then four.
    await choose(app, [samples['hill.png']])
    await trayIs(page, 'arrived')
    await send(app, '')
    const one = sentBodies(stub).at(-1)
    record(`${where}: a picture alone is sent with no words, as a message of its file`, one.text === '' && one.files.length === 1, JSON.stringify(one))
    const oneLook = await page.evaluate(filesLook, '[data-testid=user-message]', -1)
    const oneTiles = await page.evaluate(() => [...document.querySelectorAll('[data-testid=user-message]')].at(-1).querySelectorAll('[data-testid=message-text]').length)
    record(`${where}: her message of one picture is a tile 256 wide at its own proportions at the tile's corner, with no tile of words`, oneLook.length === 0 && oneTiles === 0, [...oneLook, `${oneTiles} tiles of words`].join(' | '))
    await audited(page, mode, 'a message with one picture')
    await shoot(page, mode, 'message-one-picture')

    const four = [samples['hill.png'], samples['sea.jpg'], samples['fields.png'], samples['dawn.jpg']]
    await choose(app, four)
    await trayIs(page, 'arrived', 'arrived', 'arrived', 'arrived')
    await send(app, '')
    const fourSent = sentBodies(stub).at(-1)
    const named = stub.uploads.filter((upload) => upload.answered?.length === 16).slice(-4)
    record(`${where}: four pictures are sent as one message, each named once in the order chosen, as prepared JPEGs under their own names`,
      JSON.stringify(fourSent.files) === JSON.stringify(['hill.png', 'sea.jpg', 'fields.png', 'dawn.jpg'].map((name) => named.find((upload) => upload.name === name)?.answered)),
      JSON.stringify({ fourSent, named }))
    const fourLook = await page.evaluate(filesLook, '[data-testid=user-message]', -1)
    record(`${where}: her message of four pictures is a grid of two to a row, 4 apart, of squares at the well's corner`, fourLook.length === 0, fourLook.join(' | '))
    const kept = await page.evaluate(async () => {
      const img = [...document.querySelectorAll('[data-testid=user-message]')].at(-1).querySelector('img')
      const response = await fetch(img.getAttribute('src'))
      const bytes = new Uint8Array(await response.arrayBuffer())
      return { type: response.headers.get('Content-Type'), jpeg: bytes[0] === 0xff && bytes[1] === 0xd8, sides: [img.naturalWidth, img.naturalHeight] }
    })
    record(`${where}: a picture kept is its prepared JPEG, whole and upright, its long edge within 2,576`, kept.type === 'image/jpeg' && kept.jpeg && kept.sides[0] === 1600 && kept.sides[1] === 1000, JSON.stringify(kept))
    await audited(page, mode, 'a message with four pictures')
    await shoot(page, mode, 'message-four-pictures', { desktop: true })

    await viewer(app, mode)
    await openDocument(app, mode, pdf)
  } catch (error) {
    record(`${where}: from the picker to the bubble and the viewer, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// The viewer, from the last message's first picture.
async function viewer(app, mode) {
  const { page } = app
  const where = `${mode.size}, ${mode.theme}`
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
      named: dialog.getAttribute('aria-label'),
      whole: [box.left, box.top, box.width, box.height].map(Math.round).join(' ') === `0 0 ${window.innerWidth} ${window.innerHeight}`,
      ground: getComputedStyle(dialog).backgroundColor === window.e2e.colour('background'),
      fitted: Math.round(picture.width) === Math.min(window.innerWidth, Math.round((window.innerHeight * 1600) / 1000)) || Math.round(picture.height) === window.innerHeight,
      focus: dialog.contains(document.activeElement),
      close: [Math.round(window.innerWidth - close.right), Math.round(close.top), Math.round(close.width)],
    }
  })
  record(`${where}: a ${mode.size === 'phone' ? 'tap' : 'click'} on the picture named "${WORDS.view('hill.png')}" opens it full screen in a modal dialog named by its file, on the page's ground, fitted, with the focus inside and its close control of 44 at the upper right`,
    first === WORDS.view('hill.png') && opened.modal && opened.named === 'hill.png' && opened.whole && opened.ground && opened.fitted && opened.focus && opened.close.join(' ') === '8 8 44',
    JSON.stringify({ first, ...opened }))
  await audited(page, mode, 'the viewer')
  await shoot(page, mode, 'viewer')

  // Zoomed by a double tap, or a double click, about where it fell, and
  // fitted again by the next.
  const scale = () => page.$eval('[data-testid=viewer-picture]', (picture) => {
    const matrix = getComputedStyle(picture).transform
    return matrix === 'none' ? 1 : Math.round(Number(matrix.match(/matrix\(([^,]+)/)[1]) * 100) / 100
  })
  const frame = await (await page.$('[data-testid=viewer-frame]')).boundingBox()
  const middle = { x: frame.x + frame.width / 2, y: frame.y + frame.height / 2 }
  const twice = async () => {
    if (mode.size === 'phone') {
      await page.touchscreen.tap(middle.x, middle.y)
      await page.touchscreen.tap(middle.x, middle.y)
    } else await page.mouse.click(middle.x, middle.y, { count: 2 })
    await sleep(SETTLED)
  }
  await twice()
  const doubled = await scale()
  await twice()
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

// A document opened: a PDF to the share sheet where the browser can share
// it, and in a new tab otherwise.
async function openDocument(app, mode, id) {
  const { page, context } = app
  const where = `${mode.size}, ${mode.theme}`
  await page.evaluate((id) => document.querySelector(`[data-testid=file-document][href="/api/files/${id}"]`).setAttribute('data-chosen', 'pdf'), id)
  if (mode.size === 'phone') {
    await app.press('[data-chosen=pdf]')
    await page.waitForFunction(() => window.__shared.length === 1, { timeout: 5000 })
    const shared = await page.evaluate(() => window.__shared)
    const opened = context.targets().filter((target) => target.url().includes('/api/files/')).length
    record(`${where}: a tap on the PDF's card hands it to the share sheet, as a file of its name and type, and opens no tab`,
      JSON.stringify(shared) === JSON.stringify([[{ name: 'itinerary.pdf', type: 'application/pdf', size: shared[0][0].size }]]) && shared[0][0].size > 400 && opened === 0, JSON.stringify({ shared, opened }))
  } else {
    const tab = context.waitForTarget((target) => target.url().endsWith(`/api/files/${id}`), { timeout: 5000 })
    await app.press('[data-chosen=pdf]')
    const opened = await tab
    const served = await page.evaluate(async (id) => {
      const response = await fetch(`/api/files/${id}`)
      return ['Content-Type', 'Content-Security-Policy', 'X-Content-Type-Options', 'Cross-Origin-Resource-Policy', 'Cache-Control'].map((name) => response.headers.get(name))
    }, id)
    const page2 = await opened.page()
    await page2?.close()
    record(`${where}: a click on the PDF's card, where the browser shares no file, opens it in a new tab, served as itself with no sandbox, kept as a sent file`,
      JSON.stringify(served) === JSON.stringify(['application/pdf', null, 'nosniff', 'same-origin', 'private, max-age=31536000, immutable']), JSON.stringify(served))
  }
}

// A file object, as the server gives one, of a sample made here.
const fileObject = (id, name, type, bytes, sides = null, direction = 'presented') => ({ id, name, media_type: type, bytes, width: sides?.[0] ?? null, height: sides?.[1] ?? null, direction })

// 2. What the agent presented, and an earlier session's files.
async function presented(mode, samples) {
  const where = `${mode.size}, ${mode.theme}`
  const t = Date.now()
  const plan = fileObject('a1b2c3d4e5f60718', 'plan.md', 'text/markdown', (await readFile(samples['plan.md'])).length)
  const dawn = fileObject('0718f6e5d4c3b2a1', 'dawn.jpg', 'image/jpeg', (await readFile(samples['dawn.jpg'])).length, [1800, 1200], 'sent')
  const notes = fileObject('1122334455667788', 'itinerary.pdf', 'application/pdf', (await readFile(samples['itinerary.pdf'])).length)
  const app = await open(mode, {
    messages: [
      { id: 'm1', sender: 'user', text: 'Write the week up as a note.', time: new Date(t - 3 * 60000).toISOString() },
      { id: null, sender: 'agent', text: '', time: new Date(t - 2 * 60000).toISOString(), files: [plan] },
    ],
    earlier: [
      { session: 's0', sender: 'agent', text: 'Here is the itinerary.', time: new Date(t - 26 * 3600000).toISOString(), files: [notes] },
      { session: 's0', id: 'e1', sender: 'user', text: 'The view this morning.', time: new Date(t - 26 * 3600000 - 60000).toISOString(), files: [dawn] },
    ],
    files: {
      [`/api/files/${plan.id}`]: { type: plan.media_type, path: samples['plan.md'], direction: 'presented' },
      [`/api/files/${dawn.id}`]: { type: dawn.media_type, path: samples['dawn.jpg'], direction: 'sent' },
      [`/api/files/${notes.id}`]: { type: notes.media_type, path: samples['itinerary.pdf'], direction: 'presented' },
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
    record(`${where}: an earlier session's files are drawn among its messages, her picture as a tile and his card in the earlier messages' grey`, earlierLook.length === 0, earlierLook.join(' | '))
    await audited(page, mode, 'his reply of a file and no words, under an earlier session\'s files')
    await page.$eval(CONVERSATION, (view) => (view.scrollTop = view.scrollHeight))
    await sleep(SETTLED)
    await shoot(page, mode, 'reply-file-card-no-words')

    // The Markdown opens in a new tab, as text under the sandbox, and is
    // revalidated by its ETag.
    await page.evaluate(() => [...document.querySelectorAll('[data-testid=agent-message]')].at(-1).querySelector('[data-testid=file-document]').setAttribute('data-chosen', 'plan'))
    const tab = context.waitForTarget((target) => target.url().endsWith(`/api/files/${plan.id}`), { timeout: 5000 })
    await app.press('[data-chosen=plan]')
    await (await (await tab).page())?.close()
    refuse(405, `/api/files/${plan.id}`)
    const served = await page.evaluate(async (id) => {
      const first = await fetch(`/api/files/${id}`, { cache: 'no-store' })
      const again = await fetch(`/api/files/${id}`, { cache: 'no-store', headers: { 'If-None-Match': first.headers.get('ETag') } })
      const head = await fetch(`/api/files/${id}`, { method: 'HEAD' })
      return {
        headers: ['Content-Type', 'Content-Security-Policy', 'X-Content-Type-Options', 'Cross-Origin-Resource-Policy', 'Cache-Control'].map((name) => first.headers.get(name)),
        tagged: /^"\d+-\d+"$/.test(first.headers.get('ETag') ?? ''),
        again: again.status,
        head: [head.status, head.headers.get('Allow')],
      }
    }, plan.id)
    record(`${where}: the Markdown's card opens it in a new tab, served as text in UTF-8 under the sandbox, revalidated by its ETag with 304, and to GET alone`,
      JSON.stringify(served.headers) === JSON.stringify(['text/plain; charset=utf-8', "default-src 'none'; sandbox; frame-ancestors 'none'", 'nosniff', 'same-origin', 'private, no-cache']) && served.tagged && served.again === 304 && served.head.join(' ') === '405 GET',
      JSON.stringify(served))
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

// 3. Every refusal, the App's and the server's.
async function refusals(mode, samples) {
  const where = `${mode.size}, ${mode.theme}`
  // The App's own: a file over 20 MiB and a picture it cannot decode, then
  // an eleventh file; none of them reaches the server.
  const own = await open(mode)
  try {
    const { page, stub } = own
    await choose(own, [samples['scan.tiff'], samples['broken.png']])
    await page.waitForFunction(() => document.querySelectorAll('[data-testid=tray-sentences] li').length === 2 && !document.querySelector('[data-testid=tray-item]'))
    const first = await trayHolds(page)
    record(`${where}: a file over 20 MiB and a picture the browser cannot decode are refused before any upload, each with its sentence`,
      JSON.stringify(first.said) === JSON.stringify([WORDS.tooLarge('scan.tiff'), WORDS.undecodable('broken.png')]) && first.items.length === 0 && stub.uploads.length === 0, JSON.stringify({ first, uploads: stub.uploads }))
    await audited(page, mode, 'two files refused by the App')
    await choose(own, samples.notes)
    await page.waitForFunction(() => document.querySelectorAll('[data-testid=tray-item]').length > 0)
    await traySettled(page)
    const eleven = await trayHolds(page)
    record(`${where}: of eleven files chosen, ten are taken and uploaded, and the eleventh is refused with its sentence`,
      JSON.stringify(eleven.said) === JSON.stringify([WORDS.tooMany]) && eleven.items.length === 10 && stub.uploads.length === 10 && !stub.uploads.some((upload) => upload.name === 'note-11.txt'), JSON.stringify({ said: eleven.said, uploads: stub.uploads.map((upload) => upload.name) }))
    const look = await page.evaluate(trayLook)
    record(`${where}: a full tray keeps the tray's look, its row scrolling sideways within the box's card`, look.length === 0 && (await page.$eval('[data-testid=file-tray] ul', (row) => row.scrollWidth > row.clientWidth && getComputedStyle(row).overflowX === 'auto')), look.join(' | '))
    await audited(page, mode, 'a full tray, and the eleventh refused')
  } catch (error) {
    record(`${where}: the App's own refusals, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await own.close()
  }

  // The server's, each from the bytes or scripted where the App never
  // sends such bytes, and an upload that never reaches it.
  const theirs = await open(mode)
  try {
    const { page, stub } = theirs
    const scripted = { 'note-1.txt': 'too_large', 'note-2.txt': 'unreadable', 'note-3.txt': 'too_many_pixels' }
    for (let count = 0; count < 4; count += 1) stub.upload((upload) => (scripted[upload.name] ? upload.refuse(scripted[upload.name]) : upload.answer()))
    await page.setRequestInterception(true)
    const lost = (request) => (request.url().endsWith('/api/files') && request.headers()['x-file-name'] === 'note-4.txt' ? request.abort() : request.continue())
    page.on('request', lost)
    for (const [status] of [[415], [413], [422], [422], [400]]) refuse(status, '/api/files')
    refuse('net::ERR_FAILED', '/api/files')
    await choose(theirs, [samples['archive.zip'], ...samples.notes.slice(0, 4)])
    // A name the server refuses: one holding a control character, pasted
    // into the box as a file of the page's own.
    await page.$eval('#composer-text', (box) => {
      const given = new DataTransfer()
      given.items.add(new File(['A bell.'], 'bell\u0007.txt', { type: 'text/plain' }))
      box.dispatchEvent(new ClipboardEvent('paste', { clipboardData: given, bubbles: true, cancelable: true }))
    })
    await trayIs(page, 'failed', 'failed', 'failed', 'failed', 'failed', 'failed')
    const refused = await trayHolds(page)
    const meant = [
      WORDS.unsupported_type('archive.zip'),
      WORDS.too_large('note-1.txt'),
      WORDS.unreadable('note-2.txt'),
      WORDS.too_many_pixels('note-3.txt'),
      WORDS.unreachable('note-4.txt'),
      WORDS.bad_name('bell\u0007.txt'),
    ]
    record(`${where}: each of the server's refusals, bad_name, unsupported_type, too_large, unreadable and too_many_pixels, and an upload that never reached it, marks its item with its sentence, and only the one that never reached it is a button that retries it`,
      JSON.stringify([...refused.said].sort()) === JSON.stringify([...meant].sort()) && JSON.stringify(refused.items.map((item) => [item.face, item.mark])) === JSON.stringify([['div', true], ['div', true], ['div', true], ['div', true], ['button', true], ['div', true]]) && refused.held,
      JSON.stringify(refused))
    const look = await page.evaluate(trayLook)
    record(`${where}: refused items keep the tray's look, their marks and sentences in red`, look.length === 0, look.join(' | '))
    await audited(page, mode, 'every refusal of the server\'s')
    page.off('request', lost)
    await page.setRequestInterception(false)
    await theirs.press('[data-testid=tray-item]:nth-child(5) [data-testid=tray-face]')
    await page.waitForFunction(() => document.querySelectorAll('[data-testid=tray-item]')[4].dataset.state === 'arrived')
    // Each refused item removed, the one retried is sent alone.
    for (let left = 5; left > 0; left -= 1) await theirs.press('[data-testid=tray-item][data-state=failed] [data-testid=tray-remove]')
    await trayIs(page, 'arrived')
    await send(theirs, '')
    const body = sentBodies(stub).at(-1)
    record(`${where}: the upload that never reached the server, retried by a tap, arrives, and once the refused are removed it is sent alone`,
      body.files.length === 1 && body.files[0] === stub.uploads.find((upload) => upload.name === 'note-4.txt')?.answered, JSON.stringify({ body, uploads: stub.uploads }))
  } catch (error) {
    record(`${where}: the server's refusals, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await theirs.close()
  }
}

// 4. A message whose file the server no longer has, sent again, and sent
// as new.
async function resends(mode, samples) {
  const where = `${mode.size}, ${mode.theme}`
  const app = await open(mode)
  const { page, stub } = app
  try {
    await choose(app, [samples['itinerary.pdf']])
    await trayIs(page, 'arrived')
    const forgotten = stub.uploads.at(-1).answered
    stub.forget(forgotten)
    refuse(400, '/api/messages')
    await page.$eval('#composer-text', (box) => box.focus())
    await page.keyboard.type('The itinerary.')
    await app.press('[data-testid=composer-send]')
    await page.waitForFunction(() => document.querySelector('#composer-text').value === 'The itinerary.' || document.querySelector('[data-testid=message-failure]'), { timeout: 15000 })
    await traySettled(page)
    const back = await page.evaluate(() => ({
      words: document.querySelector('#composer-text').value,
      said: document.querySelector('[data-testid=tray-sentences]')?.textContent.trim(),
      bubbles: [...document.querySelectorAll('[data-testid=user-message]')].length,
    }))
    const again = stub.uploads.at(-1).answered
    record(`${where}: a message naming a file the server no longer has is refused before its stream, and goes back to the box, its words in it, its file uploaded again under a new ID, and the sentence that says so`,
      back.words === 'The itinerary.' && back.said === WORDS.expired && back.bubbles === 1 && again !== forgotten && again?.length === 16, JSON.stringify({ back, forgotten, again }))
    await audited(page, mode, 'a message given back to the box')
    await send(app, '')
    const bodies = sentBodies(stub)
    record(`${where}: sent from the box again, it names its new file and is recorded`,
      JSON.stringify(bodies.map((body) => body.files)) === JSON.stringify([[forgotten], [again]]) && bodies[1].text === 'The itinerary.' && stub.state.messages.some((message) => message.files?.[0]?.id === again), JSON.stringify(bodies))

    // Sent again after the agent failed it: the same ID and the same files.
    stub.script(async (turn) => {
      turn.record()
      turn.error('provider_unavailable')
    })
    await choose(app, [samples['hill.png'], samples['plan.md']])
    await trayIs(page, 'arrived', 'arrived')
    await page.$eval('#composer-text', (box) => box.focus())
    await page.keyboard.type('The hill and the plan.')
    await app.press('[data-testid=composer-send]')
    await page.waitForFunction((label) => [...document.querySelectorAll('[data-testid=message-failure] button')].some((button) => button.textContent.trim() === label), {}, WORDS.sendAgain)
    await app.press('[data-testid=message-failure] button')
    await page.waitForFunction(() => !document.querySelector('[data-testid=message-failure]') && !document.querySelector('[data-testid=replying]'))
    const resent = sentBodies(stub).slice(-2)
    record(`${where}: "${WORDS.sendAgain}" sends the message again with the same ID, words and files, in their order`,
      resent[0].id === resent[1].id && JSON.stringify(resent[0]) === JSON.stringify(resent[1]) && resent[0].files.length === 2, JSON.stringify(resent))

    // Sent as new, its ID taken: a new ID, and its files uploaded again.
    stub.script((turn) => turn.error('id_taken'))
    await choose(app, [samples['sea.jpg']])
    await trayIs(page, 'arrived')
    await app.press('[data-testid=composer-send]')
    await page.waitForFunction((label) => [...document.querySelectorAll('[data-testid=message-failure] button')].some((button) => button.textContent.trim() === label), {}, WORDS.sendAsNew)
    await app.press('[data-testid=message-failure] button')
    await page.waitForFunction(() => !document.querySelector('[data-testid=message-failure]') && !document.querySelector('[data-testid=replying]'))
    const asNew = sentBodies(stub).slice(-2)
    const named = new Map()
    for (const body of sentBodies(stub)) for (const file of body.files ?? []) named.set(file, new Set([...(named.get(file) ?? []), body.id]))
    record(`${where}: "${WORDS.sendAsNew}" uploads its files again and sends a new ID naming them, so that no file is named by two messages`,
      asNew[0].id !== asNew[1].id && asNew[0].files[0] !== asNew[1].files[0] && [...named.values()].every((ids) => ids.size === 1) && stub.uploads.filter((upload) => upload.name === 'sea.jpg').length === 2,
      JSON.stringify({ asNew, uploads: stub.uploads.map((upload) => upload.name) }))
  } catch (error) {
    record(`${where}: the resends, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// 5. Files dropped on the conversation, and pasted into the box.
async function dropAndPaste(mode) {
  const where = `${mode.size}, ${mode.theme}`
  const app = await open(mode)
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
      dropped.over && dropped.drop && pasted.taken && pasted.words === '' && JSON.stringify(names) === JSON.stringify([WORDS.remove('drawn.png'), WORDS.remove('packing.md')]),
      JSON.stringify({ dropped, pasted, names }))
    await audited(page, mode, 'files dropped and pasted')
  } catch (error) {
    record(`${where}: drop and paste, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// 6. The rules of under-the-top.mjs over a conversation of files.
async function underTheTop(mode, samples) {
  const where = `${mode.size}, ${mode.theme}`
  const t = Date.now()
  const files = {}
  const picture = (id, name, sides) => {
    files[`/api/files/${id}`] = { type: name.endsWith('.png') ? 'image/png' : 'image/jpeg', path: samples[name], direction: 'sent' }
    return fileObject(id, name, name.endsWith('.png') ? 'image/png' : 'image/jpeg', 100000, sides, 'sent')
  }
  const card = (id) => {
    files[`/api/files/${id}`] = { type: 'application/pdf', path: samples['itinerary.pdf'], direction: 'presented' }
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
  const app = await open(mode, { messages, files })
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
    await audited(page, mode, 'a conversation of files')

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
        return { name: focused.dataset.testid ?? focused.localName, below: Math.round((box.top - window.e2e.topEdge()) * 10) / 10, foot: Math.round((scroller.getBoundingClientRect().bottom - box.bottom) * 10) / 10 }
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

// The run, once every step above is defined.
try {
  const samples = await makeSamples()
  for (const mode of MODES) {
    await pickerToViewer(mode, samples)
    await presented(mode, samples)
    await refusals(mode, samples)
    await resends(mode, samples)
    if (mode.size === 'desktop') await dropAndPaste(mode)
    await underTheTop(mode, samples)
  }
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
