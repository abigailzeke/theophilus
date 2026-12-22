// The end-to-end test of the reader, slice E of v0.2.0: the built App,
// against each server of servers.mjs, the stub and then the real server, in
// headless Chrome, at a phone's size, 390 by 844 points at a scale of 3,
// and at a desktop's, 1280 by 800, each in light and in dark. Every file is
// made here for the purpose: a plan of a week of nobody's, a packing list,
// a document past the reader's limit, and pictures drawn on a canvas. Each
// journey runs against every server that can make it happen; one that
// needs the stub's script runs on the stub alone, and JOURNEYS says why.
//
// 1. A Markdown file and a text file, each from its card to the reader and
//    back. The card stands mid-screen; a tap or a click opens the reader,
//    a fourth view of the frame, with the way back in the top and, once
//    the file's bytes are read, the share control at the row's end. On the
//    stub alone, its bytes held, the reader says that they are arriving.
//    It draws them when they come, read once. The Markdown is drawn whole by the replies' renderer, its
//    headings, list, table, code and quotation in the theme's look; a
//    relative link is its words, a link to a heading takes the reader to
//    it, a relative picture is its alternative text, and a remote picture,
//    an absolute link and raw HTML are drawn as a reply draws them. The
//    text is drawn as its text, wrapped, in the theme's face for code. The
//    share control hands the bytes read to the share sheet on a phone, with
//    nothing fetched again, and opens a new tab on a desktop. The way back,
//    and on a desktop Escape, returns to the conversation with the card
//    where it stood and the focus on it, and an opening after it reads the
//    file afresh: nothing of it was kept.
// 2. The rules of under-the-top.mjs over the reader: at its start its first
//    content stands wholly below the top, and its scroller reaches up
//    beneath it; scrolled, a table crossing the top's lower edge is stacked
//    beneath the top; the top draws no ground of its own over it, and its
//    ground, read from pixels with the reader made one colour, is the
//    page's at its upper edge, falls without a step, and has faded at its
//    foot; and Tab backwards from the end of a long document leaves every
//    stop wholly below the top, placed by the browser with no view moved by
//    the App.
// 3. Every state, each said in one container that stays, a status, a
//    failure an alert of its own standing after it: a file no longer on the
//    server, a 410, with its sentence and no retry; a Markdown document past
//    its kind's limit, its band's control the one share control, ready once
//    the bytes are in hand where it shares them, and at once where it opens
//    a tab; a text file past the same limit, in Hebrew, Arabic and Latin
//    mixed, too large; and a text file of those scripts at the limit, drawn
//    whole in one pre, with the processor slowed four times, within 2 s of
//    the tap. On the stub alone: a file that could not be read, by a
//    refusal and by a connection dropped, with Retry, which reads it again;
//    a file the server could not find, a 404, with its sentence and no
//    retry; and the Markdown past the limit known at its headers while its
//    body is still held: on a device that shares, its share control held
//    with the kit's spinner until the bytes are in hand, then handing them
//    to the share sheet, read once; on one that opens a tab, its control
//    ready at once and its body abandoned. One share control at a time: the
//    band's alone where a document is too large, the top's elsewhere, at
//    once where it opens a tab and once the bytes are in hand where it
//    shares.
// 4. The picture's viewer, with the share control beside its close control:
//    to the share sheet on a phone, a new tab on a desktop; and, on the stub
//    alone, where the picture's bytes could not be read to share it, a band
//    that says so.
//
// Each new state is measured by audit(): the contrast of every word
// against what is behind it, 4.5 to 1 at the least, every control 44 by
// 44 points at the least, and nothing past the window's side; and its look
// is read from computed style against the theme. A link is no control to
// audit(), so the share control's size is measured where it stands. How
// often a file was read is what its server says it received. Nothing may
// be written to the console or break the page's policy but what a step
// declares. The pictures of each state, named by what they show, the size
// and the theme, go to READER_SHOTS, or to e2e/shots, the real server's to
// its folder `real` there: every state at a phone's width, and the
// Markdown at a desktop's, in light.
//
// Chrome is the one on this machine (CHROME_PATH), started headless with a
// profile of its own in a temporary folder; it opens no window. The real
// server is started with PYTHON, as servers.mjs says. Run after `npm run
// build`: node e2e/reader.mjs.

import { mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { launchChrome } from './chrome.mjs'
import { QUIET, listen, measure, quiet, refuse } from './drive.mjs'
import { SERVERS, fileObject, runJourneys, whereOf } from './servers.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const SHOTS = path.resolve(process.env.READER_SHOTS ?? path.join(HERE, 'shots'))

// The reader's one limit, as lib/reader.ts sets it, for Markdown and text
// alike.
const LIMIT = 1024 * Number(/export const MOST_DRAWN = (\d+) \* 1024\b/.exec(await readFile(path.join(HERE, '../src/lib/reader.ts'), 'utf8'))?.[1])

const PHONE = { width: 390, height: 844, deviceScaleFactor: 3, isMobile: true, hasTouch: true }
const DESKTOP = { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false, hasTouch: false }
const MODES = [
  { size: 'phone', viewport: PHONE, theme: 'light' },
  { size: 'phone', viewport: PHONE, theme: 'dark' },
  { size: 'desktop', viewport: DESKTOP, theme: 'light' },
  { size: 'desktop', viewport: DESKTOP, theme: 'dark' },
]
const CONVERSATION = 'main[data-testid=conversation-view]'
const READER = 'main[data-testid=reader-view]'
// Past the kit's transitions, the longest of which is the theme's base.
const SETTLED = 350

// A file's name as the App isolates it, between U+2068 and U+2069.
const I = (name) => `\u2068${name}\u2069`

// The App's words this drive reads, as lib/words.ts writes them.
const WORDS = {
  back: 'Back to the conversation',
  loading: 'Loading…',
  notOpened: (name) => `Could not open ${I(name)}.`,
  retry: 'Retry',
  missing: (name) => `${I(name)} could not be found on the server.`,
  gone: (name) => `${I(name)} is no longer on the server.`,
  tooLarge: (name, sharing) => `${I(name)} is too large to show here. ${sharing === 'share' ? 'Share it to open it in another app.' : 'Open it in a new tab instead.'}`,
  share: (name) => `Share ${I(name)}`,
  openInTab: (name) => `Open ${I(name)} in a new tab`,
  shareWords: 'Share',
  openInTabWords: 'Open in a new tab',
  facts: (type, size) => `${type} · ${size}`,
}
// A file's size as the App says it: bytes under a kilobyte, and whole
// kilobytes under a megabyte.
const sizeWords = (bytes) => (bytes < 1024 ? `${bytes} bytes` : `${Math.round(bytes / 1024)} KB`)

// The plan of a week, made for the purpose: its first screen holds a
// heading, a paragraph with a link to a heading of its own, a list, a
// table, a block of code and a quotation; and after them a section with a
// relative link, a relative and a remote picture and raw HTML, the
// heading the first screen links to, with an absolute link, and days
// enough after it, each with a link of its own, that the heading can be
// brought to the top and the document scrolls a long way.
function weekOf() {
  const days = Array.from({ length: 9 }, (_, at) => `## Day ${at + 2}

The morning at the Uffizi from 8:15, and the afternoon free, with a walk along the Arno at six if the weather holds. The timetable is at [the station's page](https://example.com/timetable-${at + 2}).

- The tickets, printed.
- A coat for the evening.
`).join('\n')
  return `# The week in Florence

Five days, written up from what was said. The trains are under [Friday](#friday).

## Monday

- The Uffizi at 8:15, booked.
- Lunch at the Mercato Centrale.

| Day | To | Leaves |
|:----|:---|------:|
| Tuesday | Pisa | 9:10 |
| Friday | Siena | 8:40 |

\`\`\`sh
plan --day tuesday --to pisa
\`\`\`

> Open daily from 8:15.

## Beside it

See [the notes](./notes.md) beside it. ![the route, drawn](./route.png) and ![a map](https://example.com/map.png). Raw HTML stays text: <b>bold</b>.

## Friday

The 8:40 to Siena, back by 19:00. More at [Trenitalia](https://www.trenitalia.com/).

${days}`
}

// A packing list, plain text whose lines would be Markdown if it were.
const PACKING = 'Packing list\n\n# Not a heading\n- a coat\n- the charger, and the adapter for the plugs in Italy, which are type L\n  **not bold**\n'

const scratch = await mkdtemp(path.join(tmpdir(), 'theophilus-reader-e2e-'))
await mkdir(SHOTS, { recursive: true })
const chrome = await launchChrome('theophilus-reader')

const results = []
function record(name, ok, detail) {
  results.push({ name, ok, detail })
  console.log(`${ok ? 'pass' : 'FAIL'}: ${name}${detail && !ok ? ` (${detail})` : ''}`)
}
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))
const frames = (page) => page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))

// The samples, each written to the scratch folder: the plan, the packing
// list, a Markdown document of half as much again as the limit, a note in
// Hebrew, Arabic and Latin mixed in each line of half as much again as the
// limit, and one of those scripts at the limit to the byte, and two
// pictures drawn on a canvas, a hill and a sea.
async function makeSamples() {
  const at = (name) => path.join(scratch, name)
  await writeFile(at('week.md'), weekOf())
  await writeFile(at('packing.txt'), PACKING)
  const line = 'A line of the month written up, long enough to fill a page, and no more than words.\n\n'
  await writeFile(at('month.md'), Buffer.from(`# The month\n\n${line.repeat(Math.ceil((LIMIT * 1.5) / line.length) + 1)}`).subarray(0, LIMIT * 1.5))
  await writeFile(at('day.txt'), mixedOf(LIMIT * 1.5))
  await writeFile(at('mixed.txt'), mixedOf(LIMIT))
  const page = await chrome.browser.newPage()
  try {
    for (const [name, colours] of [['hill.png', ['#f3d6c4', '#a6cdb8', '#1d3d30']], ['sea.png', ['#1c2f4a', '#6e8fb3', '#0e2238']]]) {
      const data = await page.evaluate((colours) => {
        const canvas = document.createElement('canvas')
        canvas.width = 1200
        canvas.height = 800
        const g = canvas.getContext('2d')
        const sky = g.createLinearGradient(0, 0, 0, 800)
        sky.addColorStop(0, colours[0])
        sky.addColorStop(1, colours[1])
        g.fillStyle = sky
        g.fillRect(0, 0, 1200, 800)
        g.fillStyle = colours[2]
        g.beginPath()
        g.moveTo(0, 800)
        for (let x = 0; x <= 1200; x += 75) g.lineTo(x, 540 + Math.sin((x / 1200) * Math.PI * 3) * 48)
        g.lineTo(1200, 800)
        g.fill()
        return canvas.toDataURL('image/png').split(',')[1]
      }, colours)
      await writeFile(at(name), Buffer.from(data, 'base64'))
    }
  } finally {
    await page.close()
  }
  const size = async (name) => (await readFile(at(name))).length
  return { at, sizes: { week: await size('week.md'), packing: await size('packing.txt'), month: await size('month.md'), day: await size('day.txt'), mixed: await size('mixed.txt'), hill: await size('hill.png'), sea: await size('sea.png') } }
}

// A note in Hebrew, Arabic and Latin mixed in each line, as a note written
// in two languages is, of `bytes` bytes to the byte: whole lines, filled to
// the size with spaces.
function mixedOf(bytes) {
  const lines = ['שלום, the train to Pisa leaves at 9:10 מהרציף השני\n', 'مرحبا، the Uffizi at 8:15، والتذاكر مطبوعة today\n', 'Lunch near the market, ואחר כך המוזיאון עד 18:30\n']
  let text = ''
  for (let at = 0; Buffer.byteLength(text + lines[at % lines.length]) <= bytes; at += 1) text += lines[at % lines.length]
  return text + ' '.repeat(bytes - Buffer.byteLength(text))
}

// The App over a conversation, against a server of its own, begun with its
// names confirmed, and `files`, by each file's ID, where its bytes lie. The
// browser can share any file, through a sheet of the drive's, which keeps
// what it was given, in place of headless Chrome's own; the App uses it on
// a phone's coarse pointer alone. Every scroll position the page's scripts
// set is counted. Where anything after the server's beginning throws, the
// server is ended, and the error thrown on.
async function open(server, mode, { messages, files = {} }) {
  const served = await server.begin({ messages, files })
  let context
  try {
    context = await chrome.browser.createBrowserContext()
    return await openedIn(context, served, server, mode, messages.length)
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
  await listen(page, { label: whereOf(server, { size, theme }) })
  await measure(page)
  await page.emulate({ viewport, userAgent: await chrome.browser.userAgent() })
  await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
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
  return {
    page,
    served,
    context,
    server,
    // A press on what the selector finds, as the mode presses: a tap, or a
    // click and the pointer away. It is brought into view first only where
    // it is not in view already, so that a card pressed stands where it
    // stood.
    press: async (selector) => {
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
    },
    // How many times the server read the bytes of the file of `id`.
    reads: (id) => served.reads(id),
    close: async () => {
      try {
        await context.close()
      } finally {
        await served.end()
      }
    },
  }
}

// A conversation: her messages and his, enough to scroll, with `hers` on
// her message near its end and `his` on his reply after it.
function conversation(hers, his) {
  const t = Date.now()
  const messages = []
  for (let at = 0; at < 10; at += 1) {
    messages.push({ id: `m${at}`, sender: 'user', text: `Message number ${at}, long enough to take a line or two on a phone, so that the conversation scrolls.`, time: new Date(t - (40 - at * 2) * 60000).toISOString() })
    messages.push({ id: null, sender: 'agent', text: `Reply ${at}: noted, and it is in the plan.`, time: new Date(t - (39 - at * 2) * 60000).toISOString() })
  }
  messages.push({ id: 'mh', sender: 'user', text: 'My packing list, and write the week up, please.', time: new Date(t - 6 * 60000).toISOString(), files: hers })
  messages.push({ id: null, sender: 'agent', text: 'Here is the week, written up.', time: new Date(t - 5 * 60000).toISOString(), files: his })
  messages.push({ id: 'mz', sender: 'user', text: 'Thank you.', time: new Date(t - 4 * 60000).toISOString() })
  messages.push({ id: null, sender: 'agent', text: 'You are welcome.', time: new Date(t - 3 * 60000).toISOString() })
  return messages
}

// A picture of the window of `app`, named by what it shows, the size and
// the theme, in its server's folder; at a desktop's size, only those asked
// for, in light.
async function shoot(app, { size, theme }, what, { desktop = false } = {}) {
  if (size === 'desktop' && (!desktop || theme !== 'light')) return
  await app.page.screenshot({ path: path.join(SHOTS, app.server.pictures, `${what}-${size}-${theme}.png`) })
}

// The screen of `app` as audit() measures it, as a check of the state
// named.
async function audited(app, mode, state) {
  const found = await app.page.evaluate(() => window.e2e.audit())
  record(`${whereOf(app.server, mode)}: ${state}: every word holds 4.5 to 1 against what is behind it, every control is 44 by 44 points at the least, and nothing runs past the window's side`,
    found.problems.length === 0, found.problems.join(' | '))
}

// Runs in the page: the card of the file whose bytes are at `href`, its
// top on the screen, and whether it holds the focus.
function cardAt(href) {
  const card = [...document.querySelectorAll('[data-testid=file-document]')].find((each) => each.getAttribute('href') === href)
  return card ? { top: Math.round(card.getBoundingClientRect().top * 10) / 10, focused: document.activeElement === card } : null
}

// Runs in the page: brings the card of the file at `href` to the middle of
// the conversation's view, as a person scrolls to it, and marks it as the
// card chosen, for the drive to press.
function cardToMiddle(href) {
  const scroller = document.querySelector('main[data-testid=conversation-view]')
  for (const marked of document.querySelectorAll('[data-chosen]')) marked.removeAttribute('data-chosen')
  const card = [...scroller.querySelectorAll('[data-testid=file-document]')].find((each) => each.getAttribute('href') === href)
  card.setAttribute('data-chosen', 'card')
  const box = card.getBoundingClientRect()
  const view = scroller.getBoundingClientRect()
  scroller.scrollTop += box.top - (view.top + view.height / 2)
}

// Runs in the page: the reader as it stands: its state, by the part it
// draws, the top's way back and share control, and the focus.
function readerHolds() {
  const reader = document.querySelector('main[data-testid=reader-view]')
  const share = document.querySelector('[data-testid=reader-share]')
  const said = (testid) => reader?.querySelector(`[data-testid=${testid}] [data-slot=alert-description]`)?.textContent.trim() ?? null
  return {
    shown: Boolean(reader),
    conversation: Boolean(document.querySelector('main[data-testid=conversation-view]')),
    title: reader?.querySelector('[data-testid=reader-title]')?.textContent.trim() ?? null,
    facts: reader?.querySelector('[data-testid=reader-facts]')?.textContent.trim() ?? null,
    loading: reader?.querySelector('[data-testid=reader-loading]')?.textContent.trim() ?? null,
    failed: said('reader-failed'),
    gone: said('reader-gone'),
    large: said('reader-large'),
    outcome: reader?.querySelector('[data-testid=reader-outcome]')?.getAttribute('role') ?? null,
    // Whether a failure stands after the status, and not inside it.
    failureAfter: Boolean(reader?.querySelector('[data-testid=reader-failed]')) && reader.querySelector('[data-testid=reader-outcome]').nextElementSibling === reader.querySelector('[data-testid=reader-failed]'),
    bandControls: reader?.querySelectorAll('[data-testid=reader-large-share]').length ?? 0,
    drawn: Boolean(reader?.querySelector('[data-testid=reader-document], [data-testid=reader-text]')),
    back: document.querySelector('#back-to-conversation')?.getAttribute('aria-label') ?? null,
    share: share ? { name: share.getAttribute('aria-label'), href: share.getAttribute('href'), last: share === share.parentElement.lastElementChild } : null,
    focus: document.activeElement?.dataset.testid ?? document.activeElement?.localName ?? null,
  }
}

// Runs in the page: the drawn Markdown's look, from computed style against
// the theme: the file's name in the base size and the heading's weight, its
// facts in grey in the small size; its words in the ink at the base size;
// its first heading at 2xl and the next at xl, in the heading's weight; its
// list's marks in grey; its table in a box of its own that scrolls across;
// its code in a well of the muted fill at the well's corner, in the code
// face; its quotation edged in the theme's edge and in grey.
function markdownLook() {
  const { colour, themed } = window.e2e
  const problems = []
  const want = (label, found, meant) => {
    if (found !== meant) problems.push(`${label}: ${found}, where the theme gives ${meant}`)
  }
  const reader = document.querySelector('main[data-testid=reader-view]')
  const style = (selector) => getComputedStyle(reader.querySelector(selector))
  want('the name\'s size', style('[data-testid=reader-title]').fontSize, themed('font-size', '--text-base'))
  want('the name\'s weight', style('[data-testid=reader-title]').fontWeight, '600')
  want('the facts\' size', style('[data-testid=reader-facts]').fontSize, themed('font-size', '--text-sm'))
  want('the facts\' colour', style('[data-testid=reader-facts]').color, colour('muted-foreground'))
  const words = style('[data-testid=reader-document] > p')
  want('the words\' size', words.fontSize, themed('font-size', '--text-base'))
  want('the words\' colour', words.color, colour('foreground'))
  want('the first heading\'s size', style('[data-testid=reader-document] > h1').fontSize, themed('font-size', '--text-2xl'))
  want('the next heading\'s size', style('[data-testid=reader-document] > h2').fontSize, themed('font-size', '--text-xl'))
  want('the heading\'s weight', style('[data-testid=reader-document] > h2').fontWeight, '600')
  want('the list\'s marks', getComputedStyle(reader.querySelector('[data-testid=reader-document] li'), '::marker').color, colour('muted-foreground'))
  want('the table\'s box', style('[data-testid=document-table]').overflowX, 'auto')
  const code = style('[data-testid=reader-document] pre')
  want('the code\'s well', code.backgroundColor, colour('muted'))
  want('the code\'s corner', code.borderTopLeftRadius, themed('border-top-left-radius', '--radius-well'))
  want('the code\'s face', style('[data-testid=reader-document] pre code').fontFamily, themed('font-family', '--font-mono'))
  const quote = style('[data-testid=reader-document] blockquote')
  want('the quotation\'s edge', quote.borderLeftColor, colour('border'))
  want('the quotation\'s words', quote.color, colour('muted-foreground'))
  // The code's lines all begin at one place in its well.
  const lines = reader.querySelector('[data-testid=reader-document] pre code')
  if (getComputedStyle(lines).display !== 'block') problems.push(`the code drawn ${getComputedStyle(lines).display}, so its first line stands apart`)
  return problems
}

// Runs in the page: what the drawn Markdown makes of what a document points
// at within itself and beside itself, and of what a reply's rules decide.
function pointings() {
  const drawn = document.querySelector('[data-testid=reader-document]')
  const links = [...drawn.querySelectorAll('a')]
  const link = (words) => links.find((each) => each.textContent.trim() === words)
  const plain = drawn.textContent.replace(/\s+/g, ' ')
  const friday = link('Friday')
  const trenitalia = link('Trenitalia')
  const map = link('Image: a map')
  return {
    relativeLink: { words: plain.includes('See the notes beside it.'), link: Boolean(link('the notes')) },
    headingLink: friday ? [friday.getAttribute('href'), friday.getAttribute('target'), Boolean(document.getElementById(friday.getAttribute('href').slice(1)))] : null,
    relativePicture: {
      words: plain.includes('Image: the route, drawn and'),
      italic: [...drawn.querySelectorAll('span')].some((span) => span.textContent === 'Image: the route, drawn' && getComputedStyle(span).fontStyle === 'italic' && !span.closest('a')),
      drawn: Boolean(drawn.querySelector('img')),
    },
    remotePicture: map ? [map.getAttribute('href'), map.getAttribute('target'), map.getAttribute('rel')] : null,
    absoluteLink: trenitalia ? [trenitalia.getAttribute('href'), trenitalia.getAttribute('target'), trenitalia.getAttribute('rel'), trenitalia.nextElementSibling?.textContent] : null,
    rawHtml: { words: plain.includes('Raw HTML stays text: <b>bold</b>.'), element: Boolean(drawn.querySelector('b')) },
    pictures: document.querySelectorAll('img').length,
  }
}

// Runs in the page: the drawn text's look: its words exactly, in a pre
// that wraps them, in the code face at the small size, in the ink, and
// nothing made of them.
function textLook() {
  const { colour, themed } = window.e2e
  const drawn = document.querySelector('[data-testid=reader-text]')
  const style = getComputedStyle(drawn)
  return {
    text: drawn.textContent,
    tag: drawn.localName,
    made: drawn.querySelectorAll('*').length,
    look: [style.fontFamily === themed('font-family', '--font-mono'), style.fontSize === themed('font-size', '--text-sm'), style.whiteSpace, style.overflowWrap, style.color === colour('foreground')],
    wide: drawn.scrollWidth <= drawn.clientWidth + 1,
  }
}

// Runs in the page: the share control in the top, as it is drawn: a target
// of 44 whose face is the round outline's, at the top's row's end, its right
// edge at the top's own room from the window's.
function topShareLook() {
  const { colour } = window.e2e
  const share = document.querySelector('[data-testid=reader-share]')
  const top = document.querySelector('[data-testid=top]')
  const box = share.getBoundingClientRect()
  const face = getComputedStyle(share, '::before')
  const problems = []
  if (Math.abs(box.width - 44) > 0.5 || Math.abs(box.height - 44) > 0.5) problems.push(`its target ${box.width} by ${box.height}`)
  if (Math.abs(parseFloat(face.width) - 36) > 0.5 || face.backgroundColor !== colour('card') || face.borderTopColor !== colour('border')) problems.push(`its face ${face.width} of ${face.backgroundColor} under ${face.borderTopColor}`)
  const room = parseFloat(getComputedStyle(top).paddingRight)
  if (Math.abs(top.getBoundingClientRect().right - room - box.right) > 1) problems.push(`its right edge ${box.right}, where the top's room ends at ${top.getBoundingClientRect().right - room}`)
  const back = document.querySelector('#back-to-conversation').getBoundingClientRect()
  if (Math.abs(back.top + back.height / 2 - (box.top + box.height / 2)) > 1) problems.push('not level with the way back')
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

// The top's look over the reader, as under-the-top.mjs reads it from
// pixels: the reader made black in light and white in dark, its content
// hidden, a column of the top at its left edge, where it holds nothing, is
// read a row for each of the device's pixels. At its upper edge the ground
// is the page's at full strength, in the theme-color; down the top it falls
// without a step; at its foot it is at most 0.08. The reader is then given
// back as it was.
async function topLook(page) {
  const problems = await page.evaluate(topStyle)
  const given = await page.$eval(READER, (view) => {
    const dark = matchMedia('(prefers-color-scheme: dark)').matches
    view.style.backgroundColor = dark ? 'rgb(255, 255, 255)' : 'rgb(0, 0, 0)'
    for (const child of view.children) child.style.visibility = 'hidden'
    const top = document.querySelector('[data-testid=top]').getBoundingClientRect()
    const meta = [...document.querySelectorAll('meta[name=theme-color]')].find((each) => !each.media || matchMedia(each.media).matches)
    return { dark, y: top.top, height: top.height, ground: window.e2e.colour('background'), themeColour: meta?.content ?? '' }
  })
  await frames(page)
  const picture = await page.screenshot({ clip: { x: 1, y: given.y, width: 4, height: given.height }, encoding: 'base64' })
  await page.$eval(READER, (view) => {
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

// Shift+Tab from the last link of the reader until the focus leaves it,
// and each stop inside it, two frames after the press: its box from the
// top's lower edge and from the reader's foot; and how many scroll
// positions the App set on the way.
async function tabBack(page) {
  await page.$eval(READER, (reader) => {
    reader.scrollTop = reader.scrollHeight
    ;[...reader.querySelectorAll('a[href]')].at(-1).focus({ preventScroll: true })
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
      return { name: focused.textContent.trim().slice(0, 24), below: Math.round((box.top - window.e2e.topEdge()) * 10) / 10, foot: Math.round((scroller.getBoundingClientRect().bottom - box.bottom) * 10) / 10 }
    }, READER)
    if (!stop) break
    stops.push(stop)
  }
  const after = await page.evaluate(() => window.__scrolled)
  const left = await page.evaluate(() => document.activeElement?.dataset.testid ?? document.activeElement?.id ?? null)
  return { stops: stops.length, hidden: stops.filter((stop) => stop.below < -0.5 || stop.foot < -0.5), moved: after - before, left }
}

// Waits until the reader stands in the state given, by the part it draws.
const readerIs = (page, part) => page.waitForSelector(`${READER} [data-testid=${part}]`, { timeout: 15000 })

// The walk's conversation: her packing list, sent, and his week, presented,
// near its end.
function walked(samples) {
  const week = fileObject('a1b2c3d4e5f60718', 'week.md', 'text/markdown', samples.sizes.week)
  const packing = fileObject('1122334455667788', 'packing.txt', 'text/plain', samples.sizes.packing, null, 'sent')
  return {
    week,
    packing,
    messages: conversation([packing], [week]),
    files: { [week.id]: samples.at('week.md'), [packing.id]: samples.at('packing.txt') },
  }
}

// 1a. The reader while a file's bytes arrive, held.
async function loading(server, mode, samples) {
  const where = whereOf(server, mode)
  const phone = mode.size === 'phone'
  const { week, messages, files } = walked(samples)
  const app = await open(server, mode, { messages, files })
  const { page } = app
  const weekAt = `/api/files/${week.id}`
  try {
    await page.evaluate(cardToMiddle, weekAt)
    await sleep(SETTLED)
    let release = () => {}
    app.served.stub.read(week.id, (read) => new Promise((resolve) => (release = () => resolve(read.answer()))))
    await app.press('[data-chosen=card]')
    await readerIs(page, 'reader-loading')
    await sleep(SETTLED)
    const loading = await page.evaluate(readerHolds)
    record(`${where}: a press on the Markdown's card opens the reader, a view of the frame of its own with the way back in its top, which names the file and its facts, says that it is loading beside the spinner, has the focus on the file's name, and ${phone ? 'where its control shares, has no share control until the bytes are read' : 'where its control opens a tab, has the share control at the top\'s row\'s end at once'}`,
      loading.shown && !loading.conversation && loading.title === 'week.md' && loading.facts === WORDS.facts('Markdown', sizeWords(week.bytes)) && loading.loading === WORDS.loading && loading.back === WORDS.back && loading.focus === 'reader-title' && !loading.drawn &&
        (phone ? loading.share === null : loading.share?.name === WORDS.openInTab('week.md') && loading.share?.last),
      JSON.stringify(loading))
    const spinner = await page.$eval(`${READER} [data-testid=reader-loading]`, (said) => ({ spinner: Boolean(said.querySelector('[data-slot=spinner]')), role: said.closest('[data-testid=reader-outcome]')?.getAttribute('role'), colour: getComputedStyle(said).color === window.e2e.colour('muted-foreground') }))
    record(`${where}: the loading's sentence stands in the reader's outcome, a status, in grey, after the kit's spinner`, spinner.spinner && spinner.role === 'status' && spinner.colour, JSON.stringify(spinner))
    await audited(app, mode, 'the reader while a file loads')
    await shoot(app, mode, 'reader-loading')
    release()
    await readerIs(page, 'reader-document')
    await sleep(SETTLED)
    const drawn = await page.evaluate(readerHolds)
    const reads = await app.reads(week.id)
    record(`${where}: once its held bytes are let go, the reader draws the Markdown, its loading status gone, having read the file's bytes once`,
      drawn.drawn && drawn.loading === null && reads === 1, JSON.stringify({ reads, drawn }))
  } catch (error) {
    record(`${where}: the reader while a file loads, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// 1. A Markdown file and a text file, from the card to the reader and back.
async function walk(server, mode, samples) {
  const where = whereOf(server, mode)
  const phone = mode.size === 'phone'
  const { week, packing, messages, files } = walked(samples)
  const app = await open(server, mode, { messages, files })
  const { page, context } = app
  const weekAt = `/api/files/${week.id}`
  const packingAt = `/api/files/${packing.id}`
  try {
    // The card mid-screen, pressed.
    await page.evaluate(cardToMiddle, weekAt)
    await sleep(SETTLED)
    const stood = await page.evaluate(cardAt, weekAt)
    await app.press('[data-chosen=card]')
    await readerIs(page, 'reader-document')
    await sleep(SETTLED)
    const drawn = await page.evaluate(readerHolds)
    const blocks = await page.$eval(`${READER} [data-testid=reader-document]`, (document_) => [...document_.children].slice(0, 8).map((block) => block.localName))
    record(`${where}: a press on the Markdown's card opens the reader, a view of the frame of its own with the way back in its top, which names the file and its facts, has the focus on the file's name, and, once its bytes come, draws the Markdown whole, its heading, paragraph, heading, list, table, code and quotation in order, and puts the share control at the top's row's end, named by what it does`,
      drawn.shown && !drawn.conversation && drawn.title === 'week.md' && drawn.facts === WORDS.facts('Markdown', sizeWords(week.bytes)) && drawn.back === WORDS.back && drawn.focus === 'reader-title' &&
        drawn.drawn && !drawn.loading && JSON.stringify(blocks) === JSON.stringify(['h1', 'p', 'h2', 'ul', 'div', 'pre', 'blockquote', 'h2']) &&
        drawn.share?.name === (phone ? WORDS.share('week.md') : WORDS.openInTab('week.md')) && drawn.share?.href === weekAt && drawn.share?.last,
      JSON.stringify({ drawn, blocks }))
    record(`${where}: the reader read the file's bytes once for the opening`, await app.reads(week.id) === 1, `read ${await app.reads(week.id)} times`)
    const look = await page.evaluate(markdownLook)
    record(`${where}: the Markdown is drawn in the theme's look: the name and its facts, the words in the ink, the headings at 2xl and xl in the heading's weight, the list's marks in grey, the table in a box that scrolls across, the code in a muted well in the code face, its lines together, and the quotation edged and in grey`, look.length === 0, look.join(' | '))
    const shareLook = await page.evaluate(topShareLook)
    record(`${where}: the share control is a target of 44 whose face is the round outline's, level with the way back, at the end of the top's room`, shareLook.length === 0, shareLook.join(' | '))
    await audited(app, mode, 'the reader with a Markdown file')
    await shoot(app, mode, 'reader-markdown', { desktop: true })

    // What a document points at.
    const pointed = await page.evaluate(pointings)
    record(`${where}: a relative link is drawn as its words and is no link; a link to a heading is a link within the page to that heading, with no new tab; a relative picture is drawn as a reply draws a picture it does not load, "Image:" and its words in italic, no link, and nothing is loaded`,
      pointed.relativeLink.words && !pointed.relativeLink.link && JSON.stringify(pointed.headingLink) === JSON.stringify(['#heading-friday', null, true]) && pointed.relativePicture.words && pointed.relativePicture.italic && !pointed.relativePicture.drawn && pointed.pictures === 0,
      JSON.stringify(pointed))
    record(`${where}: a remote picture is its link, never loaded, an absolute link opens in a new tab with no opener and no referrer, followed by where it goes, and raw HTML is drawn as text, each as a reply draws them`,
      JSON.stringify(pointed.remotePicture) === JSON.stringify(['https://example.com/map.png', '_blank', 'noopener noreferrer']) &&
        JSON.stringify(pointed.absoluteLink) === JSON.stringify(['https://www.trenitalia.com/', '_blank', 'noopener noreferrer', ' (www.trenitalia.com)']) && pointed.rawHtml.words && !pointed.rawHtml.element,
      JSON.stringify(pointed))
    const address = await page.evaluate(() => location.href)
    await app.press(`${READER} a[href="#heading-friday"]`)
    await sleep(SETTLED)
    const followed = await page.evaluate(() => {
      const heading = document.getElementById('heading-friday')
      return { below: Math.round((heading.getBoundingClientRect().top - window.e2e.topEdge()) * 10) / 10, focused: document.activeElement === heading, address: location.href }
    })
    record(`${where}: a link to a heading brings that heading to the top's lower edge, gives it the focus, and leaves the page's address as it was`,
      Math.abs(followed.below) <= 1 && followed.focused && followed.address === address, JSON.stringify(followed))

    // The rules of under-the-top.mjs over the reader.
    const start = await page.evaluate(atStart, READER)
    record(`${where}: at the reader's start its first content stands wholly below the top, and its scroller reaches up beneath the top`, start.gap >= 0 && start.reach <= 0.5, JSON.stringify(start))
    const top = await topLook(page)
    record(`${where}: over the reader the top draws no ground of its own; its ground, read from pixels, is the page's at full strength in the theme-color at its upper edge, falls without a step, and is at most 0.08 at its foot`, top.length === 0, top.join(' | '))
    const crossing = await page.evaluate(underTheTop, READER, '[data-testid=document-table]')
    record(`${where}: scrolled, the table crosses the top's lower edge and is stacked beneath the top there`, crossing.crosses && crossing.stacked, JSON.stringify(crossing))
    await sleep(SETTLED)
    await audited(app, mode, 'the reader scrolled under the top')
    if (mode.theme === 'light' && phone) await shoot(app, mode, 'reader-markdown-scrolled')
    const walked = await tabBack(page)
    record(`${where}: Tab backwards from the end of the document leaves every stop, each of its links, wholly below the top, placed by the browser with no view moved by the App, and goes on to the share control in the top`,
      walked.stops >= 11 && walked.hidden.length === 0 && walked.moved === 0 && walked.left === 'reader-share', JSON.stringify(walked))

    // The share control.
    const readsBefore = await app.reads(week.id)
    if (phone) {
      await app.press('[data-testid=reader-share]')
      await page.waitForFunction(() => window.__shared.length === 1, { timeout: 5000 })
      const shared = await page.evaluate(() => window.__shared)
      record(`${where}: the share control hands the bytes the reader read to the share sheet, as a file of its name, type and size, with nothing fetched again`,
        JSON.stringify(shared) === JSON.stringify([[{ name: 'week.md', type: 'text/markdown', size: week.bytes }]]) && await app.reads(week.id) === readsBefore, JSON.stringify({ shared, reads: await app.reads(week.id) }))
    } else {
      // The new tab closed only once its read has reached the server, so
      // that no read of its comes after the counts below.
      const tab = context.waitForTarget((target) => target.url().endsWith(weekAt), { timeout: 5000 })
      const before = await app.reads(week.id)
      await app.press('[data-testid=reader-share]')
      const opened = await tab
      for (const started = Date.now(); (await app.reads(week.id)) === before; await sleep(25)) {
        if (Date.now() - started >= 15000) throw new Error('the new tab\'s read did not reach the server within 15000 ms')
      }
      await (await opened.page())?.close()
      const shared = await page.evaluate(() => window.__shared.length)
      record(`${where}: on a fine pointer the share control opens the file in a new tab, and shares nothing`, shared === 0, JSON.stringify({ shared }))
    }

    // Back to the conversation, the card where it stood.
    await app.press('#back-to-conversation')
    await page.waitForSelector(CONVERSATION)
    await sleep(SETTLED)
    const back = await page.evaluate(cardAt, weekAt)
    const gone = await page.evaluate(readerHolds)
    record(`${where}: the way back returns to the conversation, the card where it stood and the focus on it`,
      !gone.shown && gone.conversation && back && Math.abs(back.top - stood.top) <= 1 && back.focused, JSON.stringify({ stood, back }))
    await audited(app, mode, 'the conversation, back from the reader')

    if (!phone) {
      await page.evaluate(cardToMiddle, weekAt)
      await sleep(SETTLED)
      const again = await page.evaluate(cardAt, weekAt)
      const reads = await app.reads(week.id)
      await app.press('[data-chosen=card]')
      await readerIs(page, 'reader-document')
      await sleep(SETTLED)
      const reread = await app.reads(week.id) - reads
      await page.keyboard.press('Escape')
      await page.waitForSelector(CONVERSATION)
      await sleep(SETTLED)
      const escaped = await page.evaluate(cardAt, weekAt)
      record(`${where}: opened again the reader reads the file afresh, having kept nothing of it, and Escape returns to the conversation, the card where it stood and the focus on it`,
        reread === 1 && escaped && Math.abs(escaped.top - again.top) <= 1 && escaped.focused, JSON.stringify({ reread, again, escaped }))
    }

    // The text file.
    await page.evaluate(cardToMiddle, packingAt)
    await sleep(SETTLED)
    const textStood = await page.evaluate(cardAt, packingAt)
    await app.press('[data-chosen=card]')
    await readerIs(page, 'reader-text')
    await sleep(SETTLED)
    const text = await page.evaluate(textLook)
    const textHolds = await page.evaluate(readerHolds)
    record(`${where}: a text file is drawn as its text, every character of it and nothing made of it, never as Markdown, in a pre that wraps it, in the code face at the small size, in the ink, and nothing of it runs past its side`,
      text.text === PACKING && text.tag === 'pre' && text.made === 0 && JSON.stringify(text.look) === JSON.stringify([true, true, 'pre-wrap', 'anywhere', true]) && text.wide && textHolds.facts === WORDS.facts('Text', sizeWords(packing.bytes)),
      JSON.stringify({ text, facts: textHolds.facts }))
    await audited(app, mode, 'the reader with a text file')
    await shoot(app, mode, 'reader-text')
    await app.press('#back-to-conversation')
    await page.waitForSelector(CONVERSATION)
    await sleep(SETTLED)
    const textBack = await page.evaluate(cardAt, packingAt)
    record(`${where}: back from the text file, its card stands where it stood with the focus on it`, textBack && Math.abs(textBack.top - textStood.top) <= 1 && textBack.focused, JSON.stringify({ textStood, textBack }))
  } catch (error) {
    record(`${where}: from the card to the reader and back, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// The files of the states, each with where its bytes lie: her file whose
// bytes are gone, a text at the limit and one past it; and his, a week, a
// file whose record the stub loses (lose()), and a month past the limit.
function stateFiles(samples) {
  const file = (id, name, type, bytes, at, direction = 'presented') => ({ ...fileObject(id, name, type, bytes, null, direction), at })
  return {
    week: file('a1b2c3d4e5f60718', 'week.md', 'text/markdown', samples.sizes.week, samples.at('week.md')),
    lost: file('2233445566778899', 'lost.md', 'text/markdown', 812, samples.at('week.md')),
    moved: file('3344556677889900', 'moved.txt', 'text/plain', 120, null, 'sent'),
    month: file('4455667788990011', 'month.md', 'text/markdown', samples.sizes.month, samples.at('month.md')),
    day: file('66778899aabbccdd', 'day.txt', 'text/plain', samples.sizes.day, samples.at('day.txt'), 'sent'),
    mixed: file('5566778899aabbcc', 'mixed.txt', 'text/plain', samples.sizes.mixed, samples.at('mixed.txt'), 'sent'),
  }
}

// The App over a conversation of the states' files, her `hers` and his
// `his`, by their names in stateFiles(), with what a journey of the states
// does: open a card, and go back.
async function opened(server, mode, samples, hers, his) {
  const files = stateFiles(samples)
  const shown = (names) => names.map((name) => fileObject(files[name].id, files[name].name, files[name].media_type, files[name].bytes, null, files[name].direction))
  const app = await open(server, mode, {
    messages: conversation(shown(hers), shown(his)),
    files: Object.fromEntries([...hers, ...his].map((name) => [files[name].id, files[name].at])),
  })
  return {
    ...app,
    files,
    openCard: async (file) => {
      await app.page.evaluate(cardToMiddle, `/api/files/${file.id}`)
      await sleep(SETTLED)
      await app.press('[data-chosen=card]')
    },
    backHome: async () => {
      await app.press('#back-to-conversation')
      await app.page.waitForSelector(CONVERSATION)
      await sleep(SETTLED)
    },
    alertLook: (testid, fill) => app.page.$eval(`${READER} [data-testid=${testid}]`, (band, fill) => ({ fill: getComputedStyle(band).backgroundColor === window.e2e.colour(fill), role: band.getAttribute('role') }), fill),
    // The band's share control, as it is drawn.
    control: () => app.page.$eval(`${READER} [data-testid=reader-large-share]`, (link) => {
      const box = link.getBoundingClientRect()
      return {
        words: link.textContent.trim(),
        href: link.getAttribute('href'),
        target: link.getAttribute('target'),
        height: box.height,
        held: link.getAttribute('aria-disabled'),
        spinner: link.querySelector('[data-slot=spinner]') !== null,
        // Ready, the outline pill on the card; held, the kit's held pill,
        // clear and dashed.
        drawn: link.hasAttribute('aria-disabled')
          ? getComputedStyle(link).backgroundColor === 'rgba(0, 0, 0, 0)' && getComputedStyle(link).borderTopStyle === 'dashed'
          : getComputedStyle(link).backgroundColor === window.e2e.colour('card') && getComputedStyle(link).borderTopStyle === 'solid',
      }
    }),
  }
}

// 3a. A file that could not be read, by a refusal and by a connection
// dropped, and read again; and a file the server holds no record of.
async function failures(server, mode, samples) {
  const where = whereOf(server, mode)
  const phone = mode.size === 'phone'
  const app = await opened(server, mode, samples, [], ['week', 'lost'])
  const { page, openCard, backHome, alertLook } = app
  const { stub } = app.served
  const { week, lost } = app.files
  try {
    // A browser sends a GET again of its own on an empty answer from a
    // connection it had kept, once for each it kept; the stub keeps the
    // connections of every route but those of files, and a read may go out
    // on one of them, so every read is dropped until the drive lets them
    // through, before Retry. One drop alone is read again, and opens.
    let dropping = false
    const dropped = (read) => (dropping ? read.drop() : read.answer())
    for (const [how, fail, refusal] of [['refused', (read) => read.fail(), 500], ['dropped', dropped, 'net::ERR_EMPTY_RESPONSE']]) {
      dropping = how === 'dropped'
      for (let read = 0; read < (dropping ? 12 : 1); read += 1) stub.read(week.id, fail)
      refuse(refusal, `/api/files/${week.id}`)
      await openCard(week)
      await readerIs(page, 'reader-failed')
      await sleep(SETTLED)
      const failed = await page.evaluate(readerHolds)
      const band = await alertLook('reader-failed', 'destructive-subtle')
      record(`${where}: a file whose read was ${how} is said not to open, in the kit's band of alarm with Retry, an alert standing after the reader's status and not within it, with nothing drawn, and ${phone ? 'where its control shares, no share control' : 'where its control opens a tab, the share control in the top'}`,
        failed.failed === WORDS.notOpened('week.md') && band.fill && band.role === 'alert' && failed.outcome === 'status' && failed.failureAfter && !failed.drawn && (phone ? failed.share === null : failed.share?.name === WORDS.openInTab('week.md')),
        JSON.stringify({ failed, band }))
      if (how === 'refused') {
        await audited(app, mode, 'the reader with a file that could not be read')
        await shoot(app, mode, 'reader-failed')
      }
      dropping = false
      const reads = await app.reads(week.id)
      await app.press(`${READER} [data-testid=reader-failed] button`)
      await readerIs(page, 'reader-document')
      await sleep(SETTLED)
      const retried = await page.evaluate(readerHolds)
      record(`${where}: Retry after a read ${how} reads the file again, once, draws it, and gives the focus back to its name`,
        await app.reads(week.id) === reads + 1 && retried.drawn && retried.focus === 'reader-title', JSON.stringify({ reads: await app.reads(week.id) - reads, retried }))
      await backHome()
    }

    // A 404, its record lost as no server loses one.
    stub.lose(lost.id)
    await unread(app, mode, lost, 404, WORDS.missing('lost.md'), 'reader-not-found')
  } catch (error) {
    record(`${where}: the reader's failures, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// A file the server answers with `status`, a 404 or a 410, opened: its
// sentence, in the band of warning, said by the status, with no retry,
// nothing drawn and no share control; its picture `shot`.
async function unread(app, mode, file, status, said, shot) {
  const { page, openCard, backHome, alertLook } = app
  refuse(status, `/api/files/${file.id}`)
  await openCard(file)
  await readerIs(page, 'reader-gone')
  await sleep(SETTLED)
  const holds = await page.evaluate(readerHolds)
  const band = await alertLook('reader-gone', 'warning-subtle')
  const retry = await page.$(`${READER} [data-testid=reader-gone] button`)
  record(`${whereOf(app.server, mode)}: a file the server answers with ${status} has its own sentence, in the kit's band of warning, said by the reader's status, with no retry, nothing drawn and no share control`,
    holds.gone === said && band.fill && band.role === 'note' && holds.outcome === 'status' && !retry && !holds.drawn && holds.share === null, JSON.stringify({ holds, band }))
  await audited(app, mode, `the reader with a file the server answers with ${status}`)
  await shoot(app, mode, shot)
  await backHome()
}

// 3. A file no longer on the server; a Markdown document and a text past
// the limit; and a text at the limit, drawn within 2 s of the tap.
async function states(server, mode, samples) {
  const where = whereOf(server, mode)
  const phone = mode.size === 'phone'
  const app = await opened(server, mode, samples, ['moved', 'mixed', 'day'], ['week', 'month'])
  const { page, context, openCard, backHome, control } = app
  const { moved, month, day, mixed } = app.files
  try {
    // A 410.
    await unread(app, mode, moved, 410, WORDS.gone('moved.txt'), 'reader-gone')

    // Too large to draw: the band's control alone, ready once the bytes
    // are in hand where it shares them, and at once where it opens a tab.
    await openCard(month)
    await readerIs(page, 'reader-large')
    await page.waitForFunction((selector) => !document.querySelector(selector)?.hasAttribute('aria-disabled'), { timeout: 5000 }, `${READER} [data-testid=reader-large-share]`)
    await sleep(SETTLED)
    const sharing = phone ? 'share' : 'tab'
    const large = await page.evaluate(readerHolds)
    const ready = await control()
    record(`${where}: a Markdown document past its limit of ${LIMIT / 1024} KiB is said too large by the reader's status, nothing drawn, and its band's control is the one share control, the top holding none, ready, its mark what it does`,
      large.large === WORDS.tooLarge('month.md', sharing) && large.outcome === 'status' && !large.drawn && large.share === null && large.bandControls === 1 &&
        ready.words === (phone ? WORDS.shareWords : WORDS.openInTabWords) && ready.href === `/api/files/${month.id}` && ready.target === '_blank' && ready.height >= 43.5 && ready.held === null && !ready.spinner && ready.drawn,
      JSON.stringify({ large, ready }))
    await audited(app, mode, 'the reader with a document too large')
    await shoot(app, mode, 'reader-too-large', { desktop: true })
    if (phone) {
      await app.press(`${READER} [data-testid=reader-large-share]`)
      await page.waitForFunction(() => window.__shared.length === 1, { timeout: 5000 })
      const shared = await page.evaluate(() => window.__shared)
      record(`${where}: the band's control hands the whole of it to the share sheet, read once, with nothing fetched again`,
        await app.reads(month.id) === 1 && JSON.stringify(shared) === JSON.stringify([[{ name: 'month.md', type: 'text/markdown', size: month.bytes }]]), JSON.stringify({ reads: await app.reads(month.id), shared }))
    } else {
      const tab = context.waitForTarget((target) => target.url().endsWith(`/api/files/${month.id}`), { timeout: 5000 })
      await app.press(`${READER} [data-testid=reader-large-share]`)
      await (await (await tab).page())?.close()
      record(`${where}: on a fine pointer the band's control opens the document in a new tab`, true)
    }
    await backHome()

    // A text file of mixed scripts past the limit, too large.
    await openCard(day)
    await readerIs(page, 'reader-large')
    await sleep(SETTLED)
    const textLarge = await page.evaluate(readerHolds)
    record(`${where}: a text file of ${Math.round(day.bytes / 1024)} KiB in Hebrew, Arabic and Latin, past the one limit of ${LIMIT / 1024} KiB, is too large, with its sentence and its band's control alone, nothing drawn`,
      textLarge.large === WORDS.tooLarge('day.txt', sharing) && !textLarge.drawn && textLarge.share === null && textLarge.bandControls === 1, JSON.stringify(textLarge))
    await audited(app, mode, 'the reader with a text file too large')
    await shoot(app, mode, 'reader-text-too-large')
    await backHome()

    // A text file of those scripts at the limit, drawn whole in one pre,
    // timed from the tap to the first frame painted with it, with the
    // processor slowed four times.
    await page.evaluate(cardToMiddle, `/api/files/${mixed.id}`)
    await sleep(SETTLED)
    await page.evaluate(() => {
      window.__drawn = new Promise((resolve) => {
        document.addEventListener('pointerdown', () => (window.__tapped = performance.now()), { capture: true, once: true })
        const watch = new MutationObserver(() => {
          if (!document.querySelector('[data-testid=reader-text]')) return
          watch.disconnect()
          requestAnimationFrame(() => setTimeout(() => resolve(performance.now()), 0))
        })
        watch.observe(document.body, { childList: true, subtree: true })
      })
    })
    const cdp = await page.createCDPSession()
    await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 })
    let took
    try {
      await app.press('[data-chosen=card]')
      took = Math.round(await page.evaluate(async () => (await window.__drawn) - window.__tapped))
    } finally {
      await cdp.send('Emulation.setCPUThrottlingRate', { rate: 1 })
      await cdp.detach()
    }
    await sleep(SETTLED)
    const mixedDrawn = await page.$eval(`${READER} [data-testid=reader-text]`, (drawn) => ({ tag: drawn.localName, text: drawn.textContent }))
    const meant = await readFile(samples.at('mixed.txt'), 'utf8')
    record(`${where}: a text file at the limit, ${LIMIT / 1024} KiB to the byte, in Hebrew, Arabic and Latin mixed in each line, is drawn whole in one pre, with the processor slowed four times, within 2 s of the tap (${took} ms)`,
      mixed.bytes === LIMIT && mixedDrawn.tag === 'pre' && mixedDrawn.text === meant && took < 2000, JSON.stringify({ took, bytes: mixed.bytes, tag: mixedDrawn.tag, whole: mixedDrawn.text === meant }))
    await backHome()
  } catch (error) {
    record(`${where}: every state of a reading, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// 3b. Too large to draw, known at the headers while the body is held.
async function heldAtHeaders(server, mode, samples) {
  const where = whereOf(server, mode)
  const phone = mode.size === 'phone'
  const app = await opened(server, mode, samples, [], ['week', 'month'])
  const { page, context, openCard, control } = app
  const { stub } = app.served
  const { month } = app.files
  try {
    let held = null
    stub.read(month.id, (read) => {
      held = read.hold()
      return held.answered
    })
    await openCard(month)
    await readerIs(page, 'reader-large')
    await sleep(SETTLED)
    const sharing = phone ? 'share' : 'tab'
    const atHeaders = await page.evaluate(readerHolds)
    const first = await control()
    record(`${where}: a Markdown document past its limit of ${LIMIT / 1024} KiB is said too large at its headers, while its body is still held, by the reader's status, nothing drawn, and its band's control is the one share control, the top holding none`,
      atHeaders.large === WORDS.tooLarge('month.md', sharing) && atHeaders.outcome === 'status' && !atHeaders.drawn && atHeaders.share === null && atHeaders.bandControls === 1 &&
        first.words === (phone ? WORDS.shareWords : WORDS.openInTabWords) && first.href === `/api/files/${month.id}` && first.target === '_blank' && first.height >= 43.5 && first.drawn,
      JSON.stringify({ atHeaders, first }))
    if (phone) {
      record(`${where}: where it shares, the band's control is held, with the kit's spinner in its mark's place, while the bytes are not yet in hand`, first.held === 'true' && first.spinner, JSON.stringify(first))
      await audited(app, mode, 'the reader with a document too large, its bytes arriving')
      await shoot(app, mode, 'reader-too-large-arriving')
      held.release()
      await page.waitForFunction((selector) => !document.querySelector(selector)?.hasAttribute('aria-disabled'), { timeout: 5000 }, `${READER} [data-testid=reader-large-share]`)
      await sleep(SETTLED)
      const ready = await control()
      record(`${where}: once the bytes are in hand the band's control is ready, its mark the share mark, and still the only share control`,
        ready.held === null && !ready.spinner && ready.drawn && (await page.evaluate(readerHolds)).share === null, JSON.stringify(ready))
      await audited(app, mode, 'the reader with a document too large, its bytes in hand')
      await app.press(`${READER} [data-testid=reader-large-share]`)
      await page.waitForFunction(() => window.__shared.length === 1, { timeout: 5000 })
      const shared = await page.evaluate(() => window.__shared)
      record(`${where}: the band's control hands the whole of it to the share sheet, read once, its body read to its end, with nothing fetched again`,
        await app.reads(month.id) === 1 && (await held.cut) === false && JSON.stringify(shared) === JSON.stringify([[{ name: 'month.md', type: 'text/markdown', size: month.bytes }]]), JSON.stringify({ reads: await app.reads(month.id), shared }))
    } else {
      const cut = await Promise.race([held.cut, sleep(5000).then(() => 'not cut')])
      record(`${where}: where it opens a tab, the band's control is ready at once, and the body is abandoned at the headers`, first.held === null && !first.spinner && cut === true, JSON.stringify({ first, cut }))
      held.release()
      const tab = context.waitForTarget((target) => target.url().endsWith(`/api/files/${month.id}`), { timeout: 5000 })
      await app.press(`${READER} [data-testid=reader-large-share]`)
      await (await (await tab).page())?.close()
    }
  } catch (error) {
    record(`${where}: too large at the headers, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// The viewer's conversation: her hill, sent, and his sea, presented; and
// the App over it.
function overPictures(server, mode, samples) {
  const hill = fileObject('5566778899001122', 'hill.png', 'image/png', samples.sizes.hill, [1200, 800], 'sent')
  const sea = fileObject('6677889900112233', 'sea.png', 'image/png', samples.sizes.sea, [1200, 800])
  return open(server, mode, {
    messages: conversation([hill], [sea]),
    files: { [hill.id]: samples.at('hill.png'), [sea.id]: samples.at('sea.png') },
  }).then((app) => ({ ...app, hill, sea }))
}

// 4. The picture's viewer, with the share control.
async function viewer(server, mode, samples) {
  const where = whereOf(server, mode)
  const phone = mode.size === 'phone'
  const app = await overPictures(server, mode, samples)
  const { page, context, hill } = app
  try {
    await page.waitForFunction(() => [...document.querySelectorAll('img')].every((img) => img.complete && img.naturalWidth > 0), { timeout: 15000 })
    await app.press(`[data-testid=file-picture][aria-label="View ${I('hill.png')}"]`)
    await page.waitForSelector('[data-testid=picture-viewer][open]')
    await sleep(SETTLED)
    const look = await page.evaluate(() => {
      const { colour } = window.e2e
      const share = document.querySelector('[data-testid=viewer-share]')
      const close = document.querySelector('[data-testid=viewer-close]')
      const box = share.getBoundingClientRect()
      const shut = close.getBoundingClientRect()
      const face = getComputedStyle(share, '::before')
      return {
        name: share.getAttribute('aria-label'),
        href: share.getAttribute('href'),
        target: [share.getAttribute('target'), share.getAttribute('rel')].join(' '),
        size: [Math.round(box.width), Math.round(box.height)],
        face: Math.abs(parseFloat(face.width) - 36) <= 0.5 && face.backgroundColor === colour('card') && face.borderTopColor === colour('border'),
        beside: Math.abs(box.right - shut.left) <= 0.5 && Math.abs(box.top - shut.top) <= 0.5,
        focus: document.activeElement?.dataset.testid,
      }
    })
    record(`${where}: the viewer has the share control at the close control's left, a target of 44 whose face is the round outline's, a link to the picture's bytes in a new tab, named by what it does, and opens with the focus on its close control`,
      look.name === (phone ? WORDS.share('hill.png') : WORDS.openInTab('hill.png')) && look.href === `/api/files/${hill.id}` && look.target === '_blank noopener noreferrer' && look.size.join(' ') === '44 44' && look.face && look.beside && look.focus === 'viewer-close',
      JSON.stringify(look))
    await audited(app, mode, 'the viewer with its share control')
    await shoot(app, mode, 'viewer-share')
    if (phone) {
      await app.press('[data-testid=viewer-share]')
      await page.waitForFunction(() => window.__shared.length === 1, { timeout: 5000 })
      const shared = await page.evaluate(() => window.__shared)
      record(`${where}: the viewer's share control hands the picture to the share sheet, as a file of its name, type and size`, JSON.stringify(shared) === JSON.stringify([[{ name: 'hill.png', type: 'image/png', size: hill.bytes }]]), JSON.stringify(shared))
    } else {
      const tab = context.waitForTarget((target) => target.url().endsWith(`/api/files/${hill.id}`), { timeout: 5000 })
      await app.press('[data-testid=viewer-share]')
      await (await (await tab).page())?.close()
      const open = await page.evaluate(() => document.querySelector('[data-testid=picture-viewer]').open)
      record(`${where}: on a fine pointer the viewer's share control opens the picture in a new tab, and the viewer stays open`, open, JSON.stringify({ open }))
    }
    await page.keyboard.press('Escape')
    await sleep(SETTLED)
  } catch (error) {
    record(`${where}: the viewer's share control, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// 4b. A presented picture is read again to be shared; its read refused, a
// band at the viewer's foot says so.
async function viewerUnshared(server, mode, samples) {
  const where = whereOf(server, mode)
  const app = await overPictures(server, mode, samples)
  const { page, sea } = app
  try {
    await page.waitForFunction(() => [...document.querySelectorAll('img')].every((img) => img.complete && img.naturalWidth > 0), { timeout: 15000 })
    await app.press(`[data-testid=file-picture][aria-label="View ${I('sea.png')}"]`)
    await page.waitForSelector('[data-testid=picture-viewer][open]')
    await sleep(SETTLED)
    app.served.stub.read(sea.id, (read) => read.fail())
    refuse(500, `/api/files/${sea.id}`)
    await app.press('[data-testid=viewer-share]')
    await page.waitForSelector('[data-testid=viewer-unshared]', { timeout: 5000 })
    await sleep(SETTLED)
    const band = await page.$eval('[data-testid=viewer-unshared]', (said) => ({ words: said.querySelector('[data-slot=alert-description]').textContent.trim(), role: said.getAttribute('role'), fill: getComputedStyle(said).backgroundColor === window.e2e.colour('destructive-subtle') }))
    record(`${where}: where the picture's bytes could not be read to share it, a band of alarm at the viewer's foot says so`, band.words === WORDS.notOpened('sea.png') && band.role === 'alert' && band.fill, JSON.stringify(band))
    await audited(app, mode, 'the viewer, its picture not shared')
    await page.keyboard.press('Escape')
    await sleep(SETTLED)
  } catch (error) {
    record(`${where}: the viewer, its picture not shared, the walk`, false, error.stack.split('\n').slice(0, 3).join(' '))
  } finally {
    await app.close()
  }
}

// Each journey, at every size unless it names its own, and, for one the
// real server cannot make happen, why: it runs on the stub alone.
const JOURNEYS = [
  { run: walk },
  { run: loading, stubAlone: 'the stub holds a read while its bytes arrive for as long as the drive asks, where on the real server a rate of the network would set its window' },
  { run: states },
  { run: failures, stubAlone: 'a read refused with a 500 or dropped is a fault, and the memory never forgets a file a message holds, so the real server never answers 404 for one' },
  { run: heldAtHeaders, stubAlone: 'the stub holds a body after its headers for as long as the drive asks, and alone can say whether the App cut it off, where on the real server a rate of the network would set its window' },
  { run: viewer },
  { run: viewerUnshared, sizes: ['phone'], stubAlone: 'a read refused with a 500 is a fault' },
]

// The run, once every step above is defined.
try {
  const samples = await makeSamples()
  record(`the reader's one limit is read from lib/reader.ts, ${LIMIT / 1024} KiB`, Number.isSafeInteger(LIMIT) && LIMIT > 0, String(LIMIT))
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
