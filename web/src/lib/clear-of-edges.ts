// A control the keyboard's Tab brings into a view, kept clear of the App's
// top. Each view's scroller passes under the top, and its scroll padding
// asks the browser to place what takes the focus below the top (App.vue).
// WebKit, before its fix 311512@main, leaves a control that Tab moves the
// focus to where it is when it lies within that padding, under the top. So
// a move of the focus by Tab, with or without Shift, and by nothing else,
// is followed, once the browser has placed the control, by the scroll the
// padding asks for. Where the browser has done it already, as Chrome does,
// nothing moves.
import { useEventListener } from '@vueuse/core'
import type { Ref } from 'vue'

// How far to scroll a view so that a control whose box begins at
// `control` stands at `edge`, the top's lower edge: up by as much where it
// begins above it, by more than half a point, and otherwise not at all.
export const clearOfTop = (control: number, edge: number) => (control < edge - 0.5 ? control - edge : 0)

// The view's scroller that holds `control`, the frame's own part that it
// lies in, when that part passes under the top; otherwise null. A control
// in a dialog over the App, or in the top itself, is in none.
function viewUnderTop(control: Element, shell: HTMLElement, header: HTMLElement, edge: number): HTMLElement | null {
  if (control.closest('dialog')) return null
  let part: Element | null = control
  while (part && part.parentElement !== shell) part = part.parentElement
  if (!(part instanceof HTMLElement) || part === header) return null
  return part.getBoundingClientRect().top < edge ? part : null
}

// For the frame, `shell`, and its top, `header`: a keydown of Tab arms the
// one focusin that follows, which a keyup clears if none came. The control
// is read on the next frame, after the browser's own scroll into view, and
// only while it still holds the focus.
export function useTabClearOfTop(shell: Ref<HTMLElement | null>, header: Ref<HTMLElement | null>) {
  let armed = false
  let reading = 0
  useEventListener(document, 'keydown', (event: KeyboardEvent) => {
    if (event.key === 'Tab') armed = true
  }, { capture: true })
  useEventListener(document, 'keyup', () => {
    armed = false
  }, { capture: true })
  useEventListener(document, 'focusin', (event: FocusEvent) => {
    if (!armed) return
    armed = false
    const control = event.target
    if (!(control instanceof Element)) return
    cancelAnimationFrame(reading)
    reading = requestAnimationFrame(() => {
      reading = 0
      if (!shell.value || !header.value || document.activeElement !== control) return
      const edge = header.value.getBoundingClientRect().bottom
      const view = viewUnderTop(control, shell.value, header.value, edge)
      const by = view ? clearOfTop(control.getBoundingClientRect().top, edge) : 0
      if (view && by) view.scrollTop += by
    })
  }, { capture: true })
}
