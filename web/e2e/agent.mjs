// The end-to-end test of the agent's dialog: the built App, against each
// server of servers.mjs, the stub and then the real server, in headless
// Chrome, at a phone's size, 390 by 844 points at a scale of 3, and at a
// desktop's, 1280 by 800, each in light and in dark. The agent and what the
// memory keeps of him are made here for the purpose: nobody's profile. Each
// journey runs against every server that can make it happen; one that needs
// the stub's script runs on the stub alone, and JOURNEYS says why.
//
// 1. The agent at the top of the conversation is one button on a glass of
//    the kit's, named for what it opens and by the agent, 44 points tall:
//    his portrait of 36 at its start, his name and the memory line. A tap, or a
//    click, opens the dialog, and so does Enter with the focus on it. The
//    dialog is named by the agent, the focus on his name; it holds, from
//    its top, his portrait, a circle of 112, his name, the controls of his
//    photo and his bio under its heading, which nothing in the dialog can
//    change. The bio is drawn as the reader draws Markdown: the profile's
//    headings under "Bio", its statements in a list, an absolute link in a
//    new tab, and raw HTML as its text. Tab and Shift+Tab walk the dialog
//    and never what is behind it. Its close control closes it, and so does
//    Escape; the focus is then on the portrait, and the conversation
//    behind stands where it stood. The bio is read each time it opens, so
//    that one the memory has written since is the one shown.
// 2. With no profile yet, one sentence says when there is one.
// 3. The dialog is as tall as what it holds, and opens whole. A press asks
//    for the bio, and the dialog opens once the answer is in, with a bio or
//    with none, as tall in its first frame as a second later, no line of
//    loading ever seen and no empty room under the bio. Where the drive
//    holds the read, it opens 400 ms after the press with that line, and its
//    height changes once, as the bio arrives. A second press while the first
//    waits reads nothing more and opens nothing more.
// 4. A bio of the most a profile holds by default, 16,000 characters,
//    scrolls inside the dialog, which stands 16 within the window, its close
//    control where it was; past its end the conversation behind has not
//    moved.
// 5. A permission request that comes while the dialog is open comes over
//    it. Escape, again and again, answers nothing and closes neither. It is
//    answered there; the dialog is then as it was, the focus in it.
// 6. A press on the dimmed page closes the dialog, and reaches nothing
//    behind it; one that begins or ends in the dialog, as a selection
//    dragged out of the bio does, closes nothing.
// 7. While a photo is on its way, its answer held by the drive, nothing
//    closes the dialog, and its close control is drawn as held; refused, the
//    photo's control says so; set, Close closes the dialog.
// 8. On the stub alone: the bio while it is read; not read, with the
//    server's answer dropped, the memory unavailable and a failure, each in
//    its sentence, with Retry, which reads it again, the last two opening
//    whole too; and the photo's picker, dismissed, which closes nothing. The
//    photo itself is changed in the dialog by e2e/photo.mjs, whose server
//    keeps one.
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
// The longest a press waits for the bio before the dialog opens without it
// (lib/bio.ts, OPENS_WITHIN), and what this drive allows past it.
const WAITS = 400
const LATE = 200
// The dialog's margins in the window, above it and below it.
const MARGINS = 32

// The App's words this drive reads, as lib/words.ts writes them.
const WORDS = {
  open: 'Agent profile',
  close: 'Close',
  bio: 'Bio',
  loading: 'Loading…',
  none: 'No bio. Memory updates write it from what you say about \u2068Rowan\u2069.',
  failed: 'Could not load the bio.',
  memory: 'Could not load the bio. The memory is unavailable.',
  unreachable: 'Could not load the bio. The server is not responding.',
  photoFailed: 'Could not change the photo.',
}

// What the memory keeps of Rowan, in the form it writes a profile: three
// parts, each a list of statements, or a line for one that holds none.
const profileOf = (facts, state) => `## Facts\n\n${facts.map((line) => `- ${line}`).join('\n')}\n\n## State\n\n${state.map((line) => `- ${line}`).join('\n')}\n\n## Essence\n\nNothing recorded.`
const PROFILE = profileOf(
  ['Rowan has kept Ines’s diary since October 2026.', 'Rowan is named after the rowan tree at the gate of Ines’s first house, as on [its page](https://example.com/rowan).', 'Rowan writes <b>short</b> letters.'],
  ['As of 14 December 2026, Rowan is planning five days in Florence for Ines, from 2 to 6 March 2027.'],
)
const LATER = PROFILE.replace('Rowan writes <b>short</b> letters.', 'Rowan keeps the accounts too.')
// The most a profile of the agent holds by default (Mind Palace,
// agent_profile_tokens, at four characters a token).
const MOST = 16000
const LONGEST = (() => {
  const facts = []
  for (let at = 1; profileOf([...facts, `Rowan helped Ines choose book ${at} of her winter list, and keeps the list in the order she means to read it.`], ['Rowan is well.']).length <= MOST; at += 1) {
    facts.push(`Rowan helped Ines choose book ${at} of her winter list, and keeps the list in the order she means to read it.`)
  }
  return profileOf(facts, ['Rowan is well.'])
})()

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

// The App, open on `server` in `mode`, over the conversation, the memory
// keeping `profile` of the agent, with the ways a step presses, opens the
// dialog and reads where the focus is.
async function open(server, { size, viewport, theme }, profile) {
  const messages = conversation()
  const served = await server.begin({ messages, profile })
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
    const press = async (selector, times = 1) => {
      const element = await page.waitForSelector(selector)
      const box = await element.boundingBox()
      const at = [box.x + box.width / 2, box.y + box.height / 2]
      for (let time = 0; time < times; time += 1) {
        if (viewport.hasTouch) await page.touchscreen.tap(...at)
        else await page.mouse.click(...at)
      }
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
      // How the dialog opens at a press on the portrait, or at `times` of
      // them one after another, read in each frame from the first press
      // until a second after it opened (openingWatched).
      opening: async (times = 1) => {
        await page.evaluate(watchOpening, DIALOG)
        await press('#open-agent', times)
        await opens()
        await sleep(1000)
        return openingWatched(page)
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
      // The room under the bio in the open dialog, less its body's own.
      emptyRoom: () => page.$eval(DIALOG, (dialog) => {
        const body = dialog.querySelector('[data-testid=agent-body]')
        const bio = dialog.querySelector('[data-testid=bio-text], [data-testid=bio-none], [data-testid=bio-failed]')
        return Math.round(body.getBoundingClientRect().bottom - parseFloat(getComputedStyle(body).paddingBottom) - bio.getBoundingClientRect().bottom)
      }),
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

// Runs in the page, before a press on the portrait: reads the dialog in each
// frame from then on, as openingWatched() gives it.
function watchOpening(selector) {
  const dialog = document.querySelector(selector)
  const seen = { presses: 0, pressed: null, opened: null, opens: 0, heights: [], loading: false }
  window.__opening = seen
  document.querySelector('#open-agent').addEventListener('click', () => {
    seen.presses += 1
    seen.pressed ??= performance.now()
  })
  let wasOpen = dialog.open
  const step = () => {
    if (window.__opening !== seen) return
    if (dialog.open) {
      if (!wasOpen) seen.opens += 1
      seen.opened ??= performance.now()
      // Rounded, since the entrance's own move leaves a height a hair's
      // breadth either side of itself.
      const height = Math.round(dialog.getBoundingClientRect().height * 100) / 100
      if (seen.heights.at(-1) !== height) seen.heights.push(height)
      seen.loading ||= dialog.querySelector('[data-testid=bio-loading]') !== null
    }
    wasOpen = dialog.open
    requestAnimationFrame(step)
  }
  requestAnimationFrame(step)
}
// What has been watched so far: how many presses the portrait took, how long
// after the first of them the dialog was open, in milliseconds, how many
// times it opened, each height it had, in order, and whether its line of
// loading was seen.
const openingWatched = (page) => page.evaluate(() => {
  const { presses, pressed, opened, opens, heights, loading } = window.__opening
  return { presses, after: Math.round(opened - pressed), opens, heights, loading }
})
// Whether a dialog so watched opened whole: once, before the wait was over,
// at one height, which is less than the window leaves it, with no line of
// loading.
const openedWhole = (seen, { viewport }) => seen.opens === 1 && seen.after < WAITS && seen.heights.length === 1 && seen.heights[0] < viewport.height - MARGINS && !seen.loading

// Runs a journey's steps over the App as open() opens it, and closes it.
async function over(server, mode, profile, steps) {
  const app = await open(server, mode, profile)
  try {
    await steps(app, whereOf(server, mode))
  } finally {
    await app.close()
  }
}

// 1. The portrait, the dialog, its walk and both ways of closing it.
const walk = (server, mode) => over(server, mode, PROFILE, async (app, where) => {
  const { page, served, press, openDialog, isOpen, focus, says, scrolled } = app
  const place = await page.evaluate(() => {
    const button = document.querySelector('#open-agent')
    const box = (element) => element.getBoundingClientRect()
    const portrait = box(button.querySelector('[data-testid=agent-portrait]'))
    const top = document.querySelector('[data-testid=top]')
    return {
      tag: button.tagName,
      name: window.e2e.said(button).heard,
      target: [box(button).width, box(button).height],
      portrait: [portrait.width, portrait.height],
      left: portrait.left - box(top).left - parseFloat(getComputedStyle(top).paddingLeft),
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
  await page.waitForSelector('[data-testid=bio-text]')
  const held = await page.$eval(DIALOG, dialogHolds)
  record(`${where}: a ${mode.viewport.hasTouch ? 'tap' : 'click'} opens the dialog, named by the agent, the focus on his name; his portrait, his name, his photo's control and his bio stand in it in order, and nothing in it changes the bio`,
    held.problems.length === 0 && (await focus()) === 'the name', JSON.stringify({ ...held, focus: await focus() }))
  const bio = await page.$eval('[data-testid=agent-bio]', bioLook)
  record(`${where}: the bio is drawn as the reader draws Markdown, the profile's headings under "Bio", a link in a new tab and raw HTML as its text`, bio.length === 0, bio.join(' | '))
  await audited(app, where, 'the dialog with a bio')
  await shoot(app, server, mode, 'with a bio')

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
  const stops = ['Add photo', 'its page', WORDS.close]
  record(`${where}: Tab walks the dialog in its order and Shift+Tab back, every control of it reached, and never what is behind`,
    walked.on.slice(0, 2).join() === stops.slice(0, 2).join() && [walked.on, walked.back].every((way) => stops.every((stop) => way.includes(stop)) && way.every((at) => !at.startsWith('behind'))), JSON.stringify(walked))

  await press('[data-testid=agent-close]')
  record(`${where}: its close control closes it, the focus on the portrait, and the conversation behind where it stood`, !(await isOpen()) && (await focus()) === WORDS.open && (await scrolled()) === stood, JSON.stringify({ open: await isOpen(), focus: await focus(), stood, now: await scrolled() }))

  // By the keyboard, from the control after it: Enter opens it, and Escape
  // closes it. What the memory has written meanwhile is what it shows.
  await served.profileWritten(LATER)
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
  await page.waitForFunction(() => document.querySelector('[data-testid=bio-text]')?.textContent.includes('the accounts too'), { timeout: 5000 }).catch(() => {})
  await sleep(SETTLED)
  const again = { open: await isOpen(), focus: await focus(), fresh: (await says('bio-text'))?.includes('Rowan keeps the accounts too.'), stale: (await says('bio-text'))?.includes('short') }
  record(`${where}: Enter on it opens the dialog, and the bio is read afresh`, again.open && again.focus === 'the name' && again.fresh && !again.stale, JSON.stringify(again))
  await page.keyboard.press('Escape')
  await sleep(SETTLED)
  record(`${where}: Escape closes it, the focus on the portrait, and the conversation behind where it stood`, !(await isOpen()) && (await focus()) === WORDS.open && (await scrolled()) === stood, JSON.stringify({ open: await isOpen(), focus: await focus(), stood, now: await scrolled() }))
})

// 2. No profile yet.
const none = (server, mode) => over(server, mode, null, async (app, where) => {
  await app.openDialog()
  await app.page.waitForSelector('[data-testid=bio-none]')
  const said = await app.page.$eval('[data-testid=agent-bio]', (bio) => ({ words: bio.querySelector('[data-testid=bio-outcome]').textContent.trim(), role: bio.querySelector('[data-testid=bio-outcome]').getAttribute('role'), drawn: bio.querySelector('[data-testid=bio-text], [data-testid=bio-failed]') === null }))
  record(`${where}: with no profile yet, one sentence says when there is one, in a status`, said.words === WORDS.none && said.role === 'status' && said.drawn, JSON.stringify(said))
  await audited(app, where, 'the dialog with no bio yet')
  await shoot(app, server, mode, 'with no bio yet')
})

// 3. The dialog as tall as what it holds, and opened whole.
const opened = (server, mode) => over(server, mode, PROFILE, async (app, where) => {
  const { page, served, opening, emptyRoom, isOpen } = app
  const closeIt = async () => {
    await page.keyboard.press('Escape')
    await sleep(SETTLED)
  }
  for (const [what, profile, shown] of [['with a bio', PROFILE, 'bio-text'], ['with none', null, 'bio-none']]) {
    await served.profileWritten(profile)
    const seen = await opening()
    const room = (await page.$(`[data-testid=${shown}]`)) && (await emptyRoom())
    record(`${where}: ${what}, the dialog opens once the answer is in, as tall in its first frame as a second later and no taller than what it holds, with no line of loading`, openedWhole(seen, mode) && room === 0, JSON.stringify({ ...seen, room }))
    await closeIt()
  }

  // The bio's read held by the drive.
  await served.profileWritten(PROFILE)
  const reads = []
  let holding = true
  await page.setRequestInterception(true)
  page.on('request', (request) => {
    if (new URL(request.url()).pathname !== '/api/agent-profile') return void request.continue()
    reads.push(request)
    if (!holding) void request.continue()
  })
  const waited = await opening()
  const says = await app.says('bio-outcome')
  await reads[0].continue()
  await page.waitForSelector('[data-testid=bio-text]', { timeout: 5000 })
  await sleep(SETTLED)
  const filled = await openingWatched(page)
  record(`${where}: with no answer in, the dialog opens ${WAITS} ms after the press, saying that it loads, and its height changes once, as the bio arrives`,
    waited.opens === 1 && waited.after >= WAITS - 1 && waited.after <= WAITS + LATE && waited.heights.length === 1 && says === WORDS.loading && filled.heights.length === 2 && (await emptyRoom()) === 0, JSON.stringify({ waited, says, filled }))
  await closeIt()

  // Two presses, one after the other, while the first waits.
  reads.length = 0
  const twice = await opening(2)
  holding = false
  for (const read of reads) await read.continue()
  await page.waitForSelector('[data-testid=bio-text]', { timeout: 5000 })
  await closeIt()
  await sleep(WAITS + LATE)
  const after = { ...(await openingWatched(page)), reads: reads.length, open: await isOpen() }
  record(`${where}: a second press while the first waits reads nothing more and opens nothing more, and the dialog, closed, stays closed`, twice.presses === 2 && after.reads === 1 && after.opens === 1 && !after.open, JSON.stringify({ twice, after }))
})

// 4. The longest bio, scrolled.
const long = (server, mode) => over(server, mode, LONGEST, async (app, where) => {
  const { page, openDialog, scrolled } = app
  const stood = await scrolled()
  await openDialog()
  await page.waitForSelector('[data-testid=bio-text]')
  await sleep(SETTLED)
  const at = () => page.$eval(DIALOG, (dialog) => {
    const box = dialog.getBoundingClientRect()
    const body = dialog.querySelector('[data-testid=agent-body]')
    return { sides: [box.left, window.innerWidth - box.right, box.top, window.innerHeight - box.bottom].map(Math.round), scrolled: Math.round(body.scrollTop), most: body.scrollHeight - body.clientHeight, close: dialog.querySelector('[data-testid=agent-close]').getBoundingClientRect().top }
  })
  const start = await at()
  await page.keyboard.press('PageDown')
  await page.waitForFunction(() => document.querySelector('[data-testid=agent-body]').scrollTop > 0, { timeout: 3000 }).catch(() => {})
  await sleep(SETTLED)
  const middle = await at()
  await shoot(app, server, mode, 'with the longest bio, scrolled')
  await audited(app, where, 'the longest bio scrolled')
  await page.keyboard.press('End')
  await page.waitForFunction(() => {
    const body = document.querySelector('[data-testid=agent-body]')
    return body.scrollTop >= body.scrollHeight - body.clientHeight - 1
  }, { timeout: 5000 }).catch(() => {})
  await page.mouse.move(mode.viewport.width / 2, mode.viewport.height / 2)
  await page.mouse.wheel({ deltaY: 600 })
  await sleep(SETTLED)
  await page.mouse.wheel({ deltaY: -600 })
  await sleep(SETTLED)
  await page.mouse.move(4, mode.viewport.height / 2)
  await page.mouse.wheel({ deltaY: -600 })
  await sleep(SETTLED)
  const end = await at()
  const sides = mode.size === 'phone' ? [16, 16, 16, 16] : [368, 368, 16, 16]
  record(`${where}: the longest bio scrolls inside the dialog, by the keys and by the wheel, which stands 16 within the window, its close control where it was, and the conversation behind has not moved`,
    start.scrolled === 0 && middle.scrolled > 0 && end.scrolled > middle.scrolled && end.scrolled < end.most && start.sides.join() === sides.join() && end.sides.join() === sides.join() && end.close === start.close && (await scrolled()) === stood, JSON.stringify({ start, middle, end, stood, now: await scrolled() }))
})

// 5. A permission request over the dialog.
const askedOver = (server, mode) => over(server, mode, PROFILE, async (app, where) => {
  const { page, served, press, openDialog, isOpen, focus } = app
  await openDialog()
  await page.waitForSelector('[data-testid=bio-text]')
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

// 6. The dimmed page round the dialog.
const outside = (server, mode) => over(server, mode, PROFILE, async (app, where) => {
  const { page, openDialog, isOpen, focus, pressScrim, scrolled } = app
  const stood = await scrolled()
  await openDialog()
  await page.waitForSelector('[data-testid=bio-text]')
  await sleep(SETTLED)
  const side = [6, mode.viewport.height / 2]
  const line = await page.$eval('[data-testid=bio-text] li', (item) => {
    const box = item.getBoundingClientRect()
    return [box.left + 60, box.top + 12]
  })
  const drag = async (from, to) => {
    await page.mouse.move(...from)
    await page.mouse.down()
    await page.mouse.move(...to, { steps: 8 })
    await page.mouse.up()
    await sleep(SETTLED)
  }
  await drag(line, side)
  const out = { open: await isOpen(), selected: await page.evaluate(() => String(window.getSelection()).trim().length > 0) }
  record(`${where}: a selection dragged out of the bio onto the dimmed page closes nothing`, out.open && out.selected, JSON.stringify(out))
  if (!out.open) await openDialog()
  await drag(side, line)
  record(`${where}: a press begun on the dimmed page and ended in the dialog closes nothing`, await isOpen())
  if (!(await isOpen())) await openDialog()
  await pressScrim()
  record(`${where}: a press on the dimmed page closes the dialog, the focus on the portrait, and the conversation behind where it stood`, !(await isOpen()) && (await focus()) === WORDS.open && (await scrolled()) === stood, JSON.stringify({ open: await isOpen(), focus: await focus(), stood, now: await scrolled() }))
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

// 7. The photo on its way, set, and refused by the server at the end.
const changing = (server, mode) => over(server, mode, PROFILE, async (app, where) => {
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
  await page.waitForSelector('[data-testid=bio-text]')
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
  await sleep(SETTLED)
  await pressClose()
  record(`${where}: once the photo is set, Close closes the dialog`, !(await isOpen()), `open ${await isOpen()}, said ${await says('photo-control')}`)
})

// 8. What the stub's script makes happen.
const scripted = (server, mode) => over(server, mode, PROFILE, async (app, where) => {
  const { page, served, press, openDialog, opening, isOpen, focus, says } = app
  const { stub } = served
  let answer
  const held = new Promise((resolve) => (answer = resolve))
  stub.readProfile(async (read) => {
    await held
    read.answer()
  })
  await openDialog()
  const loading = await page.$eval('[data-testid=bio-outcome]', (outcome) => ({ words: outcome.textContent.trim(), role: outcome.getAttribute('role'), spins: outcome.querySelector('[data-slot=spinner]') !== null, bio: document.querySelector('[data-testid=bio-text]') !== null }))
  await audited(app, where, 'the bio while it is read')
  await shoot(app, server, mode, 'while the bio is read')
  answer()
  await page.waitForSelector('[data-testid=bio-text]', { timeout: 5000 })
  record(`${where}: while the bio is read it says so beside the spinner, in a status, and it is then drawn in its place`, loading.words === WORDS.loading && loading.role === 'status' && loading.spins && !loading.bio && (await says('bio-outcome')) === '', JSON.stringify(loading))

  // The picker of the photo's file, dismissed.
  const picker = page.waitForFileChooser()
  await page.evaluate(() => undefined)
  await press('[data-testid=photo-choose]')
  await (await picker).cancel()
  await sleep(SETTLED)
  record(`${where}: the photo's picker, dismissed, leaves the dialog open and the photo as it was`, (await isOpen()) && (await page.$(`${DIALOG} [data-testid=portrait-photo]`)) === null, `open ${await isOpen()}`)

  // Not read, by why; and read again.
  const closeIt = async () => {
    await page.keyboard.press('Escape')
    await sleep(SETTLED)
  }
  // Chrome asks again by itself for a read dropped on a connection it had
  // used before, so every read is dropped until the band is shown, and
  // those left over answer.
  let dropping = false
  const failures = [
    ['the memory unavailable', WORDS.memory, () => {
      stub.state.memoryDown = true
      refuse(503, '/api/agent-profile')
    }],
    ['a failure of the server', WORDS.failed, () => {
      stub.readProfile((read) => read.fail())
      refuse(500, '/api/agent-profile')
    }],
    ['the answer dropped', WORDS.unreachable, () => {
      dropping = true
      for (let read = 0; read < 12; read += 1) stub.readProfile((read) => (dropping ? read.drop() : read.answer()))
      refuse('net::ERR_EMPTY_RESPONSE', '/api/agent-profile')
    }],
  ]
  for (const [why, words, fails] of failures) {
    await closeIt()
    fails()
    // Answered at once, the dialog opens whole; a dropped read may be asked
    // again by Chrome for longer than the press waits.
    const seen = await opening()
    await page.waitForSelector('[data-testid=bio-failed]', { timeout: 5000 })
    const whole = dropping || (openedWhole(seen, mode) && (await app.emptyRoom()) === 0)
    stub.state.memoryDown = false
    dropping = false
    const band = await page.$eval('[data-testid=bio-failed]', (alert) => ({ words: alert.querySelector('[data-slot=alert-description]').textContent.trim(), role: alert.getAttribute('role'), retry: alert.querySelector('button').textContent.trim(), fill: getComputedStyle(alert).backgroundColor === window.e2e.colour('destructive-subtle') }))
    if (why === 'the memory unavailable') {
      await audited(app, where, 'the bio not read')
      await shoot(app, server, mode, 'the bio not read')
    }
    await press('[data-testid=bio-failed] button')
    await page.waitForSelector('[data-testid=bio-text]', { timeout: 5000 }).catch(() => {})
    record(`${where}: the bio not read, ${why}: ${why === 'the answer dropped' ? '' : 'the dialog opens whole, '}an alert says so, and Retry reads it, the focus on its heading`, band.words === words && band.role === 'alert' && band.retry === 'Retry' && band.fill && whole && (await page.$('[data-testid=bio-text]')) !== null && (await focus()) === WORDS.bio, JSON.stringify({ ...band, seen, focus: await focus() }))
  }
})

// Runs in the page, on the open dialog: what of it is not as it is meant to
// be, with its name.
function dialogHolds(dialog) {
  const problems = []
  const name = document.getElementById(dialog.getAttribute('aria-labelledby'))?.textContent.trim()
  if (name !== 'Rowan' || !dialog.matches(':modal')) problems.push(`named "${name}"`)
  const parts = ['agent-close', 'agent-portrait', 'agent-name', 'photo-control', 'agent-bio'].map((testid) => dialog.querySelector(`[data-testid=${testid}]`))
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
  if (dialog.querySelector('[data-testid=agent-bio] :is(input, textarea, button, [contenteditable])')) problems.push('a control in the bio')
  return { name, problems }
}

// Runs in the page, on the bio: what of it is not drawn as the reader
// draws a document, under its heading.
function bioLook(bio) {
  const problems = []
  const expect = (what, found, wanted) => {
    if (found !== wanted) problems.push(`${what}: ${found}, for ${wanted}`)
  }
  const look = (element) => `${element.tagName} ${getComputedStyle(element).fontSize} ${getComputedStyle(element).fontWeight}`
  expect('its headings', [...bio.querySelectorAll('h1, h2, h3, h4, h5, h6')].map((each) => `${each.textContent.trim()} ${look(each)}`).join(', '), 'Bio H3 18px 600, Facts H4 16px 600, State H4 16px 600, Essence H4 16px 600')
  const lines = [...bio.querySelectorAll('ul > li')]
  expect('its statements', lines.length, 4)
  expect('a statement', `${getComputedStyle(lines[0]).fontSize} ${getComputedStyle(lines[0]).color} ${getComputedStyle(lines[0].parentElement).listStyleType}`, `16px ${window.e2e.colour('popover-foreground')} disc`)
  expect('a mark', getComputedStyle(lines[0], '::marker').color, window.e2e.colour('muted-foreground'))
  const link = bio.querySelector('a')
  expect('its link', [link?.getAttribute('href'), link?.target, link?.rel].join(' '), 'https://example.com/rowan _blank noopener noreferrer')
  expect('its raw HTML', `${lines[2].textContent} ${lines[2].childElementCount}`, 'Rowan writes <b>short</b> letters. 0')
  return problems
}

// Each journey, and, for one the real server cannot make happen, why: it
// runs on the stub alone.
const JOURNEYS = [
  { run: walk },
  { run: none },
  { run: opened },
  { run: long },
  { run: askedOver },
  { run: outside },
  { run: changing },
  { run: scripted, stubAlone: 'the stub holds, drops or fails a read of the profile when the drive asks, and each is a fault on the real server' },
]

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
