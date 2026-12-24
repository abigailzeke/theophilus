// Where each thing of a wall stands (lib/place.ts): held over 60,000 walls
// drawn at random from a seed, of two to six columns, to leave no hole, to
// lay none over another, to lose nothing and to give them in the order they
// are read in; that a thing that fits is never passed over; and the orders
// that single presses make.

import { describe, expect, it } from 'vitest'
import { drawn, first, place, type Placed, type Sized, stepped } from '../../src/lib/place'

// Numbers from 0 up to 1, the same in every run.
function numbers(seed: number) {
  let at = seed
  return () => (at = (at * 1103515245 + 12345) % 2147483648) / 2147483648
}

// A wall of one to 24 things: a quarter of them two columns across, some of
// those as high as a long list, and the others one, two or four rows.
function anyWall(next: () => number): Sized[] {
  return Array.from({ length: 1 + Math.floor(next() * 24) }, (_, at) => {
    const across = next() < 0.25 ? 2 : 1
    return { id: String(at), across, down: across === 2 && next() < 0.3 ? 3 + Math.floor(next() * 8) : [1, 2, 2, 4][Math.floor(next() * 4)]! }
  })
}

// How many cells are free with a thing somewhere under them, and how many
// are taken twice.
function cells(placed: readonly Placed[], columns: number) {
  const rows = Math.max(...placed.map((thing) => thing.row + thing.down))
  const taken = new Uint8Array(rows * columns)
  for (const { row, column, across, down } of placed) for (let r = row; r < row + down; r += 1) for (let c = column; c < column + across; c += 1) taken[r * columns + c]! += 1
  let holes = 0
  for (let c = 0; c < columns; c += 1) {
    let isOver = false
    for (let r = rows - 1; r >= 0; r -= 1) {
      if (taken[r * columns + c]) isOver = true
      else if (isOver) holes += 1
    }
  }
  return { holes, overlaps: taken.filter((times) => times > 1).length }
}
const isRead = (one: Placed, other: Placed) => one.row < other.row || (one.row === other.row && one.column < other.column)

const row = (across: number, down: number, id: string): Sized => ({ id, across, down })

describe('where things stand', () => {
  it('leaves no hole, lays none over another, loses nothing and reads as it is drawn, over 60,000 walls', () => {
    const next = numbers(11)
    const found = { walls: 0, things: 0, holes: 0, overlaps: 0, lost: 0, outside: 0, 'read out of order': 0 }
    for (let time = 0; time < 60000; time += 1) {
      const columns = 2 + Math.floor(next() * 5)
      const things = anyWall(next)
      const placed = place(things, columns)
      const { holes, overlaps } = cells(placed, columns)
      found.walls += 1
      found.things += things.length
      found.holes += holes
      found.overlaps += overlaps
      if (new Set(placed.map(({ id }) => id)).size !== things.length) found.lost += 1
      found.outside += placed.filter(({ column, across }) => column < 0 || column + across > columns).length
      found['read out of order'] += placed.filter((thing, at) => at > 0 && !isRead(placed[at - 1]!, thing)).length
    }
    expect(found.things).toBeGreaterThan(600000)
    expect(found).toEqual({ walls: 60000, things: found.things, holes: 0, overlaps: 0, lost: 0, outside: 0, 'read out of order': 0 })
  }, 20000)

  it('never passes over a thing that fits for one that would close its place more neatly', () => {
    // Beside a thing of one row, the next is of four, and one of one follows.
    const at = place([row(1, 1, 'small'), row(1, 4, 'tall'), row(1, 1, 'neat')], 2)
    expect(at.map(({ id, row, column }) => [id, row, column])).toEqual([['small', 0, 0], ['tall', 0, 1], ['neat', 1, 0]])
  })

  it('brings one that fits forward past one that is too wide, and no further than three', () => {
    const wide = (id: string) => row(2, 2, id)
    expect(drawn([row(1, 2, 'a'), wide('b'), row(1, 2, 'c')], 2)).toEqual(['a', 'c', 'b'])
    expect(drawn([row(1, 2, 'a'), wide('b'), wide('c'), wide('d'), wide('e'), row(1, 2, 'f')], 2)).toEqual(['a', 'b', 'c', 'd', 'e', 'f'])
  })

  it('grows what stands above or beside a place that nothing fits', () => {
    // Nothing follows but what is as wide as the wall.
    expect(place([row(1, 2, 'a'), row(1, 1, 'b'), row(2, 2, 'c')], 2).map(({ id, down }) => [id, down])).toEqual([['a', 2], ['b', 2], ['c', 2]])
    expect(place([row(1, 2, 'a'), row(2, 2, 'b')], 2).map(({ id, across }) => [id, across])).toEqual([['a', 2], ['b', 2]])
  })

  it('leaves the things it is given as they were, and holds one wider than the wall to it', () => {
    const things = [row(1, 2, 'a'), row(4, 2, 'b')]
    const before = structuredClone(things)
    expect(place(things, 2).find(({ id }) => id === 'b')!.across).toBe(2)
    expect(things).toEqual(before)
  })
})

describe('the orders that single presses make', () => {
  it('take a thing further the way that was asked, or say that none does, and never lose one, over 4,000 walls', () => {
    const next = numbers(7)
    const found = { asked: 0, 'the wrong way': 0, lost: 0, 'not first': 0, 'none though it is not first': 0, 'given though it is at the end': 0 }
    for (let time = 0; time < 4000; time += 1) {
      const columns = 2 + Math.floor(next() * 5)
      const things = anyWall(next)
      const sizes = new Map(things.map((thing) => [thing.id, thing]))
      const as = (order: readonly string[]) => drawn(order.map((id) => sizes.get(id)!), columns)
      const now = drawn(things, columns)
      const at = Math.floor(next() * now.length)
      const id = now[at]!
      for (const by of [-1, 1] as const) {
        const order = stepped(things, columns, id, by)
        found.asked += 1
        if (!order) {
          if (by === -1 && at > 0) found['none though it is not first'] += 1
          continue
        }
        if (at === (by === -1 ? 0 : now.length - 1)) found['given though it is at the end'] += 1
        if ((as(order).indexOf(id) - at) * by <= 0) found['the wrong way'] += 1
        if (new Set(order).size !== things.length) found.lost += 1
      }
      if (as(first(things, columns, id))[0] !== id) found['not first'] += 1
    }
    expect(found).toEqual({ asked: 8000, 'the wrong way': 0, lost: 0, 'not first': 0, 'none though it is not first': 0, 'given though it is at the end': 0 })
  })

  it('go on past as many as it takes for a thing to be drawn elsewhere', () => {
    // Of two columns: c fills the place beside a that b is too wide for, so
    // a step that puts it after b alone would be drawn as it is now.
    const things = [row(1, 2, 'a'), row(2, 2, 'b'), row(1, 2, 'c'), row(1, 2, 'd'), row(1, 2, 'e')]
    expect(drawn(things, 2)).toEqual(['a', 'c', 'b', 'd', 'e'])
    expect(stepped(things, 2, 'c', 1)).toEqual(['a', 'b', 'd', 'c', 'e'])
  })
})
