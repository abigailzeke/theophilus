// A control the keyboard's Tab brings into a view, kept clear of the App's top
// and of its foot. Each view's scroller passes under the top, and the
// conversation's under the foot too, and its scroll padding asks the browser to
// place what takes the focus between the two (App.vue). WebKit, before its fix
// 311512@main, leaves a control that Tab moves the focus to where it is when it
// lies within that padding. So a move of the focus by Tab, with or without
// Shift, and by nothing else, is followed, once the browser has placed the
// control, by the scroll the padding asks for. Where the browser has done it
// already, as Chrome does, nothing moves.
import { useEventListener } from '@vueuse/core'
import type { Ref } from 'vue'

// Where what is seen of a view begins and ends: the top's lower edge and the
// foot's upper one, or, of an edge the view does not pass under, none.
export interface Edges {
  top: number
  foot: number
}

// How far to scroll a view so that a control whose box begins at `top` and ends
// at `bottom` stands between the edges: up by as much as it begins above the
// first, by more than half a point; else down by as much as it ends below the
// second, by more than that, but never so far that it begins above the first;
// and otherwise not at all.
export function clearOfEdges({ top, bottom }: { top: number; bottom: number }, edges: Edges): number {
  if (top < edges.top - 0.5) return top - edges.top
  return bottom > edges.foot + 0.5 ? Math.max(0, Math.min(bottom - edges.foot, top - edges.top)) : 0
}

// The view's scroller that holds `control`, the frame's own part that it lies
// in; or null for a control in a dialog over the App, in the top or in the foot,
// which are no views.
function viewOf(control: Element, shell: HTMLElement, header: HTMLElement, footer: HTMLElement): HTMLElement | null {
  if (control.closest('dialog')) return null
  let part: Element | null = control
  while (part && part.parentElement !== shell) part = part.parentElement
  return part instanceof HTMLElement && part !== header && part !== footer ? part : null
}

// Those of the edges that a view passes under.
function edgesOf(view: HTMLElement, header: HTMLElement, footer: HTMLElement): Edges {
  const { top, bottom } = view.getBoundingClientRect()
  const [under, over] = [header.getBoundingClientRect().bottom, footer.getBoundingClientRect().top]
  return { top: top < under ? under : -Infinity, foot: bottom > over ? over : Infinity }
}

// For the frame, `shell`, its top, `header`, and its foot, `footer`: a keydown
// of Tab arms the one focusin that follows, which a keyup clears if none came.
// The control is read on the next frame, after the browser's own scroll into
// view, and only while it still holds the focus.
export function useTabClearOfEdges(shell: Ref<HTMLElement | null>, header: Ref<HTMLElement | null>, footer: Ref<HTMLElement | null>) {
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
      if (!shell.value || !header.value || !footer.value || document.activeElement !== control) return
      const view = viewOf(control, shell.value, header.value, footer.value)
      const by = view ? clearOfEdges(control.getBoundingClientRect(), edgesOf(view, header.value, footer.value)) : 0
      if (view && by) view.scrollTop += by
    })
  }, { capture: true })
}
