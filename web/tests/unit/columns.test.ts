// How many columns a grid has (lib/columns.ts), by its width and the gap its
// own classes give, and again as its width changes.

import { defineComponent, h, ref } from 'vue'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { columnsIn, useColumns } from '../../src/lib/columns'
import { mount } from './kit-mount'

describe('how many columns a width holds', () => {
  it('is two on a phone, as many as fit past that, and six at the most', () => {
    expect([0, 288, 358, 563, 564, 756, 948, 1140, 1232, 3000].map((width) => columnsIn(width, 12))).toEqual([2, 2, 2, 2, 3, 4, 5, 6, 6, 6])
  })
})

describe('the columns of a grid on the page', () => {
  const observer = globalThis.ResizeObserver
  afterEach(() => {
    globalThis.ResizeObserver = observer
    vi.restoreAllMocks()
  })

  it('are read from its own width and gap as it is drawn, and as its width changes', async () => {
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
    vi.spyOn(window, 'getComputedStyle').mockReturnValue({ columnGap: '30px' } as CSSStyleDeclaration)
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
    unmount()
    expect(seen).toEqual([3, 2])
  })
})
