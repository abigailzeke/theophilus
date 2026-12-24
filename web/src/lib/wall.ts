// The wall: how high each thing on it is, where each stands (lib/place.ts),
// and, of the one in the user's hand, which place is nearest to it. It knows
// sizes, and nothing of what stands on it.
//
// A thing has as many of the grid's rows as it is given, or is as high as
// what it holds. That one, where it fills the grid's width, has a row that
// grows with it; and where others stand beside it, as many rows as it needs,
// by its height as it is drawn, so that it stretches none of them.
//
// While a thing is in the hand, the order it would make is the wall's own,
// and whoever holds the wall has theirs until it is dropped. What is slow is
// done once: the sizes are read as it is lifted, and where it would stand in
// every order it could make is worked out as that order changes, so that a
// frame in which it only moves compares points.
import { useMutationObserver, useResizeObserver } from '@vueuse/core'
import { computed, onMounted, type Ref, shallowRef, watch } from 'vue'
import { useColumns } from './columns'
import type { Point } from './drag'
import { first, place, type Placed, type Sized, stepped } from './place'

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

// Where the middle of the thing `id` would be among `placed`, from the
// grid's corner: the grid's rows as the browser makes them, each its least,
// and those a thing spans grown alike by what its height needs besides.
export function middleOf(placed: readonly Placed[], id: string, columns: number, { width, row, gap }: Grid, heights: ReadonlyMap<string, number>): Point {
  const rows = Array.from({ length: Math.max(...placed.map((thing) => thing.row + thing.down)) }, () => row)
  const top = (to: number) => rows.slice(0, to).reduce((sum, height) => sum + height + gap, 0)
  for (const thing of [...placed].sort((one, other) => one.down - other.down)) {
    const lacks = (heights.get(thing.id) ?? 0) - (top(thing.row + thing.down) - top(thing.row) - gap)
    if (lacks > 0) for (let each = thing.row; each < thing.row + thing.down; each += 1) rows[each] += lacks / thing.down
  }
  const one = placed.find((thing) => thing.id === id)!
  const column = (width + gap) / columns
  return { x: (one.column + one.across / 2) * column - gap / 2, y: (top(one.row) + top(one.row + one.down) - gap) / 2 }
}

// The wall of `things`, on the grid that `list` is, whose `items` are the
// elements each is drawn in, by its ID.
export function useWall(things: () => readonly Thing[], list: Ref<HTMLElement | null>, items: ReadonlyMap<string, HTMLElement>) {
  const columns = useColumns(list)
  const grid = shallowRef<Grid>({ width: 0, row: 0, gap: 0 })
  // The height each thing has by itself, by its ID.
  const heights = shallowRef<ReadonlyMap<string, number>>(new Map())
  // The one in the hand, and the order it would make.
  const carried = shallowRef<{ id: string; order: readonly string[] } | null>(null)
  const held = computed(() => carried.value?.id ?? null)

  const sizes = computed(() => {
    const { row, gap } = grid.value
    const rowsFor = (height: number) => Math.max(1, row ? Math.ceil((height + gap) / (row + gap)) : 1)
    const down = (thing: Thing) => (thing.down !== 'content' ? thing.down : thing.across >= columns.value ? 1 : rowsFor(heights.value.get(thing.id) ?? 0))
    return new Map(things().map((thing) => [thing.id, { id: thing.id, across: thing.across, down: down(thing) }]))
  })
  // The things in their order, one that came while another was carried last.
  const given = computed<readonly Sized[]>(() => {
    const ids = [...new Set([...(carried.value?.order ?? []), ...sizes.value.keys()])]
    return ids.flatMap((id) => sizes.value.get(id) ?? [])
  })
  const placed = computed(() => place(given.value, columns.value))

  // Reads the grid and the heights, each thing let stand at its own for the
  // reading: as the wall's width, its columns or what stands on it changes,
  // and as a thing is lifted, after which they stay as they were read until
  // it is let go.
  function measure() {
    if (!list.value || carried.value) return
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

  // Every order the one in the hand could make, with where its middle would
  // then be: among the others as they are drawn, in each place there is.
  const offers = computed(() => {
    const id = held.value!
    const others = placed.value.filter((thing) => thing.id !== id).map((thing) => sizes.value.get(thing.id)!)
    return Array.from({ length: others.length + 1 }, (_, to) => {
      const order = [...others.slice(0, to), sizes.value.get(id)!, ...others.slice(to)]
      return { order: order.map((thing) => thing.id), middle: middleOf(place(order, columns.value), id, columns.value, grid.value, heights.value) }
    })
  })
  const here = computed(() => middleOf(placed.value, held.value!, columns.value, grid.value, heights.value))

  // How high a thing is by itself, stretched by none beside it: its rows, or
  // what it holds where that is more.
  function heightOf(id: string): number {
    const { row, gap } = grid.value
    return Math.max(heights.value.get(id) ?? 0, (sizes.value.get(id)?.down ?? 0) * (row + gap) - gap)
  }

  function lift(id: string) {
    measure()
    carried.value = { id, order: given.value.map((thing) => thing.id) }
  }
  // Takes the place nearest to `middle`, that of the thing in the hand, from
  // the grid's corner, and gives the order it makes, or null where that is
  // the place it has.
  function carry(middle: Point): readonly string[] | null {
    const away = ({ x, y }: Point) => Math.hypot(x - middle.x, y - middle.y)
    const nearest = offers.value.reduce((one, other) => (away(other.middle) < away(one.middle) ? other : one))
    if (away(nearest.middle) >= away(here.value) - NEARER) return null
    carried.value = { id: held.value!, order: nearest.order }
    return nearest.order
  }
  // Lets go of the one in the hand, and gives the order it was dropped in.
  function letGo(): readonly string[] {
    const order = given.value.map((thing) => thing.id)
    carried.value = null
    return order
  }

  return {
    columns,
    placed,
    held,
    given,
    heightOf,
    lift,
    carry,
    letGo,
    // The order the things are drawn in, and those that single presses make.
    drawn: computed(() => placed.value.map(({ id }) => id)),
    first: (id: string) => first(given.value, columns.value, id),
    stepped: (id: string, by: -1 | 1) => stepped(given.value, columns.value, id, by),
  }
}
