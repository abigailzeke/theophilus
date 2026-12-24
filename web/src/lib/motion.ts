// Whether the user asked for less motion, and the glide that is then none:
// what would glide stands at once.
export const reducedMotion = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false

// Glides an element to where it stands and as it is drawn there, from
// `from`: a translate, and whatever else it was drawn with. It takes the
// time and the curve that the element's own classes give its transitions,
// and one that has left the page glides nowhere.
export function glide(element: HTMLElement, from: Keyframe) {
  if (reducedMotion() || !element.isConnected) return
  const { transitionDuration, transitionTimingFunction } = getComputedStyle(element)
  element.animate([from, { ...from, translate: '0 0', scale: '1' }], { duration: parseFloat(transitionDuration) * 1000, easing: transitionTimingFunction })
}

// Glides each of `elements` from where it is seen to where it is once
// `moved` has come, one that was still on its way from where it had got to.
export async function glideAll(elements: readonly HTMLElement[], moved: () => Promise<void>) {
  if (reducedMotion()) return
  const before = elements.map((element) => element.getBoundingClientRect())
  await moved()
  for (const element of elements) for (const running of element.getAnimations()) running.cancel()
  const after = elements.map((element) => element.getBoundingClientRect())
  elements.forEach((element, at) => {
    const [x, y] = [before[at].left - after[at].left, before[at].top - after[at].top]
    if (x || y) glide(element, { translate: `${x}px ${y}px` })
  })
}
