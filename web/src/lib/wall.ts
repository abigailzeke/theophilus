// The wall: how high each thing on it is, where each stands (lib/place.ts),
// and, of the one in the user's hand, which place is nearest to it. It knows
// sizes, and nothing of what stands on it.
//
// A thing has as many of the grid's rows as it is given, or is as high as
// what it holds. That one, where it fills the grid's width, has a row that
// grows with it; and where others stand beside it, as many rows as it needs,
// by its height as it is drawn, so that it stretches none of them.
//
// The order belongs to whoever holds the wall. While a thing is in the hand,
// the wall keeps only whose place in that order the thing has taken, so that
// what it says is the order it was given with that one thing moved, and the
// very order it was given once the thing is brought back to its own place.
// What is slow is done once, as it is lifted: the sizes are read, and where
// it would stand in every place it could take is worked out, so that a frame
// only compares points.
import { useMutationObserver, useResizeObserver } from '@vueuse/core'
import { computed, onMounted, type Ref, shallowRef, watch } from 'vue'
import { useColumns } from './columns'
import type { Point } from './drag'
import { first, idsOf, moved, place, type Placed, type Sized, stepped } from './place'

// What stands on the wall: how many columns it is across, and how many rows
// down, or as high as what it holds.
export interface Thing {
  id: string
  across: number
  down: number | 'content'
}

// The grid as its own classes and the browser make it, in points: its width,
// the least height of a row, and the gap between two rows or two columns.
interface Grid {
  width: number
  row: number
  gap: number
}
function gridOf(list: HTMLElement): Grid {
  const { gridAutoRows, rowGap } = getComputedStyle(list)
  return { width: list.clientWidth, row: parseFloat(gridAutoRows.replace('minmax(', '')) || 0, gap: parseFloat(rowGap) || 0 }
}

// How much nearer another place has to be before a thing in the hand takes
// it, so that between two it does not go to and fro.
const NEARER = 12
const apart = (one: Point, other: Point) => Math.hypot(one.x - other.x, one.y - other.y)

// Where the thing `id` would stand among `placed`: the middle of its upper
// edge, from the grid's corner, since how high it is is the same in every
// place, and how far down a place is stretched is nothing of its own. The
// grid's rows are as the browser makes them, each its least, and those a
// thing spans grown alike by what its height needs besides.
export function standsAt(placed: readonly Placed[], id: string, columns: number, { width, row, gap }: Grid, heights: ReadonlyMap<string, number>): Point {
  const rows = Array.from({ length: Math.max(...placed.map((thing) => thing.row + thing.down)) }, () => row)
  const top = (to: number) => rows.slice(0, to).reduce((sum, height) => sum + height + gap, 0)
  for (const thing of [...placed].sort((one, other) => one.down - other.down)) {
    const lacks = (heights.get(thing.id) ?? 0) - (top(thing.row + thing.down) - top(thing.row) - gap)
    if (lacks > 0) for (let each = thing.row; each < thing.row + thing.down; each += 1) rows[each] += lacks / thing.down
  }
  const one = placed.find((thing) => thing.id === id)!
  const column = (width + gap) / columns
  return { x: (one.column + one.across / 2) * column - gap / 2, y: top(one.row) }
}

// The wall of `things`, on the grid that `list` is, whose `items` are the
// elements each is drawn in, by its ID.
export function useWall(things: () => readonly Thing[], list: Ref<HTMLElement | null>, items: ReadonlyMap<string, HTMLElement>) {
  const columns = useColumns(list)
  const grid = shallowRef<Grid>({ width: 0, row: 0, gap: 0 })
  // The height each thing has by itself, by its ID.
  const heights = shallowRef<ReadonlyMap<string, number>>(new Map())
  // The one that was lifted, where it stood then, and the one whose place in
  // the order it has taken, itself at first.
  const carried = shallowRef<{ id: string; from: Point; to: string } | null>(null)

  // The things in the order they are given, each with the rows it needs.
  const given = computed<readonly Sized[]>(() => {
    const { row, gap } = grid.value
    const rowsFor = (height: number) => Math.max(1, row ? Math.ceil((height + gap) / (row + gap)) : 1)
    const down = (thing: Thing) => (thing.down !== 'content' ? thing.down : thing.across >= columns.value ? 1 : rowsFor(heights.value.get(thing.id) ?? 0))
    return things().map((thing) => ({ id: thing.id, across: thing.across, down: down(thing) }))
  })
  // The one in the hand, which is none once it has gone from the wall.
  const held = computed(() => given.value.find((thing) => thing.id === carried.value?.id)?.id ?? null)
  // The order as it would be were that one let go.
  const order = computed<readonly Sized[]>(() => (carried.value ? moved(given.value, carried.value.id, carried.value.to) : given.value))
  const placed = computed(() => place(order.value, columns.value))

  // Reads the grid and the heights, each thing let stand at its own for the
  // reading: as the wall's width, its columns or what stands on it changes,
  // and as a thing is lifted, after which they stay as they were read until
  // it is let go.
  function measure() {
    if (!list.value || held.value !== null) return
    for (const item of items.values()) item.style.alignSelf = 'start'
    const read = new Map([...items].map(([id, item]) => [id, item.offsetHeight]))
    for (const item of items.values()) item.style.alignSelf = ''
    grid.value = gridOf(list.value)
    heights.value = read
  }
  onMounted(measure)
  watch([columns, held], measure, { flush: 'post' })
  useResizeObserver(list, measure)
  useMutationObserver(list, measure, { childList: true, characterData: true, subtree: true })

  const standing = (order: readonly Placed[], id: string) => standsAt(order, id, columns.value, grid.value, heights.value)
  // Every place in the order that the one in the hand could take, each by
  // the thing that has it, with where it would then stand. One that a
  // hand could not tell from its own place is not among them: the others may
  // stand otherwise there, and one brought home has to leave them as they
  // were given.
  const offers = computed(() => {
    const id = held.value!
    const all = given.value.map(({ id: to }) => ({ to, at: standing(place(moved(given.value, id, to), columns.value), id) }))
    const own = all.find(({ to }) => to === id)!
    return all.filter((offer) => offer === own || apart(offer.at, own.at) > NEARER)
  })
  const here = computed(() => standing(placed.value, held.value!))

  // How high a thing is by itself, stretched by none beside it: its rows, or
  // what it holds where that is more.
  function ownHeight(id: string): number {
    const { row, gap } = grid.value
    return Math.max(heights.value.get(id) ?? 0, (given.value.find((thing) => thing.id === id)?.down ?? 0) * (row + gap) - gap)
  }

  function lift(id: string) {
    measure()
    carried.value = { id, from: standing(placed.value, id), to: id }
  }
  // Takes the place nearest to the thing in the hand, `by` from where it
  // stood as it was lifted, and gives the order it makes, or null where that
  // is the place it has.
  function carry(by: Point): readonly string[] | null {
    const { id, from } = carried.value!
    const at = { x: from.x + by.x, y: from.y + by.y }
    const nearest = offers.value.reduce((one, other) => (apart(other.at, at) < apart(one.at, at) ? other : one))
    if (apart(nearest.at, at) >= apart(here.value, at) - NEARER) return null
    carried.value = { id, from, to: nearest.to }
    return idsOf(order.value)
  }
  // Lets go of the one in the hand, and gives the order it was dropped in.
  function letGo(): readonly string[] {
    const dropped = idsOf(order.value)
    carried.value = null
    return dropped
  }

  return {
    columns,
    placed,
    held,
    order,
    ownHeight,
    lift,
    carry,
    letGo,
    // The order the things are drawn in, and those that single presses make
    // of the one given.
    drawn: computed(() => idsOf(placed.value)),
    first: (id: string) => first(given.value, id),
    stepped: (id: string, by: -1 | 1) => stepped(given.value, columns.value, id, by),
  }
}
