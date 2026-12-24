// Whether the conversation follows its end, for the conversation's scroller,
// and the one place where it is decided.
//
// The conversation follows its end while the view stands at it. Whenever the
// end may have moved, as a reply arrives or the view resizes, the view is
// read where it then stands, against the end as it was before, and is taken
// to the new end only from there. So a user who has scrolled up stays where
// they are, by however little and by whatever means they scrolled, also when
// the browser has yet to say that they did.
//
// They are taken along again once they have scrolled back down to the end:
// the one there was when they set out for it, since a reply moves the end on
// while a scroll is on its way, and a key's or a wheel's stops where the end
// had been. An end that comes up to them, as content under them goes, is not
// one they went back to.
import { useResizeObserver } from '@vueuse/core'
import { onScopeDispose, type Ref } from 'vue'

// How far from the end the view may stand and be at it, in points: a browser
// gives its place in fractions of one, and its heights in whole ones.
const ROUNDING = 1

const endOf = (scroller: HTMLElement) => scroller.scrollHeight - scroller.clientHeight

// For a scroller and the `content` in it, of which `told` hears whether the
// view follows, whenever that or the end may have changed. scrolled() is for
// a scroll of the user's, and changed() for a change of the content, once it
// is on the page; a change of either's size is seen here. The App moves the
// view by toEnd(), from wherever it stands, and by moveBy(), over content that
// may have been added above it, and says placed() where it has moved it
// otherwise: it then follows if it was put at the end.
export function useFollowing(scroller: Ref<HTMLElement | null>, content: Ref<HTMLElement | null>, told: (following: boolean) => void) {
  let following = true
  // The end the view is read against: as it was when the view last followed
  // it, or last stood still.
  let end = 0
  // Where a view that does not follow stood on the last frame, and the next
  // frame it is looked at on.
  let stood = 0
  let looking = 0

  function tell() {
    told(following)
    if (!following) looking ||= requestAnimationFrame(look)
  }
  // Frame by frame, until the view stands where it stood on the frame before.
  function look() {
    looking = 0
    const element = scroller.value
    if (!element || following) return
    if (element.scrollTop === stood) end = endOf(element)
    else {
      stood = element.scrollTop
      looking = requestAnimationFrame(look)
    }
  }
  function scrolled() {
    const element = scroller.value
    if (!element) return
    const { scrollTop } = element
    const now = endOf(element)
    following = scrollTop >= Math.min(end, now) - ROUNDING && (following || scrollTop > stood)
    if (following) {
      if (now > end) element.scrollTop = element.scrollHeight
      end = now
    }
    tell()
  }
  // A view that follows is taken along at once, so that nothing finds it
  // short of its end before the next frame. One that does not is not read
  // now: it could be laid out between two of the App's renders, whose
  // clamping would move it.
  function changed() {
    if (following) scrolled()
    else tell()
  }
  function placed() {
    const element = scroller.value
    if (!element) return
    end = endOf(element)
    following = element.scrollTop >= end - ROUNDING
    tell()
  }
  function toEnd() {
    if (scroller.value) scroller.value.scrollTop = scroller.value.scrollHeight
    placed()
  }
  function moveBy(distance: number) {
    if (scroller.value) scroller.value.scrollTop += distance
    placed()
  }
  useResizeObserver([scroller, content], changed)
  onScopeDispose(() => cancelAnimationFrame(looking))
  return { scrolled, changed, placed, toEnd, moveBy }
}
