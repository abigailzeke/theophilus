// Tiles of the dashboard on the kit's wall, kit/pages/panel-wall.vue, driven
// by e2e/kit.mjs in each of its modes: three, twelve and forty of them. At
// every width of a phone and of a laptop they stand with no hole between them
// and none over another. Each fills its place, and is at its least as high as
// the rows that the wall was told of it and the gaps between those; and a row
// is higher than its least only where what a tile in it holds needs more. So
// it is with a row and a gap of other sizes, each of which is said in one
// place.
//
// Then each of the forty is lifted by its title and let go where it is, which
// moves none and presses none, however far its row is stretched. And one is
// carried by its title, and by a question on it: by a finger on the phones and
// by the mouse on the laptops. That is a press of neither, nor is lifting it
// and letting go where it is; while it is held nothing in it answers a press
// or a key; and a press on either afterwards is one. What had the focus in it
// has it again once it is let go, dropped or put back.

import { fixtures } from './panel-look.mjs'
import { WIDTHS, gridOf, handOf, highOf, standing, wait } from './wall-look.mjs'

export { fixtures }

const COUNTS = [3, 12, 40]
// The tile that is carried on each wall, by its number: the one that asks.
const ID = '1'
const TITLE = '[data-testid=tile-title]'
const QUESTION = 'li:nth-child(1) button'

export default async function panelWall(kit) {
  const { page, mode, check, state, press, settle } = kit
  const byTouch = mode.viewport.hasTouch
  const root = (count) => state(`tiles-${count}`)
  const look = (count) => page.$eval(root(count), wallNow)
  const control = (count, id, part) => `${root(count)} [data-panel="${id}"] ${part}`
  const hand = await handOf(page, byTouch)
  await page.waitForFunction((where) => [...document.querySelectorAll(`${where} [data-slot=picture] img`)].every((img) => img.complete), {}, kit.section)

  // What is wrong with how the tiles stand, on each of the walls.
  const wrong = async () => {
    const problems = []
    const grid = await gridOf(page)
    for (const count of COUNTS) {
      const { tiles, width, columns } = await look(count)
      if (tiles.length !== count) problems.push(`${count}: ${tiles.length} tiles`)
      problems.push(...[...standing(tiles, width, columns, grid.gap), ...fitting(tiles, grid)].map((problem) => `${count}: ${problem}`))
    }
    return problems
  }
  for (const width of WIDTHS[byTouch ? 'phone' : 'laptop']) {
    await page.setViewport({ ...mode.viewport, width })
    await settle()
    const problems = await wrong()
    check(`at ${width}, 3, 12 and 40 tiles stand with no hole and none over another, each as high as its rows, which are higher than their least only for what a tile holds`, problems.length === 0, problems.join(' | '))
  }
  await page.setViewport(mode.viewport)
  await settle()
  await page.evaluate(theme, { '--min-height-panel-row': '80px', '--gap-panel': '20px' })
  await settle()
  const [{ grid }, others] = [await look(12), await wrong()]
  await page.evaluate(theme, { '--min-height-panel-row': '', '--gap-panel': '' })
  await settle()
  check('and so they do with a higher row and a wider gap in the theme, which the wall and its tiles take from there alike', grid === 'minmax(80px, auto) 20px' && others.length === 0, JSON.stringify([grid, ...others]))

  const letGo = async (count) => {
    await hand.up()
    await wait(120)
    await settle()
    return look(count)
  }

  // Each of them, on the wall as it is given.
  const strayed = []
  let stood = await look(40)
  const stretched = stood.tiles.filter(({ height, own, least }) => height > Math.max(own, least) + 1).length
  for (const { id } of stood.tiles) {
    const at = await page.$eval(control(40, id, TITLE), middleInWindow)
    await hand.lift(at.x, at.y)
    const { held } = await look(40)
    const now = await letGo(40)
    if (held !== id || now.held !== null || now.order !== stood.order || now.pressed !== stood.pressed) strayed.push(`${id}, held as ${held}: ${stood.order} to ${now.order}, pressed "${now.pressed}"`)
    stood = now
  }
  check('each of the forty, lifted by its title and let go where it is, keeps its place and is not pressed, in a row that is stretched too', strayed.length === 0 && stretched > 0, `${stretched} stretched; ${strayed.join(' | ')}`)

  // Takes the tile `id` by the middle of a control in it and carries it over
  // another, as far from there as the window shows one; and gives the wall as
  // it is then.
  const carry = async (count, id, part) => {
    const at = await page.$eval(control(count, id, part), middleInWindow)
    const { tiles } = await look(count)
    const one = tiles.find((tile) => tile.id === id)
    const [other] = tiles.filter((tile) => tile.id !== id && tile.y + tile.height / 2 > 60 && tile.y + tile.height / 2 < mode.viewport.height - 60).toSorted((a, b) => Math.hypot(b.x - one.x, b.y - one.y) - Math.hypot(a.x - one.x, a.y - one.y))
    await hand.lift(at.x, at.y)
    await hand.to(at.x + other.x + other.width / 2 - one.x - one.width / 2, at.y + other.y + other.height / 2 - one.y - one.height / 2, 14)
    await settle()
    return look(count)
  }

  // With the focus nowhere: a mouse gives it to what it presses, unseen.
  const plain = await carry(3, ID, TITLE)
  const after = await letGo(3)
  check('a tile that is carried and let go has no ring round it', plain.held === ID && after.held === null && !after.isRinged, JSON.stringify([plain.held, after.focus]))

  for (const count of COUNTS) {
    for (const [what, part, said] of [['title', TITLE, ID], ['question', QUESTION, `${ID}-reply-4`]]) {
      // The control has the focus, as by a keyboard.
      await page.$eval(control(count, ID, part), (element) => element.focus({ preventScroll: true }))
      const before = await look(count)
      const held = await carry(count, ID, part)
      await page.keyboard.press('Enter')
      const dropped = await letGo(count)
      check(`at ${count}, a tile carried by its ${what} takes another place, and that is no press`, held.held === ID && dropped.held === null && dropped.order !== before.order && dropped.pressed === before.pressed, JSON.stringify({ held: held.held, order: [before.order, dropped.order], pressed: dropped.pressed }))
      check(`and while it is held, by its ${what}, all it holds is inert, under the finger and to a key`, held.controls > 1 && held.answering.length === 0, JSON.stringify([held.controls, held.answering]))
      check(`and let go, its ${what} has the focus it had`, before.focus !== null && dropped.focus === before.focus, JSON.stringify([before.focus, dropped.focus]))
      await press(control(count, ID, part))
      const { pressed } = await look(count)
      check(`and a press on its ${what} then is one`, pressed === `${before.pressed} ${said}`.trim(), JSON.stringify([before.pressed, pressed]))
      const at = await page.$eval(control(count, ID, part), middleInWindow)
      await hand.lift(at.x, at.y)
      const lifted = await look(count)
      const same = await letGo(count)
      check(`and lifted by its ${what} and let go where it is, it is not pressed`, lifted.held === ID && same.held === null && same.order === dropped.order && same.pressed === pressed, JSON.stringify([lifted.held, dropped.order, same.order, pressed, same.pressed]))
    }
  }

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

// What is wrong with how high tiles stand on the rows of `grid`. One that
// the wall was told is as high as what it holds has no number of rows to
// be held to, and any may be given more than its own, to close a hole.
function fitting(tiles, grid) {
  const problems = []
  const high = (rows) => highOf(rows, grid)
  const needing = tiles.filter(({ rows, own }) => own > high(rows) + 0.5)
  for (const { id, above, height, filled, rows, told, least } of tiles) {
    if (Math.abs(filled - height) > 0.5) problems.push(`${id} is ${filled} high in a place of ${height}`)
    if (told !== 'content' && (Math.abs(least - high(Number(told))) > 0.5 || rows < Number(told))) problems.push(`${id} is ${least} high at the least, was told of as ${told} rows, and has ${rows}`)
    const isShared = needing.some((other) => other.above < above + height && other.above + other.height > above)
    if (Math.abs(height - high(rows)) > 0.5 && !isShared) problems.push(`${id} is ${height} high, where its ${rows} rows are ${high(rows)} and nothing beside it needs more`)
  }
  return problems
}

// These run in the page. Gives the theme's tokens other values, or, by "",
// their own again.
function theme(tokens) {
  for (const [name, value] of Object.entries(tokens)) document.documentElement.style.setProperty(name, value)
}

// A wall as it stands: its tiles, in the order they are written, each with
// its place, how many rows that is and how many the wall was told, how high it
// is by itself and what it is at the least; the least of a row and the gap, as
// the wall has them; the one in the hand, with how many controls it holds and
// those of them that would answer; what has the focus, and whether it is seen
// to; and what was pressed.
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
    return { id: tile.dataset.panel, x, y, width, height, left: x - corner.x, above: y - corner.y, rows: Number(/span (\d+)/.exec(item.style.gridArea)[1]), told: tile.dataset.rows, own: own(item), least: parseFloat(getComputedStyle(tile).minHeight), filled: tile.offsetHeight }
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
