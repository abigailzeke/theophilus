// Walls drawn at random from a seed, the same in every run, for the tests
// that hold something of any wall.

import type { Sized } from '../../src/lib/place'

// Numbers from 0 up to 1.
export function numbers(seed: number) {
  let at = seed
  return () => (at = (at * 1103515245 + 12345) % 2147483648) / 2147483648
}

// A wall of one to 24 things: a quarter of them two columns across, some of
// those as high as a long list, and the others one, two or four rows.
export function anyWall(next: () => number): Sized[] {
  return Array.from({ length: 1 + Math.floor(next() * 24) }, (_, at) => {
    const across = next() < 0.25 ? 2 : 1
    return { id: String(at), across, down: across === 2 && next() < 0.3 ? 3 + Math.floor(next() * 8) : [1, 2, 2, 4][Math.floor(next() * 4)]! }
  })
}

// An order of IDs with one thing taken out of it.
export const without = (order: readonly string[], id: string) => order.filter((each) => each !== id)
