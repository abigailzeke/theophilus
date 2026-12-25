// Whether the user asked for less motion, and the glide that is then none:
// what would glide stands at once.
export const reducedMotion = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false

// The time and the curve that an element's own classes give its transitions.
function timingOf(element: HTMLElement): KeyframeAnimationOptions {
  const { transitionDuration, transitionTimingFunction } = getComputedStyle(element)
  return { duration: parseFloat(transitionDuration) * 1000, easing: transitionTimingFunction }
}

// Glides an element to where it stands and as it is drawn there, from
// `from`: a translate, and whatever else it was drawn with, in the time its
// own classes give or in `timing`. One that has left the page glides nowhere.
export function glide(element: HTMLElement, from: Keyframe, timing = timingOf(element)) {
  if (reducedMotion() || !element.isConnected) return
  element.animate([from, { ...from, translate: '0 0', scale: '1' }], timing)
}

const isInView = ({ top, bottom }: DOMRect) => bottom > 0 && top < window.innerHeight

// Glides each of `elements`, which are of one kind and take the time of the
// first, from where it is seen to where it is once `moved` has come, one
// that was still on its way from where it had got to. One that is out of the
// window both before and after stands at once, since nobody would see it.
export async function glideAll(elements: readonly HTMLElement[], moved: () => Promise<void>) {
  if (!elements.length || reducedMotion()) return
  const before = elements.map((element) => element.getBoundingClientRect())
  const timing = timingOf(elements[0])
  await moved()
  for (const element of elements) for (const running of element.getAnimations()) running.cancel()
  const after = elements.map((element) => element.getBoundingClientRect())
  elements.forEach((element, at) => {
    const [x, y] = [before[at].left - after[at].left, before[at].top - after[at].top]
    if ((x || y) && (isInView(before[at]) || isInView(after[at]))) glide(element, { translate: `${x}px ${y}px` }, timing)
  })
}
