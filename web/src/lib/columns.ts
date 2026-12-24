// How many columns a grid has, by its own width: two on a phone however
// narrow, and past that as many of COLUMN and a gap as fit, six at the most.
import { useResizeObserver } from '@vueuse/core'
import { onMounted, readonly, ref, type Ref } from 'vue'

const COLUMN = 180
export const columnsIn = (width: number, gap: number): number => Math.max(2, Math.min(6, Math.floor((width + gap) / (COLUMN + gap))))

// The same for the element that is the grid, whose classes give the gap,
// kept as its width changes.
export function useColumns(grid: Ref<HTMLElement | null>): Readonly<Ref<number>> {
  const columns = ref(columnsIn(0, 0))
  function read() {
    if (grid.value) columns.value = columnsIn(grid.value.clientWidth, parseFloat(getComputedStyle(grid.value).columnGap) || 0)
  }
  onMounted(read)
  useResizeObserver(grid, read)
  return readonly(columns)
}
