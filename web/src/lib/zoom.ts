// The viewer's zoom (PictureViewer): how a picture fitted to the screen is
// scaled and moved, as functions of the view alone, so that a pinch, a
// double tap and a drag each give the next view.
//
// A View is a scale, from 1, the picture fitted to the screen, to MOST,
// and the offset of the picture's centre from the frame's centre, in
// points. A point is given from the frame's centre too. Every view given
// back is held(): its scale within its bounds, and its offset within what
// keeps the picture over the whole frame where it is larger than the
// frame, and centred where it is not.

export interface View {
  scale: number
  x: number
  y: number
}

export interface Size {
  width: number
  height: number
}

export interface Point {
  x: number
  y: number
}

export const MOST = 4
// The scale a double tap takes a fitted picture to.
export const DOUBLED = 2.5
export const FITTED: View = Object.freeze({ scale: 1, x: 0, y: 0 })

// A value within ±most, never -0, which a held offset of none would be.
const within = (value: number, most: number) => Math.min(most, Math.max(-most, value)) + 0

export function held(view: View, picture: Size, frame: Size): View {
  const scale = Math.min(MOST, Math.max(1, view.scale))
  const room = (side: number, of: number) => Math.max(0, (side * scale - of) / 2)
  return { scale, x: within(view.x, room(picture.width, frame.width)), y: within(view.y, room(picture.height, frame.height)) }
}

// The view scaled by `factor` about `at`: the point of the picture under
// `at` stays under it.
export function zoomedAt(view: View, factor: number, at: Point, picture: Size, frame: Size): View {
  const scale = Math.min(MOST, Math.max(1, view.scale * factor))
  const ratio = scale / view.scale
  return held({ scale, x: at.x - (at.x - view.x) * ratio, y: at.y - (at.y - view.y) * ratio }, picture, frame)
}

// The view moved by `by`.
export function moved(view: View, by: Point, picture: Size, frame: Size): View {
  return held({ scale: view.scale, x: view.x + by.x, y: view.y + by.y }, picture, frame)
}

// A double tap at `at`: a fitted picture is doubled about it, and any
// other fitted again.
export function toggled(view: View, at: Point, picture: Size, frame: Size): View {
  return view.scale > 1 ? FITTED : zoomedAt(view, DOUBLED, at, picture, frame)
}

// A pinch from its start to now: the view at its start, scaled by how far
// apart the two points now are against then, about where they began, and
// moved as their middle has moved.
export function pinched(start: View, from: { apart: number; middle: Point }, now: { apart: number; middle: Point }, picture: Size, frame: Size): View {
  const scaled = zoomedAt(start, from.apart > 0 ? now.apart / from.apart : 1, from.middle, picture, frame)
  return moved(scaled, { x: now.middle.x - from.middle.x, y: now.middle.y - from.middle.y }, picture, frame)
}

// The transform that draws a view.
export function transformOf(view: View): string {
  return `translate(${view.x}px, ${view.y}px) scale(${view.scale})`
}
