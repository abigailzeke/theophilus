// What has only just come takes no press in its first moments: a dialog or a
// view that is shown, or a control that has changed into another. The second
// tap of a double tap, or one that was meant for what stood there a moment
// before, so presses nothing in it.
//
// `begin` is called as it comes, and again each time that it comes or changes
// anew: the moments are counted from there. Until it is called every press is
// taken, as by a control that has not changed yet. `beginRound` is called in its
// place where one part of it stays where it was, and nothing there has come
// under the finger: every press in that part is taken. `guard` is bound to it by
// v-bind, and keeps a press from it and from all that it holds: neither the
// press's beginning nor its click comes to what it fell on, and neither does
// anything by itself, so that it moves no focus, selects no word and follows
// no link. Only a listener in the capture phase, round it or on it, still hears
// both, and one bound on it after `guard` finds a refused click prevented.
//
// What counts is when the press began, however late it ends. No key is held
// back, unless `keys` asks for it, as by a control that changes into another
// under the keyboard's focus: a press by a key, Enter's or the space bar's, is
// then held back as one by a pointer is, and a key that is held down presses
// once, whatever the control changes into meanwhile. Every other key does what
// it did.

// How long the first moments last, in milliseconds: longer than the two taps
// of a double tap are apart, and of their own, whatever time an entrance takes,
// with reduced motion too.
const LAST_MS = 400

// Keeps an event of a press from what it fell on, and from what it does by
// itself: a mousedown moves the focus and begins a selection, a click may
// follow a link, and a key makes a click of its own.
function refuse(event: MouseEvent | KeyboardEvent) {
  event.stopPropagation()
  event.preventDefault()
}

// The keys that press a control.
const PRESS_KEYS = new Set(['Enter', ' '])

export function useFirstMoments({ keys = false }: { keys?: boolean } = {}) {
  // When they last began, by the clock that stamps events.
  let begun = -Infinity
  // When the press now on its way began, by the event's own stamp, since a
  // busy page may come to it later. One that began elsewhere, before this was
  // there, is known by its click alone, and is as old as that.
  let pressedAt: number | null = null
  // The part that has stayed where it was, or null for none.
  let stayed: Element | null = null
  const isEarly = (event: MouseEvent | KeyboardEvent) => (pressedAt ?? event.timeStamp) - begun < LAST_MS && !stayed?.contains(event.target as Node)

  function beginRound(part: Element | null) {
    stayed = part
    begun = performance.now()
  }
  return {
    begin: () => beginRound(null),
    beginRound,
    guard: {
      onPointerdownCapture(event: PointerEvent) {
        pressedAt = event.timeStamp
        if (isEarly(event)) event.stopPropagation()
      },
      onMousedownCapture(event: MouseEvent) {
        if (isEarly(event)) refuse(event)
      },
      onKeydownCapture(event: KeyboardEvent) {
        if (!keys || !PRESS_KEYS.has(event.key)) return
        if (event.repeat) return refuse(event)
        // One that is refused makes no click, so that no press is on its way.
        pressedAt = null
        if (isEarly(event)) return refuse(event)
        pressedAt = event.timeStamp
      },
      // A click by a key or by a script is told by its `detail`, which counts
      // presses, and is 0 for both.
      onClickCapture(event: MouseEvent) {
        if ((keys || event.detail > 0) && isEarly(event)) refuse(event)
        pressedAt = null
      },
    },
  }
}
