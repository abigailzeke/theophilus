// Whether something in a place gives way for the words that run on in a room
// there (ui/room), as the second line of a title does for the words that lead
// under it. Words that the theme's `line-clamp-room` ends have as many lines
// as the room holds, so it gives way where they are cut with it there and
// have more lines without it, and stays where that would gain them none.
//
// How many lines words take is the browser's to say, and no style can ask it
// for one part of a place by another. So it is read, once with that thing
// there and once without, as the place is made another size, larger text
// among what does so, and as what it is given changes; and both before the
// place is seen.
import { useResizeObserver } from '@vueuse/core'
import { nextTick, onMounted, readonly, ref, type Ref, watch } from 'vue'

const WORDS = '[class*=line-clamp-room]'

// `given` is what the place is drawn from, all of it, since any of it may be
// among those words or take room from them.
export function useGivesWay(place: Ref<HTMLElement | null>, given: () => unknown): Readonly<Ref<boolean>> {
  const givesWay = ref(false)
  const words = () => [...(place.value?.querySelectorAll(WORDS) ?? [])]
  const drawn = () => words().reduce((sum, { clientHeight }) => sum + clientHeight, 0)
  async function weigh() {
    givesWay.value = false
    await nextTick()
    const beside = drawn()
    // A line's box may be a point higher than the lines are apart.
    if (!words().some(({ scrollHeight, clientHeight }) => scrollHeight > clientHeight + 1)) return
    givesWay.value = true
    await nextTick()
    givesWay.value = drawn() > beside
  }
  onMounted(weigh)
  watch(given, weigh, { flush: 'post' })
  useResizeObserver(place, weigh)
  return readonly(givesWay)
}
