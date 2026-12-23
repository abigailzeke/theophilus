// The end-to-end test of the Files view, v0.2.5: the built App, against
// each server of servers.mjs, the stub and then the real server, in
// headless Chrome, at a phone's size, 390 by 844 points at a scale of 3,
// and at a desktop's, 1280 by 800, each in light and in dark. Every file is
// made here for the purpose: a plan of a week of nobody's, a packing list,
// fares, a ticket, pictures drawn on a canvas, a document no browser draws
// and a picture broken on purpose. Each journey runs against every server
// that can make it happen; one that needs the stub's script runs on the
// stub alone, and one that needs the stream of notices on the real server
// alone, and JOURNEYS says why.
//
// 1. A dozen files of every kind, some in folders, written under outputs/
//    over five days, and three hidden ones beside them, which are in no
//    list. The folder control in the conversation's top, named
//    Files, beside Settings, opens the view, a fifth view of the frame,
//    with its title focused and the way back in its top: each file a row
//    of a card under the day it was last changed on, newest first, its
//    name, its folder under outputs/ where it lies in one, and its type,
//    size and time; a file the server would not serve says why, and is no
//    link. The rules of under-the-top.mjs over the view: its first content
//    below the top, its scroller reaching beneath it, a row scrolled across
//    the top's edge stacked beneath it, the top's ground read from pixels,
//    and a Tab walk backwards leaving every stop below the top with no view
//    moved by the App. A Markdown file and a text file open in the reader,
//    whose way back is named for the view and returns to it, by the control
//    and on a desktop by Escape, the row where it stood with the focus on
//    it; a picture in the viewer, whose close gives the focus back to the
//    row; a PDF to the share sheet on a phone and a new tab on a desktop.
//    The way back from the view, and on a desktop Escape, returns to the
//    conversation with the focus on the folder control.
// 1b. A file the server has no right to read, listed all the same, no link,
//    and said to be one the server cannot read; and deleted as any other.
// 2. More files than a page holds, reached by the control at the list's
//    foot.
// 3. On the stub alone: the view while the list arrives, held; the list
//    that could not be read, refused and dropped, with Retry, which reads it
//    again; and no file yet, with what will appear there.
// 4. A file gone since the list was read, which opens in the reader as a
//    file the server no longer has.
// 4b. On a phone, a PDF and a picture written again at the same path: the
//    share sheet is given the newer bytes, and the viewer draws the newer
//    picture, though the App and the browser both read the older.
// 5. Deleting: the delete control named by its file asks first, below the
//    row, naming the file and what deleting means, its Delete focused;
//    Cancel and Escape put the question away with the focus back on the
//    control, and the file stays; Delete takes the row out of the view and
//    the file out of the Workspace, with the focus on the next row; a file
//    found already gone is taken out as deleted; and a file is deleted while
//    a reply is being written, nothing held for it. One question is asked
//    at a time, the whole of it in view with the focus on its Delete,
//    whichever row was asked before. On the stub alone: while a deletion
//    runs, the focus stays where it was, every control is held and Escape
//    does nothing; and one refused and one dropped keep the row, saying why,
//    with the focus on Retry, which deletes it.
// 6. A card of the conversation for a file deleted in the view opens as a
//    file the server no longer has, as 0.2.0 draws one.
// 7. On the real server alone: the list read again on another device as a
//    reply that presents a file ends, as a file is deleted, and as one is
//    deleted while a file of the view stands in the reader; and more
//    files than a page, all of one second, every one still listed once a
//    file is deleted and the list read again at the deletion's own notice.
//
// Each new state is measured by audit(): the contrast of every word
// against what is behind it, 4.5 to 1 at the least, every control 44 by
// 44 points at the least, and nothing past the window's side. A link is no
// control to audit(), so a row's link is measured where it stands. Nothing
// may be written to the console or break the page's policy but what a
// step declares. The pictures of each state, named by what they show, the
// size and the theme, go to FILES_VIEW_SHOTS, or to e2e/shots, the real
// server's to its folder `real` there: every state at a phone's width, and
// the view at a desktop's, in light.
//
// Chrome is the one on this machine (CHROME_PATH), started headless with a
// profile of its own in a temporary folder; it opens no window. The real
// server is started with PYTHON, as servers.mjs says. Run after `npm run
// build`: node e2e/files-view.mjs.

import { createHash } from 'node:crypto'
import { copyFile, mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { launchChrome } from './chrome.mjs'
import { QUIET, listen, measure, quiet, refuse } from './drive.mjs'
import { SERVERS, fileObject, runJourneys, whereOf } from './servers.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const SHOTS = path.resolve(process.env.FILES_VIEW_SHOTS ?? path.join(HERE, 'shots'))

const PHONE = { width: 390, height: 844, deviceScaleFactor: 3, isMobile: true, hasTouch: true }
const DESKTOP = { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false, hasTouch: false }
const MODES = [
  { size: 'phone', viewport: PHONE, theme: 'light' },
  { size: 'phone', viewport: PHONE, theme: 'dark' },
  { size: 'desktop', viewport: DESKTOP, theme: 'light' },
  { size: 'desktop', viewport: DESKTOP, theme: 'dark' },
]
const CONVERSATION = 'main[data-testid=conversation-view]'
const FILES = 'main[data-testid=files-view]'
const READER = 'main[data-testid=reader-view]'
// Past the kit's transitions, the longest of which is the theme's base.
const SETTLED = 350
// A page of the list, as the server gives one.
const PAGE = 50

// A name as the App isolates it, between U+2068 and U+2069.
const I = (name) => `\u2068${name}\u2069`

// The App's words this drive reads, as lib/words.ts writes them.
const WORDS = {
  open: 'Files',
  title: 'Files',
  back: 'Back to the conversation',
  backShort: 'Conversation',
  backToFiles: 'Back to files',
  backToFilesShort: 'Files',
  loading: 'Loading…',
  failed: 'Could not load the files.',
  empty: 'Files the agent makes for you appear here.',
  older: 'Show older files',
  retry: 'Retry',
  folder: (folder) => `In ${I(folder)}`,
  unsupported: 'Only JPEG, PNG and WebP images, PDFs and UTF-8 text files can be opened here.',
  unreadable: 'This image cannot be read, so it cannot be opened here.',
  notRead: 'The server cannot read this file, so it cannot be opened here.',
  delete: (name) => `Delete ${I(name)}`,
  ask: (name) => `Delete ${I(name)}?`,
  says: 'The file will be permanently removed from the Workspace.',
  yes: 'Delete',
  cancel: 'Cancel',
  deleting: 'Deleting…',
  notDeleted: (name) => `Could not delete ${I(name)}.`,
  unreachable: (name) => `Could not delete ${I(name)}. The server is not responding.`,
  gone: (name) => `${I(name)} is no longer on the server.`,
}

// The path the bytes of a file under outputs/ are served at, which the
// App's address of one follows with its version.
const addressOf = (where) => `/api/outputs/${encodeURIComponent(where)}`
const versioned = (address, where) => address.startsWith(`${addressOf(where)}?`) && /\?version=\d+-\d{19}$/.test(address)
// A file's ID under outputs/, as the server gives it (outputs.py,
// output_id).
const idOf = (where) => createHash('sha256').update(`outputs/${where}`, 'utf8').digest('hex').slice(0, 16)

const scratch = await mkdtemp(path.join(tmpdir(), 'theophilus-files-view-e2e-'))
await mkdir(SHOTS, { recursive: true })
const chrome = await launchChrome('theophilus-files-view')

const results = []
function record(name, ok, detail) {
  results.push({ name, ok, detail })
  console.log(`${ok ? 'pass' : 'FAIL'}: ${name}${detail && !ok ? ` (${detail})` : ''}`)
}
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))
const frames = (page) => page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))

// The samples, each written to the scratch folder once, and copied for
// each journey, since the stub deletes a file's own bytes.
const PLAN = `# The week in Florence

## Monday

- The Uffizi at 8:15, booked.
- Lunch at the Mercato Centrale.

## Tuesday

The 9:10 to Pisa, back by six.
`
async function makeSamples() {
  const at = (name) => path.join(scratch, 'samples', name)
  await mkdir(path.join(scratch, 'samples'), { recursive: true })
  await writeFile(at('plan.md'), PLAN)
  await writeFile(at('day-1.md'), '# Day one\n\nThe Duomo, early, before the queues.\n')
  await writeFile(at('day-2.md'), '# Day two\n\nThe Oltrarno, and dinner in Santo Spirito.\n')
  await writeFile(at('packing.txt'), 'Packing list\n\n- a coat\n- the charger, and the adapter for the plugs, type L\n')
  await writeFile(at('ideas.txt'), 'Ideas for the evenings: a concert at the Orsanmichele, a walk to San Miniato.\n')
  await writeFile(at('fares.csv'), 'day,to,fare\nTuesday,Pisa,9.90\nFriday,Siena,10.20\n')
  await writeFile(at('budget.csv'), 'item,cost\nhotel,620\ntrains,40\n')
  await writeFile(at('tickets.pdf'), '%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 72 72]>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF\n')
  // The PDF again, corrected.
  await writeFile(at('invoice.pdf'), `${await readFile(at('tickets.pdf'), 'utf8')}% corrected\n`)
  // A document no browser draws, and a picture broken after its first bytes.
  await writeFile(at('itinerary.docx'), Buffer.from([0x50, 0x4b, 0x03, 0x04, 0x14, 0x00, 0x00, 0x00, 0x08, 0x00]))
  await writeFile(at('scan.png'), Buffer.concat([Buffer.from('\x89PNG\r\n\x1a\n', 'latin1'), Buffer.from('not a picture after all')]))
  const page = await chrome.browser.newPage()
  try {
    for (const [name, colours, scale = 1] of [['map.png', ['#f3d6c4', '#a6cdb8', '#1d3d30']], ['duomo.png', ['#1c2f4a', '#6e8fb3', '#0e2238']], ['small.png', ['#f3d6c4', '#a6cdb8', '#1d3d30'], 1 / 15]]) {
      const data = await page.evaluate((colours, scale) => {
        const canvas = document.createElement('canvas')
        canvas.width = 900 * scale
        canvas.height = 600 * scale
        const g = canvas.getContext('2d')
        g.scale(scale, scale)
        const sky = g.createLinearGradient(0, 0, 0, 600)
        sky.addColorStop(0, colours[0])
        sky.addColorStop(1, colours[1])
        g.fillStyle = sky
        g.fillRect(0, 0, 900, 600)
        g.fillStyle = colours[2]
        g.beginPath()
        g.moveTo(0, 600)
        for (let x = 0; x <= 900; x += 60) g.lineTo(x, 400 + Math.sin((x / 900) * Math.PI * 3) * 40)
        g.lineTo(900, 600)
        g.fill()
        return canvas.toDataURL('image/png').split(',')[1]
      }, colours, scale)
      await writeFile(at(name), Buffer.from(data, 'base64'))
    }
  } finally {
    await page.close()
  }
  return { at }
}

// The dozen files, newest first: each its path under outputs/, the sample
// it is made of, and how many minutes before now it was last changed, over
// today, yesterday and three days before.
const DOZEN = [
  ['plan.md', 'plan.md', 3],
  ['Florence/days/day-2.md', 'day-2.md', 9],
  ['map.png', 'map.png', 20],
  ['Florence/days/day-1.md', 'day-1.md', 60 * 24 + 5],
  ['packing.txt', 'packing.txt', 60 * 24 + 30],
  ['Florence/fares.csv', 'fares.csv', 60 * 24 + 50],
  ['Florence/photos/duomo.png', 'duomo.png', 60 * 72],
  ['tickets.pdf', 'tickets.pdf', 60 * 72 + 10],
  ['itinerary.docx', 'itinerary.docx', 60 * 72 + 20],
  ['scan.png', 'scan.png', 60 * 96],
  ['notes/ideas.txt', 'ideas.txt', 60 * 120],
  ['budget.csv', 'budget.csv', 60 * 120 + 15],
]
// Files whose name, or a folder's, begins with a dot, which are never
// listed.
const HIDDEN = [['.DS_Store', 'itinerary.docx', 1], ['Florence/.draft.md', 'plan.md', 2], ['.cache/plan.md', 'plan.md', 4]]
const nameOf = (where) => where.split('/').pop()

// The files under outputs/ a journey begins with, each a copy of its
// sample of its own, changed as it says.
async function outputsOf(samples, listed = DOZEN) {
  const folder = await mkdtemp(path.join(scratch, 'outputs-'))
  const now = Date.now()
  const made = []
  for (const [where, sample, minutes] of listed) {
    const at = path.join(folder, `${made.length}-${nameOf(where)}`)
    await copyFile(samples.at(sample), at)
    made.push({ path: where, at, changed: now - minutes * 60000 })
  }
  return made
}

// The App over a conversation, against a server of its own, begun with its
// names confirmed, its files under outputs/, and `files`, by each file's ID,
// where its bytes lie. The browser can share any file, through a sheet of
// the drive's, which keeps what it was given, in place of headless
// Chrome's own; the App uses it on a phone's coarse pointer alone. Every
// scroll position the page's scripts set is counted. Where anything after
// the server's beginning throws, the server is ended, and the error thrown
// on.
async function open(server, mode, { messages = welcome(), outputs = [], files = {} }) {
  const served = await server.begin({ messages, outputs, files })
  let context
  try {
    context = await chrome.browser.createBrowserContext()
    const app = await openedIn(context, served, server, mode, messages.length)
    // When each file under outputs/ was last changed, by its path there.
    return { ...app, changed: Object.fromEntries(outputs.map((each) => [each.path, each.changed])) }
  } catch (error) {
    await context?.close().catch(() => {})
    await served.end().catch(() => {})
    throw error
  }
}

// The open session's messages: a greeting, and one of hers.
function welcome() {
  const t = Date.now()
  return [
    { id: 'first_words', sender: 'agent', text: 'Good evening. I keep what you tell me.', time: new Date(t - 90 * 60000).toISOString() },
    { id: 'm1', sender: 'user', text: 'Write the week up, and keep the files.', time: new Date(t - 80 * 60000).toISOString() },
  ]
}

// The App opened in `context`, over `served`, once it shows `count`
// messages: see open().
async function openedIn(context, served, server, { size, viewport, theme }, count) {
  const page = await context.newPage()
  await listen(page, { label: whereOf(server, { size, theme }) })
  await measure(page)
  await page.emulate({ viewport, userAgent: await chrome.browser.userAgent() })
  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
  await page.emulateTimezone('Europe/London')
  await page.evaluateOnNewDocument(() => {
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
    Object.defineProperty(navigator, 'canShare', { configurable: true, value: (data) => Array.isArray(data?.files) })
    Object.defineProperty(navigator, 'share', { configurable: true, value: async (data) => void window.__shared.push(data.files.map((file) => ({ name: file.name, type: file.type, size: file.size }))) })
  })
  await page.goto(served.url, { waitUntil: 'load' })
  await page.waitForSelector('#composer-text')
  await page.waitForFunction((count) => document.querySelectorAll('[data-testid=user-message], [data-testid=agent-message]').length >= count, {}, count)
  await sleep(SETTLED)
  const touch = viewport.hasTouch
  const press = async (selector) => {
    const element = await page.waitForSelector(selector)
    const shown = await element.evaluate((each) => {
      const box = each.getBoundingClientRect()
      return box.top >= window.e2e.topEdge() && box.bottom <= window.innerHeight
    })
    if (!shown) await element.scrollIntoView()
    const box = await element.boundingBox()
    if (touch) await page.touchscreen.tap(box.x + box.width / 2, box.y + box.height / 2)
    else {
      await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2)
      await page.mouse.move(0, 0)
    }
  }
  return {
    page,
    served,
    context,
    server,
    // A press on what the selector finds, as the mode presses: a tap, or a
    // click and the pointer away. It is brought into view first only where
    // it is not in view already, so that a row pressed stands where it
    // stood.
    press,
    // The Files view, opened from the top's control, once its list is in.
    files: async () => {
      await press('#open-files')
      await page.waitForSelector(`${FILES} [data-testid=files-title]`)
      await page.waitForFunction((selector) => !document.querySelector(`${selector} [data-testid=files-loading]`), {}, FILES)
      await sleep(SETTLED)
    },
    // What the server lists under outputs/, by path, read on a socket of
    // the drive's own, every page.
    listed: async () => {
      const names = []
      for (let before = null, first = true; first || before; first = false) {
        const body = await (await fetch(`${served.url}/api/outputs${before ? `?before=${encodeURIComponent(before)}` : ''}`)).json()
        names.push(...body.files.map((each) => (each.folder ? `${each.folder}/${each.name}` : each.name)))
        before = body.before
      }
      return names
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

// A picture of the window of `app`, named by what it shows, the size and
// the theme, in its server's folder; at a desktop's size, only those asked
// for, in light.
async function shoot(app, { size, theme }, what, { desktop = false } = {}) {
  if (size === 'desktop' && (!desktop || theme !== 'light')) return
  await frames(app.page)
  await app.page.screenshot({ path: path.join(SHOTS, app.server.pictures, `${what}-${size}-${theme}.png`) })
}

// The screen of `app` as audit() measures it, as a check of the state
// named.
async function audited(app, mode, state) {
  const found = await app.page.evaluate(() => window.e2e.audit())
  record(`${whereOf(app.server, mode)}: ${state}: every word holds 4.5 to 1 against what is behind it, every control is 44 by 44 points at the least, and nothing runs past the window's side`,
    found.problems.length === 0, found.problems.join(' | '))
}

// Runs in the page: the Files view as it stands: its title and the focus,
// the way back, its outcome, and each row: its name, folder, facts, why it
// cannot be opened, whether it is a link and to where, under which day.
function viewHolds() {
  const view = document.querySelector('main[data-testid=files-view]')
  const text = (element, testid) => element?.querySelector(`[data-testid=${testid}]`)?.textContent.trim() ?? null
  return {
    shown: Boolean(view),
    conversation: Boolean(document.querySelector('main[data-testid=conversation-view]')),
    title: text(view, 'files-title'),
    outcome: view?.querySelector('[data-testid=files-outcome]')?.getAttribute('role') ?? null,
    loading: text(view, 'files-loading'),
    empty: text(view, 'files-empty'),
    failed: view?.querySelector('[data-testid=files-failed] [data-slot=alert-description]')?.textContent.trim() ?? null,
    days: [...(view?.querySelectorAll('[data-testid=files-day-title]') ?? [])].map((day) => day.textContent.trim()),
    rows: [...(view?.querySelectorAll('[data-testid=file-row]') ?? [])].map((row) => ({
      name: text(row, 'file-row-name'),
      folder: text(row, 'file-row-folder'),
      facts: text(row, 'file-row-facts'),
      refused: text(row, 'file-row-refused'),
      link: row.querySelector('[data-testid=file-link]')?.getAttribute('href') ?? null,
      day: row.closest('[data-testid=files-day]')?.querySelector('[data-testid=files-day-title]')?.textContent.trim() ?? null,
    })),
    older: text(view, 'files-older'),
    back: [document.querySelector('#back-to-conversation')?.getAttribute('aria-label') ?? null, document.querySelector('#back-to-conversation')?.textContent.trim() ?? null],
    focus: document.activeElement?.dataset.testid ?? document.activeElement?.id ?? document.activeElement?.localName ?? null,
  }
}

// Runs in the page: a row's link, by the file's ID: its top on the screen,
// and whether it holds the focus.
function linkAt(id) {
  const link = document.querySelector(`main[data-testid=files-view] [data-output="${id}"]`)
  return link ? { top: Math.round(link.getBoundingClientRect().top * 10) / 10, focused: document.activeElement === link } : null
}

// Runs in the page: brings a row's link to the middle of the view, as a
// person scrolls to it.
function linkToMiddle(id) {
  const scroller = document.querySelector('main[data-testid=files-view]')
  const link = scroller.querySelector(`[data-output="${id}"]`)
  const box = link.getBoundingClientRect()
  const view = scroller.getBoundingClientRect()
  scroller.scrollTop += box.top - (view.top + view.height / 2)
}

// Runs in the page: the look of the view's rows from computed style
// against the theme: each row of a card of the kit, its link from the
// row's start to its delete control and at least 44 tall, the name in the
// title's size and weight, its lines in grey in the small size, the day's
// heading in the small size and the heading's weight, and the delete
// control a round target of 44 at the row's end.
function rowsLook() {
  const { colour, themed } = window.e2e
  const problems = []
  const view = document.querySelector('main[data-testid=files-view]')
  for (const [at, row] of [...view.querySelectorAll('[data-testid=file-row]')].entries()) {
    if (!row.closest('[data-slot=card]') || row.dataset.slot !== 'item') problems.push(`row ${at + 1} not an item of a card`)
    const link = row.querySelector('[data-testid=file-link]')
    const control = row.querySelector('[data-testid=file-delete]')
    const own = row.getBoundingClientRect()
    const remove = control.getBoundingClientRect()
    if (Math.abs(remove.width - 44) > 0.5 || Math.abs(remove.height - 44) > 0.5) problems.push(`row ${at + 1}'s control ${remove.width} by ${remove.height}`)
    if (Math.abs(own.right - 8 - remove.right) > 0.5) problems.push(`row ${at + 1}'s control ends ${own.right - remove.right} from the row's end`)
    if (link) {
      const box = link.getBoundingClientRect()
      const gap = parseFloat(getComputedStyle(row).columnGap)
      if (Math.abs(box.left - own.left) > 0.5 || Math.abs(remove.left - gap - box.right) > 0.5 || box.height < 43.5) problems.push(`row ${at + 1}'s link ${box.left}–${box.right}, ${box.height} tall, its control at ${remove.left}`)
      if (getComputedStyle(link).color !== colour('foreground')) problems.push(`row ${at + 1}'s words ${getComputedStyle(link).color}`)
    }
    const name = getComputedStyle(row.querySelector('[data-testid=file-row-name]'))
    if (name.fontSize !== themed('font-size', '--text-base') || name.fontWeight !== '600') problems.push(`row ${at + 1}'s name ${name.fontSize} ${name.fontWeight}`)
    for (const line of row.querySelectorAll('[data-testid=file-row-folder], [data-testid=file-row-facts], [data-testid=file-row-refused]')) {
      const style = getComputedStyle(line)
      if (style.fontSize !== themed('font-size', '--text-sm') || style.color !== colour('muted-foreground')) problems.push(`row ${at + 1}'s line ${style.fontSize} in ${style.color}`)
    }
  }
  for (const day of view.querySelectorAll('[data-testid=files-day-title]')) {
    const style = getComputedStyle(day)
    if (style.fontSize !== themed('font-size', '--text-xs') || style.fontWeight !== '600') problems.push(`a day's heading ${style.fontSize} ${style.fontWeight}`)
  }
  return problems
}

// Runs in the page: the scroller at its start, how far up beneath the top
// it reaches, and where its first drawn content stands from the top's
// lower edge.
function atStart(selector) {
  const scroller = document.querySelector(selector)
  scroller.scrollTop = 0
  const top = document.querySelector('[data-testid=top]').getBoundingClientRect()
  let first = { gap: Infinity, name: null }
  for (const element of scroller.querySelectorAll('*')) {
    if (window.e2e.unseen(element)) continue
    const box = element.getBoundingClientRect()
    if (!box.width || !box.height) continue
    if (box.top - top.bottom < first.gap) first = { gap: box.top - top.bottom, name: element.dataset.testid || element.id || element.localName }
  }
  return { reach: Math.round((scroller.getBoundingClientRect().top - top.top) * 10) / 10, gap: Math.round(first.gap * 10) / 10, first: first.name }
}

// Runs in the page: scrolls what the selector finds in the scroller across
// the top's lower edge, half above it and half below, and says whether it
// crosses, and whether the browser hits the top before it there.
function underTheTop(selector, item) {
  const scroller = document.querySelector(selector)
  const header = document.querySelector('[data-testid=top]')
  const element = scroller.querySelector(item)
  const edge = header.getBoundingClientRect()
  let box = element.getBoundingClientRect()
  scroller.scrollTop += box.top - (edge.bottom - Math.min(box.height, edge.height) / 2)
  box = element.getBoundingClientRect()
  const stack = document.elementsFromPoint(box.left + Math.min(box.width / 2, 24), (Math.max(box.top, edge.top) + edge.bottom) / 2)
  const topAt = stack.findIndex((each) => header.contains(each))
  const itemAt = stack.findIndex((each) => element.contains(each))
  return { crosses: box.top < edge.bottom - 1 && box.bottom > edge.bottom + 1, stacked: topAt >= 0 && itemAt > topAt }
}

// Runs in the page: the top's own style over a view, as under-the-top.mjs
// holds it: no ground, edge or filter of its own, no mask on its words, and
// its ground a layer of its own over the whole of it, beneath its words,
// blurred as the theme's glass.
function topStyle() {
  const header = document.querySelector('[data-testid=top]')
  const top = getComputedStyle(header)
  const problems = []
  const want = (label, found, meant) => {
    if (found !== meant) problems.push(`${label}: ${found}, where the theme gives ${meant}`)
  }
  want('the top\'s own ground', `${top.backgroundColor} ${top.backgroundImage}`, 'rgba(0, 0, 0, 0) none')
  want('the top\'s edges', [top.borderTopWidth, top.borderRightWidth, top.borderBottomWidth, top.borderLeftWidth].join(' '), '0px 0px 0px 0px')
  want('the top\'s own filter', top.backdropFilter, 'none')
  const words = header.querySelector('#back-to-conversation')
  for (let at = words; at && at !== header.parentElement; at = at.parentElement) want(`the mask on ${at.dataset.testid || at.localName}`, getComputedStyle(at).maskImage, 'none')
  const ground = header.querySelector(':scope > [data-testid=top-ground]')
  if (!ground) return [...problems, 'the top has no ground of its own']
  const middle = words.getBoundingClientRect()
  const stack = document.elementsFromPoint(middle.left + Math.min(middle.width / 2, 12), middle.top + middle.height / 2)
  const wordsAt = stack.findIndex((each) => words.contains(each))
  want('the ground beneath the words', wordsAt >= 0 && stack.indexOf(ground) > wordsAt, true)
  want('the ground\'s blur', getComputedStyle(ground).backdropFilter, 'blur(16px) saturate(1.4)')
  return problems
}

// Runs in the page: each row of a picture given as a PNG in base64, as the
// mean of its pixels' red, green and blue.
async function rowsOf(picture) {
  const bytes = Uint8Array.from(atob(picture), (char) => char.charCodeAt(0))
  const image = await createImageBitmap(new Blob([bytes], { type: 'image/png' }))
  const g = new OffscreenCanvas(image.width, image.height).getContext('2d', { willReadFrequently: true })
  g.drawImage(image, 0, 0)
  const { data } = g.getImageData(0, 0, image.width, image.height)
  return Array.from({ length: image.height }, (_, y) => [0, 1, 2].map((channel) => {
    let sum = 0
    for (let x = 0; x < image.width; x += 1) sum += data[(y * image.width + x) * 4 + channel]
    return sum / image.width
  }))
}

// The top's look over the view, as under-the-top.mjs reads it from pixels:
// the view made black in light and white in dark, its content hidden, a
// column of the top at its left edge, where it holds nothing, is read a row
// for each of the device's pixels. At its upper edge the ground is the
// page's at full strength, in the theme-color; down the top it falls
// without a step; at its foot it is at most 0.08. The view is then given
// back as it was.
async function topLook(page) {
  const problems = await page.evaluate(topStyle)
  const given = await page.$eval(FILES, (view) => {
    const dark = matchMedia('(prefers-color-scheme: dark)').matches
    view.style.backgroundColor = dark ? 'rgb(255, 255, 255)' : 'rgb(0, 0, 0)'
    for (const child of view.children) child.style.visibility = 'hidden'
    const top = document.querySelector('[data-testid=top]').getBoundingClientRect()
    const meta = [...document.querySelectorAll('meta[name=theme-color]')].find((each) => !each.media || matchMedia(each.media).matches)
    return { dark, y: top.top, height: top.height, ground: window.e2e.colour('background'), themeColour: meta?.content ?? '' }
  })
  await frames(page)
  const picture = await page.screenshot({ clip: { x: 1, y: given.y, width: 4, height: given.height }, encoding: 'base64' })
  await page.$eval(FILES, (view) => {
    view.style.removeProperty('background-color')
    for (const child of view.children) child.style.removeProperty('visibility')
  })
  const rows = await page.evaluate(rowsOf, picture)
  const mean = (colour) => (colour[0] + colour[1] + colour[2]) / 3
  const ground = mean(given.ground.match(/\d+/g).map(Number))
  const alpha = rows.map((row) => (given.dark ? (255 - mean(row)) / (255 - ground) : mean(row) / ground))
  const themeColour = given.themeColour.match(/^#(..)(..)(..)$/)?.slice(1).map((each) => parseInt(each, 16)) ?? null
  const at = (value) => Math.round(value * 1000) / 1000
  if (alpha[0] < 0.98) problems.push(`the ground at the top's upper edge is ${at(alpha[0])} of its strength`)
  if (!themeColour || rows[0].some((value, index) => Math.abs(value - themeColour[index]) > 2)) problems.push(`the top's upper edge is ${rows[0].map(Math.round).join(', ')}, where the theme-color is ${themeColour}`)
  const step = alpha.findIndex((value, row) => row > 0 && (value > alpha[row - 1] + 0.02 || alpha[row - 1] - value > 0.1))
  if (step > 0) problems.push(`the ground steps at row ${step} of ${alpha.length}, from ${at(alpha[step - 1])} to ${at(alpha[step])}`)
  if (alpha.at(-1) > 0.08) problems.push(`the ground at the top's foot is ${at(alpha.at(-1))}, where it is at most 0.08`)
  return problems
}

// Shift+Tab from the last control of the view until the focus leaves it,
// and each stop inside it, two frames after the press: its box from the
// top's lower edge and from the view's foot; and how many scroll positions
// the App set on the way.
async function tabBack(page) {
  await page.$eval(FILES, (view) => {
    view.scrollTop = view.scrollHeight
    ;[...view.querySelectorAll('a[href], button')].at(-1).focus({ preventScroll: true })
  })
  await frames(page)
  const before = await page.evaluate(() => window.__scrolled)
  const stops = []
  for (let press = 0; press < 80; press += 1) {
    await page.keyboard.down('Shift')
    await page.keyboard.press('Tab')
    await page.keyboard.up('Shift')
    await frames(page)
    const stop = await page.evaluate((selector) => {
      const focused = document.activeElement
      const scroller = document.querySelector(selector)
      if (!focused || !scroller.contains(focused)) return null
      const box = focused.getBoundingClientRect()
      return { name: (focused.getAttribute('aria-label') ?? focused.textContent).trim().slice(0, 24), below: Math.round((box.top - window.e2e.topEdge()) * 10) / 10, foot: Math.round((scroller.getBoundingClientRect().bottom - box.bottom) * 10) / 10 }
    }, FILES)
    if (!stop) break
    stops.push(stop)
  }
  const after = await page.evaluate(() => window.__scrolled)
  const left = await page.evaluate(() => document.activeElement?.dataset.testid ?? document.activeElement?.id ?? null)
  return { stops: stops.length, hidden: stops.filter((stop) => stop.below < -0.5 || stop.foot < -0.5), moved: after - before, left }
}

// Waits until the view, or the reader, stands in the state given, by the
// part it draws.
const viewIs = (page, part) => page.waitForSelector(`${FILES} [data-testid=${part}]`, { timeout: 15000 })
const readerIs = (page, part) => page.waitForSelector(`${READER} [data-testid=${part}]`, { timeout: 15000 })

// The way back from the reader, or Escape, and the row where it stood.
async function backToRow(app, id, how) {
  if (how === 'escape') await app.page.keyboard.press('Escape')
  else await app.press('#back-to-conversation')
  await app.page.waitForSelector(FILES)
  await sleep(SETTLED)
  return app.page.evaluate(linkAt, id)
}

// 1. A dozen files, the view and its rules, and each kind opened and back.
async function walk(server, mode, samples) {
  const where = whereOf(server, mode)
  const phone = mode.size === 'phone'
  const app = await open(server, mode, { outputs: await outputsOf(samples, [...DOZEN, ...HIDDEN]) })
  const { page, context, served } = app
  try {
    // The top, and its control.
    const control = await page.evaluate(() => {
      const folder = document.querySelector('#open-files')
      const gear = document.querySelector('#open-settings')
      const [box, beside] = [folder.getBoundingClientRect(), gear.getBoundingClientRect()]
      return { name: folder.getAttribute('aria-label'), size: [Math.round(box.width), Math.round(box.height)], before: Math.abs(box.right - beside.left) <= 0.5 && Math.abs(box.top - beside.top) <= 0.5 }
    })
    record(`${where}: the conversation's top has the folder control, named Files, a target of 44 at the gear's left`, control.name === WORDS.open && control.size.join(' ') === '44 44' && control.before, JSON.stringify(control))
    await audited(app, mode, 'the conversation\'s top with its folder control')
    await shoot(app, mode, 'top-files-control')

    await app.files()
    const held = await page.evaluate(viewHolds)
    const meant = DOZEN.map(([path]) => nameOf(path))
    const folders = Object.fromEntries(DOZEN.filter(([path]) => path.includes('/')).map(([path]) => [nameOf(path), WORDS.folder(path.split('/').slice(0, -1).join('/'))]))
    record(`${where}: the folder control opens the Files view, a view of the frame of its own with the way back in its top, its title focused, each file a row under the day it was last changed on, newest first, its folder where it lies in one`,
      held.shown && !held.conversation && held.title === WORDS.title && held.focus === 'files-title' && held.back.join(' / ') === `${WORDS.back} / ${WORDS.backShort}` &&
        JSON.stringify(held.rows.map((row) => row.name)) === JSON.stringify(meant) && held.days.length >= 3 && held.days.length <= 6 && held.days[0] === 'Today' &&
        held.rows.every((row) => row.folder === (folders[row.name] ?? null)),
      JSON.stringify(held))
    const facts = Object.fromEntries(held.rows.map((row) => [row.name, row.facts.split(' · ').slice(0, 2).join(' · ')]))
    record(`${where}: each row says its file's type and size as a card says them, and the time it was last changed`,
      facts['plan.md'] === `Markdown · ${Buffer.byteLength(PLAN)} bytes` && facts['map.png'].startsWith('PNG image · ') && facts['fares.csv'].startsWith('CSV · ') && facts['tickets.pdf'].startsWith('PDF · ') && facts['packing.txt'].startsWith('Text · ') &&
        held.rows.every((row) => /^.+ · .+ · \d\d:\d\d$/.test(row.facts)),
      JSON.stringify(facts))
    const docx = held.rows.find((row) => row.name === 'itinerary.docx')
    const scan = held.rows.find((row) => row.name === 'scan.png')
    record(`${where}: a file the server would not serve is no link, and says why: a document no browser draws, and a picture that cannot be read`,
      docx.link === null && docx.refused === WORDS.unsupported && docx.facts.startsWith('File · ') && scan.link === null && scan.refused === WORDS.unreadable &&
        held.rows.filter((row) => row.link === null).length === 2 && versioned(held.rows.find((row) => row.name === 'plan.md').link, 'plan.md'),
      JSON.stringify({ docx, scan }))
    const look = await page.evaluate(rowsLook)
    record(`${where}: each row is an item of a card, its link from the row's start to its delete control and 44 tall at the least, its name in the title's size and weight, its lines in grey in the small size, its control a round target of 44 at its end; each day's heading in the small size and the heading's weight`, look.length === 0, look.join(' | '))
    await audited(app, mode, 'the Files view with a dozen files')
    await shoot(app, mode, 'files', { desktop: true })

    // The rules of under-the-top.mjs over the view.
    const start = await page.evaluate(atStart, FILES)
    record(`${where}: at the view's start its first content stands wholly below the top, and its scroller reaches up beneath the top`, start.gap >= 0 && start.reach <= 0.5, JSON.stringify(start))
    const top = await topLook(page)
    record(`${where}: over the view the top draws no ground of its own; its ground, read from pixels, is the page's at full strength in the theme-color at its upper edge, falls without a step, and is at most 0.08 at its foot`, top.length === 0, top.join(' | '))
    if (phone) {
      const crossing = await page.evaluate(underTheTop, FILES, `[data-output="${idOf('packing.txt')}"]`)
      record(`${where}: scrolled, a row crosses the top's lower edge and is stacked beneath the top there`, crossing.crosses && crossing.stacked, JSON.stringify(crossing))
      await sleep(SETTLED)
      await audited(app, mode, 'the Files view scrolled under the top')
    }
    const walked = await tabBack(page)
    record(`${where}: Tab backwards from the end of the view leaves every stop, each row's link and delete control, wholly below the top, placed by the browser with no view moved by the App, and goes on to the way back in the top`,
      walked.stops === DOZEN.length * 2 - 3 && walked.hidden.length === 0 && walked.moved === 0 && walked.left === 'back-to-conversation', JSON.stringify(walked))

    // A row whose file cannot be opened, in view, the focus on none.
    await page.evaluate(() => document.activeElement?.blur())
    await page.$eval(FILES, (view) => (view.scrollTop = 0))
    await page.evaluate(() => {
      const scroller = document.querySelector('main[data-testid=files-view]')
      const row = [...scroller.querySelectorAll('[data-testid=file-row]')].find((each) => each.querySelector('[data-testid=file-row-name]').textContent.trim() === 'itinerary.docx')
      scroller.scrollTop += row.getBoundingClientRect().top - (scroller.getBoundingClientRect().top + scroller.clientHeight / 3)
    })
    await sleep(SETTLED)
    await shoot(app, mode, 'files-unopenable')

    // Markdown and text, in the reader and back, the row where it stood.
    for (const [file, part] of [['plan.md', 'reader-document'], ['packing.txt', 'reader-text']]) {
      const id = idOf(file)
      for (const how of phone ? ['control'] : ['control', 'escape']) {
        await page.evaluate(linkToMiddle, id)
        await sleep(SETTLED)
        const stood = await page.evaluate(linkAt, id)
        await app.press(`${FILES} [data-output="${id}"]`)
        await readerIs(page, part)
        await sleep(SETTLED)
        const reader = await page.evaluate(() => ({
          title: document.querySelector('[data-testid=reader-title]')?.textContent.trim(),
          back: [document.querySelector('#back-to-conversation').getAttribute('aria-label'), document.querySelector('#back-to-conversation').textContent.trim()],
          files: Boolean(document.querySelector('main[data-testid=files-view]')),
        }))
        const back = await backToRow(app, id, how)
        record(`${where}: ${file}'s row opens it in the reader, whose way back is named for the view, and ${how === 'escape' ? 'Escape' : 'the way back'} returns to the view, the row where it stood with the focus on its link`,
          reader.title === file && reader.back.join(' / ') === `${WORDS.backToFiles} / ${WORDS.backToFilesShort}` && !reader.files && back && Math.abs(back.top - stood.top) <= 1 && back.focused,
          JSON.stringify({ reader, stood, back }))
      }
    }
    await audited(app, mode, 'the Files view, back from the reader')

    // A picture, in the viewer, and its close.
    const map = idOf('map.png')
    await page.evaluate(linkToMiddle, map)
    await sleep(SETTLED)
    await app.press(`${FILES} [data-output="${map}"]`)
    await page.waitForSelector('[data-testid=picture-viewer][open]')
    await page.waitForFunction(() => document.querySelector('[data-testid=picture-viewer] img')?.complete && document.querySelector('[data-testid=picture-viewer] img').naturalWidth > 0, { timeout: 15000 })
    await sleep(SETTLED)
    const viewing = await page.evaluate(() => ({ name: document.querySelector('[data-testid=viewer-name]')?.textContent.trim(), files: Boolean(document.querySelector('main[data-testid=files-view]')) }))
    if (phone) await app.press('[data-testid=viewer-close]')
    else await page.keyboard.press('Escape')
    await page.waitForFunction(() => !document.querySelector('[data-testid=picture-viewer]').open)
    await sleep(SETTLED)
    const closed = await page.evaluate(linkAt, map)
    record(`${where}: a picture's row opens it in the viewer, over the view, and its close gives the focus back to the row's link`,
      viewing.name === 'map.png' && viewing.files && closed?.focused, JSON.stringify({ viewing, closed }))

    // A PDF, to the share sheet on a phone, and a new tab on a desktop.
    const tickets = idOf('tickets.pdf')
    if (phone) {
      await page.evaluate(linkToMiddle, tickets)
      await sleep(SETTLED)
      await app.press(`${FILES} [data-output="${tickets}"]`)
      await page.waitForFunction(() => window.__shared.length === 1, { timeout: 5000 })
      const shared = await page.evaluate(() => window.__shared)
      record(`${where}: a PDF's row hands the file to the share sheet, as a file of its name and type, and the view stays`,
        shared[0]?.[0]?.name === 'tickets.pdf' && shared[0]?.[0]?.type === 'application/pdf' && (await page.evaluate(viewHolds)).shown, JSON.stringify(shared))
    } else {
      const tab = context.waitForTarget((target) => versioned(target.url().replace(served.url, ''), 'tickets.pdf'), { timeout: 5000 })
      await page.evaluate(linkToMiddle, tickets)
      await sleep(SETTLED)
      await app.press(`${FILES} [data-output="${tickets}"]`)
      const opened = await tab
      await sleep(SETTLED)
      await (await opened.page())?.close()
      record(`${where}: on a fine pointer a PDF's row opens it in a new tab, and the view stays`, (await page.evaluate(viewHolds)).shown && (await page.evaluate(() => window.__shared.length)) === 0, '')
    }

    // Back to the conversation, the focus on the folder control.
    for (const how of phone ? ['control'] : ['control', 'escape']) {
      if (how === 'escape') {
        await app.files()
        await page.keyboard.press('Escape')
      } else await app.press('#back-to-conversation')
      await page.waitForSelector(CONVERSATION)
      await sleep(SETTLED)
      const back = await page.evaluate(() => ({ focused: document.activeElement?.id, files: Boolean(document.querySelector('main[data-testid=files-view]')) }))
      record(`${where}: ${how === 'escape' ? 'Escape' : 'the way back'} returns from the view to the conversation, with the focus on the folder control`, back.focused === 'open-files' && !back.files, JSON.stringify(back))
    }
  } catch (error) {
    record(`${where}: the Files view, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// 1b. A file the server cannot read, beside one it can.
async function unread(server, mode, samples) {
  const where = whereOf(server, mode)
  const listed = await outputsOf(samples, [['plan.md', 'plan.md', 3], ['Florence/bookings.md', 'day-1.md', 9], ['map.png', 'map.png', 20]])
  listed[1].unreadable = true
  const app = await open(server, mode, { outputs: listed })
  const { page } = app
  try {
    await app.files()
    const held = await page.evaluate(viewHolds)
    const row = held.rows[1]
    record(`${where}: a file the server cannot read is listed with its size and its time, no link, saying that the server cannot read it`,
      held.rows.length === 3 && row.name === 'bookings.md' && row.link === null && row.refused === WORDS.notRead && row.facts.startsWith('File · '), JSON.stringify(held.rows))
    const look = await page.evaluate(rowsLook)
    record(`${where}: and its row is drawn as the others are`, look.length === 0, look.join(' | '))
    await audited(app, mode, 'the Files view with a file the server cannot read')
    await page.evaluate(() => document.activeElement?.blur())
    await shoot(app, mode, 'files-not-read')
    await app.press(`${FILES} #file-${idOf('Florence/bookings.md')}-delete`)
    await page.waitForSelector(`${FILES} [data-testid=file-ask]`)
    await sleep(SETTLED)
    await app.press(`${FILES} [data-testid=file-confirm]`)
    await page.waitForFunction(() => document.querySelectorAll('[data-testid=file-row]').length === 2, { timeout: 15000 })
    record(`${where}: and it is deleted as any other file is`, !(await app.listed()).includes('Florence/bookings.md'), '')
  } catch (error) {
    record(`${where}: a file the server cannot read, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// 2. More files than a page holds, reached at the list's foot.
async function paging(server, mode, samples) {
  const where = whereOf(server, mode)
  const many = Array.from({ length: PAGE + 5 }, (_, at) => [`week/day-${String(at).padStart(2, '0')}.md`, 'day-1.md', at + 1])
  const app = await open(server, mode, { outputs: await outputsOf(samples, many) })
  const { page } = app
  try {
    await app.files()
    const first = await page.evaluate(viewHolds)
    await app.press(`${FILES} [data-testid=files-older]`)
    await page.waitForFunction((count) => document.querySelectorAll('[data-testid=file-row]').length === count, { timeout: 15000 }, PAGE + 5)
    await sleep(SETTLED)
    const all = await page.evaluate(viewHolds)
    record(`${where}: a page of ${PAGE} files, newest first, and the control at the list's foot reads the ${5} older after them, once each, and is gone with none left`,
      first.rows.length === PAGE && first.older === WORDS.older && JSON.stringify(all.rows.map((row) => row.name)) === JSON.stringify(many.map(([path]) => nameOf(path))) && all.older === null,
      JSON.stringify({ first: first.rows.length, older: first.older, all: all.rows.length, foot: all.older }))
    await audited(app, mode, 'the Files view with its older files')
  } catch (error) {
    record(`${where}: more files than a page, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// 3. On the stub alone: loading, failed and empty.
async function states(server, mode, samples) {
  const where = whereOf(server, mode)
  const app = await open(server, mode, { outputs: await outputsOf(samples, DOZEN.slice(0, 3)) })
  const { page, served } = app
  try {
    let release = () => {}
    served.stub.readOutputs((read) => new Promise((resolve) => (release = () => resolve(read.answer()))))
    await app.press('#open-files')
    await viewIs(page, 'files-loading')
    await sleep(SETTLED)
    const loading = await page.evaluate(viewHolds)
    const spinner = await page.$eval(`${FILES} [data-testid=files-loading]`, (said) => ({ spinner: Boolean(said.querySelector('[data-slot=spinner]')), colour: getComputedStyle(said).color === window.e2e.colour('muted-foreground') }))
    record(`${where}: while the list arrives the view says so beside the kit's spinner, in grey, in its outcome, a status, its title focused`,
      loading.loading === WORDS.loading && loading.outcome === 'status' && loading.focus === 'files-title' && spinner.spinner && spinner.colour && loading.rows.length === 0, JSON.stringify({ loading, spinner }))
    await audited(app, mode, 'the Files view while its list arrives')
    await shoot(app, mode, 'files-loading')
    release()
    await viewIs(page, 'file-row')
    record(`${where}: once the held list is let go, its rows are drawn and the loading's sentence is gone`, (await page.evaluate(viewHolds)).loading === null, '')

    for (const how of ['fail', 'drop']) {
      await app.press('#back-to-conversation')
      await page.waitForSelector(CONVERSATION)
      // Chrome sends a request again on a dropped connection it kept alive,
      // so the drop is scripted for every read until the failure is shown,
      // and the scripts left over answer.
      let dropping = how === 'drop'
      if (how === 'fail') {
        served.stub.readOutputs((read) => read.fail())
        refuse(500, '/api/outputs')
      } else {
        for (let each = 0; each < 12; each += 1) served.stub.readOutputs((read) => (dropping ? read.drop() : read.answer()))
        refuse('net::ERR_EMPTY_RESPONSE', '/api/outputs')
      }
      await app.press('#open-files')
      await viewIs(page, 'files-failed')
      await sleep(SETTLED)
      const failed = await page.evaluate(viewHolds)
      const alert = await page.$eval(`${FILES} [data-testid=files-failed]`, (band) => ({ role: band.getAttribute('role'), fill: getComputedStyle(band).backgroundColor === window.e2e.colour('destructive-subtle'), retry: band.querySelector('button')?.textContent.trim() }))
      record(`${where}: a list ${how === 'fail' ? 'refused with a 500' : 'whose connection was dropped'} says it could not be read, an alert on the destructive band, with Retry`,
        failed.failed === WORDS.failed && alert.role === 'alert' && alert.fill && alert.retry === WORDS.retry && failed.rows.length === 0, JSON.stringify({ failed, alert }))
      if (how === 'fail') {
        await audited(app, mode, 'the Files view whose list could not be read')
        await shoot(app, mode, 'files-failed')
      }
      dropping = false
      served.stub.state.outputs = []
      await app.press(`${FILES} [data-testid=files-failed] button`)
      await viewIs(page, 'files-empty')
      await sleep(SETTLED)
      const empty = await page.evaluate(viewHolds)
      record(`${where}: Retry reads the list again, and with no file yet the view says what will appear there, in its outcome, a status, the focus on its title`,
        empty.empty === WORDS.empty && empty.failed === null && empty.outcome === 'status' && empty.focus === 'files-title', JSON.stringify(empty))
      if (how === 'fail') {
        await audited(app, mode, 'the Files view with no file yet')
        await shoot(app, mode, 'files-empty')
      }
      served.stub.state.outputs = await outputsOf(samples, DOZEN.slice(0, 3))
    }
  } catch (error) {
    record(`${where}: the Files view's states, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// 4. A file gone since the list was read.
async function goneSince(server, mode, samples) {
  const where = whereOf(server, mode)
  const app = await open(server, mode, { outputs: await outputsOf(samples, DOZEN.slice(0, 3)) })
  const { page, served } = app
  try {
    await app.files()
    await served.outputGone('plan.md')
    refuse(410, addressOf('plan.md'))
    await app.press(`${FILES} [data-output="${idOf('plan.md')}"]`)
    await readerIs(page, 'reader-gone')
    await sleep(SETTLED)
    const said = await page.$eval(`${READER} [data-testid=reader-gone] [data-slot=alert-description]`, (each) => each.textContent.trim())
    record(`${where}: a file gone since the list was read opens in the reader as a file the server no longer has`, said === WORDS.gone('plan.md'), said)
    await backToRow(app, idOf('plan.md'), 'control')
  } catch (error) {
    record(`${where}: a file gone since the list was read, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// 4b. A PDF and a picture, each opened, written again and opened again.
async function rewritten(server, mode, samples) {
  const where = whereOf(server, mode)
  const files = [['invoice.pdf', 'tickets.pdf', 5], ['map.png', 'map.png', 6]]
  const app = await open(server, mode, { outputs: await outputsOf(samples, files) })
  const { page, served } = app
  const opened = async () => {
    const shares = await page.evaluate(() => window.__shared.length)
    await app.press(`${FILES} [data-output="${idOf('invoice.pdf')}"]`)
    await page.waitForFunction((shares) => window.__shared.length === shares + 1, { timeout: 5000 }, shares)
    await app.press(`${FILES} [data-output="${idOf('map.png')}"]`)
    await page.waitForFunction(() => document.querySelector('[data-testid=picture-viewer][open] img')?.naturalWidth > 0, { timeout: 15000 })
    const seen = await page.evaluate(() => ({ shared: window.__shared.at(-1)[0].size, width: document.querySelector('[data-testid=picture-viewer] img').naturalWidth }))
    await app.press('[data-testid=viewer-close]')
    await page.waitForFunction(() => !document.querySelector('[data-testid=picture-viewer]').open)
    return seen
  }
  try {
    await app.files()
    const before = await opened()
    // The same second, a few milliseconds on, so that only the full time
    // tells the two apart.
    const again = (await outputsOf(samples, [['invoice.pdf', 'invoice.pdf', 0], ['map.png', 'small.png', 0]])).map((each) => ({ ...each, changed: app.changed[each.path] + 7 }))
    await served.outputsWritten(again)
    await app.press('#back-to-conversation')
    await app.files()
    const after = await opened()
    const [older, newer] = await Promise.all(['tickets.pdf', 'invoice.pdf'].map(async (name) => (await readFile(samples.at(name))).length))
    record(`${where}: a PDF and a picture written again at the same path are opened as they now are: the newer bytes to the share sheet, and the newer picture in the viewer`,
      before.shared === older && before.width === 900 && after.shared === newer && after.width === 60, JSON.stringify({ before, after, older, newer }))
  } catch (error) {
    record(`${where}: a file written again, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// Runs in the page: the question before a deletion, as it stands: the row
// it is under, its role and name, what it says, its answers, the control's
// state, and the focus.
function askHolds() {
  const ask = document.querySelector('[data-testid=file-ask]')
  const row = ask?.closest('[data-testid=file-row]')
  const control = row?.querySelector('[data-testid=file-delete]')
  return ask
    ? {
        row: row.querySelector('[data-testid=file-row-name]').textContent.trim(),
        role: ask.getAttribute('role'),
        named: document.getElementById(ask.getAttribute('aria-labelledby'))?.textContent.trim(),
        says: ask.querySelector('[data-testid=file-ask-says]')?.textContent.trim(),
        answers: [...ask.querySelectorAll('button')].map((button) => button.textContent.trim()),
        failure: ask.querySelector('[data-testid=file-not-deleted]')?.textContent.trim() ?? null,
        expanded: control.getAttribute('aria-expanded'),
        controls: control.getAttribute('aria-controls') === ask.id,
        focus: document.activeElement?.dataset.testid ?? null,
        fill: getComputedStyle(ask).backgroundColor === window.e2e.colour('sunken'),
      }
    : null
}
const focusedRow = (page) => page.evaluate(() => document.activeElement?.closest('[data-testid=file-row]')?.querySelector('[data-testid=file-row-name]')?.textContent.trim() ?? null)

// 5. Deleting.
async function deleting(server, mode, samples) {
  const where = whereOf(server, mode)
  const phone = mode.size === 'phone'
  const app = await open(server, mode, { outputs: await outputsOf(samples, DOZEN.slice(0, 5)) })
  const { page, served } = app
  const control = (name) => `${FILES} #file-${idOf(DOZEN.find(([path]) => nameOf(path) === name)[0])}-delete`
  try {
    await app.files()
    const named = await page.$eval(control('map.png'), (button) => button.getAttribute('aria-label'))
    await app.press(control('map.png'))
    await page.waitForSelector(`${FILES} [data-testid=file-ask]`)
    await sleep(SETTLED)
    const asked = await page.evaluate(askHolds)
    record(`${where}: the delete control, named by its file, asks first, under the row, on the sunken fill: a group named by its question, which names the file, saying that it will be permanently removed from the Workspace, its Delete focused`,
      named === WORDS.delete('map.png') && asked?.row === 'map.png' && asked.role === 'group' && asked.named === WORDS.ask('map.png') && asked.says === WORDS.says && JSON.stringify(asked.answers) === JSON.stringify([WORDS.yes, WORDS.cancel]) &&
        asked.expanded === 'true' && asked.controls && asked.focus === 'file-confirm' && asked.fill,
      JSON.stringify({ named, asked }))
    await audited(app, mode, 'the question before a deletion')
    await shoot(app, mode, 'files-delete-question')

    // Cancel, and Escape: the question put away, the file kept.
    for (const how of ['cancel', 'escape']) {
      if (how === 'escape') {
        await app.press(control('map.png'))
        await page.waitForSelector(`${FILES} [data-testid=file-ask]`)
        await sleep(SETTLED)
        await page.keyboard.press('Escape')
      } else await app.press(`${FILES} [data-testid=file-cancel]`)
      await page.waitForFunction(() => !document.querySelector('[data-testid=file-ask]'))
      await sleep(SETTLED)
      const after = await page.evaluate(() => ({ focus: document.activeElement?.dataset.testid, expanded: document.activeElement?.getAttribute('aria-expanded'), files: Boolean(document.querySelector('main[data-testid=files-view]')) }))
      const listed = await app.listed()
      record(`${where}: ${how === 'escape' ? 'Escape' : 'Cancel'} puts the question away, the focus back on the delete control, the view where it was, and the file kept`,
        after.focus === 'file-delete' && after.expanded === 'false' && after.files && listed.includes('map.png'), JSON.stringify({ after, listed }))
    }

    // A file found already gone is taken out as deleted.
    await served.outputGone('packing.txt')
    await app.press(control('packing.txt'))
    await page.waitForSelector(`${FILES} [data-testid=file-ask]`)
    await sleep(SETTLED)
    refuse(410, `/api/outputs/${encodeURIComponent('packing.txt')}`)
    await app.press(`${FILES} [data-testid=file-confirm]`)
    await page.waitForFunction(() => ![...document.querySelectorAll('[data-testid=file-row-name]')].some((each) => each.textContent.trim() === 'packing.txt'), { timeout: 15000 })
    await sleep(SETTLED)
    record(`${where}: a file found already gone is taken out of the view as deleted, with the focus on the row before, where it was the last`, (await focusedRow(page)) === 'day-1.md' && !(await page.evaluate(askHolds)), '')
    if (!phone) await audited(app, mode, 'the Files view after a file found gone')

    // Delete, while a reply is being written, held: the row out, the focus
    // on the next, and the file out of the Workspace.
    const reply = await served.presenting({ words: 'Writing the week up.', files: [], held: true })
    const answer = fetch(`${served.url}/api/messages`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: 'm-held', text: 'Write the week up.' }) }).then((given) => given.text())
    await reply.presented()
    try {
      await app.press(control('map.png'))
      await page.waitForSelector(`${FILES} [data-testid=file-ask]`)
      await sleep(SETTLED)
      await app.press(`${FILES} [data-testid=file-confirm]`)
      await page.waitForFunction(() => ![...document.querySelectorAll('[data-testid=file-row-name]')].some((each) => each.textContent.trim() === 'map.png'), { timeout: 15000 })
      await sleep(SETTLED)
      const next = await focusedRow(page)
      const listed = await app.listed()
      const status = (await fetch(`${served.url}${addressOf('map.png')}`)).status
      record(`${where}: Delete, while a reply is being written, takes the row out of the view and the file out of the Workspace, its bytes no longer served, with the focus on the next row`,
        next === 'day-1.md' && !listed.includes('map.png') && listed.length === 3 && status === 410, JSON.stringify({ next, listed, status }))
    } finally {
      await reply.land()
      await answer
    }
    await audited(app, mode, 'the Files view after a deletion')
  } catch (error) {
    record(`${where}: deleting a file, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// Runs in the page: whether the question stands whole in what is seen of
// the view, below the top.
function askSeen() {
  const box = document.querySelector('[data-testid=file-ask]').getBoundingClientRect()
  return { below: Math.round(box.top - window.e2e.topEdge()), above: Math.round(document.querySelector('main[data-testid=files-view]').getBoundingClientRect().bottom - box.bottom) }
}

// 5a. One question at a time: asked of the last row in view, then of the row
// above it, then of the one below again, each with the focus on its own
// Delete and the whole question in view.
async function oneQuestion(server, mode, samples) {
  const where = whereOf(server, mode)
  const app = await open(server, mode, { outputs: await outputsOf(samples) })
  const { page } = app
  try {
    await app.files()
    const names = DOZEN.map(([path]) => nameOf(path))
    // The last row wholly in view, its question to open past the view's
    // foot.
    const last = await page.evaluate(() => {
      const view = document.querySelector('main[data-testid=files-view]').getBoundingClientRect()
      return [...document.querySelectorAll('[data-testid=file-row]')].findLastIndex((row) => row.getBoundingClientRect().bottom <= view.bottom)
    })
    const asked = []
    for (const at of [last, last - 1, last]) {
      await app.press(`${FILES} #file-${idOf(DOZEN[at][0])}-delete`)
      await page.waitForFunction((name) => document.querySelector('[data-testid=file-ask]')?.closest('[data-testid=file-row]').querySelector('[data-testid=file-row-name]').textContent.trim() === name, { timeout: 5000 }, names[at])
      await sleep(SETTLED)
      const { row, focus } = await page.evaluate(askHolds)
      asked.push({ row, focus, focused: await focusedRow(page), ...(await page.evaluate(askSeen)) })
    }
    record(`${where}: asked of a row, of the row above it and of the first again, the one question is under the row asked, whole in view below the top, with the focus on its Delete`,
      last > 1 && asked.every((each, at) => each.row === names[[last, last - 1, last][at]] && each.focused === each.row && each.focus === 'file-confirm' && each.below >= 0 && each.above >= 0), JSON.stringify({ last, asked }))
    await app.press(`${FILES} [data-testid=file-cancel]`)
    await page.waitForFunction(() => !document.querySelector('[data-testid=file-ask]'))
    await sleep(SETTLED)
    const focus = await page.evaluate(() => document.activeElement?.dataset.testid)
    record(`${where}: Cancel gives the focus back to the delete control of the row last asked`, focus === 'file-delete' && (await focusedRow(page)) === names[last], focus)
  } catch (error) {
    record(`${where}: one question at a time, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// 5b. On the stub alone: a deletion held, refused and dropped, kept, with
// Retry.
async function deleteFails(server, mode, samples) {
  const where = whereOf(server, mode)
  const app = await open(server, mode, { outputs: await outputsOf(samples, DOZEN.slice(0, 3)) })
  const { page, served } = app
  const plan = `${FILES} #file-${idOf('plan.md')}-delete`
  try {
    await app.files()
    // A deletion held: the focus where it was, every control held, Escape
    // doing nothing; then refused, the focus on Retry.
    await app.press(plan)
    await page.waitForSelector(`${FILES} [data-testid=file-ask]`)
    await sleep(SETTLED)
    let let_ = () => {}
    served.stub.deleteOutput((deletion) => new Promise((resolve) => (let_ = () => resolve(deletion.fail()))))
    refuse(500, addressOf('plan.md'))
    await app.press(`${FILES} [data-testid=file-confirm]`)
    await page.waitForSelector(`${FILES} [data-testid=file-confirm][aria-disabled=true]`)
    await sleep(SETTLED)
    await page.keyboard.press('Escape')
    await sleep(SETTLED)
    const held = await page.evaluate(() => ({
      asking: document.querySelector('[data-testid=file-ask]')?.closest('[data-testid=file-row]').querySelector('[data-testid=file-row-name]').textContent.trim() ?? null,
      focus: document.activeElement?.dataset.testid ?? null,
      says: document.querySelector('[data-testid=file-confirm]')?.textContent.trim(),
      controls: [...document.querySelectorAll('main[data-testid=files-view] :is([data-testid=file-delete], [data-testid=file-confirm], [data-testid=file-cancel])')].map((control) => `${control.getAttribute('aria-disabled')} ${control.disabled}`),
    }))
    record(`${where}: while a file is being deleted the focus stays on its Delete, which says so, every row's delete control and both answers are held by aria-disabled, and Escape leaves neither the question nor the view`,
      held.asking === 'plan.md' && held.focus === 'file-confirm' && held.says === WORDS.deleting && held.controls.length === 5 && held.controls.every((each) => each === 'true false'), JSON.stringify(held))
    await audited(app, mode, 'the question while its file is being deleted')
    let_()
    await page.waitForSelector(`${FILES} [data-testid=file-not-deleted]`, { timeout: 15000 })
    await sleep(SETTLED)
    const refusedNow = await page.evaluate(askHolds)
    record(`${where}: a deletion that failed leaves the focus on Retry`, refusedNow?.focus === 'file-confirm' && refusedNow.answers[0] === WORDS.retry, JSON.stringify(refusedNow))
    await app.press(`${FILES} [data-testid=file-cancel]`)
    await page.waitForFunction(() => !document.querySelector('[data-testid=file-ask]'))
    for (const how of ['fail', 'drop']) {
      await app.press(plan)
      await page.waitForSelector(`${FILES} [data-testid=file-ask]`)
      await sleep(SETTLED)
      // As a read is dropped: every attempt Chrome makes, until the failure
      // is shown, and those left over answer.
      let dropping = how === 'drop'
      if (how === 'fail') {
        served.stub.deleteOutput((deletion) => deletion.fail())
        refuse(500, `/api/outputs/${encodeURIComponent('plan.md')}`)
      } else {
        for (let each = 0; each < 12; each += 1) served.stub.deleteOutput((deletion) => (dropping ? deletion.drop() : deletion.answer()))
        refuse('net::ERR_EMPTY_RESPONSE', `/api/outputs/${encodeURIComponent('plan.md')}`)
      }
      await app.press(`${FILES} [data-testid=file-confirm]`)
      await page.waitForSelector(`${FILES} [data-testid=file-not-deleted]`, { timeout: 15000 })
      await sleep(SETTLED)
      dropping = false
      const failed = await page.evaluate(askHolds)
      const listed = await app.listed()
      record(`${where}: a deletion ${how === 'fail' ? 'refused with a 500' : 'whose connection was dropped'} keeps the row, its question saying why, an alert, with Retry`,
        failed?.row === 'plan.md' && failed.failure === (how === 'fail' ? WORDS.notDeleted('plan.md') : WORDS.unreachable('plan.md')) && failed.answers[0] === WORDS.retry && listed.includes('plan.md'),
        JSON.stringify({ failed, listed }))
      await audited(app, mode, `the question before a deletion that ${how === 'fail' ? 'was refused' : 'got no answer'}`)
      if (how === 'fail') {
        await app.press(`${FILES} [data-testid=file-confirm]`)
        await page.waitForFunction(() => ![...document.querySelectorAll('[data-testid=file-row-name]')].some((each) => each.textContent.trim() === 'plan.md'), { timeout: 15000 })
        record(`${where}: Retry deletes it, and the row leaves`, !(await app.listed()).includes('plan.md'), '')
        served.stub.state.outputs.push(...(await outputsOf(samples, [DOZEN[0]])))
        await app.press('#back-to-conversation')
        await app.files()
      } else {
        await app.press(`${FILES} [data-testid=file-cancel]`)
      }
    }
  } catch (error) {
    record(`${where}: a deletion that does not take, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// 6. A card of the conversation for a file deleted in the view.
async function cardGone(server, mode, samples) {
  const where = whereOf(server, mode)
  const [output] = await outputsOf(samples, [['week.md', 'plan.md', 2]])
  const week = fileObject('a1b2c3d4e5f60718', 'week.md', 'text/markdown', Buffer.byteLength(PLAN))
  const t = Date.now()
  const messages = [
    { id: 'm1', sender: 'user', text: 'Write the week up, please.', time: new Date(t - 6 * 60000).toISOString() },
    { id: null, sender: 'agent', text: 'Here is the week, written up.', time: new Date(t - 5 * 60000).toISOString(), files: [week] },
  ]
  // The stub serves the card from the bytes it lists under outputs/, as the
  // real server keeps a presented file in a folder of its own ID there.
  const app = await open(server, mode, { messages, files: { [week.id]: output.at }, outputs: server.scripted ? [output] : [] })
  const { page } = app
  try {
    await app.files()
    const row = await page.evaluate(() => [...document.querySelectorAll('[data-testid=file-row]')].map((each) => each.querySelector('[data-testid=file-row-name]').textContent.trim()))
    await app.press(`${FILES} [data-testid=file-delete]`)
    await page.waitForSelector(`${FILES} [data-testid=file-ask]`)
    await sleep(SETTLED)
    await app.press(`${FILES} [data-testid=file-confirm]`)
    await viewIs(page, 'files-empty')
    await app.press('#back-to-conversation')
    await page.waitForSelector(CONVERSATION)
    await sleep(SETTLED)
    refuse(410, `/api/files/${week.id}`)
    await app.press(`[data-testid=file-document][data-card="${week.id}"]`)
    await readerIs(page, 'reader-gone')
    await sleep(SETTLED)
    const said = await page.$eval(`${READER} [data-testid=reader-gone] [data-slot=alert-description]`, (each) => each.textContent.trim())
    record(`${where}: the card of a presented file deleted in the view opens as a file the server no longer has`, JSON.stringify(row) === JSON.stringify(['week.md']) && said === WORDS.gone('week.md'), JSON.stringify({ row, said }))
  } catch (error) {
    record(`${where}: a card of a file deleted, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// 7. On the real server alone: the list read again on another device, as a
// reply that presents a file ends, and as a file is deleted.
async function fresh(server, mode, samples) {
  const where = whereOf(server, mode)
  if (server.scripted) return
  const app = await open(server, mode, { outputs: await outputsOf(samples, DOZEN.slice(0, 3)) })
  const { page, served } = app
  let other = null
  try {
    other = await openedIn(await chrome.browser.createBrowserContext(), served, server, mode, 2)
    await app.files()
    await other.files()
    const presenting = await served.presenting({ words: 'The fares, as a table.', files: [samples.at('fares.csv')] })
    const answer = fetch(`${served.url}/api/messages`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: 'm-fares', text: 'Write the fares down.' }) }).then((given) => given.text())
    await presenting.presented()
    await answer
    await page.waitForFunction(() => [...document.querySelectorAll('[data-testid=file-row-name]')].some((each) => each.textContent.trim() === 'fares.csv'), { timeout: 15000 })
    record(`${where}: the view reads its list again as a reply that presents a file ends, and shows the file at its top`,
      (await page.evaluate(viewHolds)).rows[0]?.name === 'fares.csv', JSON.stringify((await page.evaluate(viewHolds)).rows.map((row) => row.name)))
    await other.press(`${FILES} #file-${idOf('plan.md')}-delete`)
    await other.page.waitForSelector(`${FILES} [data-testid=file-ask]`)
    await sleep(SETTLED)
    await other.press(`${FILES} [data-testid=file-confirm]`)
    await page.waitForFunction(() => ![...document.querySelectorAll('[data-testid=file-row-name]')].some((each) => each.textContent.trim() === 'plan.md'), { timeout: 15000 })
    record(`${where}: a file deleted on another device leaves this device's view, which reads its list again at the notice`, true, '')
    // And while a file of the view stands in the reader.
    await app.press(`${FILES} [data-output="${idOf('Florence/days/day-2.md')}"]`)
    await readerIs(page, 'reader-document')
    const again = page.waitForResponse((response) => new URL(response.url()).pathname === '/api/outputs', { timeout: 15000 })
    await other.press(`${FILES} #file-${idOf('map.png')}-delete`)
    await other.page.waitForSelector(`${FILES} [data-testid=file-ask]`)
    await sleep(SETTLED)
    await other.press(`${FILES} [data-testid=file-confirm]`)
    await again
    const back = await backToRow(app, idOf('Florence/days/day-2.md'), 'control')
    const left = (await page.evaluate(viewHolds)).rows.map((row) => row.name)
    record(`${where}: a file deleted on another device while one of the view is in the reader is gone from the view on the way back, the focus on the row that was opened`,
      JSON.stringify(left) === JSON.stringify(['fares.csv', 'day-2.md']) && back?.focused, JSON.stringify({ left, back }))
  } catch (error) {
    record(`${where}: the list read again at a notice, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await other?.context.close().catch(() => {})
    await app.close()
  }
}

// 7b. On the real server alone: more files than a page, all changed within
// one second, every page read, and one deleted.
async function oneSecond(server, mode, samples) {
  const where = whereOf(server, mode)
  if (server.scripted) return
  const second = Math.floor(Date.now() / 1000) * 1000 - 60000
  // Two to a millisecond, whose order their IDs alone tell.
  const many = (await outputsOf(samples, Array.from({ length: PAGE + 20 }, (_, at) => [`day-${String(at).padStart(2, '0')}.md`, 'day-1.md', 0]))).map((each, at) => ({ ...each, changed: second + Math.floor(at / 2) }))
  const app = await open(server, mode, { outputs: many })
  const { page } = app
  try {
    await app.files()
    await app.press(`${FILES} [data-testid=files-older]`)
    await page.waitForFunction((count) => document.querySelectorAll('[data-testid=file-row]').length === count, { timeout: 15000 }, many.length)
    const names = () => page.evaluate(() => [...document.querySelectorAll('[data-testid=file-row-name]')].map((each) => each.textContent.trim()))
    const before = await names()
    await app.press(`${FILES} #file-${idOf(before[1])}-delete`)
    await page.waitForSelector(`${FILES} [data-testid=file-ask]`)
    await sleep(SETTLED)
    const again = page.waitForResponse((response) => new URL(response.url()).pathname === '/api/outputs' && response.request().method() === 'GET', { timeout: 15000 })
    await app.press(`${FILES} [data-testid=file-confirm]`)
    await again
    await sleep(SETTLED)
    const after = await names()
    record(`${where}: ${many.length} files of one second, every page read and one deleted: the list is read again at the deletion's notice, and the ${many.length - 1} left are listed, once each, in their order`,
      before.length === many.length && JSON.stringify(after) === JSON.stringify(before.filter((_, at) => at !== 1)), JSON.stringify({ before: before.length, after: after.length }))
  } catch (error) {
    record(`${where}: files of one second, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// Each journey, at every size unless it names its own, and, for one the
// real server cannot make happen, why: it runs on the stub alone.
const JOURNEYS = [
  { run: walk },
  { run: unread, sizes: ['phone'] },
  { run: paging, sizes: ['phone'] },
  { run: states, stubAlone: 'the stub holds a read while the list arrives for as long as the drive asks, and a read refused with a 500 or dropped is a fault' },
  { run: goneSince },
  { run: rewritten, sizes: ['phone'] },
  { run: deleting },
  { run: oneQuestion },
  { run: deleteFails, stubAlone: 'a deletion refused with a 500 or dropped is a fault, which the real server makes only when the file system refuses' },
  { run: cardGone, sizes: ['phone'] },
  { run: fresh, sizes: ['desktop'] },
  { run: oneSecond, sizes: ['phone'] },
]

// The run, once every step above is defined.
try {
  const samples = await makeSamples()
  console.log('on the real server alone: fresh and oneSecond, since the stub keeps no stream of notices')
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
