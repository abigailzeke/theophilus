// The live card: the files the agent presents while it writes a reply,
// drawn on the reply as each `file` event comes, against each server of
// servers.mjs, the stub and then the real server, in headless Chrome, at a
// phone's size in light and dark and at a desktop's. Each server presents
// the files as the agent presents them, the real server's stand-in through
// the Tool server's present tool, each under an ID of its own making, and
// each journey first holds them to the file objects their bytes make.
//
// 1. A reply of words, a picture and two documents: while it is written,
//    the words, the picture's tile and the documents' cards are drawn in
//    the reply's bubble, each once, with the dots under them, and each
//    opens as it does afterwards: the picture in the viewer,
//    the Markdown in the reader, the PDF in the share sheet on a phone and
//    in a new tab on a desktop. When the reply lands and the conversation
//    is read again, the same files are drawn from `files`, with no second
//    copy, and nothing that moves: every frame between holds each file at
//    the same place, every picture drawn whole.
// 2. A reply of files alone: its cards, and no tile of words and no empty
//    reply, while it is written and after.
//
// It writes its pictures to LIVE_CARD_SHOTS, or to e2e/shots, the real
// server's to its folder `real` there. The real server is started with
// PYTHON, as servers.mjs says.

import { mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { launchChrome } from './chrome.mjs'
import { QUIET, listen, measure, quiet } from './drive.mjs'
import { SERVERS, fileObject, runJourneys, whereOf } from './servers.mjs'
import { FILE_ID } from './stub.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const SHOTS = path.resolve(process.env.LIVE_CARD_SHOTS ?? path.join(HERE, 'shots'))

const PHONE = { width: 390, height: 844, deviceScaleFactor: 3, isMobile: true, hasTouch: true }
const DESKTOP = { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false, hasTouch: false }
const MODES = [
  { size: 'phone', viewport: PHONE, theme: 'light' },
  { size: 'phone', viewport: PHONE, theme: 'dark' },
  { size: 'desktop', viewport: DESKTOP, theme: 'light' },
]
const CONVERSATION = 'main[data-testid=conversation-view]'
const LAST_REPLY = '[data-testid=agent-message]:last-of-type'
// Past the kit's transitions.
const SETTLED = 350
const WORDS = 'Here is the week, with the view from the hill.'

const scratch = await mkdtemp(path.join(tmpdir(), 'theophilus-live-card-e2e-'))
const chrome = await launchChrome('theophilus-live-card')

const results = []
function record(name, ok, detail) {
  results.push({ name, ok, detail })
  console.log(`${ok ? 'pass' : 'FAIL'}: ${name}${detail && !ok ? ` (${detail})` : ''}`)
}
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

// The files the agent presents, made here: a picture drawn on a canvas, of
// nobody, a Markdown note and a PDF of one page.
async function makeSamples() {
  const page = await chrome.browser.newPage()
  try {
    const hill = await page.evaluate(() => {
      const canvas = document.createElement('canvas')
      canvas.width = 1600
      canvas.height = 1000
      const g = canvas.getContext('2d')
      const sky = g.createLinearGradient(0, 0, 0, 1000)
      sky.addColorStop(0, '#f3d6c4')
      sky.addColorStop(1, '#a6cdb8')
      g.fillStyle = sky
      g.fillRect(0, 0, 1600, 1000)
      g.fillStyle = '#1d3d30'
      g.beginPath()
      g.moveTo(0, 1000)
      for (let x = 0; x <= 1600; x += 100) g.lineTo(x, 680 + Math.sin((x / 1600) * Math.PI * 3) * 60)
      g.lineTo(1600, 1000)
      g.fill()
      return canvas.toDataURL('image/png').split(',')[1]
    })
    const samples = { 'hill.png': path.join(scratch, 'hill.png'), 'plan.md': path.join(scratch, 'plan.md'), 'itinerary.pdf': path.join(scratch, 'itinerary.pdf') }
    await writeFile(samples['hill.png'], Buffer.from(hill, 'base64'))
    await writeFile(samples['plan.md'], '# The week\n\n- Monday: the Uffizi at 8:15.\n- Tuesday: the train to Pisa.\n')
    await writeFile(samples['itinerary.pdf'], pdfOf('Itinerary: Florence, Monday to Friday.'))
    return samples
  } finally {
    await page.close()
  }
}

// A PDF of one page that says `words`.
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

// The file objects the files at `paths` make, in order, each under the ID
// the server gave it in `presented`, by the facts of each file made here:
// its type, and a picture's sides.
async function madeOf(paths, presented) {
  const facts = { 'hill.png': ['image/png', [1600, 1000]], 'plan.md': ['text/markdown'], 'itinerary.pdf': ['application/pdf'] }
  return Promise.all(paths.map(async (at, index) => {
    const name = path.basename(at)
    return fileObject(presented[index]?.id, name, facts[name][0], (await readFile(at)).length, facts[name][1])
  }))
}

// Records whether the files a reply `presented`, given by where their bytes
// lie (`paths`), are the file objects their bytes make, in order, each
// under an ID of the server's form, no two alike.
async function heldFiles(where, paths, presented) {
  const made = await madeOf(paths, presented)
  record(`${where}: the reply presents each file as the file object its bytes make, in order, each under an ID of the server's own form, no two alike`,
    JSON.stringify(presented) === JSON.stringify(made) && presented.every((file) => FILE_ID.test(file.id)) && new Set(presented.map((file) => file.id)).size === presented.length,
    JSON.stringify({ presented, made }))
}

// The App over a short conversation, against a server of its own, with an
// earlier session still being taken into the memory, so that the App reads
// the conversation again once its reply has landed, as it does then; and a
// share sheet of the drive's. Where anything after the server's beginning
// throws, the server is ended, and the error thrown on.
async function open(server, { size, viewport, theme }) {
  const t = Date.now()
  const served = await server.begin({
    messages: [
      { id: 'm0', sender: 'user', text: 'Plan the week in Florence, please.', time: new Date(t - 5 * 60000).toISOString() },
      { id: null, sender: 'agent', text: 'Gladly. I will write it up.', time: new Date(t - 4 * 60000).toISOString() },
    ],
    earlier: [{ session: 's0', id: 'e1', sender: 'user', text: 'We land on Sunday.', time: new Date(t - 26 * 3600000).toISOString() }],
    takingIn: true,
  })
  let context
  try {
    context = await chrome.browser.createBrowserContext()
    const page = await context.newPage()
    await listen(page, { label: whereOf(server, { size, theme }) })
    await measure(page)
    await page.emulate({ viewport, userAgent: await chrome.browser.userAgent() })
    await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
    await page.evaluateOnNewDocument(() => {
      window.__shared = []
      Object.defineProperty(navigator, 'canShare', { configurable: true, value: (data) => Array.isArray(data?.files) && data.files.every((file) => file.type === 'application/pdf') })
      Object.defineProperty(navigator, 'share', { configurable: true, value: async (data) => void window.__shared.push(data.files.map((file) => ({ name: file.name, type: file.type }))) })
    })
    const reads = []
    page.on('request', (request) => {
      if (request.method() === 'GET' && new URL(request.url()).pathname === '/api/messages') reads.push(Date.now())
    })
    await page.goto(served.url, { waitUntil: 'load' })
    await page.waitForSelector('#composer-text')
    await page.waitForFunction(() => document.querySelectorAll('[data-testid=agent-message]').length >= 1)
    await sleep(SETTLED)
    const touch = viewport.hasTouch
    return {
      page,
      served,
      server,
      context,
      reads,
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
  } catch (error) {
    await context?.close().catch(() => {})
    await served.end().catch(() => {})
    throw error
  }
}

async function send(app, words) {
  await app.page.$eval('#composer-text', (box) => box.focus())
  await app.page.keyboard.type(words)
  await app.press('[data-testid=composer-send]')
}

// Runs in the page: his last reply, as drawn: its tiles of words, its
// picture tiles and cards by the file each names, whether it is still
// being written, how often the three dots stand in it, whether its time
// does, and whether it is drawn as empty.
function replyDrawn() {
  const his = [...document.querySelectorAll('[data-testid=agent-message]')].at(-1)
  const named = (element) => element.closest('[data-card]')?.dataset.card ?? element.getAttribute('href') ?? element.querySelector('img')?.getAttribute('src')
  return {
    words: his.querySelectorAll('[data-testid=reply-tile]').length,
    pictures: [...his.querySelectorAll('[data-testid=file-picture]')].map((tile) => tile.querySelector('img')?.getAttribute('src')),
    cards: [...his.querySelectorAll('[data-testid=file-card]')].map((card) => card.querySelector('[data-testid=file-name]')?.textContent),
    documents: [...his.querySelectorAll('[data-testid=file-document]')].map(named),
    writing: !!his.querySelector('[aria-busy=true]'),
    dots: his.querySelectorAll('[data-slot=typing-dots]').length,
    timed: !!his.querySelector('[data-testid=stamp]'),
    empty: his.querySelectorAll('[data-testid=empty-reply]').length,
    key: his.querySelector('[data-testid=message-more]')?.id ?? null,
  }
}

// Runs in the page: samples, at every frame until stopped, where each file
// of his last reply stands in it, as an offset from the reply's own top
// left corner, with its size; where the reply stands in the conversation,
// from the top of what the conversation holds, so that no scroll counts;
// and whether every picture of it is drawn whole.
function startSampling() {
  window.__samples = []
  window.__sampling = true
  const round = (value) => Math.round(value * 10) / 10
  const take = () => {
    const view = document.querySelector('main[data-testid=conversation-view]')
    const his = [...document.querySelectorAll('[data-testid=agent-message]')].at(-1)
    const at = his.getBoundingClientRect()
    const files = [...his.querySelectorAll('[data-testid=file-picture], [data-testid=file-document]')]
    window.__samples.push({
      key: his.querySelector('[data-testid=message-more]')?.id ?? null,
      places: files.map((file) => {
        const box = file.getBoundingClientRect()
        return `${file.dataset.testid} ${round(box.left - at.left)},${round(box.top - at.top)} ${round(box.width)}x${round(box.height)}`
      }),
      reply: round(at.top - view.getBoundingClientRect().top + view.scrollTop),
      whole: [...his.querySelectorAll('[data-testid=file-picture] img')].every((img) => img.complete && img.naturalWidth > 0),
    })
    if (window.__sampling) requestAnimationFrame(take)
  }
  requestAnimationFrame(take)
}

async function audited(page, where, state) {
  const found = await page.evaluate(() => window.e2e.audit())
  record(`${where}: ${state}: every word holds 4.5 to 1 against what is behind it, every control is 44 by 44 points at the least, and nothing runs past the window's side`, found.problems.length === 0, found.problems.join(' | '))
}

async function shoot(app, { size, theme }, what) {
  if (size !== 'phone') return
  await app.page.$eval(CONVERSATION, (view) => (view.scrollTop = view.scrollHeight))
  await sleep(SETTLED)
  await app.page.screenshot({ path: path.join(SHOTS, app.server.pictures, `${what}-${size}-${theme}.png`) })
}

// 1. A reply of words, a picture and two documents.
async function arriving(server, mode, samples) {
  const where = whereOf(server, mode)
  const app = await open(server, mode)
  const { page, context } = app
  try {
    const paths = [samples['hill.png'], samples['plan.md'], samples['itinerary.pdf']]
    const turn = await app.served.presenting({ words: WORDS, files: paths, held: true })
    await send(app, 'Write the week up, please.')
    await page.waitForFunction((selector) => {
      const his = [...document.querySelectorAll('[data-testid=agent-message]')].at(-1)
      // Its words are drawn once they are sure, a moment after the last
      // piece (QUIET, lib/store.ts).
      return his.querySelectorAll('[data-testid=reply-tile]').length && his.querySelectorAll('[data-testid=file-card]').length === 2 && [...his.querySelectorAll('[data-testid=file-picture] img')].every((img) => img.complete && img.naturalWidth > 0) && his.querySelector('[aria-busy=true]')
    }, { timeout: 10000 })
    const presented = await turn.presented()
    await heldFiles(where, paths, presented)
    const [hill, plan, pdf] = presented
    await sleep(SETTLED)
    const writing = await page.evaluate(replyDrawn)
    record(`${where}: while the reply is written, the reply's bubble draws its words, the picture's tile and a card for each document, each once and in the order they came, with the three dots once and no empty reply`,
      writing.writing && writing.dots === 1 && writing.words >= 1 && JSON.stringify(writing.pictures) === JSON.stringify([`/api/files/${hill.id}`]) && JSON.stringify(writing.cards) === JSON.stringify(['plan.md', 'itinerary.pdf']) && writing.empty === 0,
      JSON.stringify(writing))
    const order = await page.evaluate(() => {
      const his = [...document.querySelectorAll('[data-testid=agent-message]')].at(-1)
      const top = (selector) => his.querySelector(selector).getBoundingClientRect().top
      return { words: top('[data-testid=reply-tile]'), files: top('[data-testid=message-files]'), dots: top('[data-testid=typing]') }
    })
    record(`${where}: the reply's files stand after its words, and the dots under them`, order.words < order.files && order.files < order.dots, JSON.stringify(order))
    await audited(page, where, 'a reply being written with a picture and two documents')
    await shoot(app, mode, 'live-card-arriving')

    // Each opens while the reply is still written, as it does afterwards.
    await app.press(`${LAST_REPLY} [data-testid=file-picture]`)
    await page.waitForFunction(() => document.querySelector('[data-testid=picture-viewer]')?.open && document.querySelector('[data-testid=viewer-picture]')?.complete, { timeout: 5000 })
    const viewer = await page.evaluate(() => document.querySelector('[data-testid=viewer-picture]').getAttribute('src'))
    record(`${where}: a tap on the picture of the reply being written opens it in the viewer`, viewer === `/api/files/${hill.id}`, viewer)
    await page.keyboard.press('Escape')
    await page.waitForFunction(() => !document.querySelector('[data-testid=picture-viewer]')?.open)
    await page.evaluate((id) => [...document.querySelectorAll('[data-testid=agent-message]')].at(-1).querySelector(`[data-testid=file-document][href="/api/files/${id}"]`).setAttribute('data-chosen', 'plan'), plan.id)
    await app.press('[data-chosen=plan]')
    await page.waitForSelector('[data-testid=reader-document]', { timeout: 5000 })
    const read = await page.$eval('[data-testid=reader-document]', (document_) => document_.textContent.includes('The week'))
    record(`${where}: a tap on the Markdown's card of the reply being written opens it in the reader`, read, String(read))
    await app.press('#back-to-conversation')
    await page.waitForSelector(CONVERSATION)
    await sleep(SETTLED)
    await page.evaluate((id) => [...document.querySelectorAll('[data-testid=agent-message]')].at(-1).querySelector(`[data-testid=file-document][href="/api/files/${id}"]`).setAttribute('data-chosen', 'pdf'), pdf.id)
    if (mode.size === 'phone') {
      await app.press('[data-chosen=pdf]')
      await page.waitForFunction(() => window.__shared.length === 1, { timeout: 5000 })
      const shared = await page.evaluate(() => window.__shared)
      record(`${where}: a tap on the PDF's card of the reply being written hands it to the share sheet`, JSON.stringify(shared) === JSON.stringify([[{ name: 'itinerary.pdf', type: 'application/pdf' }]]), JSON.stringify(shared))
    } else {
      const tab = context.waitForTarget((target) => target.url().endsWith(`/api/files/${pdf.id}`), { timeout: 5000 })
      await app.press('[data-chosen=pdf]')
      const opened = await tab
      record(`${where}: a click on the PDF's card of the reply being written opens it in a new tab`, !!opened, opened?.url() ?? '')
      await (await opened.page())?.close()
    }
    const still = await page.evaluate(replyDrawn)
    record(`${where}: after each was opened the reply is still being written, its files as they were`, still.writing && JSON.stringify(still.cards) === JSON.stringify(writing.cards) && JSON.stringify(still.pictures) === JSON.stringify(writing.pictures), JSON.stringify(still))

    // The reply lands, and the conversation is read again.
    await page.$eval(CONVERSATION, (view) => (view.scrollTop = view.scrollHeight))
    await sleep(SETTLED)
    const readsBefore = app.reads.length
    await page.evaluate(startSampling)
    await sleep(100)
    await turn.land()
    await page.waitForFunction(() => {
      const his = [...document.querySelectorAll('[data-testid=agent-message]')].at(-1)
      return !his.querySelector('[aria-busy=true]') && his.querySelector('[data-testid=message-more]')?.id.startsWith('more-s')
    }, { timeout: 10000 })
    await sleep(SETTLED)
    const samples_ = await page.evaluate(() => {
      window.__sampling = false
      return window.__samples
    })
    const after = await page.evaluate(replyDrawn)
    const places = new Set(samples_.map((sample) => sample.places.join(' | ')))
    const replyAt = new Set(samples_.map((sample) => sample.reply))
    const keys = [...new Set(samples_.map((sample) => sample.key))]
    record(`${where}: once the reply lands the conversation is read again, and its reply is the server's, drawn from its files`, app.reads.length > readsBefore && keys.length === 2 && keys[1].startsWith('more-s'), JSON.stringify({ reads: app.reads.length - readsBefore, keys }))
    record(`${where}: the same files are drawn from the conversation's files, each once, with no second copy`,
      JSON.stringify(after.pictures) === JSON.stringify(writing.pictures) && JSON.stringify(after.cards) === JSON.stringify(writing.cards) && after.empty === 0 && !after.writing,
      JSON.stringify(after))
    record(`${where}: nothing jumps: in every frame from before the reply landed to after the conversation was read again, the reply stands at one place in the conversation, each file at one place and size in the reply, and every picture is drawn whole`,
      samples_.length > 5 && places.size === 1 && replyAt.size === 1 && samples_.every((sample) => sample.whole && sample.places.length === 3),
      JSON.stringify({ frames: samples_.length, places: [...places].slice(0, 3), replyAt: [...replyAt], whole: samples_.filter((sample) => !sample.whole).length }))
    await audited(page, where, 'the reply landed and read again')
    await shoot(app, mode, 'live-card-read-again')
  } catch (error) {
    record(`${where}: a reply with a picture and documents arriving, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// 2. A reply of files alone.
async function filesAlone(server, mode, samples) {
  const where = whereOf(server, mode)
  const app = await open(server, mode)
  const { page } = app
  try {
    const paths = [samples['plan.md'], samples['itinerary.pdf']]
    const turn = await app.served.presenting({ words: '', files: paths, held: true })
    await send(app, 'Just the files, please.')
    await page.waitForFunction(() => {
      const his = [...document.querySelectorAll('[data-testid=agent-message]')].at(-1)
      return his.querySelectorAll('[data-testid=file-card]').length === 2 && his.querySelector('[aria-busy=true]')
    }, { timeout: 10000 })
    await heldFiles(where, paths, await turn.presented())
    await sleep(SETTLED)
    const writing = await page.evaluate(replyDrawn)
    record(`${where}: a reply of files alone, while it is written, draws its cards with the dots under them, no tile of words, no time and no empty reply`,
      writing.writing && writing.dots === 1 && !writing.timed && writing.words === 0 && writing.empty === 0 && JSON.stringify(writing.cards) === JSON.stringify(['plan.md', 'itinerary.pdf']), JSON.stringify(writing))
    const end = await page.$eval(CONVERSATION, (view) => view.scrollHeight - view.scrollTop - view.clientHeight)
    record(`${where}: the conversation followed each card to its end as it came`, end < 2, String(end))
    await audited(page, where, 'a reply of files alone being written')
    await shoot(app, mode, 'live-card-files-alone')
    await turn.land()
    await page.waitForFunction(() => {
      const his = [...document.querySelectorAll('[data-testid=agent-message]')].at(-1)
      return !his.querySelector('[aria-busy=true]') && his.querySelector('[data-testid=message-more]')?.id.startsWith('more-s')
    }, { timeout: 10000 })
    await sleep(SETTLED)
    const after = await page.evaluate(replyDrawn)
    const said = await page.$eval(CONVERSATION, (view) => view.textContent)
    record(`${where}: once it lands and is read again, it is still its cards alone, with its time, no dots, no tile of words and no empty reply`,
      !after.writing && after.dots === 0 && after.timed && after.words === 0 && after.empty === 0 && JSON.stringify(after.cards) === JSON.stringify(['plan.md', 'itinerary.pdf']) && !said.includes('The reply was empty.'),
      JSON.stringify(after))
    await audited(page, where, 'a reply of files alone, landed')
    await shoot(app, mode, 'live-card-files-alone-landed')
  } catch (error) {
    record(`${where}: a reply of files alone, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// Each journey, on every server: none needs the stub's script.
const JOURNEYS = [{ run: arriving }, { run: filesAlone }]

try {
  const samples = await makeSamples()
  for (const server of SERVERS) await mkdir(path.join(SHOTS, server.pictures), { recursive: true })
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
