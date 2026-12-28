// The App's frame, from the visual viewport.
//
// The frame is the App's top and height, so that it fills the visual
// viewport, and `covered`: the height an on-screen keyboard takes at the
// foot. The foot's safe-area padding is reduced by `covered`, since a
// keyboard over the home indicator leaves no inset to keep clear of.
//
// An on-screen keyboard shrinks the visual viewport. What it does to the
// layout viewport differs by browser: the layout viewport keeps its height,
// scrolls under the keyboard, or shrinks with it. So `covered` is not
// measured against the layout viewport. It is the visual viewport's height
// with no text field focused, less its height while one is focused: an
// on-screen keyboard is up only while a text field has the focus.
//
// A pinch zoom shrinks the visual viewport too, so nothing is counted as
// covered while the page is zoomed.

export interface Frame {
  top: number
  height: number
  covered: number
}

export interface Viewport {
  offsetTop: number
  width: number
  height: number
  scale: number
}

export type FrameReader = (layoutHeight: number, visual: Viewport | null | undefined, editing: boolean) => Frame

// The returned reader remembers the visual viewport's height from the
// last read with no text field focused, at the current width. A new
// width, as after a rotation, resets it from that read.
export function createFrameReader(): FrameReader {
  let width = 0
  let open = 0
  return (layoutHeight, visual, editing) => {
    if (!visual) return { top: 0, height: layoutHeight, covered: 0 }
    const { offsetTop: top, height } = visual
    if (visual.scale > 1) return { top, height, covered: 0 }
    if (visual.width !== width) {
      width = visual.width
      open = Math.max(layoutHeight, height)
    } else if (!editing) {
      open = height
    }
    return { top, height, covered: Math.max(0, open - height) }
  }
}

const NO_KEYBOARD = new Set(['button', 'checkbox', 'color', 'file', 'hidden', 'image', 'radio', 'range', 'reset', 'submit'])

// Whether the element is one an on-screen keyboard comes up for.
export function takesText(element: Element | null): boolean {
  if (element instanceof HTMLTextAreaElement) return true
  if (element instanceof HTMLInputElement) return !NO_KEYBOARD.has(element.type)
  return element instanceof HTMLElement && element.isContentEditable === true
}

// How much of a scroller's height lies under the App's top, and under its
// foot: its scroll padding at either end, which the frame sets to the height of
// each that the scroller passes under (App.vue), and 0 for any other. What it
// shows is its height less the two together.
export const underTop = (scroller: Element) => parseFloat(getComputedStyle(scroller).scrollPaddingTop) || 0
export const underFoot = (scroller: Element) => parseFloat(getComputedStyle(scroller).scrollPaddingBottom) || 0
export const underEdges = (scroller: Element) => underTop(scroller) + underFoot(scroller)
