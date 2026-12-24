// The end-to-end test of the agent's dialog: the built App, against each
// server of servers.mjs, the stub and then the real server, in headless
// Chrome, at a phone's size, 390 by 844 points at a scale of 3, and at a
// desktop's, 1280 by 800, each in light and in dark. The agent is made here
// for the purpose.
//
// 1. The agent at the top of the conversation is one button on a glass of
//    the kit's, named for what it opens and by the agent, 44 points tall:
//    his portrait of 36 at its start, his name and the memory line. A tap, or a
//    click, opens the dialog, and so does Enter with the focus on it. The
//    dialog is named by the agent, the focus on his name; it holds, from
//    its top, his portrait, a circle of 112, his name and the controls of
//    his photo, and nothing below them. Tab and Shift+Tab walk the dialog
//    and never what is behind it. Its close control closes it, and so does
//    Escape; the focus is then on the agent's button, and the
//    conversation behind stands where it stood.
// 2. The dialog opens once at a press, as tall in its first frame as a
//    second later, and no taller than what it holds.
// 3. A permission request that comes while the dialog is open comes over
//    it. Escape, again and again, answers nothing and closes neither. It is
//    answered there; the dialog is then as it was, the focus in it.
// 4. A press on the dimmed page closes the dialog, and reaches nothing
//    behind it; one that begins or ends in the dialog, as a selection
//    dragged out of the name does, closes nothing.
// 5. While a photo is on its way, its answer held by the drive, nothing
//    closes the dialog, and its close control is drawn as held; refused, the
//    photo's control says so; set, the dialog holds nothing below his
//    photo's controls, as with none, and Close closes it.
// 6. The photo's picker, dismissed, closes nothing. The photo itself is
//    changed in the dialog by e2e/photo.mjs, whose server keeps one.
// 7. Two taps on the agent's button, or two clicks, as near each other as
//    a double tap's, leave the dialog open, though the second falls on the
//    dimmed page, with reduced motion too; and a tap there later closes it.
//
// Each state is measured by audit(): the contrast of every word against
// what is behind it, 4.5 to 1 at the least, every control 44 by 44 points
// at the least, and nothing past the window's side. Nothing may be written
// to the console or break the page's policy but what a step declares. The
// pictures of each state, named by what they show, the size and the theme,
// go to AGENT_SHOTS, or to e2e/shots, the real server's to its folder
// `real` there.
//
// Chrome is the one on this machine (CHROME_PATH), started headless with a
// profile of its own in a temporary folder; it opens no window. The real
// server is started with PYTHON, as servers.mjs says. Run after `npm run
// build`: node e2e/agent.mjs.

import { mkdir, readFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { launchChrome } from './chrome.mjs'
import { FREE, QUIET, listen, measure, quiet, refuse } from './drive.mjs'
import { rowsOf } from './pixels.mjs'
import { SERVERS, runJourneys, whereOf } from './servers.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const SHOTS = path.resolve(process.env.AGENT_SHOTS ?? path.join(HERE, 'shots'))

const PHONE = { width: 390, height: 844, deviceScaleFactor: 3, isMobile: true, hasTouch: true }
const DESKTOP = { width: 1280, height: 800, deviceScaleFactor: 1, isMobile: false, hasTouch: false }
const MODES = [
  { size: 'phone', viewport: PHONE, theme: 'light' },
  { size: 'phone', viewport: PHONE, theme: 'dark' },
  { size: 'desktop', viewport: DESKTOP, theme: 'light' },
  { size: 'desktop', viewport: DESKTOP, theme: 'dark' },
]
const CONVERSATION = 'main[data-testid=conversation-view]'
const DIALOG = '[data-testid=agent-dialog]'
// A picture to choose as the photo: the App's own icon.
const PICTURE = path.join(HERE, '../public/icon-192.png')
// Past the dialog's entrance, over the theme's slow time.
const SETTLED = 350
// The time after the dialog is shown in which a press on the dimmed page
// closes nothing, and past it, in milliseconds.
const INERT = 400
const PAST = 500
// The double taps tried: how far apart the two are, in milliseconds, and
// the motion the system asks for.
const DOUBLE_TAPS = [
  { gap: 60, motion: 'no-preference' },
  { gap: 120, motion: 'no-preference' },
  { gap: 250, motion: 'no-preference' },
  { gap: 250, motion: 'reduce' },
]
// The App's words this drive reads, as lib/words.ts writes them.
const WORDS = {
  open: 'Agent profile',
  close: 'Close',
  photoFailed: 'Could not change the photo.',
}

await mkdir(SHOTS, { recursive: true })
const chrome = await launchChrome('theophilus-agent')

const results = []
function record(name, ok, detail) {
  results.push({ name, ok, detail })
  console.log(`${ok ? 'pass' : 'FAIL'}: ${name}${detail && !ok ? ` (${detail})` : ''}`)
}
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

// A conversation long enough to scroll.
function conversation() {
  const t = Date.now()
  return Array.from({ length: 24 }, (_, at) => ({
    id: at % 2 ? null : `m${at}`,
    sender: at % 2 ? 'agent' : 'user',
    text: at % 2 ? `Reply ${at}: noted, and it is in the plan.` : `Message number ${at}, long enough to take a line or two on a phone, so that the conversation scrolls.`,
    time: new Date(t - (40 - at) * 60000).toISOString(),
  }))
}

// The App, open on `server` in `mode`, over the conversation, with the ways
// a step presses, opens the dialog and reads where the focus is.
async function open(server, { size, viewport, theme }) {
  const messages = conversation()
  const served = await server.begin({ messages })
  let context
  try {
    context = await chrome.browser.createBrowserContext()
    const page = await context.newPage()
    await listen(page, { label: whereOf(server, { size, theme }) })
    await measure(page)
    await page.emulate({ viewport, userAgent: await chrome.browser.userAgent() })
    await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: theme }])
    await page.goto(served.url, { waitUntil: 'load' })
    await page.waitForFunction((count) => document.querySelectorAll('[data-testid=user-message], [data-testid=agent-message]').length >= count, {}, messages.length)
    await sleep(SETTLED)
    const press = async (selector) => {
      const element = await page.waitForSelector(selector)
      const box = await element.boundingBox()
      const at = [box.x + box.width / 2, box.y + box.height / 2]
      if (viewport.hasTouch) await page.touchscreen.tap(...at)
      else await page.mouse.click(...at)
      if (!viewport.hasTouch) await page.mouse.move(0, 0)
      await sleep(SETTLED)
    }
    const opens = () => page.waitForSelector(`${DIALOG}[open]`, { timeout: 3000 })
    return {
      page,
      served,
      press,
      openDialog: async () => {
        await press('#open-agent')
        await opens()
        await sleep(SETTLED)
      },
      // How the dialog opens at a press on the agent, read in each frame
      // from the press until a second after it opened: how many times it
      // opened, and each height it had, in order.
      opening: async () => {
        await page.evaluate(watchOpening, DIALOG)
        await press('#open-agent')
        await opens()
        await sleep(1000)
        return page.evaluate(() => window.__opening)
      },
      isOpen: () => page.$eval(DIALOG, (dialog) => dialog.open),
      // Where the focus is: a part of the dialog, or what is behind it.
      focus: () => page.evaluate((selector) => {
        const at = document.activeElement
        const dialog = document.querySelector(selector)
        if (!at || at === document.body) return 'the page'
        const named = at.dataset.testid === 'agent-name' ? 'the name' : at.id === 'open-agent' ? at.querySelector('[data-testid=who-text]').textContent.split(':')[0].trim() : at.getAttribute('aria-label') || at.textContent.trim().slice(0, 40)
        return dialog.open && !dialog.contains(at) ? `behind: ${named}` : named
      }, DIALOG),
      says: (testid) => page.evaluate((testid) => document.querySelector(`[data-testid=${testid}]`)?.textContent.replace(/\s+/g, ' ').trim() ?? null, testid),
      scrolled: () => page.$eval(CONVERSATION, (view) => view.scrollTop),
      // A press on the dimmed page, at the window's side, half way down.
      pressScrim: async () => {
        const [x, y] = [6, viewport.height / 2]
        if (viewport.hasTouch) await page.touchscreen.tap(x, y)
        else await page.mouse.click(x, y)
        await sleep(SETTLED)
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

async function shoot(app, server, { size, theme }, what) {
  await app.page.screenshot({ path: path.join(SHOTS, server.pictures, `agent, ${what}, ${size}, ${theme}.png`) })
}

async function audited(app, where, state) {
  const found = await app.page.evaluate(() => window.e2e.audit())
  record(`${where}: ${state}, every word 4.5 to 1, every control 44 by 44 and nothing past the side`, found.problems.length === 0, found.problems.join(' | '))
}

// Runs in the page, before a press on the agent: reads the dialog in each
// frame from then on.
function watchOpening(selector) {
  const dialog = document.querySelector(selector)
  const seen = { opens: 0, heights: [] }
  window.__opening = seen
  let wasOpen = dialog.open
  const step = () => {
    if (window.__opening !== seen) return
    if (dialog.open) {
      if (!wasOpen) seen.opens += 1
      // Rounded, since the entrance's own move leaves a height a hair's
      // breadth either side of itself.
      const height = Math.round(dialog.getBoundingClientRect().height * 100) / 100
      if (seen.heights.at(-1) !== height) seen.heights.push(height)
    }
    wasOpen = dialog.open
    requestAnimationFrame(step)
  }
  requestAnimationFrame(step)
}

// What the open dialog holds below the controls of the agent's photo, by
// its parts and by its pixels: nothing but its body's own room, in its own
// fill.
async function belowTheControls(page) {
  const { problems, clip, fill } = await page.$eval(DIALOG, (dialog) => {
    const problems = []
    const body = dialog.querySelector('[data-testid=agent-body]')
    const held = [...body.children].map((part) => part.dataset.testid)
    if (held.join() !== 'agent-portrait,agent-name,photo-control') problems.push(`its body holds ${held.join(', ')}`)
    const own = dialog.getBoundingClientRect()
    const foot = body.querySelector('[data-testid=photo-control]').getBoundingClientRect().bottom
    const room = own.bottom - foot - parseFloat(getComputedStyle(body).paddingBottom)
    if (Math.abs(room) > 0.5) problems.push(`${room} of room below its controls, less its body's own`)
    // Clear of the round corners at the dialog's foot.
    const corner = parseFloat(getComputedStyle(dialog).borderBottomLeftRadius)
    const paint = new OffscreenCanvas(1, 1).getContext('2d')
    paint.fillStyle = getComputedStyle(dialog).backgroundColor
    paint.fillRect(0, 0, 1, 1)
    return { problems, clip: { x: own.left + corner, y: foot + 1, width: own.width - 2 * corner, height: own.bottom - foot - 2 }, fill: [...paint.getImageData(0, 0, 1, 1).data].slice(0, 3) }
  })
  // Within the window as it stands: taken beyond it, a picture sizes the
  // window anew, and moves the conversation behind.
  const rows = await page.evaluate(rowsOf, await page.screenshot({ clip, encoding: 'base64', captureBeyondViewport: false }))
  const drawn = rows.filter((row) => row.some((channel, at) => Math.abs(channel - fill[at]) > 0.5)).length
  if (drawn) problems.push(`${drawn} of ${rows.length} rows of pixels below its controls are not its fill`)
  return problems
}

// Runs a journey's steps over the App as open() opens it, and closes it.
async function over(server, mode, steps) {
  const app = await open(server, mode)
  try {
    await steps(app, whereOf(server, mode))
  } finally {
    await app.close()
  }
}

// 1. The agent's button, the dialog, its walk and both ways of closing it.
const walk = (server, mode) => over(server, mode, async (app, where) => {
  const { page, press, openDialog, isOpen, focus, scrolled } = app
  const place = await page.evaluate(() => {
    const button = document.querySelector('#open-agent')
    const box = (element) => element.getBoundingClientRect()
    const portrait = box(button.querySelector('[data-testid=agent-portrait]'))
    return {
      tag: button.tagName,
      name: window.e2e.said(button).heard,
      target: [box(button).width, box(button).height],
      portrait: [portrait.width, portrait.height],
      left: portrait.left - box(button.parentElement).left,
      above: portrait.top - box(button).top,
      gap: box(document.querySelector('[data-testid=who-text]')).left - portrait.right,
      holds: ['who-name', 'memory-line'].every((part) => button.contains(document.querySelector(`[data-testid=${part}]`))),
      glass: button.parentElement.dataset.slot,
      middle: (portrait.top + portrait.bottom) / 2 - (box(document.querySelector('#open-settings')).top + box(document.querySelector('#open-settings')).bottom) / 2,
      drawn: window.e2e.hairline(button.querySelector('[data-testid=agent-portrait]')) && getComputedStyle(button).backgroundColor === 'rgba(0, 0, 0, 0)' && getComputedStyle(button).borderTopWidth === '0px' && getComputedStyle(button, '::before').content === 'none',
    }
  })
  record(`${where}: the agent at the top is one button on a glass, named for what it opens and by the agent, 44 tall, his portrait of 36 at its start with 4 round it, his name and the memory line after it, and draws nothing of its own`,
    place.tag === 'BUTTON' && place.name.startsWith(`${WORDS.open}: Rowan`) && place.target[0] > 100 && place.target[1] === 44 && place.portrait.join() === '36,36' && place.left === 4 && place.above === 4 && place.gap === 5 && place.holds && place.glass === 'glass' && Math.abs(place.middle) < 0.51 && place.drawn, JSON.stringify(place))

  const stood = await scrolled()
  await openDialog()
  const held = await page.$eval(DIALOG, dialogHolds)
  record(`${where}: a ${mode.viewport.hasTouch ? 'tap' : 'click'} opens the dialog, named by the agent, the focus on his name; his portrait, his name and his photo's control stand in it in order`,
    held.problems.length === 0 && (await focus()) === 'the name', JSON.stringify({ ...held, focus: await focus() }))
  const below = await belowTheControls(page)
  record(`${where}: the dialog draws nothing below his photo's control but its own ground`, below.length === 0, below.join(' | '))
  await audited(app, where, 'the dialog')
  await shoot(app, server, mode, 'with no photo')

  // The walk of the focus, both ways, past both ends.
  const walked = { on: [], back: [] }
  for (let at = 0; at < 6; at += 1) {
    await page.keyboard.press('Tab')
    walked.on.push(await focus())
  }
  for (let at = 0; at < 6; at += 1) {
    await page.keyboard.down('Shift')
    await page.keyboard.press('Tab')
    await page.keyboard.up('Shift')
    walked.back.push(await focus())
  }
  const stops = ['Add photo', WORDS.close]
  record(`${where}: Tab walks the dialog in its order and Shift+Tab back, every control of it reached, and never what is behind`,
    walked.on[0] === stops[0] && [walked.on, walked.back].every((way) => stops.every((stop) => way.includes(stop)) && way.every((at) => !at.startsWith('behind'))), JSON.stringify(walked))

  await press('[data-testid=agent-close]')
  record(`${where}: its close control closes it, the focus on the agent's button, and the conversation behind where it stood`, !(await isOpen()) && (await focus()) === WORDS.open && (await scrolled()) === stood, JSON.stringify({ open: await isOpen(), focus: await focus(), stood, now: await scrolled() }))

  // By the keyboard, from the control after it: Enter opens it, and Escape
  // closes it.
  await page.focus('#open-files')
  for (let at = 0; at < 3 && (await focus()) !== WORDS.open; at += 1) {
    await page.keyboard.down('Shift')
    await page.keyboard.press('Tab')
    await page.keyboard.up('Shift')
  }
  await sleep(SETTLED)
  const ring = await page.evaluate(() => {
    const at = document.activeElement
    const style = getComputedStyle(at)
    const box = at.getBoundingClientRect()
    const top = document.querySelector('[data-testid=top]').getBoundingClientRect()
    const controls = document.querySelector('#open-files').closest('[data-slot=glass]').getBoundingClientRect()
    const past = parseFloat(style.outlineOffset) + parseFloat(style.outlineWidth)
    return { on: at.id, colour: style.outlineColor === window.e2e.colour('ring'), width: style.outlineWidth, style: style.outlineStyle, filled: style.backgroundColor === window.e2e.colour('background'), off: parseFloat(style.outlineOffset), inside: [box.left - past - top.left, box.top - past - top.top, top.bottom - box.bottom - past].every((room) => room >= 0), clear: controls.left - box.right - past }
  })
  await shoot(app, server, mode, 'the agent focused')
  record(`${where}: the agent, reached by the keyboard, draws the kit's ring close about his glass, filled with the page's ground, whole inside the top and clear of the controls' glass`, ring.on === 'open-agent' && ring.colour && ring.width === '3px' && ring.style === 'solid' && ring.filled && ring.off === 0 && ring.inside && ring.clear >= 1, JSON.stringify(ring))
  await page.keyboard.press('Enter')
  await sleep(SETTLED)
  const again = { open: await isOpen(), focus: await focus() }
  record(`${where}: Enter on it opens the dialog, the focus on his name`, again.open && again.focus === 'the name', JSON.stringify(again))
  await page.keyboard.press('Escape')
  await sleep(SETTLED)
  record(`${where}: Escape closes it, the focus on the agent's button, and the conversation behind where it stood`, !(await isOpen()) && (await focus()) === WORDS.open && (await scrolled()) === stood, JSON.stringify({ open: await isOpen(), focus: await focus(), stood, now: await scrolled() }))
})

// 2. The dialog as tall as what it holds, from its first frame.
const opened = (server, mode) => over(server, mode, async (app, where) => {
  const seen = await app.opening()
  const below = await belowTheControls(app.page)
  record(`${where}: the dialog opens once at a press, as tall in its first frame as a second later and no taller than what it holds`, seen.opens === 1 && seen.heights.length === 1 && below.length === 0, JSON.stringify({ ...seen, below }))
})

// 3. A permission request over the dialog.
const askedOver = (server, mode) => over(server, mode, async (app, where) => {
  const { page, served, press, openDialog, isOpen, focus } = app
  await openDialog()
  await page.focus('[data-testid=photo-choose]')
  const answered = await served.asking()
  await page.waitForSelector('[data-testid=request-dialog][open]', { timeout: 15000 })
  await page.waitForSelector(`[data-testid=answer-deny]${FREE}`)
  await sleep(SETTLED)
  await shoot(app, server, mode, 'a request over it')
  const hit = await page.$eval('[data-testid=answer-deny]', (deny) => {
    const box = deny.getBoundingClientRect()
    return document.elementFromPoint(box.left + box.width / 2, box.top + box.height / 2)?.closest('button') === deny
  })
  const under = await isOpen()
  // Escape, once and then again and again, as a browser may group two
  // dialogs opened with no press between them, or let one go at the second.
  const escaped = []
  for (let time = 0; time < 5; time += 1) {
    await page.keyboard.press('Escape')
    await sleep(120)
    escaped.push(await page.evaluate((selector) => [document.querySelector('[data-testid=request-dialog]').open, document.querySelector(selector).open], DIALOG))
  }
  const waiting = (await (await fetch(`${served.url}/api/permissions`)).json()).permissions.length
  record(`${where}: Escape, five times, while a permission request stands over the dialog, answers nothing and closes neither: the request is the one asked, and the dialog is still under it`,
    escaped.every(([request, dialog]) => request && dialog) && waiting === 1, JSON.stringify({ escaped, waiting }))
  await press('[data-testid=answer-deny]')
  await answered()
  await page.waitForFunction(() => !document.querySelector('[data-testid=request-dialog]').open, { timeout: 5000 }).catch(() => {})
  await sleep(SETTLED)
  record(`${where}: a permission request comes over the open dialog and is answered there, and the dialog is then as it was, the focus where it was in it`, hit && under && (await isOpen()) && (await focus()) === 'Add photo', JSON.stringify({ hit, under, open: await isOpen(), focus: await focus() }))
})

// 4. The dimmed page round the dialog.
const outside = (server, mode) => over(server, mode, async (app, where) => {
  const { page, openDialog, isOpen, focus, pressScrim, scrolled } = app
  const stood = await scrolled()
  await openDialog()
  const side = [6, mode.viewport.height / 2]
  const name = await page.$eval('[data-testid=agent-name] bdi', (words) => {
    const box = words.getBoundingClientRect()
    return [box.left + box.width / 2, box.top + box.height / 2]
  })
  const drag = async (from, to) => {
    await page.mouse.move(...from)
    await page.mouse.down()
    await page.mouse.move(...to, { steps: 8 })
    await page.mouse.up()
    await sleep(SETTLED)
  }
  await drag(name, side)
  const out = { open: await isOpen(), selected: await page.evaluate(() => String(window.getSelection()).trim().length > 0) }
  record(`${where}: a selection dragged out of the name onto the dimmed page closes nothing`, out.open && out.selected, JSON.stringify(out))
  if (!out.open) await openDialog()
  await drag(side, name)
  record(`${where}: a press begun on the dimmed page and ended in the dialog closes nothing`, await isOpen())
  if (!(await isOpen())) await openDialog()
  await pressScrim()
  record(`${where}: a press on the dimmed page closes the dialog, the focus on the agent's button, and the conversation behind where it stood`, !(await isOpen()) && (await focus()) === WORDS.open && (await scrolled()) === stood, JSON.stringify({ open: await isOpen(), focus: await focus(), stood, now: await scrolled() }))
  if (mode.size !== 'desktop') return
  // On the dimmed page over a control behind it, which is not pressed.
  if (!(await isOpen())) await openDialog()
  const gear = await page.$eval('#open-settings', (button) => {
    const box = button.getBoundingClientRect()
    return [box.left + box.width / 2, box.top + box.height / 2]
  })
  await page.mouse.click(...gear)
  await sleep(SETTLED)
  record(`${where}: nor does that press reach what is behind it`, !(await isOpen()) && (await page.$('[data-testid=settings-panel]')) === null, `open ${await isOpen()}`)
})

// 5. The photo on its way, refused by the server, and set.
const changing = (server, mode) => over(server, mode, async (app, where) => {
  const { page, openDialog, isOpen, says, pressScrim } = app
  const picture = await readFile(PICTURE)
  await page.setRequestInterception(true)
  let sent = null
  page.on('request', (request) => {
    if (new URL(request.url()).pathname !== '/api/agent-photo') void request.continue()
    else if (request.method() === 'PUT') sent = request
    else void request.respond({ status: 200, contentType: 'image/png', body: picture })
  })
  const closeControl = '[data-testid=agent-close]'
  const pressClose = async () => {
    const box = await (await page.$(closeControl)).boundingBox()
    const at = [box.x + box.width / 2, box.y + box.height / 2]
    if (mode.viewport.hasTouch) await page.touchscreen.tap(...at)
    else await page.mouse.click(...at)
    await sleep(SETTLED)
  }
  const begin = async () => {
    sent = null
    await (await page.$(`${DIALOG} input[type=file]`)).uploadFile(PICTURE)
    for (const started = Date.now(); !sent && Date.now() - started < 10000; ) await sleep(50)
    if (!sent) throw new Error('the photo was not sent')
  }
  await openDialog()
  await begin()
  const tried = {}
  for (const [how, tries] of [['Close', pressClose], ['Escape', async () => {
    for (let time = 0; time < 4; time += 1) {
      await page.keyboard.press('Escape')
      await sleep(120)
    }
  }], ['the dimmed page', pressScrim]]) {
    await tries()
    tried[how] = await isOpen()
    if (!tried[how]) await openDialog()
  }
  const held = await page.$eval(closeControl, (control) => [control.getAttribute('aria-disabled'), getComputedStyle(control, '::before').borderTopStyle].join(' '))
  await shoot(app, server, mode, 'while the photo is sent')
  await audited(app, where, 'the dialog while the photo is sent')
  refuse(500, '/api/agent-photo')
  await sent.respond({ status: 500, contentType: 'application/json', body: JSON.stringify({ error: 'failed', message: 'Something went wrong.' }) })
  await sleep(SETTLED)
  const said = await page.$eval('[data-testid=photo-control]', (control) => control.querySelector('[role=alert]')?.textContent.trim() ?? null).catch(() => null)
  record(`${where}: while the photo is sent, Close, Escape and the dimmed page close nothing, Close drawn as held, and its failure is then said`, Object.values(tried).every(Boolean) && held === 'true dashed' && said === WORDS.photoFailed, JSON.stringify({ tried, held, said }))
  // Set, at the second try: what closes the dialog closes it again.
  await begin()
  await sent.respond({ status: 200, contentType: 'application/json', body: JSON.stringify({ photo: 'c'.repeat(32) }) })
  await page.waitForFunction(() => document.querySelector('[data-testid=photo-control] [role=status]')?.textContent === 'Photo updated.', { timeout: 5000 })
  await page.waitForFunction((selector) => document.querySelector(selector).querySelector('[data-testid=portrait-photo]')?.naturalWidth > 0, { timeout: 5000 }, DIALOG)
  await sleep(SETTLED)
  const below = await belowTheControls(page)
  record(`${where}: with a photo too, the dialog draws nothing below its controls but its own ground`, below.length === 0, below.join(' | '))
  await audited(app, where, 'the dialog with a photo')
  await shoot(app, server, mode, 'with a photo')
  await pressClose()
  record(`${where}: once the photo is set, Close closes the dialog`, !(await isOpen()), `open ${await isOpen()}, said ${await says('photo-control')}`)
})

// 6. The picker of the photo's file, dismissed.
const dismissed = (server, mode) => over(server, mode, async (app, where) => {
  const { page, press, openDialog, isOpen } = app
  await openDialog()
  const picker = page.waitForFileChooser()
  await page.evaluate(() => undefined)
  await press('[data-testid=photo-choose]')
  await (await picker).cancel()
  await sleep(SETTLED)
  record(`${where}: the photo's picker, dismissed, leaves the dialog open and the photo as it was`, (await isOpen()) && (await page.$(`${DIALOG} [data-testid=portrait-photo]`)) === null, `open ${await isOpen()}`)
})

// 7. The agent's button, tapped twice, in the middle of its glass.
const twice = (server, mode) => over(server, mode, async (app, where) => {
  const { page, isOpen, pressScrim } = app
  const button = await (await page.$('#open-agent')).boundingBox()
  const at = [button.x + button.width / 2, button.y + button.height / 2]
  const tap = () => (mode.viewport.hasTouch ? page.touchscreen.tap(...at) : page.mouse.click(...at))
  // Each press, by whether it began on the dialog's own dimmed page, and
  // when; and when the first was let go, before which no dialog was shown.
  await page.evaluate((selector) => {
    const hear = (event) => window.__taps.push({ type: event.type, onScrim: event.target.matches(selector), at: event.timeStamp })
    for (const type of ['pointerdown', 'click']) window.addEventListener(type, hear, true)
  }, DIALOG)
  for (const { gap, motion } of DOUBLE_TAPS) {
    await page.emulateMediaFeatures([{ name: 'prefers-color-scheme', value: mode.theme }, { name: 'prefers-reduced-motion', value: motion }])
    // Tried again where the machine was late with the second, so that it
    // fell on the button before the dialog was drawn, or past the time.
    let second = null
    for (let tries = 0; tries < 5 && !(second?.onScrim && second.after < INERT); tries += 1) {
      if (await isOpen()) await page.keyboard.press('Escape')
      await sleep(SETTLED)
      await page.evaluate(() => (window.__taps = []))
      await tap()
      await sleep(gap)
      await tap()
      await sleep(PAST)
      second = await page.evaluate(() => {
        const [, down] = window.__taps.filter(({ type }) => type === 'pointerdown')
        return { onScrim: down.onScrim, after: down.at - window.__taps.find(({ type }) => type === 'click').at }
      })
    }
    const open = await isOpen()
    await pressScrim()
    const closed = !(await isOpen())
    record(`${where}: two ${mode.viewport.hasTouch ? 'taps' : 'clicks'} on the agent's button, ${gap} ms apart${motion === 'reduce' ? ', with reduced motion' : ''}, leave the dialog open, and one on the dimmed page later closes it`, second.onScrim && second.after < INERT && open && closed, JSON.stringify({ second, open, closed }))
  }
})

// Runs in the page, on the open dialog: what of it is not as it is meant to
// be, with its name.
function dialogHolds(dialog) {
  const problems = []
  const name = document.getElementById(dialog.getAttribute('aria-labelledby'))?.textContent.trim()
  if (name !== 'Rowan' || !dialog.matches(':modal')) problems.push(`named "${name}"`)
  const parts = ['agent-close', 'agent-portrait', 'agent-name', 'photo-control'].map((testid) => dialog.querySelector(`[data-testid=${testid}]`))
  const boxes = parts.map((part) => part?.getBoundingClientRect())
  if (boxes.some((box) => !box?.width)) problems.push('a part is not drawn')
  else {
    for (let at = 1; at < boxes.length; at += 1) if (boxes[at].top < boxes[at - 1].bottom - 0.5) problems.push(`${parts[at].dataset.testid} stands above the foot of ${parts[at - 1].dataset.testid}`)
    const portrait = boxes[1]
    if (portrait.width !== 112 || portrait.height !== 112 || getComputedStyle(parts[1]).borderTopLeftRadius !== '50%') problems.push(`a portrait of ${portrait.width} by ${portrait.height}`)
    const middle = (box) => (box.left + box.right) / 2
    const own = dialog.getBoundingClientRect()
    for (const at of [1, 2, 3]) if (Math.abs(middle(boxes[at]) - middle(own)) > 1) problems.push(`${parts[at].dataset.testid} is not in the middle`)
  }
  // What the photo's control keeps from the eye is placed in the body that
  // scrolls, so that none of it lies past the dialog's foot.
  const body = dialog.querySelector('[data-testid=agent-body]')
  for (const hidden of dialog.querySelectorAll('[data-testid=photo-control] :is(input, [role=status])')) if (hidden.offsetParent !== body) problems.push(`${hidden.tagName} is placed in ${hidden.offsetParent?.tagName}`)
  return { name, problems }
}

// Each journey, which either server can make happen.
const JOURNEYS = [{ run: walk }, { run: opened }, { run: askedOver }, { run: outside }, { run: changing }, { run: dismissed }, { run: twice }]

// The run, once every step above is defined.
try {
  for (const server of SERVERS) await mkdir(path.join(SHOTS, server.pictures), { recursive: true })
  await runJourneys(JOURNEYS, MODES, record)
  record(QUIET, quiet().length === 0, quiet().join(' | '))
} catch (error) {
  console.error(error)
  results.push({ name: 'the run itself', ok: false, detail: String(error) })
} finally {
  await chrome.close()
}
const failedCount = results.filter((result) => !result.ok).length
console.log(`${results.length - failedCount} passed, ${failedCount} failed`)
process.exit(failedCount ? 1 : 0)
