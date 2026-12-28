// How long the App waits before it asks the server again for what it could not
// have, and the tries of a read by those waits.
//
// WAITS: the wait after the first failure in a row, after the second and so on,
// in milliseconds. The stream of notices and the reads that a notice asks for
// (lib/live.ts) go on with the last of them for as long as they fail. The tries
// of a read end with it, or go on by ONWARD while what is read is on the screen.
// MAY_ANSWER: how long the first try may be out before the failure is said without
// its answer, which is time enough for a server that is well again to give one, so
// that nothing is said of what heals by that try.

export const WAITS = [1000, 2000, 4000, 8000, 16000, 30000]
export const ONWARD = 60000
export const MAY_ANSWER = 500

// Has a call made once so many milliseconds have passed, and returns the
// function that calls it off.
export type Later = (milliseconds: number, call: () => void) => () => void

// The tries of a read that fails, from when they begin. One waits at a time, and
// keeps its time whatever else has the read made meanwhile: a failure that comes
// while one waits is none of theirs. One whose time comes while a read is out is
// due, and is made as soon as that has failed. Whoever makes the read gives:
// - again(), which makes it, unless it is out;
// - goesOn(), whether it is to be made after the last of the waits too;
// - say(), which says that it fails, where the first try has no answer in time;
// and calls:
// - made() each time it is made, for whatever reason;
// - failed() each time it fails, which gives whether that is to be said: not
//   before the first try has failed too, or has had its time to answer;
// - end() to call off what waits.
export function createTries(later: Later, again: () => void, goesOn: () => boolean, say: () => void) {
  let count = 0
  let waits = false
  let isDue = false
  let isSaid = false
  let endWait = () => {}
  const tell = () => {
    isSaid = true
    say()
  }
  const come = () => {
    if (count > WAITS.length && !goesOn()) return void (waits = false)
    isDue = true
    if (count === 1) endWait = later(MAY_ANSWER, tell)
    again()
  }
  return {
    made() {
      if (isDue) waits = isDue = false
    },
    failed(): boolean {
      if (waits) return isSaid
      endWait()
      isSaid ||= count > 0
      waits = true
      endWait = later(WAITS[count] ?? ONWARD, come)
      count += 1
      return isSaid
    },
    isDue: () => isDue,
    end: () => endWait(),
  }
}
