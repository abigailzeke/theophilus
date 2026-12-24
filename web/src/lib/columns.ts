// How many columns a grid has, by its own width and the size of the page's
// text: two on a phone, and past that as many of COLUMN and a gap as fit, six
// at the most; but one alone where two would each be under NARROWEST, in
// widths of that text, since a word would no longer fit in one, and no column
// is under it where there are more. One not drawn yet, of no width, has two.
import { useResizeObserver } from '@vueuse/core'
import { onMounted, readonly, ref, type Ref } from 'vue'

const COLUMN = 180
const NARROWEST = 8
export function columnsIn(width: number, gap: number, text: number): number {
  const narrowest = NARROWEST * text
  const least = width > 0 && (width - gap) / 2 < narrowest ? 1 : 2
  return Math.max(least, Math.min(6, Math.floor((width + gap) / (Math.max(COLUMN, narrowest) + gap))))
}

// The same for the element that is the grid, whose classes give the gap,
// kept as its width changes, or its height, as the text's size changes that.
export function useColumns(grid: Ref<HTMLElement | null>): Readonly<Ref<number>> {
  const columns = ref(columnsIn(0, 0, 0))
  function read() {
    if (!grid.value) return
    const gap = parseFloat(getComputedStyle(grid.value).columnGap) || 0
    const text = parseFloat(getComputedStyle(document.documentElement).fontSize) || 0
    columns.value = columnsIn(grid.value.clientWidth, gap, text)
  }
  onMounted(read)
  useResizeObserver(grid, read)
  return readonly(columns)
}
