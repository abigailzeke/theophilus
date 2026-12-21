// The viewer's zoom (lib/zoom.ts): a picture fitted to the screen, scaled
// from 1 to 4 about the point under the fingers or the tap, moved within
// what keeps it over the screen, and doubled by a double tap and fitted
// again by the next.

import { describe, expect, it } from 'vitest'
import { DOUBLED, FITTED, held, MOST, moved, pinched, toggled, transformOf, zoomedAt } from '../../src/lib/zoom'

// A picture fitted to a phone's width, 390 by 244, on a frame of 390 by
// 844.
const PICTURE = { width: 390, height: 244 }
const FRAME = { width: 390, height: 844 }

describe('the zoom', () => {
  it('holds its scale from fitted to four times, and a fitted picture centred', () => {
    expect(held({ scale: 0.5, x: 40, y: -12 }, PICTURE, FRAME)).toEqual(FITTED)
    expect(held({ scale: 9, x: 0, y: 0 }, PICTURE, FRAME).scale).toBe(MOST)
  })

  it('keeps the point of the picture under the fingers where it was', () => {
    const at = { x: 100, y: 50 }
    const view = zoomedAt(FITTED, 2, at, PICTURE, FRAME)
    // The picture's point under `at` was (100, 50) from its centre; scaled
    // by 2 it is drawn at 2 × that, plus the offset.
    expect(view).toEqual({ scale: 2, x: -100, y: 0 })
    expect(view.x + 100 * view.scale).toBe(at.x)
  })

  it('moves a zoomed picture no further than keeps it over the frame', () => {
    const view = { scale: 2, x: 0, y: 0 }
    // At twice, the picture is 780 by 488: 195 to spare on each side
    // across, and none up or down on a frame of 844.
    expect(moved(view, { x: 500, y: 300 }, PICTURE, FRAME)).toEqual({ scale: 2, x: 195, y: 0 })
    expect(moved(view, { x: -60, y: 0 }, PICTURE, FRAME)).toEqual({ scale: 2, x: -60, y: 0 })
  })

  it('doubles a fitted picture about a double tap, and fits it again at the next', () => {
    const doubled = toggled(FITTED, { x: 0, y: 0 }, PICTURE, FRAME)
    expect(doubled).toEqual({ scale: DOUBLED, x: 0, y: 0 })
    expect(toggled(doubled, { x: 80, y: 0 }, PICTURE, FRAME)).toEqual(FITTED)
  })

  it('pinches by how far apart the fingers now are against then, and moves with their middle', () => {
    const from = { apart: 100, middle: { x: 0, y: 0 } }
    expect(pinched(FITTED, from, { apart: 300, middle: { x: 0, y: 0 } }, PICTURE, FRAME)).toEqual({ scale: 3, x: 0, y: 0 })
    expect(pinched(FITTED, from, { apart: 300, middle: { x: 40, y: 0 } }, PICTURE, FRAME)).toEqual({ scale: 3, x: 40, y: 0 })
    expect(pinched({ scale: 3, x: 0, y: 0 }, from, { apart: 20, middle: { x: 0, y: 0 } }, PICTURE, FRAME)).toEqual(FITTED)
  })

  it('is drawn as a move, then a scale about the picture’s centre', () => {
    expect(transformOf({ scale: 2.5, x: -12, y: 4 })).toBe('translate(-12px, 4px) scale(2.5)')
  })
})
