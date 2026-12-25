// The focus, kept in a part of the page that is drawn anew. What has it may
// leave as the part is drawn, or be made inert, and the browser then gives it
// to nothing: a keyboard would begin again at the top of the page, and a
// screen reader lose its place. So before the part is drawn, whoever holds it
// says what takes the focus in place of what has it now, its heir, and once it
// is drawn that heir is given it, where it was lost. It is never taken from
// what still has it, or from what the user has moved it to.
import { onBeforeUpdate, onUpdated, type Ref } from 'vue'

export type Heir = () => HTMLElement | null | undefined

const isLost = (element: Element | null) => element === null || element === document.body || element.closest('[inert]') !== null

// Called in the setup of what draws `part`. `heirOf` is asked before each
// drawing, for what has the focus in it, and the heir it gives is found after.
// While `isHeld`, as a thing is in the user's hand and what it holds is inert,
// the heir waits. One given the focus in place of what a pointer had pressed
// draws no ring, as that drew none.
export function useKeptFocus(part: Ref<HTMLElement | null>, heirOf: (had: HTMLElement) => Heir, isHeld: () => boolean = () => false) {
  let kept: { heir: Heir; focusVisible: boolean } | null = null
  onBeforeUpdate(() => {
    const { activeElement: had } = document
    if (had instanceof HTMLElement && part.value?.contains(had) && !isLost(had)) kept = { heir: heirOf(had), focusVisible: had.matches(':focus-visible') }
  })
  onUpdated(() => {
    if (isHeld()) return
    if (kept && isLost(document.activeElement)) kept.heir()?.focus({ preventScroll: true, focusVisible: kept.focusVisible })
    kept = null
  })
}
