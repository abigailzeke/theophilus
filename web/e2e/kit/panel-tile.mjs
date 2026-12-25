// The tile of a panel of the dashboard, kit/pages/panel-tile.vue, driven by
// e2e/kit.mjs in each of its modes: what a tile is on each of its grounds,
// and its head; what leads it, by each kind and at each size; that no word
// of it is cut or broken, and that a tall tile has the items after the
// first that there is room for, each whole; a picture's place, and a file's
// icon where it cannot be loaded; a panel being read, one that could not
// be read again and one with nothing to say; its one control, which is the
// whole of it, its name and its ring, and the control that asks for the
// panel again, which the page answers when it is told to here; its words
// and its marks against what is behind them, from pixels, at rest and, on a
// laptop, under the pointer and pressed; and, on a phone, its controls and
// its sides at each width.
import { failsOnLinux } from '../on-linux.mjs'
import { atWidths, fixtures, lowestOf, pointedAt, wholeWords } from './panel-look.mjs'

export { fixtures }

const KINDS = ['time', 'who', 'picture', 'title', 'share', 'status', 'pair', 'questions', 'line']
const SIZES = ['small', 'wide', 'tall']
const EACH = SIZES.flatMap((size) => KINDS.map((kind) => ({ state: `tile-${kind}-${size}`, kind, size, ground: kind === 'status' ? 'well' : 'plain', faint: kind === 'status' })))
// Each state, and the ground it stands on.
const STATES = { loading: 'plain', kept: 'plain', 'kept-well': 'plain', again: 'plain', never: 'wrong', 'never-pending': 'plain', empty: 'plain', nothing: 'plain', wanting: 'wanting', wrong: 'wrong', 'wanting-kept': 'wanting', 'wrong-kept': 'wrong', connected: 'plain', off: 'plain', unlit: 'wrong', lost: 'plain', 'loading-tall': 'plain', 'kept-small': 'plain', 'lost-wide': 'plain' }
// Those whose mark stands large and faint behind them.
const FAINT = ['wanting', 'wrong', 'unlit']
// Those whose panel could not be read, and why, where that is in the head.
const FAILED = { kept: 'Could not refresh.', 'kept-well': 'The memory is unavailable.', 'kept-small': 'Could not refresh.', never: null, 'never-pending': 'Could not load this panel.', 'wanting-kept': 'Could not refresh.', 'wrong-kept': 'Could not refresh.' }
// Those whose words are as long as the server lets any be.
const LONGS = ['long', 'long-who', 'long-status', 'long-wanting', 'long-well', 'long-line', 'long-pair', 'long-picture', 'long-wide', 'long-who-wide']

export default async function panelTile(kit) {
  const { page, mode, check, state, section, press, tabTo, settle, shoot } = kit
  await page.waitForFunction((where) => [...document.querySelectorAll(`${where} [data-slot=picture] img`)].every((img) => img.complete), {}, section)

  for (const each of EACH) {
    const problems = [...await page.$eval(state(each.state), tileLook, each), ...await page.$eval(state(each.state), leadLook, each), ...await page.$eval(state(each.state), wholeWords)]
    check(`${each.state}: the panel's corner, padded 16, on its ground, its mark and its title small over what leads it, which is drawn as its kind is, no word of it cut or broken`, problems.length === 0, problems.join(' | '))
  }
  for (const [each, ground] of Object.entries(STATES)) {
    const problems = [...await page.$eval(state(`tile-${each}`), tileLook, { size: /tall/.test(each) ? 'tall' : /wide|^kept$|^again$/.test(each) ? 'wide' : 'small', ground, faint: FAINT.includes(each) }), ...await page.$eval(state(`tile-${each}`), wholeWords)]
    check(`tile-${each}: a tile as any other, on its ground, no word of it cut or broken`, problems.length === 0, problems.join(' | '))
  }
  for (const each of LONGS) {
    const problems = await page.$eval(state(`tile-${each}`), wholeWords, false)
    check(`tile-${each}: words as long as the server lets any be end at a whole line`, problems.length === 0, problems.join(' | '))
  }

  // The items after the first, on a tall tile: as many as there is room
  // for, and more where the grid makes it taller.
  const after = await page.$eval(state('tile-many'), afterLook)
  await page.$eval(state('tile-many'), (root) => (root.style.height = `${root.offsetHeight + 60}px`))
  const taller = await page.$eval(state('tile-many'), afterLook)
  await page.$eval(state('tile-many'), (root) => (root.style.height = ''))
  const least = await page.$eval(state('tile-many'), (root) => {
    root.style.alignSelf = 'start'
    root.style.alignItems = 'start'
    const height = root.firstElementChild.offsetHeight
    return height
  })
  const alone = await page.$eval(state('tile-many'), afterLook)
  await page.$eval(state('tile-many'), (root) => root.removeAttribute('style'))
  check('tile-many: at the foot of a tall tile, as many of the items after the first as there is room for, each whole and in order, more in a taller tile and one at the least',
    [after, taller, alone].every((each) => each.problems.length === 0) && taller.shown > after.shown && after.shown >= alone.shown && alone.shown >= 1 && after.shown < 9, JSON.stringify({ after, taller, alone, least }))

  const pictures = [...await page.$eval(state('tile-picture-small'), pictureLook, 'over'), ...await page.$eval(state('tile-picture-tall'), pictureLook, 'over'), ...await page.$eval(state('tile-picture-wide'), pictureLook, 'beside'), ...await page.$eval(state('tile-lost'), pictureLook, 'over', true), ...await page.$eval(state('tile-lost-wide'), pictureLook, 'beside', true), ...await page.$eval(state('tile-long-picture'), pictureLook, 'beside')]
  check('a picture fills its place, over its name on a small tile and a tall one and to the edges of a wide one\'s right half, clear of its words however long they are; and a file\'s icon stands in that place where it cannot be loaded', pictures.length === 0, pictures.join(' | '))

  const sizes = await page.evaluate((...where) => where.map((each) => {
    const root = document.querySelector(each)
    root.style.alignSelf = 'start'
    const { width, height } = root.firstElementChild.getBoundingClientRect()
    root.style.removeProperty('align-self')
    return [Math.round(width), Math.round(height)]
  }), state('tile-empty'), state('tile-connected'))
  check('tile-empty: with nothing to say it keeps the size it was given, as wide and as tall by itself as any other of that size', JSON.stringify(sizes[0]) === JSON.stringify(sizes[1]) && sizes[0][1] === 132, JSON.stringify(sizes))
  const heads = []
  for (const [each, why] of Object.entries(FAILED)) heads.push(...(await page.$eval(state(`tile-${each}`), headLook, why)).map((problem) => `${each}: ${problem}`))
  check('a tile that could not be read, on whatever ground, says why in its head, beside its title where there is room and under it where there is none, with the control to try again at the head\'s end, both in the failure\'s colour', heads.length === 0, heads.join(' | '))

  // What is heard of a tile, as Chrome's accessibility tree has it.
  const heard = await page.accessibility.snapshot({ root: await page.$(state('tile-time-tall')), interestingOnly: false })
  // A button is heard as one thing, by its name, whatever it holds.
  const flat = (node) => [node, ...(node.role === 'button' ? [] : (node.children ?? []).flatMap(flat))]
  const lines = flat(heard).filter((node) => node.name).map((node) => `${node.role} ${node.name.replace(/[\u2068\u2069]/g, '')}`)
  const name = 'Google Calendar: Call with Nina, today at 18:30. Next: Flight to Florence, Monday at 07:10.'
  check('a screen reader hears of a tile a heading that is one button, by the title and the glance\'s sentence, and nothing of what is drawn beside it', JSON.stringify(lines) === JSON.stringify([`heading ${name}`, `button ${name}`]), JSON.stringify(lines))

  // The whole tile is its control, a picture that leads it too; and the
  // control in its head is no part of it.
  const answered = state('tile-answered')
  const count = () => page.$eval(answered, (root) => Number(root.dataset.pressed))
  const before = await count()
  const corners = await page.$eval(state('tile-picture-wide'), hits)
  const own = await page.$eval(answered, hits)
  await press(`${answered} [data-testid=tile-lead]`)
  const pressed = await count()
  check('a press anywhere on a tile is its control\'s, on its picture too, but for one on the control that asks for it again', corners.length === 0 && own.join() === 'its head\'s end' && pressed === before + 1, JSON.stringify({ corners, own, before, pressed }))

  await tabTo(`${answered} [data-testid=tile-title]`)
  await settle()
  const ring = await page.$eval(`${answered} [data-testid=tile-title]`, ringLook)
  check('focused by the keyboard, a tile draws the theme\'s ring of 3 inside its own edge, 3 to 1 against its ground', ring.length === 0, ring.join(' | '))
  await shoot(answered, 'kit-tile-answered-focused')
  await page.keyboard.press('Tab')
  const reached = await page.evaluate(() => document.activeElement.dataset.testid)

  // The control to try again, whose page answers when it is told to: with
  // the kind of a failure, or with what was read.
  const answer = async (where, failure) => {
    await page.$eval(where, (root, detail) => root.dispatchEvent(new CustomEvent('kit-answer', { detail })), failure)
    await settle()
  }
  const told = (where) => page.$eval(where, (root) => {
    const again = root.querySelector('[data-testid=tile-retry]')
    return { again: again && (again.getAttribute('aria-disabled') === 'true' ? 'held' : 'free'), focused: document.activeElement.dataset.testid ?? null, says: root.querySelector('[role=status]').textContent.replace(/[\u2068\u2069]/g, ''), ground: root.querySelector('[data-testid=panel-tile]').dataset.ground, leads: root.querySelector('[data-testid=tile-lead]')?.textContent.trim() ?? 'a shape', pressed: root.dataset.pressed }
  })
  const SHOWN = { focused: 'tile-retry', ground: 'plain', leads: (await told(answered)).leads, pressed: String(pressed) }
  await page.keyboard.press('Enter')
  const asked = await told(answered)
  await answer(answered, 'failed')
  const missed = await told(answered)
  await page.keyboard.press('Enter')
  const askedAgain = await told(answered)
  await answer(answered, null)
  const read = await told(answered)
  const isAs = (found, meant) => Object.entries(meant).every(([key, value]) => found[key] === value)
  check('Tab goes on to the control that asks for it again; Enter holds it, focused, until the answer; one that failed again is said, the control free and still focused; and after one that did not, the focus is the title\'s and nothing is said',
    reached === 'tile-retry' && [asked, askedAgain].every((each) => isAs(each, { ...SHOWN, again: 'held', says: 'Refreshing…' })) && isAs(missed, { ...SHOWN, again: 'free', says: 'Could not refresh.' }) && isAs(read, { ...SHOWN, again: null, focused: 'tile-title', says: '' }), JSON.stringify({ reached, asked, missed, askedAgain, read }))
  await page.evaluate(() => document.activeElement?.blur())

  // One never read stands on the failure's ground until it is read again,
  // and returns to it where that fails too.
  const filled = state('tile-filled')
  const again = `${filled} [data-testid=tile-retry]`
  const unread = await told(filled)
  await press(again)
  const first = await told(filled)
  await answer(filled, 'unreachable')
  const still = await told(filled)
  await press(again)
  await answer(filled, null)
  const whole = await told(filled)
  const WHY = 'The server is not responding.'
  check('tile-filled: one never read is on the failure\'s ground, led by why; plain, a shape in place of its words, while it is read again; back on that ground, why it failed said, where it fails again; and plain, led by what it holds, once it is read',
    isAs(unread, { again: 'free', ground: 'wrong', leads: WHY, says: '' }) && isAs(first, { again: 'held', ground: 'plain', leads: 'a shape', says: 'Weekly usage is loading' }) && isAs(still, { again: 'free', ground: 'wrong', leads: WHY, says: WHY }) && whole.again === null && whole.ground === 'plain' && whole.leads.startsWith('24%') && whole.says === '', JSON.stringify({ unread, first, still, whole }))
  await page.evaluate(() => document.activeElement?.blur())

  // Words and marks, from pixels: at rest, and with the mouse on the tile,
  // then pressed, and on the control in its head. A phone has no hover.
  const drawn = [...EACH.map((one) => one.state), ...Object.keys(STATES).map((one) => `tile-${one}`), 'tile-long-status', 'tile-long-wanting', 'tile-long-well', 'tile-long'].map(state)
  const faintest = failsOnLinux(check, 'a line as long as any may be, on the ground of a panel that wants an answer, has less there', /^(tile-long-wanting, 4\.4\d: [^|]*(\| |$))+$/)
  const hold = async (how, words, selectors, at) => {
    const found = await lowestOf(page, selectors, { at })
    console.log(`  panel-tile, ${mode.name}: from pixels, ${how}, the lowest words ${found.words.toFixed(2)} to 1, the lowest marks ${found.marks.toFixed(2)} to 1`)
    faintest(`from pixels, ${words}, every word of a tile keeps 4.5 to 1 and every mark 3 to 1 against the least favourable point behind it, on each of its grounds`, found.problems.length === 0, found.problems.join(' | '))
  }
  await hold('at rest', 'at rest', drawn, null)
  if (!mode.viewport.isMobile) {
    const onTitle = pointedAt(kit, '[data-testid=tile-title]')
    const onAgain = pointedAt(kit, '[data-testid=tile-retry]')
    await hold('under the pointer', 'under the pointer', drawn, onTitle)
    await hold('pressed', 'pressed', drawn, async (selector) => {
      const isThere = await onTitle(selector)
      await page.mouse.down()
      await settle()
      return async () => {
        const is = await isThere() && await page.$eval(`${selector} [data-testid=tile-title]`, (title) => title.matches(':active'))
        // Let go of elsewhere, so that it is no press.
        await page.mouse.move(0, 0)
        await page.mouse.up()
        return is
      }
    })
    const colours = []
    await hold('its control to try again under the pointer', 'its control to try again under the pointer', Object.keys(FAILED).map((one) => state(`tile-${one}`)), async (selector) => {
      const isThere = await onAgain(selector)
      colours.push(...await page.$eval(`${selector} [data-testid=tile-retry]`, (control) => (getComputedStyle(control).color === window.e2e.colour('destructive') ? [] : [getComputedStyle(control).color])))
      return isThere
    })
    check('the control to try again keeps the failure\'s colour under the pointer', colours.length === 0, colours.join(' | '))
    await page.mouse.move(0, 0)
    await settle()
  }

  if (!mode.viewport.isMobile) return
  const narrow = await atWidths(kit, async () => [
    ...await page.$eval(section, (root) => [...window.e2e.controls(root).problems, ...window.e2e.pastTheSide(root.querySelectorAll('*')), ...(document.documentElement.scrollWidth > window.innerWidth ? [`the page is ${document.documentElement.scrollWidth} wide`] : [])]),
    ...(await Promise.all([...EACH.map((one) => one.state), ...Object.keys(STATES).map((one) => `tile-${one}`), 'tile-wide', 'tile-full', 'tile-many'].map(async (each) => (await page.$eval(state(each), wholeWords)).map((problem) => `${each}: ${problem}`)))).flat(),
    ...(await Promise.all(['tile-share-small', 'tile-full'].map((each) => page.$eval(state(each), ringClear)))).flat(),
  ])
  check('at 320, 360, 390 and 430 wide, every control of a tile is 44 by 44 at least, nothing runs past the side, and no word is cut or broken', narrow.length === 0, narrow.join(' | '))
}

// Runs in the page, on a tile's state: the tile itself and its head.
function tileLook(root, { size, ground, faint }) {
  const { colour, themed } = window.e2e
  const problems = []
  const tile = root.querySelector('[data-testid=panel-tile]')
  const style = getComputedStyle(tile)
  const box = tile.getBoundingClientRect()
  const least = parseFloat(themed('min-height', '--min-height-panel')) * (size === 'tall' ? 2 : 1)
  const GROUNDS = { plain: { fill: 'agent-tile', words: 'agent-tile-foreground', head: 'muted-foreground' }, wanting: { fill: 'warning-subtle', words: 'warning', head: 'warning' }, wrong: { fill: 'destructive-subtle', words: 'destructive', head: 'destructive' }, well: { words: 'niche-foreground', head: 'niche-foreground' } }
  const meant = GROUNDS[ground]
  if (tile.dataset.size !== size || tile.dataset.ground !== ground) problems.push(`${tile.dataset.size} on ${tile.dataset.ground}`)
  if (style.borderTopLeftRadius !== themed('border-top-left-radius', '--radius-panel') || style.padding !== '16px' || style.overflow !== 'hidden') problems.push(`corner ${style.borderTopLeftRadius}, padded ${style.padding}, ${style.overflow}`)
  if (box.height < least - 0.5 || !(least > 100)) problems.push(`${box.height} tall, where ${least} is its least`)
  if (ground === 'well' ? !style.backgroundImage.startsWith('linear-gradient') || ![colour('niche-top'), colour('niche-bottom')].every((each) => style.backgroundImage.includes(each)) : style.backgroundColor !== colour(meant.fill) || style.backgroundImage !== 'none') problems.push(`its ground ${style.backgroundColor} ${style.backgroundImage}`)
  if (style.color !== colour(meant.words)) problems.push(`its words ${style.color}`)
  const head = getComputedStyle(tile.querySelector('[data-testid=tile-head]'))
  if (head.color !== colour(meant.head) || head.fontSize !== themed('font-size', '--text-xs') || head.fontWeight !== '500') problems.push(`its head ${head.color} ${head.fontSize} ${head.fontWeight}`)
  const mark = tile.querySelector('[data-testid=tile-head] [data-testid=panel-mark]').getBoundingClientRect()
  const title = tile.querySelector('[data-testid=tile-title] bdi').getBoundingClientRect()
  if (Math.abs(mark.width - 16) > 0.5 || Math.abs(mark.left - box.left - 16) > 0.5 || Math.abs(mark.top - box.top - 16) > 0.5) problems.push(`its mark ${mark.width} wide at ${mark.left - box.left}, ${mark.top - box.top}`)
  if (Math.abs(title.left - mark.right - 6) > 0.5 || Math.abs(title.top - mark.top) > 0.5) problems.push(`its title ${title.left - mark.right} from its mark`)
  const behind = [...tile.querySelectorAll('[data-testid=panel-mark]')].filter((each) => getComputedStyle(each).opacity === '0.12').map((each) => each.getBoundingClientRect())
  if (behind.length !== (faint ? 1 : 0) || behind.some((each) => Math.abs(each.top - box.top + 4) > 0.5 || Math.abs(each.right - box.right - 12) > 0.5 || each.width < 40)) problems.push(`${behind.length} faint marks, ${JSON.stringify(behind)}`)
  return problems
}

// Runs in the page, on a tile's state: what leads it, by its kind, each
// line by its words, its size and its colour.
function leadLook(root, { kind, size }) {
  const { colour, themed } = window.e2e
  const problems = []
  const tile = root.querySelector('[data-testid=panel-tile]')
  const lead = tile.querySelector('[data-testid=tile-lead]')
  const [figure, words] = [32, 22]
  const room = tile.getBoundingClientRect().width - 32
  const [ink, grey] = [colour('foreground'), colour('muted-foreground')]
  const [xs, sm, base, lg] = ['xs', 'sm', 'base', 'lg'].map((step) => parseFloat(themed('font-size', `--text-${step}`)))
  const [large, stated] = [Math.min(figure, room * 0.22), Math.min(words, room * 0.16)]
  const lit = colour('niche-foreground')
  const WANT = {
    time: [['Today', sm, 400, grey], ['18:30', large, 600, ink], ['Call with Nina', base, 500, ink]],
    who: [['Casa Lucerna', sm, 400, grey], ['07:52', xs, 400, grey], ['Your arrival on Monday', base, 600, ink], ['Asks what time you arrive, to have the keys ready.', sm, 400, grey]],
    picture: size === 'wide' ? [['oltrarno-map.png', base, 600, ink], ['Today 08:10', xs, 400, grey]] : [['oltrarno-map.png', sm, 500, ink]],
    title: [['The Stones of Florence', lg, 600, ink], ['Mary McCarthy', sm, 400, grey], ['Yesterday 21:00 · 2 more', xs, 400, grey]],
    share: [['24%', large, 600, ink], ['Resets', xs, 400, grey], ['Sunday at 09:00', xs, 400, grey]],
    status: [['Up to date', stated, 600, lit], ['Next update', xs, 400, lit], ['tomorrow at 04:00', xs, 400, lit]],
    pair: [['£366', stated, 600, ink], ['Left to spend', xs, 400, grey]],
    questions: [['3 for you', base, 500, ink]],
    line: [['Rain from 15:00, clearing by the evening.', base, 500, ink]],
  }
  const drawn = window.e2e.texts(lead, { anywhere: true }).filter((element) => !element.closest('[data-slot=monogram]'))
  if (JSON.stringify(drawn.map((element) => element.textContent.trim())) !== JSON.stringify(WANT[kind].map(([said]) => said))) return [`it says ${JSON.stringify(drawn.map((element) => element.textContent.trim()))}`]
  WANT[kind].forEach(([said, points, weight, ground], at) => {
    const style = getComputedStyle(drawn[at])
    if (Math.abs(parseFloat(style.fontSize) - points) > 0.1 || style.fontWeight !== String(weight) || style.color !== ground) problems.push(`"${said}" ${style.fontSize} ${style.fontWeight} ${style.color}, where it is ${points} ${weight} ${ground}`)
  })
  const box = tile.getBoundingClientRect()
  const inner = lead.getBoundingClientRect()
  // What stands at the foot, and what under the head.
  const atFoot = !['time', 'who'].includes(kind)
  if (atFoot && Math.abs(box.bottom - 16 - inner.bottom) > 0.5) problems.push(`its lead ends ${box.bottom - inner.bottom} above its foot`)
  if (!atFoot && Math.abs(inner.top - tile.querySelector('[data-testid=tile-head]').getBoundingClientRect().bottom - 12) > 0.5) problems.push('its lead not 12 under its head')
  if (kind === 'share') {
    const ring = lead.querySelector('[data-slot=progress]').getBoundingClientRect()
    if (Math.abs(ring.width - Math.min(44, room * 0.3)) > 0.5 || Math.abs(ring.right - box.right + 16) > 0.5) problems.push(`its ring ${ring.width} wide, ${box.right - ring.right} from its side`)
  }
  if (kind === 'who') {
    const circle = lead.querySelector('[data-slot=monogram]').getBoundingClientRect()
    const note = drawn[2].getBoundingClientRect()
    if (Math.abs(circle.width - (size === 'wide' ? 40 : 36)) > 0.5 || (size === 'wide' ? note.left < circle.right + 11.5 : Math.abs(note.left - circle.left) > 0.5 || note.top < circle.bottom)) problems.push(`its monogram ${circle.width} wide, its note from ${note.left - circle.left}`)
  }
  const list = tile.querySelector('[data-testid=tile-after]')
  if (Boolean(list) !== (kind === 'time' && size === 'tall')) problems.push(`${list ? 'the' : 'no'} items after the first`)
  return problems
}

// Runs in the page, on a tall tile's state: how many of the items after the
// first are drawn, and whether each is whole and stands over the next.
function afterLook(root) {
  const list = root.querySelector('[data-testid=tile-after]')
  const box = list.getBoundingClientRect()
  const rows = [...list.children].map((row) => row.getBoundingClientRect())
  const shown = rows.filter((row) => row.left < box.right - 0.5)
  const problems = []
  if (rows.indexOf(shown.at(-1)) !== shown.length - 1) problems.push('not the first of them')
  if (shown.some((row) => row.top < box.top - 0.5 || row.bottom > box.bottom + 0.5)) problems.push('one cut')
  if (shown.some((row, at) => at && row.top - shown[at - 1].bottom < 9.5)) problems.push('one on another')
  if (Math.abs(box.bottom - shown.at(-1).bottom) > 0.5) problems.push(`the last ${box.bottom - shown.at(-1).bottom} above the foot`)
  const next = rows[shown.length]
  if (next && box.height - (shown.at(-1).bottom - shown[0].top) >= next.height + 10) problems.push('room for one more')
  if (Math.abs(root.querySelector('[data-testid=panel-tile]').getBoundingClientRect().bottom - 16 - box.bottom) > 0.5) problems.push('not at the foot')
  return { shown: shown.length, problems }
}

// Runs in the page, on the state of a tile led by a picture: its place, and
// what stands in it.
function pictureLook(root, where, isLost = false) {
  const problems = []
  const tile = root.querySelector('[data-testid=panel-tile]').getBoundingClientRect()
  const place = root.querySelector('[data-slot=picture]')
  const box = place.getBoundingClientRect()
  const picture = place.querySelector('img')
  const icon = place.querySelector('[data-slot=picture-lost]')
  if (Boolean(picture) === isLost || Boolean(icon) !== isLost) problems.push(`${where}: ${picture ? 'a picture' : 'no picture'}, ${icon ? 'an icon' : 'no icon'}`)
  if (picture && !(picture.naturalWidth > 0)) problems.push(`${where}: its picture is not drawn`)
  const inside = (picture ?? icon)?.getBoundingClientRect()
  if (picture && (['left', 'top', 'right', 'bottom'].some((side) => Math.abs(inside[side] - box[side]) > 0.5) || getComputedStyle(picture).objectFit !== 'cover')) problems.push(`${where}: its picture does not fill its place`)
  if (icon && (Math.abs(inside.left + inside.width / 2 - box.left - box.width / 2) > 0.5 || Math.abs(inside.top + inside.height / 2 - box.top - box.height / 2) > 0.5)) problems.push(`${where}: its icon not in the middle`)
  const meant = where === 'beside' ? { left: tile.left + tile.width / 2, top: tile.top, right: tile.right, bottom: tile.bottom } : { left: tile.left + 16, right: tile.right - 16 }
  for (const [side, at] of Object.entries(meant)) if (Math.abs(box[side] - at) > 0.6) problems.push(`${where}: its ${side} at ${box[side]}, not ${at}`)
  const name = root.querySelector('[data-testid=tile-lead] bdi').getBoundingClientRect()
  const head = [...root.querySelectorAll('[data-testid=tile-head], [data-testid=tile-head] *')].map((each) => each.getBoundingClientRect().right)
  if (where === 'beside' ? name.right > box.left - 7.5 || Math.max(...head) > box.left + 4.5 : name.top < box.bottom) problems.push(`${where}: its name or its head on it`)
  if (where === 'over' && box.height < 59.5) problems.push(`${where}: ${box.height} tall`)
  return problems
}

// Runs in the page, on the state of a tile whose panel could not be read:
// its head, in one line where the tile has 320 of room inside it; `meant` is
// why it is not newer, or null where that leads the tile.
function headLook(root, meant) {
  const problems = []
  const isBeside = root.querySelector('[data-testid=panel-tile]').clientWidth - 32 >= 320
  const head = root.querySelector('[data-testid=tile-head]')
  const why = head.querySelector('[data-testid=tile-kept]')
  const again = head.querySelector('[data-testid=tile-retry]')
  const [title, control, tile] = [head.querySelector('[data-testid=tile-title] bdi'), again, root.querySelector('[data-testid=panel-tile]')].map((each) => each.getBoundingClientRect())
  if ((why?.textContent.trim() ?? null) !== meant) problems.push(`it says "${why?.textContent.trim()}"`)
  if (why) {
    const said = why.getBoundingClientRect()
    if (getComputedStyle(why).color !== window.e2e.colour('destructive') || !why.querySelector('svg')) problems.push('why it is not newer, not in the failure\'s colour')
    if (isBeside ? Math.abs(said.top - title.top) > 0.5 || said.left < title.right || said.right > control.left + 0.5 : said.top < title.bottom || Math.abs(said.left - tile.left - 16) > 0.5) problems.push(`why it is not newer at ${said.left - tile.left}, ${said.top - tile.top}, its title at ${title.left - tile.left}, ${title.top - tile.top}`)
  }
  if (getComputedStyle(again).color !== window.e2e.colour('destructive')) problems.push(`the control to try again in ${getComputedStyle(again).color}`)
  if (Math.abs(control.width - 44) > 0.5 || Math.abs(control.top + 22 - title.top - 8) > 0.5 || Math.abs(tile.right - control.right - 4) > 0.5) problems.push(`the control to try again ${control.width} wide, ${tile.right - control.right} from its side`)
  return problems
}

// Runs in the page, on a tile's state: each of nine places on the tile
// where a press is not its control's, by name.
function hits(root) {
  root.scrollIntoView({ block: 'center' })
  const tile = root.querySelector('[data-testid=panel-tile]')
  const control = tile.querySelector('[data-testid=tile-title]')
  const box = tile.getBoundingClientRect()
  const places = { 'its head\'s end': [box.right - 24, box.top + 24], 'its start': [box.left + 3, box.top + box.height / 2], 'its end': [box.right - 3, box.top + box.height / 2], 'its top': [box.left + box.width / 2, box.top + 3], 'its foot': [box.left + box.width / 2, box.bottom - 3], 'its middle': [box.left + box.width / 2, box.top + box.height / 2], 'its upper corner': [box.left + 12, box.top + 12], 'its lower corner': [box.right - 12, box.bottom - 12], 'its right half': [box.left + box.width * 0.75, box.top + box.height / 2] }
  return Object.entries(places).filter(([, [x, y]]) => document.elementFromPoint(x, y) !== control).map(([name]) => name)
}

// Runs in the page, on a tile's focused title: the ring its ::after draws.
function ringLook(control) {
  const { colour } = window.e2e
  const problems = []
  const ring = getComputedStyle(control, '::after')
  const tile = control.closest('[data-testid=panel-tile]')
  if (document.activeElement !== control) problems.push('not focused')
  if (ring.outlineStyle !== 'solid' || ring.outlineWidth !== '3px' || ring.outlineOffset !== '-3px' || ring.outlineColor !== colour('ring')) problems.push(`its ring ${ring.outlineStyle} ${ring.outlineWidth} ${ring.outlineOffset} ${ring.outlineColor}`)
  if (Math.abs(parseFloat(ring.width) - tile.clientWidth) > 0.5 || Math.abs(parseFloat(ring.height) - tile.clientHeight) > 0.5 || ring.borderTopLeftRadius !== getComputedStyle(tile).borderTopLeftRadius) problems.push(`its ring round ${ring.width} by ${ring.height}`)
  const against = window.kit.ratio(window.kit.parse(ring.outlineColor), window.kit.ground(tile))
  if (against < 3) problems.push(`its ring ${against.toFixed(2)} to 1`)
  return problems
}

// Runs in the page, on a share's tile: its ring clear of its figure.
function ringClear(root) {
  const figure = root.querySelector('[data-testid=tile-lead] p')
  const range = document.createRange()
  range.selectNodeContents(figure)
  const [words, ring] = [range.getBoundingClientRect(), root.querySelector('[data-slot=progress]').getBoundingClientRect()]
  return words.right > ring.left - 2 ? [`${root.dataset.testid}: its figure to ${words.right}, its ring from ${ring.left}`] : []
}
