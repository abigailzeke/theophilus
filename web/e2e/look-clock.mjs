// The clocks a capture holds still, so that two captures of one build tell
// the same times: Node's, which the stub reads, and each page's.

// A Date whose every date made with no time given is `held`, called with
// new or without, as the real one can be; and whose now() stands at
// `held`, or, with `runs`, runs on from it. It runs in the page as well as
// here, so it holds all it uses.
export function heldDate(Real, held, runs) {
  const opened = Real.now()
  function Held(...given) {
    if (!new.target) return new Real(held).toString()
    return Reflect.construct(Real, given.length ? given : [held], new.target)
  }
  Object.setPrototypeOf(Held, Real)
  Held.prototype = Real.prototype
  Held.now = runs ? () => held + (Real.now() - opened) : () => held
  return Held
}

// Holds Node's clock still at `held`, so the times the stub gives, and the
// seconds a request has left, are the same in every capture. Returns the
// function that puts the real clock back.
export function holdClock(held) {
  const Real = globalThis.Date
  globalThis.Date = heldDate(Real, held, false)
  return () => {
    globalThis.Date = Real
  }
}

// Holds the page's clock from before its first script: every date it
// makes is `held`, and performance.now() stands still, so a request's time
// left does not run down. Date.now() runs on from `held`, since Vue orders
// a bubbling event after the handlers it reaches by it.
export function holdPageClock(page, held) {
  return page.evaluateOnNewDocument(`globalThis.Date = (${heldDate})(Date, ${held}, true); performance.now = () => 1000`)
}
