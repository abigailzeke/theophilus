// The wall: how high each thing on it is, where each stands (lib/place.ts),
// and, of the one in the user's hand, which place is nearest to it. It knows
// sizes, and nothing of what stands on it.
//
// A thing has as many of the grid's rows as it is given, and every row is as
// high as any other, whatever stands in it. So no thing is measured: how high
// one is, and where it stands, follow from the grid and the sizes alone.
//
// The order belongs to whoever holds the wall. While a thing is in the hand,
// the wall keeps only whose place in that order the thing has taken, so that
// what it says is the order it was given with that one thing moved, and the
// very order it was given once the thing is brought back to its own place.
// What is slow is done once, as it is lifted: where it would stand in every
// place it could take is worked out, so that a frame only compares points.
import { useResizeObserver } from '@vueuse/core'
import { computed, onMounted, type Ref, shallowRef, watch } from 'vue'
import { useColumns } from './columns'
import type { Point } from './drag'
import { first, idsOf, moved, place, type Placed, type Sized, stepped } from './place'

// What stands on the wall: how many columns it is across, and how many rows
// down.
export type Thing = Sized

// The grid as its own classes and the browser make it, in points: its width,
// the height of a row, and the gap between two rows or two columns.
interface Grid {
  width: number
  row: number
  gap: number
}
function gridOf(list: HTMLElement): Grid {
  const { gridAutoRows, rowGap } = getComputedStyle(list)
  return { width: list.clientWidth, row: parseFloat(gridAutoRows) || 0, gap: parseFloat(rowGap) || 0 }
}

// How much nearer another place has to be before a thing in the hand takes
// it, so that between two it does not go to and fro.
const NEARER = 12
const apart = (one: Point, other: Point) => Math.hypot(one.x - other.x, one.y - other.y)

// Where the thing `id` would stand among `placed`: the middle of its upper
// edge, from the grid's corner, since how high it is is the same in every
// place, and how far down a place is stretched is nothing of its own.
export function standsAt(placed: readonly Placed[], id: string, columns: number, { width, row, gap }: Grid): Point {
  const one = placed.find((thing) => thing.id === id)!
  const column = (width + gap) / columns
  return { x: (one.column + one.across / 2) * column - gap / 2, y: one.row * (row + gap) }
}

// The wall of `things`, on the grid that `list` is.
export function useWall(things: () => readonly Thing[], list: Ref<HTMLElement | null>) {
  const columns = useColumns(list)
  const grid = shallowRef<Grid>({ width: 0, row: 0, gap: 0 })
  // The one that was lifted, where it stood then, and the one whose place in
  // the order it has taken, itself at first.
  const carried = shallowRef<{ id: string; from: Point; to: string } | null>(null)

  // The things in the order they are given.
  const given = computed(things)
  // The one in the hand, which is none once it has gone from the wall.
  const held = computed(() => given.value.find((thing) => thing.id === carried.value?.id)?.id ?? null)
  // The order as it would be were that one let go.
  const order = computed<readonly Sized[]>(() => (carried.value ? moved(given.value, carried.value.id, carried.value.to) : given.value))
  const placed = computed(() => place(order.value, columns.value))

  // Reads the grid: as the wall is made wider or higher, which larger text
  // makes it, and as a thing is lifted, after which it stays as it was read
  // until that is let go.
  function readGrid() {
    if (list.value && held.value === null) grid.value = gridOf(list.value)
  }
  onMounted(readGrid)
  watch(held, readGrid, { flush: 'post' })
  useResizeObserver(list, readGrid)

  const standing = (order: readonly Placed[], id: string) => standsAt(order, id, columns.value, grid.value)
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

  // How high a thing is by itself, in points: its own rows, and none that it
  // was given besides to close a hole.
  function ownHeight(id: string): number {
    const { row, gap } = grid.value
    return given.value.find((thing) => thing.id === id)!.down * (row + gap) - gap
  }

  function lift(id: string) {
    readGrid()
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
