// A control held by aria-disabled keeps its focus and takes no press: its
// click, and the keys that activate it or open what it opens, Enter, Space
// and the arrow down, go no further. Bound in the capture phase on the
// control itself, it runs before the control's own listeners, a menu
// trigger's among them, and before the bubble phase. An ancestor listening
// in the capture phase still hears the click, since that phase reaches it
// first: known, and accepted, as no part of the App listens so.

const KEYS = new Set(['Enter', ' ', 'ArrowDown'])

export function refuseWhenHeld(event: Event) {
  if ((event.currentTarget as Element).getAttribute('aria-disabled') !== 'true') return
  if (event instanceof KeyboardEvent && !KEYS.has(event.key)) return
  event.preventDefault()
  event.stopImmediatePropagation()
}
