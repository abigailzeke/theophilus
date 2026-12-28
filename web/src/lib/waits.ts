// How long the App waits before it asks the server again for what it could not
// have, and the tries of a read by those waits.
//
// WAITS: the wait after the first failure in a row, after the second and so on,
// in milliseconds. The stream of notices and the reads that a notice asks for
// (lib/live.ts) go on with the last of them for as long as they fail. The tries
// of a read end with it.

export const WAITS = [1000, 2000, 4000, 8000, 16000, 30000]

// Has a call made once so many milliseconds have passed, and returns the
// function that calls it off.
export type Later = (milliseconds: number, call: () => void) => () => void

// The tries of a read that fails, from when they begin. `again` makes the read,
// after each failure by the next of the waits, until it has failed after the last
// of them. One try waits at a time.
// - made() is told each time the read is made, for whatever reason: it takes the
//   place of the try that waits;
// - failed() is told that it failed, and gives whether the first wait is over,
//   before which nothing is said of a failure. How many have failed goes on from
//   one to the next, so that no read made meanwhile makes a wait shorter;
// - end() calls off what waits.
export function createTries(later: Later, again: () => void) {
  let count = 0
  let isFirstOver = false
  let endFirst = () => {}
  let endWait = () => {}
  return {
    made: () => endWait(),
    failed(): boolean {
      if (count === 0) endFirst = later(WAITS[0], () => void (isFirstOver = true))
      if (count < WAITS.length) endWait = later(WAITS[count], again)
      count += 1
      return isFirstOver
    },
    end() {
      endFirst()
      endWait()
    },
  }
}
