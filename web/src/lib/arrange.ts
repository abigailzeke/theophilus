// The orders that a page of panels asks for. The wall its tiles stand on
// (ui/wall) knows what is shown alone, and says an order of those with one of
// them moved. What is asked for is the order of every panel, those not shown
// among them: the one given, with that one panel put next to the tile whose
// place it has taken, on the side it came to it by, so that it has the same
// neighbour as on the wall, and every other panel, shown or not, stays where
// it was given.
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
