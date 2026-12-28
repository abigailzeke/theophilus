// The clock of a drive whose days are to be the same at every hour it is
// run at: a Wednesday noon in London, running on from there. Left to the
// real clock, what is minutes old falls on yesterday for the first minutes
// after midnight in London, and what is days old on one day more. A drive may put
// it to another moment, before a page is opened or while one is, as to the next
// midnight: the App hears of that at the next turn of its own clock, which reads
// the time every 30 seconds (lib/clock.ts).

export const NOON = Date.parse('2026-12-09T12:00:00Z')

// A Date that is `shift` milliseconds from the real one, and as far from it as its
// own `shift` says from then on. It runs in the page as well as here, so it holds
// all it uses.
function shiftedDate(Real, shift) {
  return class Shifted extends Real {
    static shift = shift

    constructor(...given) {
      if (given.length === 0) super(Real.now() + Shifted.shift)
      else super(...given)
    }

    static now() {
      return Real.now() + Shifted.shift
    }
  }
}

// Sets Node's clock, which the drive and the stub read, to NOON, and returns
// the function that sets a page's to the same before its first script. That has
// one of its own, to(), which puts Node's clock to another moment, and with it that
// of each of the pages given, as it stands and as it is loaded anew.
export function fromNoon() {
  const Real = Date
  const Shifted = shiftedDate(Real, NOON - Real.now())
  globalThis.Date = Shifted
  // The script that each page is given before its own, by which it is taken away.
  const scripts = new Map()
  const setClock = async (page) => {
    if (scripts.has(page)) await page.removeScriptToEvaluateOnNewDocument(scripts.get(page))
    const kept = await page.evaluateOnNewDocument(`globalThis.Date = (${shiftedDate})(Date, ${Shifted.shift})`)
    scripts.set(page, kept?.identifier)
  }
  setClock.to = async (moment, ...pages) => {
    Shifted.shift = moment - Real.now()
    for (const page of pages) {
      await setClock(page)
      await page.evaluate((shift) => void (Date.shift = shift), Shifted.shift)
    }
  }
  return setClock
}
