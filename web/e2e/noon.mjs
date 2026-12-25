// The clock of a drive whose days are to be the same at every hour it is
// run at: a Wednesday noon in London, running on from there. Left to the
// real clock, what is minutes old falls on yesterday for the first minutes
// after midnight in London, and what is days old on one day more.

export const NOON = Date.parse('2026-12-09T12:00:00Z')

// A Date that is `shift` milliseconds from the real one. It runs in the page
// as well as here, so it holds all it uses.
function shiftedDate(Real, shift) {
  return class extends Real {
    constructor(...given) {
      if (given.length === 0) super(Real.now() + shift)
      else super(...given)
    }

    static now() {
      return Real.now() + shift
    }
  }
}

// Sets Node's clock, which the drive and the stub read, to NOON, and returns
// the function that sets a page's to the same before its first script.
export function fromNoon() {
  const shift = NOON - Date.now()
  globalThis.Date = shiftedDate(Date, shift)
  return (page) => page.evaluateOnNewDocument(`globalThis.Date = (${shiftedDate})(Date, ${shift})`)
}
