import { describe, expect, it } from 'vitest'
import { createFrameReader, takesText, underEdges, underFoot, underTop } from '../../src/lib/viewport'

const open = { offsetTop: 0, width: 402, height: 874, scale: 1 }

describe('the frame the App is drawn in', () => {
  it('fills the layout viewport where there is no visual viewport', () => {
    const frame = createFrameReader()
    expect(frame(874, null, false)).toEqual({ top: 0, height: 874, covered: 0 })
    expect(frame(874, undefined, true)).toEqual({ top: 0, height: 874, covered: 0 })
  })

  it('covers nothing while no text field is focused', () => {
    const frame = createFrameReader()
    expect(frame(874, open, false)).toEqual({ top: 0, height: 874, covered: 0 })
  })

  it('counts the keyboard where the layout viewport keeps its height', () => {
    const frame = createFrameReader()
    frame(874, open, false)
    expect(frame(874, { ...open, height: 480 }, true)).toEqual({ top: 0, height: 480, covered: 394 })
  })

  it('counts the keyboard where the page has scrolled under it to its foot', () => {
    const frame = createFrameReader()
    frame(874, open, false)
    expect(frame(874, { ...open, offsetTop: 394, height: 480 }, true)).toEqual({ top: 394, height: 480, covered: 394 })
  })

  it('counts the keyboard where the layout viewport shrinks with it', () => {
    const frame = createFrameReader()
    frame(874, open, false)
    expect(frame(480, { ...open, height: 480 }, true)).toEqual({ top: 0, height: 480, covered: 394 })
  })

  it('counts nothing with a text field focused and no on-screen keyboard', () => {
    const frame = createFrameReader()
    frame(874, open, false)
    expect(frame(874, open, true).covered).toBe(0)
  })

  it('counts nothing again once the keyboard has gone', () => {
    const frame = createFrameReader()
    frame(874, open, false)
    frame(874, { ...open, offsetTop: 394, height: 480 }, true)
    expect(frame(874, open, false).covered).toBe(0)
  })

  it('takes the layout viewport as the open height when first read with a text field focused', () => {
    const frame = createFrameReader()
    expect(frame(874, { ...open, height: 480 }, true).covered).toBe(394)
  })

  it('starts again at a new width', () => {
    const frame = createFrameReader()
    frame(874, open, false)
    frame(874, { ...open, height: 480 }, true)
    expect(frame(402, { offsetTop: 0, width: 874, height: 402, scale: 1 }, true).covered).toBe(0)
  })

  it('counts nothing as covered while the page is pinch-zoomed, and still fills the visual viewport', () => {
    const frame = createFrameReader()
    frame(874, open, false)
    expect(frame(874, { offsetTop: 120, width: 201, height: 437, scale: 2 }, true)).toEqual({ top: 120, height: 437, covered: 0 })
    expect(frame(874, { ...open, height: 480 }, true).covered).toBe(394)
  })

  it('never counts less than nothing', () => {
    const frame = createFrameReader()
    frame(874, open, false)
    expect(frame(874, { ...open, height: 900 }, true).covered).toBe(0)
  })
})

describe('an element an on-screen keyboard comes up for', () => {
  const input = (type: string) => Object.assign(document.createElement('input'), { type })

  it('is a text area, or an input that takes text', () => {
    expect(takesText(document.createElement('textarea'))).toBe(true)
    expect(takesText(input('text'))).toBe(true)
    expect(takesText(input('search'))).toBe(true)
    expect(takesText(input('password'))).toBe(true)
  })

  it('is not a button, a checkbox, a file field or nothing', () => {
    expect(takesText(document.createElement('button'))).toBe(false)
    expect(takesText(input('checkbox'))).toBe(false)
    expect(takesText(input('file'))).toBe(false)
    expect(takesText(document.body)).toBe(false)
    expect(takesText(null)).toBe(false)
  })
})

describe('how much of a scroller lies under the App', () => {
  const scroller = (top: string, bottom: string) => {
    const element = document.createElement('main')
    if (top) element.style.setProperty('scroll-padding-top', top)
    if (bottom) element.style.setProperty('scroll-padding-bottom', bottom)
    return element
  }
  const read = (element: Element) => [underTop(element), underFoot(element), underEdges(element)]

  it('is its scroll padding at the top, at the foot, and the two together, and nothing of one that passes under neither', () => {
    expect([scroller('61.5px', '142px'), scroller('61.5px', ''), scroller('', '142px'), scroller('', '')].map(read)).toEqual([[61.5, 142, 203.5], [61.5, 0, 61.5], [0, 142, 142], [0, 0, 0]])
  })
})
