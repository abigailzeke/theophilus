// Where each thing of a wall stands: the things, in the order they are
// given, placed on a grid of `columns` so that no hole is left between
// them, and given back in the order they are then read in, by row and then
// by column. Whoever draws them writes them in that order, so that what is
// drawn first is what is read, heard and focused first. All of it is worked
// out from sizes alone, with nothing on a screen.
//
// The next thing takes the highest free place, the leftmost of those as
// high, and one that is not too wide for it is never passed over, so that a
// thing let go somewhere is not moved from there. Where it is too wide, one
// of the few after it that fits comes forward, over AHEAD things at the
// most, so that an order is never changed out of the eye's reach. Where none
// fits, the things above the place grow down over it, or, where they are
// wider than it, the thing beside it grows across.
//
// An order as it is drawn, given back, may be drawn otherwise, since what
// had come forward then stands for itself. So the orders worked out here are
// the ones to give, and not what they are drawn as.

// How many columns a thing is across, and how many rows down.
export interface Sized {
  id: string
  across: number
  down: number
}
export interface Placed extends Sized {
  row: number
  column: number
}
const AHEAD = 3

export function place(things: readonly Sized[], columns: number): Placed[] {
  const level: number[] = Array.from({ length: columns }, () => 0)
  const above: (Placed | null)[] = Array.from({ length: columns }, () => null)
  const placed: Placed[] = []
  const waiting = things.map((thing) => ({ ...thing, across: Math.min(thing.across, columns) }))
  while (waiting.length) {
    const row = Math.min(...level)
    const column = level.indexOf(row)
    let room = 1
    while (level[column + room] === row) room += 1
    const depth = Math.min(level[column - 1] ?? Infinity, level[column + room] ?? Infinity) - row
    const [next, ...near] = waiting.slice(0, AHEAD + 1)
    const fits = (thing: Sized) => thing.across <= room
    const at = fits(next) ? 0 : near.findIndex((thing) => fits(thing) && thing.down <= depth) + 1 || -1
    if (at < 0) {
      const over = [...new Set(above.slice(column, column + room))].filter((thing) => thing !== null)
      const inside = over.length > 0 && over.every((thing) => thing.column >= column && thing.column + thing.across <= column + room)
      const beside = [above[column - 1], above[column + room]].find((thing) => thing?.row === row) ?? null
      if (inside) for (const thing of over) thing.down += depth
      else if (beside) {
        beside.column = Math.min(beside.column, column)
        beside.across += room
      }
      for (let each = column; each < column + room; each += 1) {
        level[each] = row + (inside || !beside ? depth : beside.down)
        if (!inside && beside) above[each] = beside
      }
      continue
    }
    const [thing] = waiting.splice(at, 1)
    const stands = { ...thing, row, column }
    placed.push(stands)
    for (let each = column; each < column + thing.across; each += 1) {
      level[each] = row + thing.down
      above[each] = stands
    }
  }
  return placed.sort((one, other) => one.row - other.row || one.column - other.column)
}

// The IDs of the things, in the order they are drawn and read in.
export const drawn = (things: readonly Sized[], columns: number): string[] => place(things, columns).map(({ id }) => id)

// The order that brings the thing `id` before all the others.
export const first = (things: readonly Sized[], columns: number, id: string): string[] => [id, ...drawn(things, columns).filter((each) => each !== id)]

// The order that takes the thing `id` one step earlier, by -1, or later, by
// 1: before or after the one drawn next to it, and on past as many as it
// takes for it to be drawn further that way, since the grid may close a hole
// with it. Null where no order does.
export function stepped(things: readonly Sized[], columns: number, id: string, by: -1 | 1): string[] | null {
  const sizes = new Map(things.map((thing) => [thing.id, thing]))
  const now = drawn(things, columns)
  const at = now.indexOf(id)
  const others = now.filter((each) => each !== id)
  for (let to = at + by; to >= 0 && to < now.length; to += by) {
    const order = [...others.slice(0, to), id, ...others.slice(to)]
    const then = drawn(order.map((each) => sizes.get(each)!), columns).indexOf(id)
    if ((then - at) * by > 0) return order
  }
  return null
}
