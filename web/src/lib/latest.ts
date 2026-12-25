// The way back to the latest message, for the conversation's scroller:
// when it is offered, and the travel that carries the conversation to its
// end once it is taken.
//
// It is offered once something has arrived below since the user left the
// end, however near it they are, and otherwise while more than one whole
// screen of the conversation lies below what is shown, a screen being what
// the scroller shows below the App's top; and never while the conversation
// follows its end or travels there. The travel is a smooth scroll that reads
// the end afresh on every frame, so that a reply arriving, or anything else
// that changes the conversation's height, never leaves it short of the end;
// a scroll of the user's own takes over at once; and under reduced motion it
// arrives on its first frame.
import { onScopeDispose, readonly, ref, type Ref } from 'vue'
import { underTop } from './viewport'

// What the way back reads of a scroller.
export interface Scrolled {
  scrollTop: number
  scrollHeight: number
  clientHeight: number
}

// Whether more than one whole screen of the conversation lies below what
// is shown, when `under` of the scroller's height lies under the App's top.
export const farFromEnd = (view: Scrolled, under = 0) => view.scrollHeight - view.scrollTop - view.clientHeight > view.clientHeight - under

// How long a travel takes, in milliseconds, for a distance measured in
// screens: 300 for one, growing with the distance's square root, and 800
// from about seven on, however long the conversation, so that a long one
// is crossed quickly and still seen to move.
const FIRST = 300
const LONGEST = 800
export const travelTime = (screens: number) => Math.min(LONGEST, FIRST * Math.sqrt(Math.max(1, screens)))

// Slow away from where the user was, fastest in the middle and slow into
// the end: ease-in-out, cubic.
export const eased = (share: number) => (share < 0.5 ? 4 * share ** 3 : 1 - (2 - 2 * share) ** 3 / 2)

// Carries `element` to its end, on each frame a share of the way from where
// it began to where the end is on that frame, and calls `ended` once it is
// there, or once a scroll of the user's own, seen as a place the travel did
// not set, has taken over. Under `reduced` motion it arrives on its first
// frame. Returns what stops it where it stands, without `ended`.
export function travelToEnd(element: HTMLElement, ended: () => void, reduced = false): () => void {
  const end = () => element.scrollHeight - element.clientHeight
  const from = element.scrollTop
  const begun = performance.now()
  const duration = reduced ? 0 : travelTime((end() - from) / (element.clientHeight - underTop(element)))
  let placed = from
  let id = 0
  const step = () => {
    if (Math.abs(element.scrollTop - placed) > 1) return ended()
    const share = duration ? Math.min(1, (performance.now() - begun) / duration) : 1
    element.scrollTop = share < 1 ? from + (end() - from) * eased(share) : end()
    placed = element.scrollTop
    if (share < 1) id = requestAnimationFrame(step)
    else ended()
  }
  id = requestAnimationFrame(step)
  return () => cancelAnimationFrame(id)
}

const reducedMotion = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false

// The way back for a scroller. `shown` while it is offered;
// see(following, arrived) after anything that may have moved the view or the
// end, with whether the conversation follows its end, and whether anything
// has arrived below since it left it; travel(ended) takes it, and calls
// `ended` once the travel is over, at the end or where the user took over;
// travelling() while it is on its way. What see() is told is read on the
// next frame, as the browser lays the conversation out, so that it never
// lays out a conversation caught between two of the App's renders, whose
// clamping would move the view. A travel, and a reading to come, are
// stopped with the scope that made them.
export function useLatest(scroller: Ref<HTMLElement | null>) {
  const shown = ref(false)
  let stop: (() => void) | null = null
  let follows = true
  let below = false
  let reading = 0
  function see(following: boolean, arrived: boolean) {
    follows = following
    below = arrived
    reading ||= requestAnimationFrame(() => {
      reading = 0
      const element = scroller.value
      shown.value = !stop && !follows && element !== null && (below || farFromEnd(element, underTop(element)))
    })
  }
  function travel(ended: () => void) {
    const element = scroller.value
    if (!element || stop) return
    shown.value = false
    stop = travelToEnd(
      element,
      () => {
        stop = null
        ended()
      },
      reducedMotion(),
    )
  }
  onScopeDispose(() => {
    stop?.()
    cancelAnimationFrame(reading)
  })
  return { shown: readonly(shown), see, travel, travelling: () => stop !== null }
}
