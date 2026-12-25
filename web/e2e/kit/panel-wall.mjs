// Tiles of the dashboard on the kit's wall, kit/pages/panel-wall.vue, driven by
// e2e/kit.mjs in each of its modes: three, twelve and forty of them, and every
// size of those whose words are the longest there are and of those that could
// not be read. At every width of a phone and of a laptop, and with the text at
// twice its size too, they stand with no hole between them and none over
// another. Each fills its place, and is by itself as high as the rows that the
// wall was told of it and the gaps between those, and no higher for what it
// holds: no letter of it is cut through, in a browser that cannot count the
// lines of a room either, nothing of it passes a side, and every control of it
// is as large as a target; and what leads it has every line that its title
// could give up for it. One that could not be read has under that why, whole,
// where there is room for all of it, and nothing of it where there is not. The
// wall has one column where two would no longer hold a word. So it is with a
// row and a gap of other sizes, each of which is said in one place.
//
// Then each of the forty is lifted by its title and let go where it is, which
// moves none and presses none, and so is each that was given more rows than
// its own. And one is carried by its title, and by a question on it, and one
// on a wall of one column: by a finger on the phones and by the mouse on the
// laptops. That is a press of neither, nor is lifting it and letting go where
// it is; while it is held nothing in it answers a press or a key; and a press
// on either afterwards is one. What had the focus in it has it again once it
// is let go, dropped or put back.

import { asOlder, causes, endedLines, fixtures, givesWay, keptToRows, wholeWords } from './panel-look.mjs'
import { WIDTHS, gridOf, handOf, highOf, standing, wait } from './wall-look.mjs'

export { fixtures }

const COUNTS = [3, 12, 40]
// Those, and the one of tiles whose words are the longest there are and of
// those that say why they could not be read, and how many it has.
const WALLS = [...COUNTS, 'longest']
const LONGEST = 84
// The narrowest that a column may be where there are more than one, in widths
// of the page's text.
const NARROWEST = 8
const isTooNarrow = (columns, width, gap, text) => columns > 1 && (width - (columns - 1) * gap) / columns < NARROWEST * text - 0.5
// The tile that is carried on each wall, by its number: the one that asks.
const ID = '1'
// One half as high, for a wall of one column, on which the first is as high as
// most of the window.
const SMALL = '10'
const TITLE = '[data-testid=tile-title]'
const QUESTION = 'li:nth-child(1) button'

export default async function panelWall(kit) {
  const { page, mode, check, state, press, settle, shoot } = kit
  const byTouch = mode.viewport.hasTouch
  const root = (count) => state(`tiles-${count}`)
  const look = (count) => page.$eval(root(count), wallNow)
  const control = (count, id, part) => `${root(count)} [data-panel="${id}"] ${part}`
  const hand = await handOf(page, byTouch)
  await page.waitForFunction((where) => [...document.querySelectorAll(`${where} [data-slot=picture] img`)].every((img) => img.complete), {}, kit.section)

  // What is wrong with how the tiles stand, on each of the walls, and how many
  // columns those have.
  const wrong = async () => {
    const problems = []
    const grid = await gridOf(page)
    const text = await page.evaluate(() => parseFloat(getComputedStyle(document.documentElement).fontSize))
    for (const name of WALLS) {
      const { tiles, width, columns } = await look(name)
      if (tiles.length !== (COUNTS.includes(name) ? name : LONGEST)) problems.push(`${name}: ${tiles.length} tiles`)
      if (isTooNarrow(columns, width, grid.gap, text) || (columns === 1 && !isTooNarrow(2, width, grid.gap, text))) problems.push(`${name}: ${columns} columns in ${width}, in text of ${text}`)
      problems.push(...[...standing(tiles, width, columns, grid.gap), ...fitting(tiles, grid)].map((problem) => `${name}: ${problem}`))
    }
    return problems
  }
  // What is wrong with their words, their controls and their sides; and the
  // words again, as an older browser draws them, which has no ellipsis.
  const said = async () => {
    const problems = await page.$eval(kit.section, (section) => [...window.e2e.controls(section).problems, ...window.e2e.pastTheSide(section.querySelectorAll('*')), ...(document.documentElement.scrollWidth > window.innerWidth ? [`the page is ${document.documentElement.scrollWidth} wide`] : [])])
    problems.push(...await page.$eval(kit.section, wholeWords, false), ...await page.$eval(kit.section, endedLines), ...await page.$eval(kit.section, keptToRows))
    await page.$eval(kit.section, asOlder, true)
    const older = [...await page.$eval(kit.section, wholeWords, false), ...(await page.$eval(kit.section, causes)).problems, ...await wrong()]
    await page.$eval(kit.section, asOlder, false)
    return { problems, older }
  }
  // The page's text at a size, or at its own, by "". Meanwhile the kit's other
  // pages, some of which such text makes wider than a phone, are not there.
  const inText = async (size) => {
    await page.$eval(kit.section, (section, size) => {
      for (const other of document.querySelectorAll('[id^=kit-page-]')) other.hidden = size !== '' && other !== section
      document.documentElement.style.fontSize = size
    }, size)
    await settle()
  }
  for (const width of WIDTHS[byTouch ? 'phone' : 'laptop']) {
    await page.setViewport({ ...mode.viewport, width })
    for (const size of ['100%', '200%']) {
      await inText(size)
      const problems = [...await wrong(), ...await page.evaluate((width) => (window.innerWidth === width ? [] : [`a window of ${window.innerWidth}`]), width)]
      check(`at ${width}, the text at ${size}, 3, 12 and 40 tiles and those of the longest words stand with no hole and none over another, each as high as its rows, and none higher for what it holds, in columns that each hold a word`, problems.length === 0, problems.join(' | '))
      if (width === 360 && size === '100%') await shoot(root('longest'), 'kit-tiles-longest-at-360')
      if (width === 320 && size === '200%') await shoot(root(12), 'kit-tiles-12-at-320-twice-as-large')
      const given = await page.$eval(kit.section, givesWay)
      check(`and there what leads a tile has every line that its title could give up for it, and no title gives one up for nothing`, given.length === 0, given.join(' | '))
      const why = await page.$eval(root('longest'), causes)
      check(`and there a tile that could not be read has why under that, whole, where it has room for all of it, and no line of it where it has not, and there are tiles of both`, why.problems.length === 0 && why.drawn.length > 0 && why.gone.length > 0, JSON.stringify(why))
      const { problems: words, older } = await said()
      check(`and there no letter is cut through, from below or from the side, no hairline runs through a row's words, nothing passes a side, and every control is 44 by 44 at the least`, words.length === 0, words.join(' | '))
      check(`nor is a letter in a browser that cannot count the lines of a room, where the tiles stand the same`, older.length === 0, older.join(' | '))
    }
    await inText('')
  }
  await page.setViewport(mode.viewport)
  await settle()
  await page.evaluate(theme, { '--min-height-panel-row': '80px', '--gap-panel': '20px' })
  await settle()
  const [{ grid }, others] = [await look(12), await wrong()]
  await page.evaluate(theme, { '--min-height-panel-row': '', '--gap-panel': '' })
  await settle()
  check('and so they do with a higher row and a wider gap in the theme, which the wall and its tiles take from there alike', grid === '80px 20px' && others.length === 0, JSON.stringify([grid, ...others]))

  const letGo = async (count) => {
    await hand.up()
    await wait(120)
    await settle()
    return look(count)
  }

  // Each of them, on the wall as it is given; and those of the longest words
  // that have more rows than their own there, to close a hole.
  const liftEach = async (name, isLifted) => {
    const strayed = []
    let stood = await look(name)
    const lifted = stood.tiles.filter(isLifted)
    for (const { id } of lifted) {
      const at = await page.$eval(control(name, id, TITLE), middleInWindow)
      await hand.lift(at.x, at.y)
      const { held } = await look(name)
      const now = await letGo(name)
      if (held !== id || now.held !== null || now.order !== stood.order || now.pressed !== stood.pressed) strayed.push(`${id}, held as ${held}: ${stood.order} to ${now.order}, pressed "${now.pressed}"`)
      stood = now
    }
    return { lifted: lifted.length, strayed }
  }
  const forty = await liftEach(40, () => true)
  check('each of the forty, lifted by its title and let go where it is, keeps its place and is not pressed', forty.lifted === 40 && forty.strayed.length === 0, forty.strayed.join(' | '))
  const grown = await liftEach('longest', ({ height, own }) => height > own + 1)
  check('and so does each that is higher in its place than by itself', grown.lifted > 0 && grown.strayed.length === 0, `${grown.lifted}: ${grown.strayed.join(' | ')}`)

  // Takes the tile `id` by the middle of a control in it and carries it to
  // where another stands, by their upper edges, the furthest from there that
  // the finger or the mouse can reach in the window; and gives the wall as it
  // is then.
  const carry = async (count, id, part) => {
    const at = await page.$eval(control(count, id, part), middleInWindow)
    const { tiles } = await look(count)
    const one = tiles.find((tile) => tile.id === id)
    const reached = (tile) => [at.x + tile.x + tile.width / 2 - one.x - one.width / 2, at.y + tile.y - one.y]
    const isInWindow = ([, y]) => y > 10 && y < mode.viewport.height - 10
    const [other] = tiles.filter((tile) => tile.id !== id && isInWindow(reached(tile))).toSorted((a, b) => Math.hypot(b.x - one.x, b.y - one.y) - Math.hypot(a.x - one.x, a.y - one.y))
    await hand.lift(at.x, at.y)
    await hand.to(...reached(other), 14)
    await settle()
    return look(count)
  }

  // With the focus nowhere: a mouse gives it to what it presses, unseen.
  const plain = await carry(3, ID, TITLE)
  const after = await letGo(3)
  check('a tile that is carried and let go has no ring round it', plain.held === ID && after.held === null && !after.isRinged, JSON.stringify([plain.held, after.focus]))

  // The tile `id` carried by a control in it, which has the focus, as by a
  // keyboard, and which a press says `said` by.
  const carried = async (where, count, id, what, part, said) => {
    await page.$eval(control(count, id, part), (element) => element.focus({ preventScroll: true }))
    const before = await look(count)
    const held = await carry(count, id, part)
    await page.keyboard.press('Enter')
    const dropped = await letGo(count)
    check(`${where}, a tile carried by its ${what} takes another place, and that is no press`, held.held === id && dropped.held === null && dropped.order !== before.order && dropped.pressed === before.pressed, JSON.stringify({ held: held.held, order: [before.order, dropped.order], pressed: dropped.pressed }))
    check(`and while it is held, by its ${what}, all it holds is inert, under the finger and to a key`, held.controls > 0 && held.answering.length === 0, JSON.stringify([held.controls, held.answering]))
    check(`and let go, its ${what} has the focus it had`, before.focus !== null && dropped.focus === before.focus, JSON.stringify([before.focus, dropped.focus]))
    await press(control(count, id, part))
    const { pressed } = await look(count)
    check(`and a press on its ${what} then is one`, pressed === `${before.pressed} ${said}`.trim(), JSON.stringify([before.pressed, pressed]))
    const at = await page.$eval(control(count, id, part), middleInWindow)
    await hand.lift(at.x, at.y)
    const lifted = await look(count)
    const same = await letGo(count)
    check(`and lifted by its ${what} and let go where it is, it is not pressed`, lifted.held === id && same.held === null && same.order === dropped.order && same.pressed === pressed, JSON.stringify([lifted.held, dropped.order, same.order, pressed, same.pressed]))
  }
  for (const count of COUNTS) {
    await carried(`at ${count}`, count, ID, 'title', TITLE, ID)
    await carried(`at ${count}`, count, ID, 'question', QUESTION, `${ID}-reply-4`)
  }

  // On a wall of one column, as large text makes it: a laptop's is one in a
  // window that is narrower.
  if (!byTouch) await page.setViewport({ ...mode.viewport, width: 500 })
  await inText('200%')
  const { columns: one } = await look(12)
  await carried(`at 12, of ${one} column`, 12, SMALL, 'title', TITLE, SMALL)
  await inText('')
  await page.setViewport(mode.viewport)
  await settle()
  check('and that wall was of one column, with the text at 200%', one === 1, one)

  // Put back, with the finger or the mouse still down.
  await page.$eval(control(12, ID, TITLE), (element) => element.focus({ preventScroll: true }))
  const before = await look(12)
  const gone = await carry(12, ID, TITLE)
  await page.keyboard.press('Escape')
  await settle()
  const back = await look(12)
  const end = await letGo(12)
  check('one put back by Escape has the focus it had too, where it was, and letting go is no press', gone.order !== before.order && back.held === null && back.order === before.order && before.focus !== null && back.focus === before.focus && end.focus === before.focus && end.pressed === before.pressed, JSON.stringify([before, gone, back, end].map(({ order, focus, pressed }) => ({ order, focus, pressed }))))
  await page.evaluate(() => document.activeElement.blur())
}

// What is wrong with how high tiles stand on the rows of `grid`: each is by
// itself as high as the rows the wall was told of it, whatever it holds, and
// fills its place, which may have more rows than that, to close a hole.
function fitting(tiles, grid) {
  const problems = []
  const high = (rows) => highOf(rows, grid)
  for (const { id, height, own, filled, rows, told } of tiles) {
    if (Math.abs(filled - height) > 0.5) problems.push(`${id} is ${filled} high in a place of ${height}`)
    if (Math.abs(own - high(told)) > 0.5 || rows < told) problems.push(`${id} is ${own} high by itself, was told of as ${told} rows, and has ${rows}`)
    if (Math.abs(height - high(rows)) > 0.5) problems.push(`${id} is ${height} high, where its ${rows} rows are ${high(rows)}`)
  }
  return problems
}

// These run in the page. Gives the theme's tokens other values, or, by "",
// their own again.
function theme(tokens) {
  for (const [name, value] of Object.entries(tokens)) document.documentElement.style.setProperty(name, value)
}

// A wall as it stands: its tiles, in the order they are written, each with
// its place, how many rows that is and how many the wall was told, and how
// high it is by itself; the height of a row and the gap, as the wall has them;
// the one in the hand, with how many controls it holds and those of them that
// would answer; what has the focus, and whether it is seen to; and what was
// pressed.
function wallNow(root) {
  const wall = root.querySelector('[data-slot=wall]')
  const corner = wall.getBoundingClientRect()
  const items = [...wall.children]
  const tileOf = (item) => item.querySelector('[data-testid=panel-tile]')
  const own = (item) => {
    item.style.alignSelf = 'start'
    const height = item.offsetHeight
    item.style.alignSelf = ''
    return height
  }
  const tiles = items.map((item) => {
    const { x, y, width, height } = item.getBoundingClientRect()
    const tile = tileOf(item)
    return { id: tile.dataset.panel, x, y, width, height, left: x - corner.x, above: y - corner.y, rows: Number(/span (\d+)/.exec(item.style.gridArea)[1]), told: Number(tile.dataset.rows), own: own(item), filled: tile.offsetHeight }
  })
  const place = wall.querySelector('[data-slot=wall-place]')
  const held = place && tileOf(place.parentElement)
  const controls = [...held?.querySelectorAll('button') ?? []]
  const answers = (element) => {
    const { x, y, width, height } = element.getBoundingClientRect()
    return !element.closest('[inert]') || element.contains(document.elementFromPoint(x + width / 2, y + height / 2))
  }
  const nameOf = (element) => element.getAttribute('aria-label') ?? element.textContent.trim()
  const { activeElement: focused } = document
  return {
    tiles,
    order: tiles.map(({ id }) => id).join(),
    width: corner.width,
    columns: getComputedStyle(wall).gridTemplateColumns.split(' ').length,
    grid: `${getComputedStyle(wall).gridAutoRows} ${getComputedStyle(wall).rowGap}`,
    held: held?.dataset.panel ?? null,
    controls: controls.length,
    answering: controls.filter(answers).map(nameOf),
    focus: wall.contains(focused) ? `${focused.closest('[data-panel]').dataset.panel} ${nameOf(focused)}` : null,
    isRinged: focused.matches(':focus-visible'),
    pressed: root.dataset.pressed,
  }
}

// The middle of a control, which is brought into the window.
function middleInWindow(element) {
  element.scrollIntoView({ block: 'center' })
  const { x, y, width, height } = element.getBoundingClientRect()
  return { x: x + width / 2, y: y + height / 2 }
}
