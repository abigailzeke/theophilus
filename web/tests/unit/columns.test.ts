// How many columns a grid has (lib/columns.ts), by its width, the gap its own
// classes give and the size of the page's text, and again as it changes.

import { defineComponent, h, ref } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { columnsIn, useColumns } from '../../src/lib/columns'
import { mount } from './kit-mount'

describe('how many columns a width holds', () => {
  it('is two on a phone, as many as fit past that, and six at the most', () => {
    expect([0, 288, 358, 563, 564, 756, 948, 1140, 1232, 3000].map((width) => columnsIn(width, 12, 16))).toEqual([2, 2, 2, 2, 3, 4, 5, 6, 6, 6])
  })

  it('is one where two would each be under eight widths of the text, and none of several is ever under that', () => {
    // Two of 128 and a gap of 12 take 268 whole. Twice as large, the text
    // makes two of 256 and a gap of 24 of 536.
    expect([267, 268].map((width) => columnsIn(width, 12, 16))).toEqual([1, 2])
    expect([300, 358, 535, 536, 815, 816, 1232].map((width) => columnsIn(width, 24, 32))).toEqual([1, 1, 1, 2, 2, 3, 4])
  })
})

describe('the columns of a grid on the page', () => {
  const observer = globalThis.ResizeObserver
  afterEach(() => {
    globalThis.ResizeObserver = observer
    vi.restoreAllMocks()
  })

  it('are read from its own width and gap and the page’s text as it is drawn, and as it changes', async () => {
    const heard: Array<() => void> = []
    globalThis.ResizeObserver = class {
      constructor(changed: () => void) {
        heard.push(changed)
      }
      observe() {}
      unobserve() {}
      disconnect() {}
    } as unknown as typeof ResizeObserver
    let width = 600
    vi.spyOn(HTMLElement.prototype, 'clientWidth', 'get').mockImplementation(() => width)
    let text = 16
    vi.spyOn(window, 'getComputedStyle').mockImplementation((element) => ({ columnGap: '30px', fontSize: element === document.documentElement ? `${text}px` : '' }) as CSSStyleDeclaration)
    let columns = ref(0) as Readonly<{ value: number }>
    const { unmount } = await mount(() => h(defineComponent(() => {
      const grid = ref<HTMLElement | null>(null)
      columns = useColumns(grid)
      return () => h('ul', { ref: grid })
    })))
    // Three of 180 with a gap of 30 take 600 whole, and one point less, two.
    const seen = [columns.value]
    width = 599
    heard.forEach((changed) => changed())
    seen.push(columns.value)
    // Two of 288 and that gap no longer fit once the text is 36.
    text = 36
    heard.forEach((changed) => changed())
    seen.push(columns.value)
    unmount()
    expect(seen).toEqual([3, 2, 1])
  })
})
