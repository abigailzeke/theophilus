// The height of a page that loses some of what it holds while it is scrolled
// to its end. No view scrolls past the end of what is in it, so a page that is
// then made shorter is moved under the user's hand by as much. So before that
// is drawn the page takes the height it has for its least, and what it loses
// is empty at its foot. Once none of that is in sight the page lets go of it,
// which moves nothing. And it does as it is given another width, as by a phone
// that is turned, since what it holds is of another height there.
//
// Whether it is in sight is the browser's to say (IntersectionObserver), of
// the element that `empty` is, which the page draws there: what scrolls is
// never asked.
import { useIntersectionObserver, useResizeObserver } from '@vueuse/core'
import type { Ref } from 'vue'

export function useKeptHeight(page: Ref<HTMLElement | null>, empty: Ref<HTMLElement | null>) {
  const { pause, resume } = useIntersectionObserver(empty, (seen) => {
    // A part that only touches what is seen shows nothing of itself.
    if (seen.at(-1)!.intersectionRect.height < 1) letGo()
  }, { immediate: false })
  // How wide the page was as its height was kept.
  let width = 0
  // Keeps the height the page has now. It is never less than its view's.
  function keep() {
    if (!page.value) return
    width = page.value.clientWidth
    page.value.style.minHeight = `max(100%, ${page.value.getBoundingClientRect().height}px)`
    resume()
  }
  function letGo() {
    page.value?.style.removeProperty('min-height')
    pause()
  }
  useResizeObserver(page, () => {
    if (page.value?.clientWidth !== width) letGo()
  })
  return { keep, letGo }
}
