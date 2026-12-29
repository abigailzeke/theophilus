// A panel of the dashboard opened, kit/pages/panel-dialog.vue, driven by
// e2e/kit.mjs in each of its modes: every one the page opens, where it stands
// and how high it is, as high as what it holds and never so high that the page
// goes out of sight above it; what leads it, large; its words and its marks
// against what is behind them, from pixels, at rest, under the pointer,
// pressed and in focus, its files among them; and, on a phone, its controls and
// its sides at each width. The three ways to close it, each with the focus back on what opened
// it, none of which is the second press of a double tap on that, nor is that
// an answer; and, with an iPhone's own insets, its cross in one place at any
// height. How that cross is drawn while it is pressed. That each question and
// each file a key comes to stands whole in the open, in windows of each size. What passes under
// the row at its head and the one at its foot, at every width: no letter is
// read there or cut by the panel's edge, none is any less seen beside them, a
// press there answers no question that has passed out of sight, though a drag
// scrolls, and at the end nothing is left under the cross; and so that, under
// the longest head and in text twice as large, each block can still be brought
// whole between the two. That wherever it is scrolled to, in larger text too, a
// question of which no word can be seen, by a picture of it there, takes no
// press, and one of which some can takes it wherever any of its row is seen, and
// nowhere that the panel is drawn whole over it. How much higher or lower it is
// once it is read, which is said and held to nothing. The control that asks for
// it again, by a key, and where the focus and what is heard go with each answer.
// A day of a service, whole, under its own date, as it was read and as it could
// not be read again; its own icon and its own words while it holds nothing; and the
// word for what is under way, from pixels.
// What a screen reader has of it, and that it has why it could not be read
// once. And that nothing of it moves where less motion is asked for.
import { drawnAt, overColour, sharpest } from '../pixels.mjs'
import { atWidths, fixtures, lowestOf } from './panel-look.mjs'
import { capsuleSeen } from './block-schedule.mjs'
import { PAST, pressAt, pressTwice } from './press-twice.mjs'

export { fixtures }

const DIALOG = '[data-testid=panel-dialog]'
const BODY = `${DIALOG} [data-testid=panel-body]`
const CLOSE = `${DIALOG} [data-testid=panel-close]`
const REFRESH = `${DIALOG} [data-testid=panel-refresh]`
const FADES = { head: `${DIALOG} [data-testid=panel-head-fade]`, foot: `${DIALOG} [data-testid=panel-foot-fade]` }
// What leads those that say it large: its words, the line under them, and the
// colour of its niche, or of an old one's.
const SAYS = {
  'status': ['Up to date', 'Next update tomorrow at 04:00', 'well'],
  'working': ['2 working', '1 failed, 1 finished', 'plain'],
  'empty': ['No files yet.', '', 'plain'],
  'kept-well': ['Up to date', 'Next update tomorrow at 04:00', 'old'],
  'never-connected': ['Connected', '', 'plain'],
  'tool-connected': ['Connected', 'Account connector · 7 tools', 'plain'],
  'tool-wanting': ['Needs sign-in', 'Connection · 4 tools', 'wanting'],
  'tool-wrong': ['Failed', '4 tools', 'wrong'],
  'tool-pending': ['Still connecting', '', 'plain'],
  'tool-off': ['Turned off', '3 tools', 'plain'],
  'tool-not-seen': ['Not checked yet', '', 'plain'],
  'tool-silent': ['Needs sign-in', '', 'wanting-old'],
  'tool-of-no-kind': ['Connected', '', 'plain'],
  'gone-tool': ['Connected', 'Account connector · 7 tools', 'old'],
  'tool-over-blocks': ['Needs sign-in', 'Connection', 'wanting'],
  'tool-with-status': ['On time', 'Checked today at 07:50', 'plain'],
  'day-none': ['No sailing today.', 'Tell Lark when the boat goes out.', 'plain'],
}
// What a day of a service says at its head, less its title, and over its first
// thing; and that thing, with what is under way beside it, or null for none.
const DAYS = {
  'day-twelve': ['', 'Today, Thursday 15 April', '06:30 06:45 Read the forecast', ['High tide', 'Dry the sails']],
  'day-kept': ['Almanac is not responding. As of today at 07:56', 'Today, Thursday 15 April', '06:30 06:45 Read the forecast', []],
  'day-past': ['Almanac refused the key from Theophilus. As of yesterday at 22:05 If this continues, reinstall Theophilus. Your data is kept.', 'Yesterday, Wednesday 14 April', '17:00 Scrub the deck', []],
  'day-unread': ['Almanac cannot use its data. The file that holds the tides is locked by another program. Close that program.', null, null, []],
}
// What of a panel's own can be pressed: each question, and each file that opens.
const ROW_CONTROLS = ':is(ol button, ul a)'
// Of the rest, those that say it large, in words as long as the server lets
// any be.
const LONG_SAYS = /^(long-(status|wanting|well|line|brief)|gone-long)$/
// The room between it and a phone's sides and foot, or a wider window's edge,
// in points; and an iPhone's own insets, upright and on its side.
const PHONE = 8
const WINDOW = 16
const IPHONE = { top: 47, bottom: 34, left: 0, right: 0 }
const ON_ITS_SIDE = { top: 0, bottom: 21, left: 47, right: 47 }
const NONE = { top: 0, bottom: 0, left: 0, right: 0 }

export default async function panelDialog(kit) {
  const { page, mode, section, check, state, press, settle, shoot } = kit
  const isPhone = mode.viewport.isMobile
  const isDark = (mode.chosen ?? mode.scheme) === 'dark'
  const opener = (name) => `${state(`panel-dialog-${name}`)} > button`
  // Opened with the page behind it back at its start, so that a place in the
  // window, which is where a dialog stands, is the same place in the page,
  // which is what a picture is taken of.
  const open = async (name) => {
    await press(opener(name))
    await page.evaluate(() => window.scrollTo(0, 0))
  }
  const isOpen = async () => (await page.$(DIALOG)) !== null
  const shut = async () => {
    await page.keyboard.press('Escape')
    await settle()
    if (await isOpen()) throw new Error('Escape did not close it')
  }
  const boxOf = (selector) => page.$eval(selector, (element) => {
    const { left, top, right, bottom, width, height } = element.getBoundingClientRect()
    return { left, top, right, bottom, width, height }
  })
  const scrollTo = async (top) => {
    await page.$eval(BODY, (body, top) => (body.scrollTop = top), top)
    await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
    await settle()
  }
  const plain = (words) => words.replace(/[\u2068\u2069]/g, '')
  const says = () => page.$eval(section, (root) => root.querySelector('[data-testid=panel-dialogs]').dataset.said)
  const answer = async (how) => {
    await page.$eval(`${section} [data-testid=panel-dialogs]`, (root, detail) => root.dispatchEvent(new CustomEvent('kit-read', { detail })), how)
    await settle()
  }
  const focus = () => page.evaluate(() => {
    const at = document.activeElement
    return at.dataset.slot === 'dialog-title' ? 'its title' : at.dataset.testid ?? at.closest('[data-testid^=kit-]')?.dataset.testid ?? at.localName
  })
  const cdp = await page.createCDPSession()
  const inset = async (insets) => {
    await cdp.send('Emulation.setSafeAreaInsetsOverride', { insets })
    await settle()
  }
  // The words and marks of the panel now open that are in the open, which are
  // all of it but what has passed under a row or into a corner; and its cross.
  const GLASS = `${DIALOG} [data-slot=glass]`
  const contrastNow = async (at = null) => {
    await page.$eval(DIALOG, inTheOpen, true)
    const found = await lowestOf(page, [BODY], { at })
    await page.$eval(DIALOG, inTheOpen, false)
    return found
  }
  // The text at another size, by the root's, from which the theme takes every
  // other, or by '' at its own again.
  const inText = async (size) => {
    await page.evaluate((size) => (document.documentElement.style.fontSize = size), size)
    await settle()
  }
  const scheme = { name: 'prefers-color-scheme', value: mode.scheme }
  const inMotion = async (isLess) => {
    await page.emulateMediaFeatures([scheme, ...(isLess ? [{ name: 'prefers-reduced-motion', value: 'reduce' }] : [])])
    await settle()
  }

  // Each of them, as it stands once it has opened, which with less motion is at
  // once.
  await inMotion(true)
  const names = await page.$$eval(`${section} [data-testid^=kit-panel-dialog-]`, (each) => each.map((one) => one.dataset.testid.replace('kit-panel-dialog-', '')))
  const least = { words: Infinity, marks: Infinity, problems: [] }
  const reckon = (name, { words, marks, problems }) => {
    least.words = Math.min(least.words, words)
    least.marks = Math.min(least.marks, marks)
    least.problems.push(...problems.map((problem) => `${name}: ${problem}`))
  }
  const sides = () => page.$eval(DIALOG, (dialog) => [...window.e2e.controls(dialog).problems, ...window.e2e.pastTheSide(dialog.querySelectorAll('*'))])
  const narrow = []
  const heights = {}
  for (const name of names) {
    await open(name)
    await page.waitForFunction((where) => [...document.querySelectorAll(`${where} [data-slot=picture] img`)].every((img) => img.complete), {}, DIALOG)
    const problems = await page.$eval(DIALOG, standsLook, { edge: isPhone ? PHONE : WINDOW, isPhone })
    const large = await page.$eval(DIALOG, saysLook, SAYS[name] ?? null)
    if (name in SAYS) problems.push(...large.problems)
    else if (LONG_SAYS.test(name) !== (large.found !== null)) problems.push(`it says "${large.found}", large`)
    heights[name] = (await boxOf(DIALOG)).height
    await shoot(DIALOG, `kit-panel-dialog-${name}-open`, { captureBeyondViewport: false })
    reckon(name, await contrastNow())
    if (await page.$eval(BODY, (body) => body.scrollHeight > body.clientHeight + 1)) {
      reckon(`${name}, its cross over what passes`, await lowestOf(page, [GLASS]))
      await scrollTo(1e6)
      reckon(`${name}, at its end`, await contrastNow())
      reckon(`${name}, its cross at its end`, await lowestOf(page, [GLASS]))
      await scrollTo(0)
    }
    if (isPhone) narrow.push(...(await atWidths(kit, sides)).map((problem) => `${name}: ${problem}`))
    else narrow.push(...(await sides()).map((problem) => `${name}: ${problem}`))
    await shut()
    check(`${name}: opens as the browser's modal dialog, the focus on its title, ${isPhone ? 'on the window\'s foot, 8 from it and from its sides' : 'in the middle of the window, as wide as the theme\'s dialogs'}, in the panel's corner, as high as what it holds, or, where that is more, up to ${isPhone ? 8 : 16} from the window's top, its cross 14 from its corner${name in SAYS ? '; and what leads it is said large, under its mark, and what goes with that under it' : ''}`, problems.length === 0, problems.join(' | '))
  }
  await inMotion(false)
  console.log(`  panel-dialog, ${mode.name}: from pixels, at rest, the lowest words ${least.words.toFixed(2)} to 1, the lowest marks ${least.marks.toFixed(2)} to 1`)
  check('from pixels, every word of an opened panel keeps 4.5 to 1 and every mark 3 to 1 against the least favourable point behind it', least.problems.length === 0, least.problems.join(' | '))
  check(`every control of it is 44 by 44 at the least, and nothing of it runs past the side${isPhone ? ', at 320, 360, 390 and 430 wide' : ''}`, narrow.length === 0, narrow.join(' | '))
  const [shortest, longest] = [Math.min(...Object.values(heights)), Math.max(...Object.values(heights))]
  check('one that holds little is low, and the longest leaves the page in sight above it', shortest < 180 && longest <= mode.viewport.height - 2 * (isPhone ? PHONE : WINDOW), JSON.stringify({ shortest, longest }))

  // One that has gone: why at its head, by its own title, and no control there,
  // for which its title keeps no room.
  const gone = []
  for (const [name, title] of [['gone-tool', 'Google Drive'], ['gone-agenda', 'Google Calendar']]) {
    await open(name)
    const now = await page.$eval(DIALOG, (dialog) => ({
      why: dialog.querySelector('[data-testid=panel-why] span').textContent.replace(/[\u2068\u2069]/g, ''),
      controls: [...dialog.querySelectorAll('button')].map((control) => control.dataset.testid).join(),
      room: dialog.querySelector('[data-testid=panel-head]').getBoundingClientRect().right - dialog.querySelector('h2').getBoundingClientRect().right,
    }))
    await shut()
    // From a tablet's width what closes the panel stands beside its title.
    if (now.why !== `${title} is no longer on the dashboard.` || now.controls !== 'panel-close' || Math.abs(now.room - (isPhone ? 16 : 68)) > 0.5) gone.push(`${name}: ${JSON.stringify(now)}`)
  }
  check('one that has gone says so by its own title, with nothing to ask for it again and no room kept for that', gone.length === 0, gone.join(' | '))

  const days = []
  for (const [name, meant] of Object.entries(DAYS)) {
    await open(name)
    const found = await page.$eval(DIALOG, (dialog) => {
      const wordsOf = (part) => part?.innerText.replace(/[\u2068\u2069]/g, '').replace(/\s+/g, ' ').trim() ?? null
      const first = dialog.querySelector('[data-slot=block-scheduled]')
      return [
        [...dialog.querySelectorAll('[data-testid=panel-head] > p:not(.sr-only)')].map(wordsOf).join(' '),
        wordsOf(dialog.querySelector('h3')),
        first && ['block-when', 'block-what'].map((slot) => wordsOf(first.querySelector(`[data-slot=${slot}]`))).join(' '),
        [...dialog.querySelectorAll('[data-stands=now] [data-slot=block-what]')].map(wordsOf),
      ]
    })
    if (JSON.stringify(found) !== JSON.stringify(meant)) days.push(`${name}: ${JSON.stringify(found)}`)
    if (name === 'day-twelve') await capsuleSeen(kit, 'day-twelve, opened', DIALOG)
    await shut()
  }
  check('a day of a service is whole, under its own date, with what is under way; and one that could not be read again says why, how old it is and, where asking again gets the same or there is nothing else to show, what to do, with nothing under way', days.length === 0, days.join(' | '))

  // The three ways to close it, and the cross by a key.
  const outside = isPhone ? [195, 12] : [100, 400]
  const past = () => new Promise((resolve) => setTimeout(resolve, PAST))
  const pressOnce = async (at) => {
    await pressAt(kit, at)
    await settle()
  }
  const WAYS = {
    'its cross': async () => {
      await past()
      await press(CLOSE)
    },
    'its cross, by a key': async () => {
      await page.focus(CLOSE)
      await page.keyboard.press('Enter')
      await settle()
    },
    'Escape': async () => {
      await page.keyboard.press('Escape')
      await settle()
    },
    'a press on the page round it': async () => {
      await past()
      await pressOnce(outside)
    },
  }
  const closed = []
  for (const [way, closes] of Object.entries(WAYS)) {
    const before = await says()
    await open('status')
    await closes()
    const now = { isOpen: await isOpen(), focus: await focus(), said: (await says()).slice(before.length).trim() }
    if (now.isOpen || now.focus !== 'kit-panel-dialog-status' || now.said !== 'close') closed.push(`${way}: ${JSON.stringify(now)}`)
  }
  check('its cross, Escape and a press on the page round it each close it, and say so once, with the focus back on the control that opened it', closed.length === 0, closed.join(' | '))

  // The second press of a double tap on what opened it, on a question and on
  // its cross.
  const middle = (selector) => page.$eval(selector, (control) => {
    const { left, top, width, height } = control.getBoundingClientRect()
    return [left + width / 2, top + height / 2]
  })
  await open('asked')
  const places = { 'a question': await middle(`${DIALOG} li:nth-child(2) h3`), 'its cross': await middle(CLOSE) }
  await shut()
  const twice = []
  for (const [what, place] of Object.entries(places)) {
    for (const gap of [60, 250]) {
      const before = await says()
      const after = await pressTwice(kit, opener('asked'), place, gap)
      const now = { isOpen: await isOpen(), said: (await says()).slice(before.length).trim() }
      if (after === null || !now.isOpen || now.said !== '') twice.push(`on ${what}, ${after} ms after: ${JSON.stringify(now)}`)
      if (now.isOpen) await shut()
    }
  }
  check('the second press of a double tap on what opened it answers no question and closes nothing', twice.length === 0, twice.join(' | '))

  // On an iPhone, by its own insets: the cross in one place, however high the
  // panel is, and a tap there or on the page above it closes it.
  if (isPhone) {
    await inset(IPHONE)
    const crosses = {}
    const problems = []
    for (const name of ['nothing', 'kept-long']) {
      await open(name)
      crosses[name] = await boxOf(CLOSE)
      const { top, bottom } = await boxOf(DIALOG)
      const { height, width } = mode.viewport
      if (bottom !== height - PHONE || (name === 'kept-long' ? top !== IPHONE.top + PHONE : top < height / 2)) problems.push(`${name} from ${top} to ${bottom}`)
      const cross = crosses[name]
      if (cross.width !== 44 || cross.height !== 44 || cross.top < height - 80 || cross.bottom !== height - IPHONE.bottom || cross.right !== width - PHONE - 14) problems.push(`${name}: its cross at ${JSON.stringify(cross)}`)
      if (name === 'kept-long') await shoot('html', 'kit-panel-dialog-on-an-iphone', { captureBeyondViewport: false, clip: { x: 0, y: 0, width: mode.viewport.width, height: mode.viewport.height } })
      await past()
      await pressOnce([width - PHONE - 14 - 22, height - IPHONE.bottom - 22])
      if (await isOpen()) problems.push(`${name}: a tap on its cross's place closed nothing`)
    }
    await open('kept-long')
    await past()
    await pressOnce([195, IPHONE.top / 2])
    if (await isOpen()) problems.push('a tap on the page above the longest closed nothing')
    await inset(NONE)
    check('with an iPhone\'s own insets, its cross is in one place at the shortest and at the longest, whole in the lowest 80 points of the window and clear of the home indicator, where a tap closes it; and at the longest, which ends 8 below the status bar, a tap on the page above it does too', problems.length === 0 && JSON.stringify(crosses.nothing) === JSON.stringify(crosses['kept-long']), JSON.stringify({ problems, crosses }))
  }

  // Under the pointer, pressed and in focus: the cross, the control that asks
  // again, a question and a file. Let go of elsewhere, a press is none.
  const held = (control) => async (selector) => {
    await page.hover(control)
    await page.mouse.down()
    await settle()
    return async () => {
      const is = await page.$eval(control, (element) => element.matches(':active'))
      await page.mouse.move(0, 0)
      await page.mouse.up()
      await settle()
      return is && (await page.$(selector)) !== null
    }
  }
  const over = (control) => async () => {
    await page.hover(control)
    await settle()
    return () => page.$eval(control, (element) => element.matches(':hover'))
  }
  const focused = (control) => async () => {
    await page.$eval(control, (element) => element.focus({ focusVisible: true }))
    await settle()
    return () => page.$eval(control, (element) => element.matches(':focus-visible'))
  }
  const hasPointer = await page.evaluate(() => matchMedia('(hover: hover)').matches)
  const HOWS = { ...(hasPointer && { 'under the pointer': over }), 'pressed': held, 'in focus': focused }
  const QUESTION = `${DIALOG} li:nth-child(2) button`
  const FILE = `${DIALOG} li:nth-child(2) a`
  for (const [how, at] of Object.entries(HOWS)) {
    const found = []
    for (const [name, control, root] of [['kept-long', REFRESH, BODY], ['asked', QUESTION, BODY], ['files', FILE, BODY], ['kept-long', CLOSE, GLASS]]) {
      await open(name)
      found.push(root === BODY ? await contrastNow(at(control)) : await lowestOf(page, [root], { at: at(control) }))
      if (name === 'kept-long' && how !== 'pressed') await shoot(DIALOG, `kit-panel-dialog-${control === CLOSE ? 'cross' : 'refresh'}-${how.split(' ').at(-1)}`, { captureBeyondViewport: false })
      if (name === 'files' && how === 'in focus') await shoot(DIALOG, 'kit-panel-dialog-file-focus', { captureBeyondViewport: false })
      await page.mouse.move(0, 0)
      await shut()
    }
    const [words, marks] = ['words', 'marks'].map((which) => Math.min(...found.map((one) => one[which])))
    console.log(`  panel-dialog, ${mode.name}: from pixels, a control ${how}, the lowest words ${words.toFixed(2)} to 1, the lowest marks ${marks.toFixed(2)} to 1`)
    check(`from pixels, with its cross, the control that asks again, a question and a file each ${how}, every word keeps 4.5 to 1 and every mark 3 to 1`, found.every((one) => one.problems.length === 0) && marks < Infinity, found.flatMap((one) => one.problems).join(' | '))
  }

  // The cross while it is pressed: its face, beside its mark, in lightness of
  // 255. The pointer's shade is worked out from the theme where the device
  // has no pointer.
  await open('status')
  const cross = await boxOf(CLOSE)
  const face = { x: cross.left + 9, y: cross.top + 22 }
  const light = ([r, g, b]) => 0.2126 * r + 0.7152 * g + 0.0722 * b
  const drawn = async () => (await drawnAt(page, [face]))[0]
  const rest = await drawn()
  const hover = await page.evaluate((rest) => {
    const { r, g, b, a } = window.kit.parse(window.e2e.colour('glass-hover'))
    return rest.map((value, at) => [r, g, b][at] * a + value * (1 - a))
  }, rest)
  const letGo = await held(CLOSE)(DIALOG)
  const pressed = await drawn()
  await shoot(DIALOG, 'kit-panel-dialog-cross-pressed', { captureBeyondViewport: false })
  const wasPressed = await letGo()
  const stillOpen = await isOpen()
  await shut()
  const shades = { rest: light(rest), hover: light(hover), pressed: light(pressed) }
  console.log(`  panel-dialog, ${mode.name}: the cross's face, in lightness of 255, ${Object.entries(shades).map(([how, value]) => `${value.toFixed(1)} ${how}`).join(', ')}`)
  check(isDark ? 'its cross is lighter while it is pressed than the pointer\'s shade makes it, by enough to be seen' : 'its cross is darker while it is pressed than at rest, by enough to be seen',
    wasPressed && stillOpen && (isDark ? shades.pressed - shades.hover >= 5 : shades.rest - shades.pressed >= 10), JSON.stringify(shades))

  // Its focus rings, round its two controls, which stand where they are, so
  // that nothing is scrolled as a key comes to them.
  const rings = []
  await open('kept-long')
  await scrollTo(40)
  for (const control of [REFRESH, CLOSE]) {
    await page.keyboard.press('Tab')
    await settle()
    const ring = await page.evaluate((body) => ({ at: document.activeElement.dataset.testid, ...window.kit.focusRing(), meant: window.kit.token('ring'), scrolled: document.querySelector(body).scrollTop }), BODY)
    if (!control.includes(ring.at) || ring.scrolled !== 40 || ring.style !== 'solid' || ring.width !== 3 || ring.colour !== ring.meant || ring.contrast < 3) rings.push(JSON.stringify(ring))
  }
  check('Tab goes from its title to the control that asks again, and last to its cross, each with the theme\'s ring, 3 to 1 or more against what is round it, and scrolls nothing for them', rings.length === 0, rings.join(' | '))

  // Each question and each file, as a key comes to it from the one before it and
  // from the one after it, stands clear of both rows whole: its words, its circle
  // or its picture, and the ring that goes round all of them.
  const reached = []
  for (const [width, height] of isPhone ? [[390, 844], [390, 800], [320, 568], [667, 375], [844, 390]] : [[1280, 800], [768, 1024], [844, 390]]) {
    await page.setViewport({ ...mode.viewport, width, height })
    await settle()
    for (const name of ['asked', 'kept-asked', 'files']) {
      await open(name)
      const questions = await page.$$eval(`${DIALOG} ${ROW_CONTROLS}`, (each) => each.length)
      const found = { forwards: 0, backwards: 0 }
      for (const way of Object.keys(found)) {
        if (way === 'backwards') await page.keyboard.down('Shift')
        for (let turn = 0; turn < questions + 3 && found[way] < questions; turn += 1) {
          await page.keyboard.press('Tab')
          await settle()
          const clear = await page.$eval(DIALOG, clearWhole)
          if (clear === null) continue
          found[way] += 1
          if (clear.length) reached.push(`${name} at ${width} by ${height}, ${way}: ${clear.join(' | ')}`)
        }
        if (way === 'backwards') await page.keyboard.up('Shift')
        if (found[way] !== questions) reached.push(`${name} at ${width} by ${height}, ${way}: ${found[way]} of ${questions}`)
      }
      await shut()
    }
  }
  await page.setViewport(mode.viewport)
  await settle()
  check('a question or a file that a key comes to, from the one before it or the one after, stands whole between the rows at the head and at the foot, with what is suggested, its file, its circle or its picture and its ring, in a window of each size', reached.length === 0, reached.join(' | '))

  // What passes under the control at its head, and under its cross at a
  // phone's foot: the control stays, the title, the reason and the age pass
  // with the blocks, and what is drawn over them gives way at the end of its
  // own row. The letters are read as they pass, a few points at a time, by a
  // line's height, with the fade over them and with it taken off.
  const HEAD = { title: `${DIALOG} h2`, why: `${DIALOG} [data-testid=panel-why]`, block: `${DIALOG} li` }
  const placesOf = async () => Object.fromEntries(await Promise.all(Object.entries({ ...HEAD, refresh: REFRESH, close: CLOSE }).map(async ([name, selector]) => [name, (await boxOf(selector)).top])))
  await shut()
  await open('long-rows')
  const seenAt = async () => page.$eval(FADES.head, (fade) => getComputedStyle(fade).opacity)
  const atRest = { places: await placesOf(), fade: await seenAt() }
  await scrollTo(100)
  const after = { places: await placesOf(), fade: await seenAt() }
  const moved = Object.fromEntries(Object.entries(after.places).map(([name, top]) => [name, Math.round(atRest.places[name] - top)]))
  check('as it is scrolled the control that asks again stays, and its cross; the title, the reason and the age, and the blocks, pass; and what is drawn over them at the head is there only then',
    JSON.stringify([moved, atRest.fade, after.fade]) === JSON.stringify([{ title: 100, why: 100, block: 100, refresh: 0, close: 0 }, '0', '1']), JSON.stringify({ moved, fades: [atRest.fade, after.fade] }))
  async function lettersIn(clips, from, by = 5) {
    const most = clips.map(() => 0)
    for (let up = 0; up < 25; up += by) {
      await page.$eval(BODY, (body, top) => (body.scrollTop = top), from + up)
      for (const [index, clip] of clips.entries()) most[index] = Math.max(most[index], await sharpest(page, clip))
    }
    return most
  }
  const [box, refresh] = [await boxOf(DIALOG), await boxOf(REFRESH)]
  const { top } = await boxOf(CLOSE)
  const ROWS = {
    head: { fade: await boxOf(FADES.head), solid: [box.top, refresh.bottom], beside: [refresh.bottom + 16, refresh.bottom + 40], row: [box.top, refresh.bottom + 16] },
    ...(isPhone && { foot: { fade: await boxOf(FADES.foot), solid: [top, box.bottom], beside: [top - 40, top - 16], row: [top - 16, box.bottom] } }),
  }
  for (const [where, { fade, solid, beside, row }] of Object.entries(ROWS)) {
    const clips = [solid, beside].map(([from, to]) => ({ x: box.left + 36, y: from, width: 160, height: to - from }))
    const [under, next] = await lettersIn(clips, 60)
    await page.$eval(FADES[where], (drawn) => (drawn.style.visibility = 'hidden'))
    const [bare, whole] = await lettersIn(clips, 60)
    await page.$eval(FADES[where], (drawn) => drawn.style.removeProperty('visibility'))
    check(`what passes under the ${where === 'head' ? 'control at its head' : 'cross at its foot'} is not read there: no letter is a fiftieth as sharp as with nothing over it, down to that control's own edge; and outside that row, 16 further, each is as sharp as it is without`,
      bare > 60 && whole > 60 && under * 50 <= bare && next >= whole * 0.98 && Math.abs(fade.top - row[0]) <= 0.5 && Math.abs(fade.bottom - row[1]) <= 0.5, JSON.stringify({ under, bare, next, whole, fade: [fade.top, fade.bottom], row }))
  }
  // Its foot from a tablet's width, which has no control: a fade as high as the
  // room under the last block, gone where that begins and whole at the edge.
  if (!isPhone) {
    const clips = [[box.bottom - 3, box.bottom - 1], [box.bottom - 40, box.bottom - 16]].map(([from, to]) => ({ x: box.left + 36, y: from, width: 160, height: to - from }))
    const fade = await boxOf(FADES.foot)
    const [under, next] = await lettersIn(clips, 60, 2)
    await page.$eval(FADES.foot, (drawn) => (drawn.style.visibility = 'hidden'))
    const [bare, whole] = await lettersIn(clips, 60, 2)
    await page.$eval(FADES.foot, (drawn) => drawn.style.removeProperty('visibility'))
    check('what passes at its foot is not cut by its edge: there no letter is a sixth as sharp as with nothing over it, and 16 above that each is as sharp as it is without', bare > 60 && whole > 60 && under * 6 <= bare && next >= whole * 0.98 && Math.abs(fade.top - box.bottom + 16) <= 0.5 && Math.abs(fade.bottom - box.bottom) <= 0.5, JSON.stringify({ under, bare, next, whole, fade: [fade.top, fade.bottom], edge: box.bottom }))
  }
  await scrollTo(100)
  await shoot(DIALOG, 'kit-panel-dialog-passing', { captureBeyondViewport: false })
  await shut()

  // The fade at the head is the panel's own, and is as high where there is no
  // control on it: of what passes there nothing is read, nor cut by the
  // panel's edge, and what is under that is as it was.
  await open('asked')
  const edge = (await boxOf(DIALOG)).top
  const bands = [[edge, edge + 58], [edge + 74, edge + 98]].map(([from, to]) => ({ x: box.left + 36, y: from, width: 160, height: to - from }))
  const bare = await page.$eval(DIALOG, fadeOf)
  await scrollTo(60)
  const fade = await page.$eval(DIALOG, fadeOf)
  const [under, next] = await lettersIn(bands, 60)
  await page.$eval(FADES.head, (drawn) => (drawn.style.visibility = 'hidden'))
  const [cut, whole] = await lettersIn(bands, 60)
  await page.$eval(FADES.head, (drawn) => drawn.style.removeProperty('visibility'))
  await shut()
  check('one with no control at its head has the same fade there once something has passed under its edge, and none before: nothing that passes is read there or cut by that edge, and what is below it is as sharp as without',
    bare === null && fade?.top === 0 && fade.height === 74 && cut > 60 && under * 50 <= cut && next >= whole * 0.98, JSON.stringify({ bare, fade, under, cut, next, whole }))

  // A tap on the blank beside either control, or at a head that has none,
  // where all that a question says, or a file, has passed under the row, presses
  // nothing, in a low window; one in the open is pressed; and a drag begun on that
  // blank, or a wheel over it, scrolls what passes there.
  const strays = []
  await page.setViewport({ ...mode.viewport, height: isPhone ? 800 : 500 })
  await settle()
  for (const [name, where] of [['kept-asked', 'head'], ['asked', 'head'], ['files', 'head'], ...(isPhone ? [['kept-asked', 'foot'], ['files', 'foot']] : [])]) {
    await open(name)
    const { left, top, bottom } = await boxOf(DIALOG)
    const [x, y] = [left + 100, where === 'head' ? top + 14 + 22 : (await boxOf(CLOSE)).top + 22]
    // Scrolls a question's row to a height in the window, by a place further
    // from its upper edge, or its lower, than half a target, so that a finger
    // there is on no other; and gives whether one came there.
    const bring = (to, edge) => page.$eval(BODY, (body, { to, edge, controls }) => {
      const placeOf = (question) => question.closest('li').getBoundingClientRect()[edge] + (edge === 'top' ? 24 : -24)
      return [...body.querySelectorAll(controls)].some((question) => {
        body.scrollTop += placeOf(question) - to
        return Math.abs(placeOf(question) - to) <= 1
      })
    }, { to, edge, controls: ROW_CONTROLS })
    const said = {}
    await past()
    for (const [how, at] of [['open', (top + bottom) / 2], ['hidden', y]]) {
      const isThere = await bring(at, where === 'head' ? 'bottom' : 'top')
      await settle()
      const before = await says()
      await pressOnce([x, at])
      said[how] = [isThere, (await says()).slice(before.length).trim()]
    }
    const scrolled = async () => page.$eval(BODY, (body) => body.scrollTop)
    await scrollTo(60)
    const from = await scrolled()
    const by = where === 'head' ? 1 : -1
    if (mode.viewport.hasTouch) {
      await page.touchscreen.touchStart(x, y)
      for (let step = 1; step <= 6; step += 1) await page.touchscreen.touchMove(x, y + by * step * 15)
      await page.touchscreen.touchEnd()
    } else {
      await page.mouse.move(x, y)
      await page.mouse.wheel({ deltaY: -by * 60 })
      await page.waitForFunction((where, from) => document.querySelector(where).scrollTop !== from, { timeout: 3000 }, BODY, from).catch(() => {})
      await page.mouse.move(0, 0)
    }
    await settle()
    const to = await scrolled()
    if (!said.open[0] || !/^(reply-\d+|(view|read)-\S+)$/.test(said.open[1]) || !said.hidden[0] || said.hidden[1] !== '' || (from - to) * by < 30) strays.push(`${name}, at its ${where}: ${JSON.stringify({ said, from, to })}`)
    await shut()
  }
  await page.setViewport(mode.viewport)
  await settle()
  check(`at its head, with a control there or without${isPhone ? ', and beside its cross at the foot' : ''}, a press where all that a question or a file says has passed out of sight does nothing, and one on either in the open does; and what is scrolled from there scrolls what passes`, strays.length === 0, strays.join(' | '))

  // Wherever two long panels are scrolled to, a question of which no word can
  // be seen takes a press nowhere on its row, and one of which some can takes it
  // wherever any of its row is seen, and nowhere that the panel is drawn whole
  // over it, as beside its controls. What is seen is read from pictures of the
  // panel, one at each place. Each row is held at each of its heights in the
  // panel by what is there to take a press; and near either edge it is pressed:
  // one that cannot be read half way over what is seen of it, its blank edge,
  // the end of its circle or a ghost under a fade, and at the end of that
  // nearest its words, by a touch a point wide and by one as wide as a target;
  // and one that can on the words that are seen, at the end of what is seen of
  // it, and where none of it is, as far from that as no finger there reaches. On
  // a phone upright and on its side, with an iPhone's own insets too; and on a
  // laptop in a window so low that questions pass at the foot. At every place, a
  // point apart; and in larger text at every seventh, by which each edge meets
  // the rows, which are of many heights, at every point of theirs. In the light
  // modes alone, since a theme moves nothing; and with less motion, so that each
  // fade is there as soon as something passes under it.
  if (!isDark) {
    await inMotion(true)
    const windows = isPhone ? [[390, 844, IPHONE], [844, 390, ON_ITS_SIDE]] : [[1280, 500, NONE]]
    for (const [text, by] of [[100, 1], [150, 7], [200, 7]]) {
      await inText(text === 100 ? '' : `${text}%`)
      const walked = { places: 0, unread: 0, read: 0, under: 0 }
      const found = { unread: [], read: [], under: [] }
      for (const [width, height, insets] of [...(isPhone && text === 100 ? [[390, 844, NONE]] : []), ...windows]) {
        await page.setViewport({ ...mode.viewport, width, height })
        if (isPhone) await inset(insets)
        await settle()
        for (const name of ['asked', 'kept-asked']) {
          await open(name)
          await past()
          const { clip, high } = await page.$eval(DIALOG, beginWalk, by)
          const picture = () => page.screenshot({ clip, encoding: 'base64', captureBeyondViewport: false, optimizeForSpeed: true })
          const walk = (step, ...given) => page.evaluate((step, given) => window.walk[step](...given), step, given)
          const fades = (visibility) => page.$$eval(Object.values(FADES).join(), (each, visibility) => each.forEach((fade) => (fade.style.visibility = visibility)), visibility)
          // All of its words with neither fade over them; and then both fades
          // over black, where something passes under each.
          await fades('hidden')
          for (let top = 0; top < high; top += clip.height / 2) {
            await scrollTo(top)
            await walk('weigh', await picture())
          }
          await fades('')
          await scrollTo(60)
          await walk('see', await overColour(page, `${BODY} > div`, 'black', picture, Object.values(FADES).join()))
          while (await walk('on')) {
            walked.places += 1
            const presses = (await walk('read', await picture())).flatMap(({ at: [x, y], of }) => {
              walked[of] += 1
              if (!mode.viewport.hasTouch) return [page.mouse.click(x, y)]
              return (of === 'read' ? [1] : [1, 22]).flatMap((radius) => [
                cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x, y, radiusX: radius, radiusY: radius }] }),
                cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] }),
              ])
            })
            await Promise.all(presses)
          }
          const where = `${name} at ${width} by ${height}${insets === NONE ? '' : ', with insets'}`
          for (const [of, problems] of Object.entries(await walk('found'))) found[of].push(...problems.map((problem) => `${where}, ${problem}`))
          await page.mouse.move(0, 0)
          await shut()
        }
      }
      console.log(`  panel-dialog, ${mode.name}: with the text at ${text}%, at ${walked.places} places that it is scrolled to, ${walked.unread} places pressed on questions of which no word can be seen, ${walked.read} on others that pass under an edge, and ${walked.under} where the panel is drawn whole over one of those`)
      const holds = (what, of) => check(`with the text at ${text}%, ${what}`, found[of].length === 0 && walked[of] > 40, JSON.stringify({ walked, found: found[of].length, some: found[of].slice(0, 8) }))
      holds(`wherever ten questions are scrolled to, ${isPhone ? 'on a phone upright and on its side, with an iPhone\'s insets, ' : ''}one of which no word can be seen takes no press${mode.viewport.hasTouch ? ', narrow or as wide as a target,' : ''} anywhere on its row`, 'unread')
      holds('one of which some words can be seen takes a press wherever any of its row is seen, what is under a fade of it too', 'read')
      holds('and none where the panel is drawn whole over it, as on the blank beside its controls', 'under')
    }
    if (isPhone) await inset(NONE)
    await page.setViewport(mode.viewport)
    await inText('')
    await inMotion(false)
  }

  // At the end of the longest, nothing of its last block is under the cross,
  // nor cut by the dialog's foot, and all of it takes a press.
  const ends = []
  for (const name of ['kept-long', 'asked', 'asked-to-read', 'long-rows', 'long-head']) {
    await open(name)
    await scrollTo(1e6)
    const { last, isOnIt } = await page.$eval(BODY, (body) => {
      const block = [...body.querySelectorAll('[data-testid^=block-]')].at(-1)
      const { left, bottom } = block.getBoundingClientRect()
      return { last: bottom, isOnIt: block.contains(document.elementFromPoint(left + 100, bottom - 2)) }
    })
    const [{ top }, { bottom }] = [await boxOf(CLOSE), await boxOf(DIALOG)]
    if (!isOnIt) ends.push(`${name}: a press on the last block's lowest edge is not on it`)
    if (last > (isPhone ? top : bottom)) ends.push(`${name}: its last block ends at ${last}, its cross from ${top}, its foot at ${bottom}`)
    if (name === 'asked') await shoot(DIALOG, 'kit-panel-dialog-asked-at-its-end', { captureBeyondViewport: false })
    await shut()
  }
  check('at the end of the longest nothing of the last block is under its cross, or past its foot, and a press on its lowest edge is on it', ends.length === 0, ends.join(' | '))

  // At a phone's narrowest, with the text twice as large: each of them, by its
  // sides and its controls; and what is under the longest title and the
  // longest cause.
  if (isPhone) {
    await inText('200%')
    await inMotion(true)
    await page.setViewport({ ...mode.viewport, width: 320 })
    const large = []
    for (const name of names) {
      await open(name)
      large.push(...(await sides()).map((problem) => `${name}: ${problem}`))
      await shut()
    }
    check('at 320, the text at 200%, every control of each is 44 by 44 at the least too, and nothing of any runs past the side', large.length === 0, large.join(' | '))
    await inMotion(false)
    const problems = []
    for (const height of [mode.viewport.height, 568]) {
      await page.setViewport({ ...mode.viewport, width: 320, height })
      await open('long-head')
      const { found, high, room } = await page.$eval(DIALOG, broughtWhole)
      if (high < 2 * height) problems.push(`at ${height}, a head only ${high} high`)
      problems.push(...found.map((problem) => `at ${height}, in a room of ${room}: ${problem}`))
      if (height === 568) await shoot(DIALOG, 'kit-panel-dialog-long-head-twice-as-large', { captureBeyondViewport: false })
      await shut()
    }
    await page.setViewport(mode.viewport)
    await inText('')
    check('at 320, the text at 200%, under the longest title and the longest cause there are, each block can be brought whole between the control at its head and the cross at its foot, in a window as low as 568 too', problems.length === 0, problems.join(' | '))
  }

  // How much its height changes as it is read, which is held to nothing.
  const changes = {}
  for (const name of ['first-rows', 'first-pictures', 'first-reading', 'never-again']) {
    await open(name)
    const before = (await boxOf(DIALOG)).height
    await answer('filled')
    changes[name] = Math.round(((await boxOf(DIALOG)).height - before) * 10) / 10
    await shut()
  }
  console.log(`  panel-dialog, ${mode.name}: as it is read its height changes by ${Object.entries(changes).map(([name, points]) => `${points} (${name})`).join(', ')}`)

  // Asked for again by a key: held until the answer, and heard; heard again
  // where that fails, the focus where it was; and once it is filled, the focus
  // on its title, and nothing scrolled for it.
  await open('long-rows')
  await page.keyboard.press('Tab')
  const told = []
  const now = async () => {
    told.push(await page.evaluate((where) => {
      const control = document.querySelector(where)
      return [document.querySelector('[data-testid=panel-status]').textContent, control?.getAttribute('aria-disabled') ?? null, Boolean(control?.querySelector('[data-slot=spinner]'))]
    }, REFRESH), await focus())
  }
  const before = await says()
  await scrollTo(260)
  const fourth = () => page.$eval(`${DIALOG} li:nth-child(4)`, (row) => row.getBoundingClientRect().top)
  await now()
  await page.keyboard.press('Enter')
  await settle()
  await now()
  await page.keyboard.press('Enter')
  await settle()
  await answer('failed')
  await now()
  await page.keyboard.press('Enter')
  await settle()
  const stood = await fourth()
  await answer('filled')
  await now()
  const [asked, strayed] = [(await says()).slice(before.length).trim(), Math.abs((await fourth()) - stood)]
  await shut()
  const CONTROL = 'panel-refresh'
  check('asked for again by a key it says so, its control held with a spinner in the arrow\'s place and asking for nothing more; where that fails it is heard why, the focus still there; and once it is filled the control has gone and the focus is on its title, with nothing scrolled for it',
    JSON.stringify(told) === JSON.stringify([['', null, false], CONTROL, ['Refreshing…', 'true', true], CONTROL, ['The server is not responding.', null, false], CONTROL, ['', null, false], 'its title']) && asked === 'retry retry' && strayed <= 1, JSON.stringify({ told, asked, strayed }))

  // What Chrome's accessibility tree has of it, in order.
  const heardOf = async (name, then) => {
    await open(name)
    await then?.()
    const tree = await page.accessibility.snapshot({ root: await page.$(DIALOG), interestingOnly: false })
    await shut()
    const flat = (node) => [node, ...(node.role === 'button' ? [] : (node.children ?? []).flatMap(flat))]
    return flat(tree).filter((node) => node.name && !['InlineTextBox', 'listitem', 'ListMarker'].includes(node.role)).map((node) => `${node.role} ${plain(node.name).trim()}`)
  }
  const inOrder = await heardOf('kept-long')
  const cause = 'The conversation cannot be opened. Its key does not match it, or its file is damaged. Restore the key, or move conversation.db to another folder to rebuild the conversation from the memory.'
  const meant = ['dialog Google Calendar', 'heading Google Calendar', `StaticText ${cause}`, 'StaticText As of today at 07:56', 'button Refresh Google Calendar', 'StaticText Call with Nina', 'StaticText Museum number 7, with its garden and its two courts', 'button Close']
  const spots = meant.map((line) => inOrder.indexOf(line))
  const once = meant.every((line) => inOrder.filter((each) => each === line).length === 1)
  check('a screen reader has a dialog by its title, then why it could not be read, once, and how old it is, the control that asks for it again, its blocks, and last its cross', once && spots[0] === 0 && spots.every((spot, at) => at === 0 || spot > spots[at - 1]) && inOrder.at(-1) === 'button Close', JSON.stringify({ spots, inOrder }))
  // Asked for again, and refused again; and a first read that fails: why is
  // heard once, at the head, and in the same place among the rest.
  const again = await heardOf('kept-long', async () => {
    await page.focus(REFRESH)
    await page.keyboard.press('Enter')
    await settle()
    await answer('failed')
  })
  const first = await heardOf('first-rows', () => answer('failed'))
  const whys = [[again, cause, meant], [first, 'The server is not responding.', ['dialog Google Calendar', 'heading Google Calendar', 'StaticText The server is not responding.', 'button Refresh Google Calendar', 'button Close']]].map(([tree, why, order]) => {
    const spots = order.map((line) => tree.indexOf(line))
    return [tree.filter((line) => line === `StaticText ${why}`).length, spots.every((spot, at) => spot >= 0 && (at === 0 || spot > spots[at - 1]))]
  })
  check('and where it could not be read again, or a first time, why is in the tree once, in its place after the title', JSON.stringify(whys) === '[[1,true],[1,true]]', JSON.stringify({ whys, again, first }))
  const loading = await heardOf('first-rows')
  check('and of one that is read for the first time, its title, that it is loading, and its cross, and nothing of its shapes', JSON.stringify(loading.filter((line) => !/^status /.test(line))) === JSON.stringify(['dialog Google Calendar', 'heading Google Calendar', 'StaticText Google Calendar', 'StaticText Google Calendar is loading', 'button Close']), JSON.stringify(loading))

  // With less motion asked for: it stands where it will as soon as it opens,
  // its shapes and its spinner are still, and what is drawn over what passes
  // is there at once.
  await inMotion(true)
  const still = []
  for (const name of ['first-rows', 'never-again', 'kept-long']) {
    const start = await page.evaluate(async (control, where) => {
      document.querySelector(control).click()
      await new Promise((resolve) => requestAnimationFrame(resolve))
      return document.querySelector(where).getBoundingClientRect().top
    }, opener(name), DIALOG)
    await settle()
    const { top } = await boxOf(DIALOG)
    if (Math.abs(top - start) > 0.5) still.push(`${name} rises from ${start} to ${top}`)
    const { moving, fade } = await page.evaluate(async ({ body, fade }) => {
      document.querySelector(body).scrollTop = 100
      await new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve)))
      return { moving: document.getAnimations().filter((each) => each.playState === 'running').length, fade: getComputedStyle(document.querySelector(fade)).opacity }
    }, { body: BODY, fade: FADES.head })
    if (moving || (name === 'kept-long' && fade !== '1')) still.push(`${name}: ${moving} moving, its fade at ${fade}`)
    await shut()
  }
  await inMotion(false)
  check('where less motion is asked for, it stands in its place as it opens, its shapes and its spinner are still, and what is drawn over what passes is there at once', still.length === 0, still.join(' | '))
  await cdp.detach()
}

// Runs in the page, on a dialog: takes from the eye, or gives back, what is
// not wholly in the open: words and marks under the row at its head or the one
// at its foot, while something passes there, or else in a rounded corner, where
// a picture has what is round the dialog.
function inTheOpen(dialog, isOnly) {
  if (!isOnly) {
    for (const part of dialog.querySelectorAll('[data-is-under]')) {
      part.style.removeProperty('visibility')
      delete part.dataset.isUnder
    }
    return
  }
  const box = dialog.getBoundingClientRect()
  const [head, foot] = ['head', 'foot'].map((where) => dialog.querySelector(`[data-testid=panel-${where}-fade]`))
  const from = window.e2e.unseen(head) ? box.top : head.getBoundingClientRect().bottom
  const to = window.e2e.unseen(foot) ? box.bottom - 4 : foot.getBoundingClientRect().top
  const body = dialog.querySelector('[data-testid=panel-body]')
  for (const part of [...window.e2e.texts(body, { anywhere: true }), ...body.querySelectorAll('svg')]) {
    if (part.closest('[data-testid=panel-refresh], [data-testid=panel-close]')) continue
    const { top, bottom } = part.getBoundingClientRect()
    if (top >= from - 0.5 && bottom <= to + 0.5) continue
    part.dataset.isUnder = ''
    part.style.visibility = 'hidden'
  }
}

// Runs in the page, on a dialog: where it stands and how high it is. `edge` is
// the room between it and a phone's sides and foot, or a wider window's top.
function standsLook(dialog, { edge, isPhone }) {
  const { themed } = window.e2e
  const problems = []
  const near = (what, found, meant) => Math.abs(found - meant) <= 0.5 || problems.push(`${what} ${found}, for ${meant}`)
  const box = dialog.getBoundingClientRect()
  const [width, height] = [document.documentElement.clientWidth, window.innerHeight]
  if (!dialog.matches(':modal') || document.activeElement !== dialog.querySelector('h2')) problems.push(`modal ${dialog.matches(':modal')}, the focus on ${document.activeElement.localName}`)
  if (getComputedStyle(dialog).borderTopLeftRadius !== themed('border-top-left-radius', '--radius-panel')) problems.push(`its corner ${getComputedStyle(dialog).borderTopLeftRadius}`)
  if (isPhone) {
    near('its left side', box.left, edge)
    near('its right side', box.right, width - edge)
    near('its foot', box.bottom, height - edge)
  } else {
    near('its width', box.width, parseFloat(themed('width', '--container-dialog')))
    near('its left side', box.left, width - box.right)
    near('its top', box.top, height - box.bottom)
  }
  // As high as what it holds, the room for the row at its foot under that; or,
  // where that is more than there is, up to its edge.
  const body = dialog.querySelector('[data-testid=panel-body]')
  const last = [...body.firstElementChild.children].filter((part) => !window.e2e.unseen(part) && getComputedStyle(part).position !== 'sticky').at(-1).getBoundingClientRect()
  if (body.scrollHeight > body.clientHeight + 1) near('its top, where it holds more than there is room for,', box.top, edge)
  else near('the room under what it holds', box.bottom - last.bottom, isPhone ? 44 + 14 + 8 : 16)
  if (box.top < edge - 0.5) problems.push(`its top ${box.top}`)
  const cross = dialog.querySelector('[data-testid=panel-close]').getBoundingClientRect()
  near('its cross from its side', box.right - cross.right, 14)
  if (isPhone) near('its cross from its foot', box.bottom - cross.bottom, 14)
  else near('its cross from its head', cross.top - box.top, 14)
  return problems
}

// Runs in the page, on a dialog: from here on, as window.walk, its walk from
// its start to its end, by so many points at a time. What is seen on the way is
// read from pictures of a strip of it, from its side, in which each line of
// words begins: this gives where that is, and how high what is scrolled is.
// Before the walk weigh() reads how much ink each line of the questions' words
// has, from pictures without the fades; and see() how much shows through at each
// height, from one of the fades over black. Then on() goes on to the next place,
// or says that it is at the end; and read() gives, by the picture there, where
// to press, and what each press is `of`: a question that cannot be read, one
// that can, or a part of that one that is under the panel where it is drawn
// whole. found() gives, by the same three, what was amiss, by the presses and
// on the way.
//
// How much is seen of a question's words is the ink that the picture has of the
// line that most is left of, as a share of all that line has. At LITTLE or less
// next to nothing of them is to be seen, and at CLEAR or more they plainly are.
// Between those, where one eye reads them and another does not, it may take a
// press or none, on all that is seen of its row alike.
function beginWalk(dialog, by) {
  const [LITTLE, CLEAR] = [0.1, 0.36]
  const found = { unread: [], read: [], under: [] }
  const body = dialog.querySelector('[data-testid=panel-body]')
  const box = dialog.getBoundingClientRect()
  const strip = { x: Math.ceil(box.left), y: Math.ceil(box.top), width: 200, height: Math.floor(box.height) }
  const x = strip.x + 100
  const [head, foot] = ['head', 'foot'].map((where) => dialog.querySelector(`[data-testid=panel-${where}-fade]`))
  const questions = [...body.querySelectorAll('ol button')]
  const nameOf = (question) => question.getAttribute('aria-label')
  const frame = () => new Promise((resolve) => requestAnimationFrame(resolve))

  // The lightness of a picture of the strip at a place in the window, and how
  // far apart its points are there.
  async function lightIn(picture) {
    const bytes = Uint8Array.from(atob(picture), (char) => char.charCodeAt(0))
    const image = await createImageBitmap(new Blob([bytes], { type: 'image/png' }))
    const g = new OffscreenCanvas(image.width, image.height).getContext('2d', { willReadFrequently: true })
    g.drawImage(image, 0, 0)
    const { data } = g.getImageData(0, 0, image.width, image.height)
    const scale = image.width / strip.width
    const light = (left, top) => {
      const at = (Math.floor((top - strip.y) * scale) * image.width + Math.floor((left - strip.x) * scale)) * 4
      return 0.2126 * data[at] + 0.7152 * data[at + 1] + 0.0722 * data[at + 2]
    }
    return { light, step: 1 / scale }
  }
  // The lines of a question's words that begin in the strip, a few letters from
  // its end.
  function linesOf(question) {
    const row = question.closest('li')
    const words = document.createTreeWalker(row, NodeFilter.SHOW_TEXT)
    const range = document.createRange()
    const lines = []
    while (words.nextNode()) {
      if (words.currentNode.parentElement.closest('.sr-only')) continue
      range.selectNode(words.currentNode)
      lines.push(...[...range.getClientRects()].filter(({ left }) => left < strip.x + strip.width - 40))
    }
    return lines
  }
  // How much ink a line has in a picture, by how much darker each point of it is
  // than the lightest at its height; and how high the middle of that ink is.
  function inkOf({ left, top, right, bottom }, { light, step }) {
    let [ink, high] = [0, 0]
    for (let y = Math.max(top, strip.y) + step / 2; y < Math.min(bottom, strip.y + strip.height); y += step) {
      let [lightest, sum, count] = [0, 0, 0]
      for (let at = left + step / 2; at < Math.min(right, strip.x + strip.width); at += step) {
        const here = light(at, y)
        lightest = Math.max(lightest, here)
        sum += here
        count += 1
      }
      ink += lightest * count - sum
      high += (lightest * count - sum) * y
    }
    return { ink, middle: high / ink }
  }

  // All the ink of each line, by its question and its place there.
  const whole = new Map()
  async function weigh(picture) {
    const drawn = await lightIn(picture)
    for (const question of questions) {
      for (const [index, line] of linesOf(question).entries()) {
        if (line.top >= strip.y && line.bottom <= strip.y + strip.height) whole.set(`${index} ${nameOf(question)}`, inkOf(line, drawn).ink)
      }
    }
  }
  // What share is seen of what stands at a height: by the picture of the fades,
  // or all of it where the fade at that edge is not there.
  let through
  async function see(picture) {
    const { light, step } = await lightIn(picture)
    const ground = light(x, strip.y)
    through = Array.from({ length: strip.height / step }, (_, at) => 1 - light(x, strip.y + (at + 0.5) * step) / ground)
  }
  function shownAt(y) {
    const at = (y - strip.y) / strip.height
    return window.e2e.unseen(at < 0.5 ? head : foot) ? 1 : through[Math.floor(at * through.length)]
  }

  // How much is seen of each question's words at this place; and the presses
  // given there and not yet heard, each on a question that can be read.
  let seen = new Map()
  let waited = []
  let top = -by
  dialog.addEventListener('click', ({ target, clientY }) => {
    const question = target.closest('ol button')
    if (!question) return
    // Chrome moves a tap near a control's edge some points into it, so the one
    // heard is the nearest to it of those given on that question.
    const [heard] = waited.filter((each) => each.question === question).sort((one, other) => Math.abs(one.y - clientY) - Math.abs(other.y - clientY))
    waited = waited.filter((each) => each !== heard)
    if (seen.get(question) <= LITTLE) found.unread.push(`scrolled by ${top}, pressed at ${clientY}: ${nameOf(question)}`)
    else if (shownAt(clientY) === 0) found.under.push(`scrolled by ${top}, pressed at ${clientY}: ${nameOf(question)}`)
  })
  async function on() {
    if (waited.length) await frame()
    found.read.push(...waited.map(({ question, y }) => `scrolled by ${top}, pressed at ${y}: not ${nameOf(question)}`))
    waited = []
    top += by
    if (top > body.scrollHeight - body.clientHeight) return false
    body.scrollTop = top
    await frame()
    return true
  }
  async function read(picture) {
    const drawn = await lightIn(picture)
    const places = []
    seen = new Map()
    for (const question of questions) {
      const row = question.closest('li')
      const from = row.getBoundingClientRect().top
      const heights = Array.from({ length: row.clientHeight }, (_, at) => from + at + 0.5).filter((y) => y > strip.y && y < strip.y + strip.height)
      if (!heights.length) continue
      const lines = linesOf(question).map((line, index) => {
        const { ink, middle } = inkOf(line, drawn)
        return { share: ink / whole.get(`${index} ${nameOf(question)}`), middle }
      })
      const share = Math.max(...lines.map((line) => line.share))
      if (Number.isNaN(share)) throw new Error(`a line of ${nameOf(question)} was never whole in a picture`)
      seen.set(question, share)
      const takes = heights.filter((y) => question.contains(document.elementFromPoint(x, y)))
      // Where the one becomes the other Chrome takes a press a point either way.
      const [open, under] = [(share) => share > 0, (share) => share === 0].map((is) => heights.filter((y) => [y - 1, y, y + 1].every((near) => is(shownAt(near)))))
      const amiss = (of, strays) => strays.length && found[of].push(`scrolled by ${top}, ${share.toFixed(2)} of it seen: ${nameOf(question)}, from ${strays[0]} to ${strays.at(-1)}`)
      if (share <= LITTLE) amiss('unread', takes)
      else {
        if (share >= CLEAR || takes.length) amiss('read', open.filter((y) => !takes.includes(y)))
        amiss('under', takes.filter((y) => under.includes(y)))
      }
      if (!open.length || heights.every((y) => shownAt(y) === 1)) continue
      const isAtHead = shownAt(heights[0]) < shownAt(heights.at(-1))
      if (share <= LITTLE) {
        places.push(...[isAtHead ? open.at(-1) : open[0], open[Math.floor(open.length / 2)]].map((y) => ({ at: [x, y], of: 'unread' })))
      } else if (share >= CLEAR) {
        const clear = lines.filter((line) => line.share >= CLEAR)
        // A point within the panel, whose own edge a tap may be rounded past.
        for (const y of [clear.at(isAtHead ? 0 : -1).middle, open.at(isAtHead ? 1 : -2)]) {
          places.push({ at: [x, y], of: 'read' })
          waited.push({ question, y })
        }
        // Further from what is seen of it than half a target.
        const [far] = under.filter((y) => open.every((other) => Math.abs(other - y) > 24))
        if (far) places.push({ at: [x, far], of: 'under' })
      }
    }
    return places
  }
  window.walk = { weigh, see, on, read, found: () => found }
  return { clip: strip, high: body.scrollHeight }
}

// Runs in the page, on a dialog: what of the question in focus is not in the
// open, by the parts of its row and by the box that its ring is drawn round;
// or null where the focus is on no question.
function clearWhole(dialog) {
  const row = document.activeElement.closest('li')
  if (!row) return null
  const [head, foot] = ['head', 'foot'].map((where) => dialog.querySelector(`[data-testid=panel-${where}-fade]`))
  const box = dialog.getBoundingClientRect()
  const from = window.e2e.unseen(head) ? box.top : head.getBoundingClientRect().bottom
  const to = window.e2e.unseen(foot) ? box.bottom : foot.getBoundingClientRect().top
  const ring = getComputedStyle(document.activeElement, '::after')
  const { top } = row.getBoundingClientRect()
  const parts = { 'its ring': { top: top + parseFloat(ring.top), bottom: top + parseFloat(ring.top) + parseFloat(ring.height) } }
  for (const part of row.querySelectorAll('h3 bdi, p, [data-slot=item-title], [data-slot=block-reply], [data-slot=picture], [data-slot=block-icon]')) parts[`"${part.textContent.trim().slice(0, 24) || part.dataset.slot}"`] = part.getBoundingClientRect()
  return Object.entries(parts).filter(([, part]) => part.top < from - 0.5 || part.bottom > to + 0.5).map(([what, part]) => `${what} from ${Math.round(part.top)} to ${Math.round(part.bottom)}, between ${Math.round(from)} and ${Math.round(to)}`)
}

// Runs in the page, on a dialog: the fade at its head, by how far under its
// edge it begins and how high it is, or null where none is seen.
function fadeOf(dialog) {
  const fade = dialog.querySelector('[data-testid=panel-head-fade]')
  if (window.e2e.unseen(fade)) return null
  const { top, height } = fade.getBoundingClientRect()
  return { top: top - dialog.getBoundingClientRect().top, height }
}

// Runs in the page, on a dialog: what it says large, or null where it says
// nothing so, and what is wrong with that by `meant`, its words, the line
// under them, and the colour of its niche: that of a ground, or of an old one.
function saysLook(dialog, meant) {
  const { colour, themed } = window.e2e
  const problems = []
  const part = dialog.querySelector('[data-testid=panel-says]')
  if (!part) return { found: null, problems: meant ? ['it says nothing large'] : [] }
  const [niche, words, line] = part.children
  const plain = (element) => element?.textContent.replace(/[\u2068\u2069]/g, '') ?? ''
  if (!meant) return { found: plain(words), problems }
  const [says, under, ground] = meant
  if (plain(words) !== says || plain(line) !== under) problems.push(`it says "${plain(words)}" over "${plain(line)}"`)
  const isOld = ground.endsWith('old')
  const FILLS = { well: 'niche-top', plain: 'niche-top', wanting: 'warning-subtle', wrong: 'destructive-subtle', old: 'muted' }
  const INKS = { well: 'niche-foreground', plain: 'niche-foreground', wanting: 'warning', wrong: 'destructive', old: 'muted-foreground' }
  const which = ground.replace(/-old$/, '')
  if (!getComputedStyle(niche).backgroundImage.includes(colour(FILLS[which])) || getComputedStyle(niche.querySelector('[data-testid=panel-mark]')).color !== colour(INKS[which])) problems.push(`its niche ${getComputedStyle(niche).backgroundImage}, its mark ${getComputedStyle(niche.querySelector('[data-testid=panel-mark]')).color}`)
  const look = getComputedStyle(words)
  const [size, ink] = isOld ? [themed('font-size', '--text-base'), colour('muted-foreground')] : [themed('font-size', '--text-xl'), colour('popover-foreground')]
  if (look.fontSize !== size || look.fontWeight !== '600' || look.color !== ink) problems.push(`its words ${look.fontSize} ${look.fontWeight} ${look.color}, for ${size} 600 ${ink}`)
  if (line && (getComputedStyle(line).fontSize !== themed('font-size', '--text-base') || getComputedStyle(line).color !== colour('muted-foreground'))) problems.push(`the line under them ${getComputedStyle(line).fontSize} ${getComputedStyle(line).color}`)
  return { found: plain(words), problems }
}

// Runs in the page, on a dialog scrolled so that each of its blocks begins
// under the row at its head, or as near as it goes: each line of words of a
// block that is not whole between that row and the one at the foot, and what
// is over the blocks where it has not passed with them; how high that is, and
// how much room there is.
function broughtWhole(dialog) {
  const body = dialog.querySelector('[data-testid=panel-body]')
  const from = dialog.querySelector('[data-testid=panel-head-fade]').getBoundingClientRect().bottom
  const to = dialog.querySelector('[data-testid=panel-foot-fade]').getBoundingClientRect().top
  const blocks = [...body.querySelectorAll('[data-testid^=block-]')]
  const found = []
  for (const block of blocks) {
    body.scrollTop += block.getBoundingClientRect().top - from
    const [head, begins] = [dialog.querySelector('[data-testid=panel-head]').getBoundingClientRect().bottom, block.getBoundingClientRect().top]
    if (head > begins + 0.5) found.push(`the head down to ${head}, over a block from ${begins}`)
    for (const element of window.e2e.texts(block, { anywhere: true })) {
      const range = document.createRange()
      range.selectNodeContents(element)
      const { top, bottom } = range.getBoundingClientRect()
      if (top < from - 0.5 || bottom > to + 0.5) found.push(`"${element.textContent.trim().slice(0, 24)}" from ${top} to ${bottom}, between ${from} and ${to}`)
    }
  }
  if (blocks.length < 4) found.push(`${blocks.length} blocks`)
  const high = body.scrollTop + blocks[0].getBoundingClientRect().top - body.getBoundingClientRect().top
  body.scrollTop = 0
  return { found, high, room: Math.round(to - from) }
}
