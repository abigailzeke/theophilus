// The tile of a panel of the dashboard, kit/pages/panel-tile.vue, driven by
// e2e/kit.mjs in each of its modes: what a tile is on each of its grounds, and
// its head, with how many things wait, how old it is and the sign that it
// opens; what leads it, by each kind and at each size; that no word of it is
// cut or broken, and that a tall tile has of what follows the lead what there
// is room for, each whole; a picture's place, and a file's icon where it cannot
// be loaded; one with no more to say than that it is there, half as high; its
// rows, in part; a panel being read, one that could not be read again and one
// that could not be loaded, which is there to be read, with why where there is
// room for all of it, and the failure's mark on those two alone; what is left
// of what leads a small tile under a head as high as any is; its one control,
// which is the whole of it, but for its rows', and what a press on each says;
// its title, which gives up its second line as a question is quoted; its name
// and its ring, and how it gives under the finger; its words and its marks
// against what is behind them, from pixels, at rest and, on a laptop, under the
// pointer and pressed; and, on a phone, its controls and its sides at each
// width.
import { rowRing } from './block-look.mjs'
import { atWidths, causes, fixtures, givesWay, keptToRows, lowestOf, pointedAt, wholeWords } from './panel-look.mjs'
import { gridOf, highOf } from './wall-look.mjs'

export { fixtures }

const KINDS = ['time', 'who', 'picture', 'title', 'share', 'status', 'pair', 'questions', 'line']
const SIZES = ['small', 'wide', 'tall']
const EACH = SIZES.flatMap((size) => KINDS.map((kind) => ({ state: `tile-${kind}-${size}`, kind, size, ground: kind === 'status' ? 'well' : 'plain', faint: kind === 'status' })))
// Those that show rows: how many, and what the row under them says.
const ROWS = { 'three-asked': [3, null], 'ten-asked': [3, '5 more questions · 2 answered'], standing: [3, null], 'all-answered': [3, null], club: [2, '2 more questions'], agenda: [3, '3 more items'], errands: [3, '1 more item'], letters: [3, '31 more items'], 'asked-kept': [1, null], 'one-asked': [1, '9 more questions'], 'one-kept': [1, '9 more questions'], 'one-file': [1, '1 more item'], 'asked-to-read': [3, null] }
// Those with no more to say than that they are there, and what they say.
const BRIEF = { empty: 'No files yet.', 'empty-wide': 'No files yet.', 'never-pending': 'Still connecting', connected: 'Connected', 'connected-wide': 'Connected · 7 tools', 'connected-kept': 'Connected', 'connected-first': '', off: 'Turned off', 'tool-account': 'Connected', 'tool-connection': 'Connected', 'tool-built-in': 'Connected', 'tool-own': 'Connected', 'tool-new': 'Connected', 'empty-kept': 'No files yet.', 'empty-again': 'No files yet.', 'connected-kept-again': 'Connected', 'connected-named': 'Connected', 'empty-kept-wide': 'No files yet.', 'connected-kept-wide': 'Connected · 7 tools' }
// How old those are that say so, on that line, and what stands there of a
// read that failed; the rest have neither.
const LINES = { 'connected-kept': [null, 'failed'], 'empty-kept': ['20m ago', 'failed'], 'empty-again': ['20m ago', 'spinner'], 'connected-kept-again': [null, 'spinner'], 'connected-named': [null, 'failed'], 'empty-kept-wide': ['20m ago', 'failed'], 'connected-kept-wide': [null, 'failed'] }
// Each other state, and the ground it stands on.
const STATES = { loading: 'plain', kept: 'plain', 'kept-well': 'plain', 'kept-below': 'plain', 'kept-again': 'plain', again: 'plain', never: 'plain', 'never-connected': 'plain', 'never-seen': 'plain', 'connected-again': 'plain', nothing: 'plain', wanting: 'wanting', wrong: 'wrong', 'wanting-kept': 'wanting', 'wrong-kept': 'wrong', 'wanting-silent': 'wanting', unlit: 'wrong', lost: 'plain', aged: 'plain', counted: 'plain', 'counted-line': 'plain', working: 'plain', 'kept-small': 'plain', 'kept-told': 'plain', 'lost-wide': 'plain', 'working-tall': 'plain', 'connected-tall': 'plain', ...Object.fromEntries(Object.keys(ROWS).map((each) => [each, 'plain'])) }
const WIDE = ['kept', 'again', 'lost-wide', ...Object.keys(ROWS)]
// Those whose mark stands large and faint behind them.
const FAINT = ['wanting', 'wrong', 'wanting-kept', 'wrong-kept', 'unlit']
// How old each that says so is; whether the failure's mark, or a spinner,
// stands before that; and the number beside the title of each that has one.
const AGES = { kept: ['20m ago', 'failed'], 'kept-small': ['20m ago', 'failed'], 'kept-told': ['20m ago', null], 'kept-below': ['20m ago', 'failed'], 'kept-again': ['20m ago', 'spinner'], again: ['20m ago', 'spinner'], 'kept-well': ['just now', 'failed'], 'wanting-kept': [null, null], 'wrong-kept': [null, null], 'wanting-silent': [null, 'failed'], 'asked-kept': ['20m ago', 'failed'], 'one-kept': ['20m ago', 'failed'], aged: ['2h ago', null], never: [null, 'failed'], 'never-connected': [null, 'failed'], 'never-seen': [null, 'failed'], working: [null, null] }
// Every state of the page that has the failure's mark; and what those say of
// which nothing could be loaded, all of it there to be read, and what is heard
// of them in place of that, where the App has words for why.
const FAILED = ['kept', 'kept-well', 'kept-below', 'kept-small', 'connected-kept', 'empty-kept', 'connected-named', 'empty-kept-wide', 'connected-kept-wide', 'asked-kept', 'one-kept', 'wanting-silent', 'cause-longer', 'cause-longest', 'cause-longest-tall', 'cause-state', 'cause-empty', 'never', 'never-connected', 'never-seen', 'long', 'long-wide', 'long-picture', 'long-asked', 'long-one-kept', 'long-rows', 'long-one-item', ...['time', 'who', 'picture', 'title', 'share', 'status', 'pair'].map((kind) => `under-${kind}`)]
const UNREAD = { never: ['Could not load.'], 'never-connected': ['Connected', 'Could not load.'], 'never-seen': ['Not checked yet', 'Could not load.'], 'cause-told': ['Not checked yet', 'Could not load.'] }
const WHY = { never: 'The memory is unavailable.', 'cause-told': 'Not checked yet. The server is not responding.' }
// Those with a cause that has words, that have the room for all of it at the
// page's own width, and that have not; the one on a page that says it once for
// every tile is neither.
const CAUSED = { drawn: ['never', 'cause-longer', 'cause-longest-tall', 'cause-state', 'cause-empty'], gone: ['cause-longest'] }
// What is left on a small tile, by what leads it, under a head as high as any
// is.
const UNDER = { time: ['Today', '18:30', 'Call with Nina'], who: ['Casa Lucerna', '07:52', 'Your arrival on Monday'], picture: [], title: ['The Stones of Florence', 'Mary McCarthy', '2 more', 'Yesterday 21:00'], share: ['24%', 'Resets', 'Sunday at 09:00'], status: ['Up to date', 'Next update', 'tomorrow at 04:00'], pair: ['£366', 'Left to spend'] }
const COUNTS = { 'three-asked': '3', 'ten-asked': '8', standing: '2', 'all-answered': null, club: '4', counted: '4', 'counted-line': '2', 'questions-small': '3', kept: null }
// Those whose words are as long as the server lets any be.
const LONGS = ['long', 'long-who', 'long-status', 'long-wanting', 'long-well', 'long-line', 'long-pair', 'long-picture', 'long-asked', 'long-one', 'long-one-kept', 'long-rows', 'long-one-item', 'long-brief', 'long-wide', 'long-who-wide']

export default async function panelTile(kit) {
  const { page, mode, check, state, section, press, tabTo, settle, shoot } = kit
  await page.waitForFunction((where) => [...document.querySelectorAll(`${where} [data-slot=picture] img`)].every((img) => img.complete), {}, section)
  // How high a tile is, in rows of the wall: four where it is tall and two
  // where it is not, but where it shows rows of its own, which has one for
  // each of those and one for its head and what counts the rest.
  const grid = await gridOf(page)
  const high = (rows) => highOf(rows, grid)
  const heightOf = (each, size) => high(each in ROWS ? ROWS[each][0] + 1 : size === 'tall' && each !== 'connected-tall' ? 4 : 2)

  for (const each of EACH) {
    const problems = [...await page.$eval(state(each.state), tileLook, { ...each, height: heightOf(each.state, each.size) }), ...await page.$eval(state(each.state), leadLook, each), ...await page.$eval(state(each.state), wholeWords)]
    check(`${each.state}: the panel's corner, padded 16, on its ground, its mark, its title and the sign that it opens small over what leads it, which is drawn as its kind is, no word of it cut or broken`, problems.length === 0, problems.join(' | '))
  }
  for (const [each, ground] of Object.entries(STATES)) {
    const size = /tall/.test(each) ? 'tall' : WIDE.includes(each) ? 'wide' : 'small'
    const problems = [...await page.$eval(state(`tile-${each}`), tileLook, { size, ground, faint: FAINT.includes(each), height: heightOf(each, size) }), ...await page.$eval(state(`tile-${each}`), wholeWords)]
    check(`tile-${each}: a tile as any other, on its ground, no word of it cut or broken`, problems.length === 0, problems.join(' | '))
  }
  const briefly = async (each) => [...await page.$eval(state(`tile-${each}`), briefLook, BRIEF[each], LINES[each] ?? [null, null]), ...await page.$eval(state(`tile-${each}`), wholeWords)]
  for (const [each, says] of Object.entries(BRIEF)) {
    const problems = await briefly(each)
    check(`tile-${each}: half as high as a small tile, less half the room between two: its mark of 20, its title in the text's colour with the whole of its line, over ${says ? 'one line in grey, with the failure\'s mark at its end or how old it is at its start' : 'a shape while it is read'}, and the sign that it opens, level with their middle`, problems.length === 0, problems.join(' | '))
  }
  for (const each of LONGS) {
    const problems = await page.$eval(state(`tile-${each}`), wholeWords, false)
    check(`tile-${each}: words as long as the server lets any be end at a whole line`, problems.length === 0, problems.join(' | '))
  }

  // What follows the lead, on a tall tile: as much as there is room for, and
  // more where the grid makes it taller.
  const after = await page.$eval(state('tile-many'), afterLook)
  await page.$eval(state('tile-many'), (root) => (root.style.height = `${root.offsetHeight + 60}px`))
  const taller = await page.$eval(state('tile-many'), afterLook)
  await page.$eval(state('tile-many'), (root) => (root.style.height = ''))
  check('tile-many: at the foot of a tall tile, as many of the items after the first as there is room for, each whole and in order, and more in a taller tile',
    [after, taller].every((each) => each.problems.length === 0) && taller.shown > after.shown && after.shown >= 1 && after.shown < 9, JSON.stringify({ after, taller }))
  const following = []
  for (const each of ['who-tall', 'picture-tall', 'title-tall', 'questions-tall', 'status-tall', 'working-tall']) {
    const { shown, problems } = await page.$eval(state(`tile-${each}`), afterLook)
    following.push(...problems.map((problem) => `${each}: ${problem}`), ...(shown ? [] : [`${each}: nothing`]))
  }
  check('whatever leads a tall tile, what follows it stands at its foot, each whole: a list\'s next items, the questions that wait, or what a second block holds', following.length === 0, following.join(' | '))

  const left = []
  for (const [each, meant] of Object.entries(UNDER)) left.push(...[...await page.$eval(state(`tile-under-${each}`), underLook, meant), ...await page.$eval(state(`tile-under-${each}`), wholeWords)].map((problem) => `${each}: ${problem}`))
  check('under a head of two lines, a title cut to its first over how old the tile is, what leads a small tile is still there, and what stands under it whole or not at all: a picture has the room of its name', left.length === 0, left.join(' | '))

  const pictures = [...await page.$eval(state('tile-picture-small'), pictureLook, 'over'), ...await page.$eval(state('tile-picture-tall'), pictureLook, 'over'), ...await page.$eval(state('tile-picture-wide'), pictureLook, 'beside'), ...await page.$eval(state('tile-lost'), pictureLook, 'over', true), ...await page.$eval(state('tile-lost-wide'), pictureLook, 'beside', true), ...await page.$eval(state('tile-long-picture'), pictureLook, 'beside')]
  check('a picture fills its place, over its name on a small tile and a tall one and to the edges of a wide one\'s right half, clear of its words however long they are, the sign that the tile opens on a ground of its own over it; and a file\'s icon stands in that place where it cannot be loaded', pictures.length === 0, pictures.join(' | '))

  const heights = await page.evaluate((...where) => where.map((each) => {
    const root = document.querySelector(each)
    root.style.alignSelf = 'start'
    const { height } = root.firstElementChild.getBoundingClientRect()
    root.style.removeProperty('align-self')
    return Math.round(height)
  }), ...['tile-connected', 'tile-empty', 'tile-connected-first', 'tile-long-brief', 'tile-connected-tall', 'tile-nothing', 'tile-never-connected'].map(state))
  check('one with no more to say than that it is there is one row of the wall high by itself, whatever it says and while it is read, so that two of them and the room between are one small tile, which it is where it is tall, and where nothing of it could be loaded', JSON.stringify(heights) === JSON.stringify([1, 1, 1, 1, 2, 2, 2].map((rows) => Math.round(high(rows)))), JSON.stringify(heights))

  const heads = []
  for (const [each, meant] of Object.entries(AGES)) heads.push(...(await page.$eval(state(`tile-${each}`), headLook, meant)).map((problem) => `${each}: ${problem}`))
  check('a tile whose reading is of another time, or that could not be read again, says how old it is at its head\'s end, or under its title where there is no room beside it, in grey, on whatever ground; after the failure\'s mark where it could not be read again, but on a page that says so of every tile, and a spinner while it is asked for again; one of which nothing could be loaded has that mark alone; and a tool\'s state has no age', heads.length === 0, heads.join(' | '))
  const marked = await page.$eval(section, (root) => [...root.querySelectorAll('[data-testid=tile-failed]')].map((mark) => mark.closest('[data-testid^=kit-tile-]').dataset.testid.replace('kit-tile-', '')))
  check('the failure\'s mark is on each tile whose panel could not be read, once, and on no other', JSON.stringify([...marked].sort()) === JSON.stringify([...FAILED, 'read'].sort()), JSON.stringify(marked))
  const unread = async () => (await Promise.all(Object.entries(UNREAD).map(async ([each, meant]) => (await page.$eval(state(`tile-${each}`), unreadLook, meant, WHY[each])).map((problem) => `${each}: ${problem}`)))).flat()
  const lost = await unread()
  check('a tile of whose panel nothing could be loaded says so in the same few words whatever the cause, each of them there to be read, and is heard to say why, whole', lost.length === 0, lost.join(' | '))
  const caused = await page.$eval(section, causes)
  check('and has why under that to be read too, whole, where it has room for all of it, and no line of it where it has not', JSON.stringify([caused.problems, caused.drawn.toSorted(), caused.gone.toSorted()]) === JSON.stringify([[], CAUSED.drawn.toSorted(), CAUSED.gone.toSorted()]), JSON.stringify(caused))
  const counts = []
  for (const [each, meant] of Object.entries(COUNTS)) counts.push(...(await page.$eval(state(`tile-${each}`), countLook, { meant, isDark: (mode.chosen ?? mode.scheme) === 'dark' })).map((problem) => `${each}: ${problem}`))
  check('how many things wait stands beside the title, in a filled green circle of 20, and in dark in the light green; and nothing where none do', counts.length === 0, counts.join(' | '))

  const rows = []
  for (const [each, [shown, rest]] of Object.entries(ROWS)) rows.push(...(await page.$eval(state(`tile-${each}`), rowsInTile, { shown, rest, isRead: each === 'asked-to-read' })).map((problem) => `${each}: ${problem}`))
  rows.push(...await page.$eval(section, keptToRows))
  const alone = await Promise.all(['one-asked', 'one-kept', 'one-file'].map((each) => page.$eval(`${state(`tile-${each}`)} [data-testid=tile-head]`, oneLine)))
  check('one that is asked for one row and holds more has a head of one line, its title ended by an ellipsis and its age beside it, so that the row keeps its whole height', alone.flat().length === 0, alone.flat().join(' | '))
  check('a wide tile that is asked for rows has the first of them from the start of its head to its end, each as high as the next, each question with one line under it and a circle at its end where a reply is taken, then how many more there are, and of what, by its source\'s number where that is more than it holds; and none of them the control the title is', rows.length === 0, rows.join(' | '))

  // What is heard of a tile, as Chrome's accessibility tree has it.
  const heardOf = async (name) => {
    const heard = await page.accessibility.snapshot({ root: await page.$(state(name)), interestingOnly: false })
    // A button is heard as one thing, by its name, whatever it holds.
    const flat = (node) => [node, ...(node.role === 'button' ? [] : (node.children ?? []).flatMap(flat))]
    return flat(heard).filter((node) => node.name && node.role !== 'InlineTextBox').map((node) => `${node.role} ${node.name.replace(/[\u2068\u2069]/g, '')}`)
  }
  const name = 'Google Calendar: Call with Nina, today at 18:30. Next: Flight to Florence, Monday at 07:10.'
  const lines = await heardOf('tile-time-tall')
  check('a screen reader hears of a tile a heading that is one button, by the title and the glance\'s sentence, and nothing of what is drawn beside it', JSON.stringify(lines) === JSON.stringify([`heading ${name}`, `button ${name}`]), JSON.stringify(lines))
  const inRows = (await heardOf('tile-ten-asked')).filter((line) => /^(heading|button) /.test(line))
  const asked = ['Which night suits dinner with Nina?', 'Is this map ready to print?', 'What is missing from the packing list?']
  check('and of one with rows, its title and how many wait, and then each question as a reply to it and what the rest are', JSON.stringify(inRows) === JSON.stringify(['heading Work queue: 8 for you.', 'button Work queue: 8 for you.', ...asked.flatMap((question) => [`heading Reply: ${question}`, `button Reply: ${question}`]), 'button 5 more questions · 2 answered']), JSON.stringify(inRows))
  const keptName = await page.$eval(`${state('tile-asked-kept')} [data-testid=tile-title]`, (title) => title.getAttribute('aria-label').replace(/[\u2068\u2069]/g, ''))
  check('and of one that could not be read again, why and how old it is', keptName === 'Work queue: 1 for you. The work queue cannot be read. As of 20 minutes ago.', keptName)

  // The whole tile is its control, a picture that leads it too, and what is
  // there to be read in a row; but for its rows' controls.
  const pressed = state('tile-pressed')
  const corners = []
  for (const each of ['tile-picture-wide', 'tile-connected', 'tile-kept', 'tile-all-answered', 'tile-agenda']) corners.push(...(await page.$eval(state(each), hits, each === 'tile-agenda')).map((place) => `${each}: ${place}`))
  for (const part of ['[data-testid=tile-head]', 'li:nth-child(1) [data-slot=block-line]', 'li:nth-child(2) [data-slot=block-reply]', '[data-slot=block-more]']) await press(`${pressed} ${part}`)
  const said = await page.$eval(pressed, (root) => root.dataset.pressed)
  check('a press anywhere on a tile is its control\'s, on its picture, on the sign that it opens and on a row that is there to be read too; and one on a question, or on the circle at its end, says its number, and on the row that counts the rest is the tile\'s', corners.length === 0 && said === 'press reply-4 reply-5 press', JSON.stringify({ corners, said }))

  // A question that is quoted has a line under it, which takes one of its own
  // unless the title gives one up.
  const quoting = state('tile-quoting')
  const quotes = []
  for (const presses of [0, 1, 1]) {
    if (presses) await press(`${quoting} li:nth-child(1) [data-slot=block-reply]`)
    quotes.push({ ...await page.$eval(quoting, linesNow), problems: await page.$eval(quoting, givesWay) })
  }
  check('a title gives up its second line as a question under it is quoted, so that the question keeps every line it had, and has it back once that is quoted no more', JSON.stringify(quotes) === JSON.stringify([[2, 'asked'], [1, 'quoted'], [2, 'asked']].map(([title, state]) => ({ title, question: 3, state, problems: [] }))), JSON.stringify(quotes))

  await tabTo(`${pressed} [data-testid=tile-title]`)
  await settle()
  const ring = await page.$eval(`${pressed} [data-testid=tile-title]`, ringLook)
  // One that leads by a picture, one half as high, and one on each ground.
  for (const each of ['tile-picture-wide', 'tile-connected', 'tile-status-small', 'tile-wanting', 'tile-wrong']) {
    await tabTo(`${state(each)} [data-testid=tile-title]`)
    await settle()
    ring.push(...(await page.$eval(`${state(each)} [data-testid=tile-title]`, ringLook)).map((problem) => `${each}: ${problem}`))
  }
  await tabTo(`${pressed} [data-testid=tile-title]`)
  await settle()
  check('focused by the keyboard, a tile draws the theme\'s ring of 3 inside its own edge, and inside that a line of 2 of the page\'s ground, on whatever ground the tile has and over a picture, so that the ring is 3 to 1 against what is on either side of it', ring.length === 0, ring.join(' | '))
  await shoot(pressed, 'kit-tile-pressed-focused')
  const reached = []
  for (let at = 0; at < 4; at += 1) {
    await page.keyboard.press('Tab')
    await settle()
    reached.push(await page.evaluate(() => document.activeElement.getAttribute('aria-label')?.replace(/[\u2068\u2069]/g, '') ?? document.activeElement.textContent.trim()))
    reached.push(...await page.evaluateHandle(() => document.activeElement).then((control) => control.evaluate(rowRing)))
  }
  await page.keyboard.press('Enter')
  const byKey = await page.$eval(pressed, (root) => root.dataset.pressed.split(' ').at(-1))
  check('Tab goes on to each of its questions, in turn, and to the row that counts the rest, each with the theme\'s ring round its own row; and Enter there is the tile\'s press', JSON.stringify(reached) === JSON.stringify([...asked.map((question) => `Reply: ${question}`), '5 more questions · 2 answered']) && byKey === 'press', JSON.stringify({ reached, byKey }))
  await page.evaluate(() => document.activeElement?.blur())

  // One that is asked for again, as the page says what was read: what is
  // heard of it, and the focus, which stays.
  const read = state('tile-read')
  await page.focus(`${read} [data-testid=tile-title]`)
  const told = []
  for (const which of ['again', 'kept', 'again', 'filled']) {
    await page.$eval(read, (root, detail) => root.dispatchEvent(new CustomEvent('kit-read', { detail })), which)
    await settle()
    told.push(await page.$eval(read, (root) => [root.querySelector('[role=status]').textContent, root.querySelector('[data-testid=tile-age]')?.textContent.trim() ?? null, document.activeElement.dataset.testid]))
  }
  check('tile-read: while it is asked for again it says so, and then why where it could not be read, and nothing once it was, its age gone; the focus stays on its title', JSON.stringify(told) === JSON.stringify([['Refreshing…', '20m ago', 'tile-title'], ['Could not refresh.', '20m ago', 'tile-title'], ['Refreshing…', '20m ago', 'tile-title'], ['', null, 'tile-title']]), JSON.stringify(told))
  await page.evaluate(() => document.activeElement?.blur())

  // Words and marks, from pixels: at rest, and with the mouse on the tile,
  // then pressed, and on a control among its rows. A phone has no hover.
  const drawn = [...EACH.map((one) => one.state), ...[...Object.keys(STATES), ...Object.keys(BRIEF)].map((one) => `tile-${one}`), 'tile-long-status', 'tile-long-wanting', 'tile-long-well', 'tile-long', 'tile-long-asked'].map(state)
  const hold = async (how, words, selectors, at) => {
    const found = await lowestOf(page, selectors, { at })
    console.log(`  panel-tile, ${mode.name}: from pixels, ${how}, the lowest words ${found.words.toFixed(2)} to 1, the lowest marks ${found.marks.toFixed(2)} to 1`)
    check(`from pixels, ${words}, every word of a tile keeps 4.5 to 1 and every mark 3 to 1 against the least favourable point behind it, on each of its grounds`, found.problems.length === 0, found.problems.join(' | '))
  }
  await hold('at rest', 'at rest', drawn, null)
  // And one whose ink is let through until it is too faint is found, however
  // the browser writes that colour.
  const counted = state('tile-club')
  const found = []
  const ink = await page.$eval(`${counted} [data-testid=tile-count]`, (count) => getComputedStyle(count).color)
  for (const faint of [ink.replace('rgb(', 'rgba(').replace(')', ', 0.4)'), `color-mix(in oklab, ${ink} 40%, transparent)`]) {
    await page.$eval(`${counted} [data-testid=tile-count]`, (count, faint) => (count.style.color = faint), faint)
    found.push((await lowestOf(page, [counted])).problems)
  }
  await page.$eval(`${counted} [data-testid=tile-count]`, (count) => count.style.removeProperty('color'))
  check('and so read, a count whose ink lets through what is behind it is found once it is too faint, and nothing beside it', found.every((problems) => problems.length === 1 && problems[0].includes('"4"')), JSON.stringify(found))
  if (!mode.viewport.isMobile) {
    const held = (control, isHeld = () => true) => async (selector) => {
      const isThere = await pointedAt(kit, control)(selector)
      await page.mouse.down()
      await settle()
      return async () => {
        const is = await isThere() && await page.$eval(`${selector} ${control}`, (element) => element.matches(':active')) && isHeld()
        // Let go of elsewhere, so that it is no press.
        await page.mouse.move(0, 0)
        await page.mouse.up()
        return is
      }
    }
    await hold('under the pointer', 'under the pointer', drawn, pointedAt(kit, '[data-testid=tile-title]'))
    await hold('pressed', 'pressed', drawn, held('[data-testid=tile-title]'))
    const replying = ['three-asked', 'ten-asked', 'standing', 'club', 'asked-kept'].map((one) => state(`tile-${one}`))
    await hold('a question under the pointer', 'a question under the pointer', replying, pointedAt(kit, 'li:nth-child(1) button'))
    await hold('a question pressed', 'a question pressed', replying, held('li:nth-child(1) button'))
    const counting = ['ten-asked', 'club', 'agenda'].map((one) => state(`tile-${one}`))
    await hold('the row that counts the rest under the pointer', 'the row that counts the rest under the pointer', counting, pointedAt(kit, '[data-slot=block-more]'))
    await hold('that row pressed', 'the row that counts the rest pressed', counting, held('[data-slot=block-more]'))
    await page.mouse.move(0, 0)
    await settle()

    // How a tile gives while it is held, and not while a question on it is,
    // nor under reduced motion.
    const scales = []
    const scaleOf = async (control) => {
      const letGo = await held(control)(pressed)
      const scale = await page.$eval(`${pressed} [data-testid=panel-tile]`, (tile) => getComputedStyle(tile).scale)
      await letGo()
      await settle()
      return scale
    }
    for (const control of ['[data-testid=tile-title]', 'li:nth-child(1) button']) scales.push(await scaleOf(control))
    const scheme = { name: 'prefers-color-scheme', value: mode.scheme }
    await page.emulateMediaFeatures([scheme, { name: 'prefers-reduced-motion', value: 'reduce' }])
    scales.push(await scaleOf('[data-testid=tile-title]'))
    await page.emulateMediaFeatures([scheme])
    check('a tile gives a little while it is held, and not while a question on it is, nor under reduced motion', JSON.stringify(scales) === JSON.stringify(['0.98', 'none', '1']), JSON.stringify(scales))
  }

  if (!mode.viewport.isMobile) return
  const narrow = await atWidths(kit, async (width) => [
    ...await page.$eval(section, (root) => [...window.e2e.controls(root).problems, ...window.e2e.pastTheSide(root.querySelectorAll('*')), ...(document.documentElement.scrollWidth > window.innerWidth ? [`the page is ${document.documentElement.scrollWidth} wide`] : [])]),
    ...(await Promise.all([...EACH.map((one) => one.state), ...[...Object.keys(STATES), ...Object.keys(BRIEF)].map((one) => `tile-${one}`), 'tile-wide', 'tile-full', 'tile-many'].map(async (each) => (await page.$eval(state(each), wholeWords)).map((problem) => `${each}: ${problem}`)))).flat(),
    ...(await Promise.all(Object.keys(BRIEF).map(async (each) => (await briefly(each)).map((problem) => `${each}: ${problem}`)))).flat(),
    ...([320, 390].includes(width) ? await page.$eval(section, namesCut) : []),
    ...(await Promise.all(['tile-share-small', 'tile-full', 'tile-aged'].map((each) => page.$eval(state(each), ringClear)))).flat(),
    ...(await Promise.all(Object.entries(AGES).map(async ([each, meant]) => (await page.$eval(state(`tile-${each}`), headLook, meant)).map((problem) => `${each}: ${problem}`)))).flat(),
    ...await unread(),
    ...(await page.$eval(section, causes)).problems,
  ])
  check('at 320, 360, 390 and 430 wide, every control of a tile is 44 by 44 at least, nothing runs past the side, no word is cut or broken, the name of a tool of one or two words is whole at 320 and 390 on a tile half as high, with the failure\'s mark or without, a tile\'s age stands clear of its title, and why nothing could be loaded is there to be read', narrow.length === 0, narrow.join(' | '))
}

// Runs in the page, on a tile's state: the tile itself, which stands in a
// place as high as its rows and is that high by itself, whatever it holds; and
// its head.
function tileLook(root, { size, ground, faint, height }) {
  const { colour, themed } = window.e2e
  const problems = []
  const tile = root.querySelector('[data-testid=panel-tile]')
  const style = getComputedStyle(tile)
  const box = tile.getBoundingClientRect()
  const GROUNDS = { plain: { fill: 'agent-tile', words: 'agent-tile-foreground', head: 'muted-foreground' }, wanting: { fill: 'warning-subtle', words: 'warning-subtle-foreground', head: 'warning-subtle-foreground' }, wrong: { fill: 'destructive-subtle', words: 'destructive', head: 'destructive' }, well: { words: 'niche-foreground', head: 'niche-foreground' } }
  const meant = GROUNDS[ground]
  if (tile.dataset.size !== size || tile.dataset.ground !== ground) problems.push(`${tile.dataset.size} on ${tile.dataset.ground}`)
  if (style.borderTopLeftRadius !== themed('border-top-left-radius', '--radius-panel') || style.padding !== '16px' || style.overflow !== 'hidden') problems.push(`corner ${style.borderTopLeftRadius}, padded ${style.padding}, ${style.overflow}`)
  root.style.alignSelf = 'start'
  const own = tile.getBoundingClientRect().height
  root.style.removeProperty('align-self')
  if (Math.abs(own - height) > 0.5 || Math.abs(box.height - height) > 0.5) problems.push(`${box.height} tall in its place and ${own} by itself, where its rows are ${height}`)
  if (ground === 'well' ? !style.backgroundImage.startsWith('linear-gradient') || ![colour('niche-top'), colour('niche-bottom')].every((each) => style.backgroundImage.includes(each)) : style.backgroundColor !== colour(meant.fill) || style.backgroundImage !== 'none') problems.push(`its ground ${style.backgroundColor} ${style.backgroundImage}`)
  if (style.color !== colour(meant.words)) problems.push(`its words ${style.color}`)
  const head = getComputedStyle(tile.querySelector('[data-testid=tile-head]'))
  if (head.color !== colour(meant.head) || head.fontSize !== themed('font-size', '--text-xs') || head.fontWeight !== '500') problems.push(`its head ${head.color} ${head.fontSize} ${head.fontWeight}`)
  const mark = tile.querySelector('[data-testid=tile-head] [data-testid=panel-mark]').getBoundingClientRect()
  const title = tile.querySelector('[data-testid=tile-title] bdi').getBoundingClientRect()
  if (Math.abs(mark.width - 16) > 0.5 || Math.abs(mark.left - box.left - 16) > 0.5 || Math.abs(mark.top - box.top - 16) > 0.5) problems.push(`its mark ${mark.width} wide at ${mark.left - box.left}, ${mark.top - box.top}`)
  if (Math.abs(title.left - mark.right - 6) > 0.5 || Math.abs(title.top - mark.top) > 0.5) problems.push(`its title ${title.left - mark.right} from its mark`)
  const behind = [...tile.querySelectorAll('[data-testid=panel-mark]')].filter((each) => getComputedStyle(each).opacity === '0.12').map((each) => each.getBoundingClientRect())
  const opens = tile.querySelector('[data-testid=tile-opens] svg').getBoundingClientRect()
  const isBeside = getComputedStyle(tile.querySelector('[data-testid=tile-opens]')).position === 'absolute'
  if (Math.abs(opens.width - 14) > 0.5 || Math.abs(opens.height - 16) > 0.5 || Math.abs(opens.top - box.top - 16) > 0.5 || Math.abs(box.right - opens.right - (isBeside ? 17 : 14)) > 0.5) problems.push(`the sign that it opens ${opens.width} by ${opens.height}, ${box.right - opens.right} from its side, ${opens.top - box.top} down`)
  if (behind.length !== (faint ? 1 : 0) || behind.some((each) => Math.abs(each.top - box.top - 32) > 0.5 || each.top < opens.bottom - 0.5 || Math.abs(each.right - box.right - 12) > 0.5 || each.width < 40)) problems.push(`${behind.length} faint marks, ${JSON.stringify(behind)}`)
  return problems
}

// Runs in the page, on a tile's state: what leads it, by its kind and the
// tile's size, each line that is drawn by its words, its size and its colour,
// and what finds no room there left out whole.
function leadLook(root, { kind, size }) {
  const { colour, themed } = window.e2e
  const problems = []
  const tile = root.querySelector('[data-testid=panel-tile]')
  const lead = tile.querySelector('[data-testid=tile-lead]')
  const room = lead.clientWidth
  const [ink, grey] = [colour('foreground'), colour('muted-foreground')]
  const [xs, sm, base, lg, xl, figure] = ['xs', 'sm', 'base', 'lg', 'xl', '3xl'].map((step) => parseFloat(themed('font-size', `--text-${step}`)))
  const [large, stated] = [Math.min(figure, room * 0.22), Math.min(xl, room * 0.16)]
  const lit = colour('niche-foreground')
  const by = (small, wide, tall) => ({ small, wide, tall })[size]
  const [name, when, note] = [['Casa Lucerna', by(xs, xs, sm), 400, grey], ['07:52', xs, 400, grey], ['Your arrival on Monday', base, 600, ink]]
  const [day, hour] = [['Today', by(xs, sm, sm), 400, grey], ['18:30', by(stated, large, large), 600, ink]]
  // Of what stands under a title on one line, as many as it has room for, each
  // whole but the first: at 390 a wide tile has all three.
  const FACTS = ['Mary McCarthy', '2 more', 'Yesterday 21:00']
  const WANT = {
    time: [...by([day, hour], [hour, day], [day, hour]), ['Call with Nina', by(sm, base, base), 500, ink]],
    who: [name, when, note, ...by([], [xs], [sm]).map((points) => ['Asks what time you arrive, to have the keys ready.', points, 400, grey])],
    picture: size === 'wide' ? [['oltrarno-map.png', base, 600, ink], ['Today 08:10', xs, 400, grey]] : [['oltrarno-map.png', sm, 500, ink]],
    title: [['The Stones of Florence', lg, 600, ink], ...FACTS.slice(0, window.kit.fitting(lead)).map((fact) => [fact, xs, 400, grey])],
    share: [['24%', large, 600, ink], ['Resets', xs, 400, grey], ['Sunday at 09:00', xs, 400, grey]],
    status: [['Up to date', stated, 600, lit], ['Next update', xs, 400, lit], ['tomorrow at 04:00', xs, 400, lit]],
    pair: [['£366', stated, 600, ink], ['Left to spend', xs, 400, grey]],
    questions: [['Which night suits dinner with Nina?', lg, 600, ink], ['2 more', xs, 400, grey]],
    line: [['Rain from 15:00, clearing by the evening.', base, 500, ink]],
  }
  // An element's own words, but for a dot between two.
  const wordsOf = (element) => window.kit.ownWords(element).replace(/^·$/, '')
  const drawn = window.e2e.texts(lead, { anywhere: true }).filter((element) => wordsOf(element) && !element.closest('[data-slot=monogram], [data-testid=tile-after]') && !window.kit.cutAway(element))
  if (JSON.stringify(drawn.map(wordsOf)) !== JSON.stringify(WANT[kind].map(([said]) => said))) return [`it says ${JSON.stringify(drawn.map(wordsOf))}`]
  WANT[kind].forEach(([said, points, weight, ground], at) => {
    const style = getComputedStyle(drawn[at])
    if (Math.abs(parseFloat(style.fontSize) - points) > 0.1 || style.fontWeight !== String(weight) || style.color !== ground) problems.push(`"${said}" ${style.fontSize} ${style.fontWeight} ${style.color}, where it is ${points} ${weight} ${ground}`)
  })
  const box = tile.getBoundingClientRect()
  const inner = lead.getBoundingClientRect()
  // The room is all that the head leaves. What leads stands at its foot, or
  // at its head where something follows it at a tall tile's foot, or where it
  // is by who wrote on a tile with the room for a monogram.
  const follows = size === 'tall' && !['share', 'pair', 'line'].includes(kind)
  if (Boolean(tile.querySelector('[data-testid=tile-after]')) !== follows) problems.push(`${follows ? 'nothing' : 'something'} after what leads it`)
  const isAtTop = follows || (kind === 'who' && size !== 'small')
  const under = inner.top - tile.querySelector('[data-testid=tile-head]').getBoundingClientRect().bottom
  const parts = [...lead.children].filter((part) => !part.matches('[data-testid=tile-after]') && !window.kit.cutAway(part)).map((part) => part.getBoundingClientRect())
  if (Math.abs(under - (isAtTop ? 8 : 4)) > 0.5 || Math.abs(box.bottom - 16 - inner.bottom) > 0.5) problems.push(`its room ${under} under its head and ${box.bottom - inner.bottom} above its foot`)
  if (isAtTop ? Math.abs(parts[0].top - inner.top) > 0.5 : Math.abs(inner.bottom - parts.at(-1).bottom) > 0.5) problems.push(`what leads it from ${parts[0].top - inner.top} to ${inner.bottom - parts.at(-1).bottom} of its room's foot`)
  if (kind === 'share') {
    const ring = lead.querySelector('[data-slot=progress]').getBoundingClientRect()
    if (Math.abs(ring.width - Math.min(44, room * 0.3)) > 0.5 || Math.abs(ring.right - box.right + 16) > 0.5) problems.push(`its ring ${ring.width} wide, ${box.right - ring.right} from its side`)
  }
  if (kind === 'who') {
    const circle = tile.querySelector('[data-slot=monogram]')?.getBoundingClientRect()
    const [words, letter] = [drawn[0], drawn[2]].map((each) => each.getBoundingClientRect())
    if (Boolean(circle) !== (size !== 'small')) problems.push(`${circle ? 'a' : 'no'} monogram`)
    if (circle && (Math.abs(circle.width - by(0, 40, 36)) > 0.5 || Math.abs(words.left - circle.right - 12) > 0.5 || (size === 'wide' ? Math.abs(letter.left - words.left) > 0.5 : Math.abs(letter.left - circle.left) > 0.5 || letter.top < circle.bottom))) problems.push(`its monogram ${circle.width} wide, its name ${words.left - circle.right} after it, its note from ${letter.left - circle.left}`)
  }
  return problems
}

// Runs in the page, on the state of a small tile whose title is longer than
// its line, over how old it is: the head, of two lines and no more, the
// title's end in an ellipsis; and what is left of what leads the tile under
// it, a picture alone where there is no room for its name too.
function underLook(root, meant) {
  const problems = []
  const [head, title, lead] = ['tile-head', 'tile-title', 'tile-lead'].map((part) => root.querySelector(`[data-testid=${part}]`))
  const name = title.querySelector('bdi')
  if (Math.abs(head.getBoundingClientRect().height - 32) > 0.5 || Math.abs(name.getBoundingClientRect().height - 16) > 0.5 || name.scrollHeight <= name.clientHeight) problems.push(`its head ${head.getBoundingClientRect().height} tall, its title ${name.getBoundingClientRect().height}`)
  const drawn = window.e2e.texts(lead, { anywhere: true }).filter((each) => !window.kit.cutAway(each)).map((each) => window.kit.ownWords(each)).filter((words) => words !== '·')
  // A picture is 48 tall at the least, and its name and the gap over it 26.
  const picture = lead.querySelector('[data-slot=picture]')
  const isNamed = picture !== null && lead.clientHeight >= 74
  if (JSON.stringify(drawn) !== JSON.stringify(isNamed ? ['oltrarno-map.png'] : meant.slice(0, 1 + (window.kit.fitting(lead) || meant.length)))) problems.push(`under it ${JSON.stringify(drawn)}`)
  if (picture && Math.abs(picture.getBoundingClientRect().height + (isNamed ? 26 : 0) - lead.clientHeight) > 0.5) problems.push(`its picture ${picture.getBoundingClientRect().height} tall, in a room of ${lead.clientHeight}`)
  return problems
}

// Runs in the page, on the state of a tile with no more to say than that it
// is there: the line it says, or "" for a shape in its place; and of that
// line how old it is, or null, and what stands there of a read that failed,
// or null. Its own mark gives way where the tile's words have less room than
// eight widths of the text.
function briefLook(root, says, [aged, sign]) {
  const { colour, themed } = window.e2e
  const problems = []
  const tile = root.querySelector('[data-testid=panel-tile]')
  const box = tile.getBoundingClientRect()
  const middle = box.top + box.height / 2
  const style = getComputedStyle(tile)
  const side = window.innerWidth < 352 ? 12 : 16
  if (tile.dataset.brief !== '' || tile.dataset.ground !== 'plain' || style.backgroundColor !== colour('agent-tile') || style.borderTopLeftRadius !== themed('border-top-left-radius', '--radius-panel')) problems.push(`${tile.dataset.brief} on ${tile.dataset.ground}, ${style.backgroundColor}, corner ${style.borderTopLeftRadius}`)
  if (box.height < parseFloat(themed('min-height', '--min-height-panel-row')) - 0.5) problems.push(`${box.height} tall`)
  const [mark, opens] = ['[data-testid=panel-mark]', '[data-testid=tile-opens] svg'].map((part) => tile.querySelector(part).getBoundingClientRect())
  const isMarked = box.width - 2 * side >= 128
  if (tile.querySelectorAll('[data-testid=panel-mark]').length !== 1 || (mark.width > 0) !== isMarked || (isMarked && (Math.abs(mark.width - 20) > 0.5 || Math.abs(mark.left - box.left - side) > 0.5 || Math.abs(mark.top + 10 - middle) > 1))) problems.push(`its mark ${mark.width} wide at ${mark.left - box.left}, ${mark.top + 10 - middle} from its middle`)
  if (Math.abs(opens.width - 14) > 0.5 || Math.abs(box.right - opens.right - side + 4) > 0.5 || Math.abs(opens.top + 8 - middle) > 1) problems.push(`the sign that it opens ${opens.width} wide, ${box.right - opens.right} from its side`)
  const title = tile.querySelector('[data-testid=tile-title] bdi')
  const look = getComputedStyle(title)
  if (look.fontSize !== themed('font-size', '--text-sm') || look.fontWeight !== '500' || look.color !== colour('agent-tile-foreground') || title.getBoundingClientRect().height > 20.5) problems.push(`its title ${look.fontSize} ${look.fontWeight} ${look.color}, ${title.getBoundingClientRect().height} tall`)
  // Its words from its start or its mark to the sign that it opens.
  const from = isMarked ? mark.right + 8 : box.left + side
  if (Math.abs(title.getBoundingClientRect().left - from) > 0.5) problems.push(`its title from ${title.getBoundingClientRect().left - from}`)
  if (title.scrollWidth > title.clientWidth + 1 && title.getBoundingClientRect().right < opens.left - 5) problems.push(`its title cut ${opens.left - title.getBoundingClientRect().right} before the sign that it opens`)
  const line = tile.querySelector('[data-testid=tile-line]')
  const words = [...line?.querySelectorAll('bdi') ?? []]
  if (words.map((each) => each.textContent).join(' · ') !== says) problems.push(`it says "${line?.textContent.trim()}"`)
  const [age, failed, spinner] = ['[data-testid=tile-age]', '[data-testid=tile-failed]', '[data-slot=spinner]'].map((part) => tile.querySelector(part))
  if ((age?.textContent.trim() ?? null) !== aged || Boolean(failed) !== (sign === 'failed') || Boolean(spinner) !== (sign === 'spinner')) problems.push(`how old "${age?.textContent.trim()}", ${failed ? 'the' : 'no'} failure's mark, ${spinner ? 'a' : 'no'} spinner`)
  if (failed && getComputedStyle(failed).color !== colour('destructive')) problems.push(`its failure's mark ${getComputedStyle(failed).color}`)
  // What stands there of a failure is on that line, whole: with the age at
  // its start, or right after the words. And of words beside an age there are
  // some letters, or none.
  const stands = (failed ?? spinner)?.parentElement
  if (stands) {
    const [at, row] = [stands, line].map((each) => each.getBoundingClientRect())
    const start = age ? row.left : stands.previousElementSibling.getBoundingClientRect().right + 6
    if (at.top < row.top - 0.5 || at.bottom > row.bottom + 0.5 || at.right > row.right + 0.5 || Math.abs(at.left - start) > 0.5) problems.push(`its failure from ${at.left - row.left} to ${at.right - row.left} on a line ${row.width} wide, not from ${start - row.left}`)
    const said = words[0].parentElement.getBoundingClientRect()
    if (age && said.top < row.bottom - 0.5 && said.width < 24) problems.push(`its words ${said.width} wide beside its age`)
  }
  if (line && (getComputedStyle(line).color !== colour('muted-foreground') || getComputedStyle(line).fontSize !== themed('font-size', '--text-xs') || Math.abs(line.getBoundingClientRect().top - title.getBoundingClientRect().bottom) > 0.5)) problems.push(`its line ${getComputedStyle(line).color} ${getComputedStyle(line).fontSize}`)
  if (!line && !tile.querySelector('[data-slot=skeleton]')) problems.push('no shape in its line\'s place')
  if (tile.querySelector('[data-testid=tile-lead]')) problems.push('a lead')
  return problems
}

// Runs in the page: each tile half as high whose name is no longer than two
// short words, and is cut.
function namesCut(section) {
  return [...section.querySelectorAll('[data-brief] [data-testid=tile-title] bdi')].filter((name) => name.textContent.length <= 13 && name.scrollWidth > name.clientWidth).map((name) => `"${name.textContent}" is cut to ${name.clientWidth} of ${name.scrollWidth}`)
}

// Runs in the page, on a tile's state: the number beside its title, or none.
function countLook(root, { meant, isDark }) {
  const { colour } = window.e2e
  const count = root.querySelector('[data-testid=tile-count]')
  if ((count?.textContent ?? null) !== meant) return [`it says ${count?.textContent}`]
  if (!count) return []
  const problems = []
  const style = getComputedStyle(count)
  const [box, title] = [count, root.querySelector('[data-testid=tile-title] bdi')].map((each) => each.getBoundingClientRect())
  const [fill, ink] = isDark ? ['primary-text', 'background'] : ['primary', 'primary-foreground']
  if (style.backgroundColor !== colour(fill) || style.color !== colour(ink)) problems.push(`${style.color} on ${style.backgroundColor}`)
  if (Math.abs(box.height - 20) > 0.5 || Math.abs(box.width - 20) > 0.5 || Math.abs(box.left - title.right - 6) > 1 || Math.abs(box.top + 10 - title.top - 8) > 0.5) problems.push(`${box.width} by ${box.height}, ${box.left - title.right} after its title, ${box.top + 10 - title.top - 8} off its middle`)
  return problems
}

// Runs in the page, on the state of a tile that shows rows: how many, where
// they stand, and what the row under them says; `isRead` where no reply is
// taken.
function rowsInTile(root, { shown, rest, isRead }) {
  const problems = []
  const tile = root.querySelector('[data-testid=panel-tile]')
  const box = tile.getBoundingClientRect()
  const rows = [...tile.querySelectorAll('[data-testid=tile-rows] li')]
  const more = tile.querySelector('[data-testid=tile-rows] > [data-slot=block-more]')
  if (rows.length !== shown || (more?.textContent.trim() ?? null) !== rest) problems.push(`${rows.length} rows, and "${more?.textContent.trim()}"`)
  if (tile.querySelector('[data-testid=tile-lead]')) problems.push('a lead as well')
  for (const [at, row] of rows.entries()) {
    const place = row.getBoundingClientRect()
    if (Math.abs(place.left - box.left - 16) > 0.5 || Math.abs(box.right - place.right - 16) > 0.5) problems.push(`row ${at + 1} from ${place.left - box.left} to ${box.right - place.right} from its end`)
    if (row.dataset.slot !== 'block-question') continue
    const takes = !isRead && row.dataset.state !== 'answered'
    if (Boolean(row.querySelector('button')) !== takes || Boolean(row.querySelector('[data-slot=block-reply]')) !== takes) problems.push(`row ${at + 1} ${takes ? 'takes no' : 'takes a'} reply`)
    if (row.querySelectorAll('p').length !== 1 || row.querySelector('p').getBoundingClientRect().height > 20.5) problems.push(`row ${at + 1} has ${row.querySelectorAll('p').length} lines under it`)
  }
  const head = tile.querySelector('[data-testid=tile-head]').getBoundingClientRect()
  const last = (more ?? rows.at(-1)).getBoundingClientRect()
  const highs = rows.map((row) => row.clientHeight)
  if (Math.max(...highs) - Math.min(...highs) > 1) problems.push(`its rows ${highs.join(', ')} high`)
  if (Math.abs(rows[0].getBoundingClientRect().top - head.bottom - 4) > 0.5) problems.push(`its rows ${rows[0].getBoundingClientRect().top - head.bottom} under its head`)
  if (Math.abs(box.bottom - last.bottom - 6) > 0.5) problems.push(`its rows end ${box.bottom - last.bottom} above its foot`)
  return problems
}

// Runs in the page, on a tile's head: one line high, with a title that runs on.
function oneLine(head) {
  const title = head.querySelector('[data-testid=tile-title] bdi')
  const [box, words] = [head, title].map((each) => each.getBoundingClientRect())
  return Math.abs(box.height - 16) > 0.5 || Math.abs(words.height - 16) > 0.5 || title.scrollHeight <= title.clientHeight + 1 ? [`${head.closest('[data-testid^=kit-]').dataset.testid}: a head ${box.height} high, its title ${words.height}`] : []
}

// Runs in the page, on a tall tile's state: how many of the things that
// follow the lead are drawn, at the foot of its room, and whether each is
// whole and stands over the next.
function afterLook(root) {
  const room = root.querySelector('[data-testid=tile-lead]')
  const box = room.getBoundingClientRect()
  const after = [...room.querySelectorAll('[data-testid=tile-after]')]
  const rows = after.map((row) => row.getBoundingClientRect())
  const shown = rows.filter((_, at) => !window.kit.cutAway(after[at]))
  if (!shown.length) return { shown: 0, problems: [] }
  const problems = []
  if (rows.indexOf(shown.at(-1)) !== shown.length - 1) problems.push('not the first of them')
  const before = [...room.children].filter((each) => !after.includes(each) && !window.kit.cutAway(each)).at(-1).getBoundingClientRect()
  if (shown.some((row, at) => row.bottom > box.bottom + 0.5 || row.top < (at ? shown[at - 1] : before).bottom - 0.5)) problems.push('one cut, or on another')
  if (Math.abs(box.bottom - shown.at(-1).bottom) > 0.5) problems.push(`the last ${box.bottom - shown.at(-1).bottom} above the foot`)
  const next = rows[shown.length]
  if (next && shown[0].top - before.bottom >= next.height) problems.push('room for one more')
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
  const head = [...root.querySelectorAll('[data-testid=tile-head], [data-testid=tile-head] *')].filter((each) => !each.closest('[data-testid=tile-opens]')).map((each) => each.getBoundingClientRect().right)
  if (where === 'beside') {
    const opens = root.querySelector('[data-testid=tile-opens]')
    const at = opens.getBoundingClientRect()
    if (Math.abs(at.width - 24) > 0.5 || Math.abs(at.height - 24) > 0.5 || Math.abs(tile.right - at.right - 12) > 0.5 || Math.abs(at.top - tile.top - 12) > 0.5 || getComputedStyle(opens).backgroundColor !== window.e2e.colour('agent-tile')) problems.push(`${where}: the sign that it opens ${at.width} by ${at.height}, ${tile.right - at.right} from its side, on ${getComputedStyle(opens).backgroundColor}`)
  }
  if (where === 'beside' ? name.right > box.left - 7.5 || Math.max(...head) > box.left + 4.5 : name.top < box.bottom) problems.push(`${where}: its name or its head on it`)
  if (where === 'over' && box.height < 47.5) problems.push(`${where}: ${box.height} tall`)
  return problems
}

// Runs in the page, on a tile's state: how old it says it is, or null, and
// what stands before that, the failure's mark, a spinner or nothing. Its age
// is at the head's end, in the title's line, or where the two have no room in
// one, at its start in the line below.
function headLook(root, [meant, sign]) {
  const { colour } = window.e2e
  const problems = []
  const tile = root.querySelector('[data-testid=panel-tile]').getBoundingClientRect()
  const head = root.querySelector('[data-testid=tile-head]')
  const [age, failed, spinner, opens] = ['[data-testid=tile-age]', '[data-testid=tile-failed]', '[data-slot=spinner]', '[data-testid=tile-opens]'].map((part) => head.querySelector(part))
  if ((age?.textContent.trim() ?? null) !== meant) problems.push(`it says "${age?.textContent.trim()}"`)
  if (Boolean(failed) !== (sign === 'failed') || Boolean(spinner) !== (sign === 'spinner')) problems.push(`${failed ? 'the' : 'no'} failure's mark, ${spinner ? 'a' : 'no'} spinner`)
  const [title, end] = [head.querySelector('[data-testid=tile-title] bdi'), opens].map((each) => each.getBoundingClientRect())
  if (failed) {
    const mark = failed.getBoundingClientRect()
    if (getComputedStyle(failed).color !== colour('destructive') || Math.abs(mark.width - 14) > 0.5) problems.push(`its mark ${mark.width} wide in ${getComputedStyle(failed).color}`)
    if (!age && (Math.abs(end.left - mark.right - 4) > 0.5 || Math.abs(mark.top + mark.height / 2 - title.top - 8) > 0.5)) problems.push(`its mark ${end.left - mark.right} before the sign that it opens`)
  }
  if (!age) return problems
  const said = age.getBoundingClientRect()
  const style = getComputedStyle(age)
  if (style.color !== colour('muted-foreground') || style.fontWeight !== '400' || said.height > 20) problems.push(`its age ${style.color} ${style.fontWeight}, ${said.height} tall`)
  // The room between the head's start and the sign, less the mark's.
  const isBeside = title.width + 4 + said.width <= end.left - 4 - (tile.left + 16 + 22) + 0.5
  if (title.height > 16.5 || head.getBoundingClientRect().height > 32.5) problems.push(`its title ${title.height} tall, its head ${head.getBoundingClientRect().height}`)
  if (isBeside ? Math.abs(said.top + said.height / 2 - title.top - 8) > 1 || Math.abs(end.left - said.right - 4) > 0.5 || said.left < title.right + 3.5 : said.top < title.bottom - 0.5 || Math.abs(said.left - tile.left - 16) > 0.5) problems.push(`its age at ${said.left - tile.left}, ${said.top - tile.top}, ${isBeside ? 'which has room beside' : 'which has none beside'} its title, to ${title.right - tile.left}`)
  return problems
}

// Runs in the page, on the state of a tile with questions: how many lines its
// title and the first question have, and how that question stands.
function linesNow(root) {
  const [title, question] = ['[data-testid=tile-title] bdi', 'li:nth-child(1) bdi'].map((part) => root.querySelector(part))
  const linesOf = (words) => Math.round(words.clientHeight / parseFloat(getComputedStyle(words).lineHeight))
  return { title: linesOf(title), question: linesOf(question), state: root.querySelector('li:nth-child(1)').dataset.state }
}

// Runs in the page, on the state of a tile of whose panel nothing could be
// loaded: that its words are `meant`, none of them cut away or left out at a
// line's end, and the title is heard by `why`, or, where that is not given,
// by the same.
function unreadLook(root, meant, why) {
  const problems = []
  const lines = [...root.querySelectorAll('[data-testid=tile-lead] bdi')]
  if (JSON.stringify(lines.map((line) => line.textContent.trim())) !== JSON.stringify(meant)) problems.push(`it says ${JSON.stringify(lines.map((line) => line.textContent.trim()))}`)
  for (const line of lines) {
    for (const box of [line, line.parentElement]) if (box.clientHeight && (box.scrollHeight > box.clientHeight + 2 || box.scrollWidth > box.clientWidth + 1)) problems.push(`"${line.textContent}" is cut`)
  }
  const heard = root.querySelector('[data-testid=tile-title]').getAttribute('aria-label').replace(/[\u2068\u2069]/g, '')
  const said = why ?? meant.map((words) => (words.endsWith('.') ? words : `${words}.`)).join(' ')
  if (!heard.endsWith(`: ${said}`)) problems.push(`it is heard as "${heard}"`)
  return problems
}

// Runs in the page, on a tile's state: each of nine places on the tile
// where a press is not its control's, by name; and, with `isCounted`, whose
// foot is a row of its own, but there.
function hits(root, isCounted = false) {
  root.scrollIntoView({ block: 'center' })
  const tile = root.querySelector('[data-testid=panel-tile]')
  const control = tile.querySelector('[data-testid=tile-title]')
  const box = tile.getBoundingClientRect()
  const places = { 'its head\'s end': [box.right - 24, box.top + 24], 'its start': [box.left + 3, box.top + box.height / 2], 'its end': [box.right - 3, box.top + box.height / 2], 'its top': [box.left + box.width / 2, box.top + 3], 'its foot': [box.left + box.width / 2, box.bottom - 3], 'its middle': [box.left + box.width / 2, box.top + box.height / 2], 'its upper corner': [box.left + 12, box.top + 12], 'its lower corner': [box.right - 12, box.bottom - 12], 'its right half': [box.left + box.width * 0.75, box.top + box.height / 2] }
  return Object.entries(places).filter(([, [x, y]]) => document.elementFromPoint(x, y) !== control).map(([name]) => name).filter((name) => !isCounted || name !== 'its lower corner')
}

// Runs in the page, on a tile's focused title: the ring its ::after draws,
// and the line of the page's ground that is all that is seen beside it.
function ringLook(control) {
  const { colour } = window.e2e
  const problems = []
  const ring = getComputedStyle(control, '::after')
  const tile = control.closest('[data-testid=panel-tile]')
  if (document.activeElement !== control) problems.push('not focused')
  if (ring.outlineStyle !== 'solid' || ring.outlineWidth !== '3px' || ring.outlineOffset !== '-3px' || ring.outlineColor !== colour('ring')) problems.push(`its ring ${ring.outlineStyle} ${ring.outlineWidth} ${ring.outlineOffset} ${ring.outlineColor}`)
  if (Math.abs(parseFloat(ring.width) - tile.clientWidth) > 0.5 || Math.abs(parseFloat(ring.height) - tile.clientHeight) > 0.5 || ring.borderTopLeftRadius !== getComputedStyle(tile).borderTopLeftRadius) problems.push(`its ring round ${ring.width} by ${ring.height}`)
  const line = getComputedStyle(document.body).backgroundColor
  if (!ring.boxShadow.includes(`${line} 0px 0px 0px 5px inset`)) problems.push(`inside its ring ${ring.boxShadow}`)
  const against = window.kit.ratio(window.kit.parse(ring.outlineColor), window.kit.parse(line))
  if (against < 3) problems.push(`its ring ${against.toFixed(2)} to 1`)
  return problems
}

// Runs in the page, on a share's tile: its ring clear of its figure.
function ringClear(root) {
  const figure = root.querySelector('[data-slot=progress]').previousElementSibling
  const range = document.createRange()
  range.selectNodeContents(figure)
  const [words, ring] = [range.getBoundingClientRect(), root.querySelector('[data-slot=progress]').getBoundingClientRect()]
  return words.right > ring.left - 2 ? [`${root.dataset.testid}: its figure to ${words.right}, its ring from ${ring.left}`] : []
}
