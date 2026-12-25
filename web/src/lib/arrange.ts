// The orders that a page of panels asks for. The wall its tiles stand on
// (ui/wall) knows what is shown alone, and says an order of those with one of
// them moved. What is asked for is the order of every panel, those not shown
// among them: the one given, with that one panel put next to the tile whose
// place it has taken, on the side it came to it by, so that it has the same
// neighbour as on the wall, and every other panel, shown or not, stays where
// it was given. And what was asked for by one, for whoever holds the panels
// (lib/dashboard.ts), who may have to ask for it again.
import { idsOf, moved } from './place'

// The single presses that move a panel.
export const MOVES = ['first', 'earlier', 'later'] as const
export type Move = (typeof MOVES)[number]

// The order of all of `panels`, from `wall`, the one the wall says with the
// panel `id` moved. Null where there is nothing to ask for: that is the order
// they are given in, or the wall says none.
export function orderOf(panels: readonly { id: string; shown: boolean }[], wall: readonly string[] | null, id: string): string[] | null {
  const to = idsOf(panels.filter(({ shown }) => shown))[wall?.indexOf(id) ?? -1]
  return to === undefined || to === id ? null : idsOf(moved(panels, id, to))
}

// An order that was asked for, with the panel that was moved to make it, or was
// moved last, and what was moved for it in all: each panel that one was moved
// past, by the two of them, of which `id` is the one that moved. So it can be
// asked for again once the panels stand otherwise.
export interface Asked {
  ids: readonly string[]
  id: string
  past: readonly Pair[]
}
interface Pair {
  id: string
  other: string
}

const isAfter = (ids: readonly string[], id: string, other: string) => ids.indexOf(id) > ids.indexOf(other)
const isOf = (id: string, other: string) => (pair: Pair) => (pair.id === id && pair.other === other) || (pair.id === other && pair.other === id)

// The order `ids`, asked for of panels that stand as in `now`, with the panel
// `id` moved.
export const askedFor = (now: readonly string[], ids: readonly string[], id: string): Asked => ({ ids, id, past: now.filter((other) => isAfter(now, id, other) !== isAfter(ids, id, other)).map((other) => ({ id, other })) })

// An order that was made of an earlier one, with what was moved for either: of
// two panels that were moved past each other for both, for the later.
export const madeOf = (earlier: Asked, later: Asked): Asked => ({ ...later, past: [...earlier.past.filter(({ id, other }) => !later.past.some(isOf(id, other))), ...later.past] })

// What is left to ask for of an order once another is asked for that was not
// made of it, or null for nothing: of a panel that is moved anew, and of two
// that are moved past each other anew, that one says where they are to stand.
export function leftOf({ ids, past }: Asked, anew: Asked): Asked | null {
  const left = past.filter(({ id, other }) => !anew.past.some((pair) => pair.id === id || isOf(id, other)(pair)))
  const last = left.at(-1)
  return last ? { ids, id: last.id, past: left } : null
}

// Whether panels that stand as in `now` have what was asked for: each that was
// moved is there, on the side that it went to of every one it was moved past
// that is there still.
export const isArranged = (now: readonly string[], { ids, past }: Asked): boolean => past.every(({ id, other }) => now.includes(id) && (!now.includes(other) || isAfter(now, id, other) === isAfter(ids, id, other)))

// The same asked for again, of panels that stand as in `now`: each that was
// moved goes past the same ones, wherever those are by now, and past as few of
// the others as it can. No other is moved, and of panels that stand as they did
// it is the same order.
export function askedAgain(now: readonly string[], asked: Asked): Asked {
  const { ids, past } = asked
  const moved = new Set(past.map(({ id }) => id).filter((id) => now.includes(id)))
  const order = now.filter((id) => !moved.has(id))
  for (const id of moved) {
    // How many it would be on the wrong side of in each place, one that it was
    // moved past counting for more than all the others together.
    const wrong = Array.from({ length: order.length + 1 }, (_, to) => order.reduce((sum, other, at) => {
      const isPast = past.some(isOf(id, other))
      return at < to === isAfter(isPast ? ids : now, id, other) ? sum : sum + (isPast ? now.length : 1)
    }, 0))
    order.splice(wrong.indexOf(Math.min(...wrong)), 0, id)
  }
  return { ...asked, ids: order }
}
