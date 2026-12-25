// What the drives of the kit's wall share, of its boxes (wall.mjs) and of the
// dashboard's tiles on it (dashboard-page.mjs): the wall's grid, which the drive
// of a tile by itself reads too (panel-tile.mjs); the hand that carries a
// thing; and how things stand on it.

// The widths a wall is seen at, of a phone and of a laptop.
export const WIDTHS = { phone: [320, 360, 390, 402, 430], laptop: [700, 768, 1000, 1280] }

// The grid of a wall, in points, as the theme has it on the page: the height
// of a row, and the gap between two things. And how high so many of
// its rows are, with the gaps between them.
export async function gridOf(page) {
  const grid = await page.evaluate(() => ({ row: parseFloat(window.e2e.themed('min-height', '--min-height-panel-row')), gap: parseFloat(window.e2e.themed('row-gap', '--gap-panel')) }))
  if (!(grid.row > 0 && grid.gap > 0)) throw new Error(`the theme has a row of ${grid.row} and a gap of ${grid.gap}`)
  return grid
}
export const highOf = (rows, { row, gap }) => rows * (row + gap) - gap

// How long a finger rests to lift, while a wall is arranged.
const SHORT = 250
export const wait = (time) => new Promise((resolve) => setTimeout(resolve, time))
export const least = (one, other) => Math.abs(one - other) < 1.5

// What carries a thing: a finger on a phone, or the mouse. `lift` puts it
// down on a thing that is then lifted, by a rest, or by the mouse's first
// points.
export async function handOf(page, byTouch) {
  const hand = byTouch ? await finger(page) : mouse(page)
  const lift = async (x, y) => {
    await hand.down(x, y)
    if (byTouch) await wait(SHORT + 80)
    else await hand.to(x + 6, y, 3)
  }
  return { ...hand, lift }
}

// A finger, by the browser's own touch events.
async function finger(page) {
  const cdp = await page.createCDPSession()
  let at = [0, 0]
  const send = (type, points) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: points.map(([x, y]) => ({ x, y, radiusX: 8, radiusY: 8, force: 1, id: 1 })) })
  return {
    down: (...to) => send('touchStart', [(at = to)]),
    async to(x, y, steps) {
      const from = at
      for (let step = 1; step <= steps; step += 1) {
        at = [from[0] + ((x - from[0]) * step) / steps, from[1] + ((y - from[1]) * step) / steps]
        await send('touchMove', [at])
        await wait(16)
      }
    },
    up: () => send('touchEnd', []),
    cancel: () => send('touchCancel', []),
  }
}

function mouse(page) {
  let at = [0, 0]
  return {
    async down(...to) {
      at = to
      await page.mouse.move(...to)
      await page.mouse.down()
    },
    async to(x, y, steps) {
      const from = at
      for (let step = 1; step <= steps; step += 1) {
        at = [from[0] + ((x - from[0]) * step) / steps, from[1] + ((y - from[1]) * step) / steps]
        await page.mouse.move(...at)
        await wait(16)
      }
    },
    async up() {
      await page.mouse.up()
      await page.mouse.move(0, 0)
    },
  }
}

export const samePlace = (one, other) => ['x', 'y', 'width', 'height'].every((side) => least(one[side], other[side]))

// What is wrong with how boxes stand: down each column, from the wall's own
// top, each begins a gap below the last; and they are written in the order
// they are read in.
export function standing(boxes, room, columns, gap) {
  const problems = []
  const column = (room + gap) / columns
  for (let at = 0; at < columns; at += 1) {
    const x = at * column + (column - gap) / 2
    let foot = -gap
    for (const each of boxes.filter((one) => one.left < x && one.left + one.width > x).sort((one, other) => one.above - other.above)) {
      if (!least(each.above, foot + gap)) problems.push(`${each.id} begins at ${each.above} in column ${at + 1}, below ${foot}`)
      foot = each.above + each.height
    }
  }
  const read = [...boxes].sort((one, other) => (least(one.above, other.above) ? one.left - other.left : one.above - other.above))
  if (read.some(({ id }, at) => id !== boxes[at].id)) problems.push(`read ${read.map(({ id }) => id)}, and written ${boxes.map(({ id }) => id)}`)
  return problems
}
