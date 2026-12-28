// What a block does by what of its place is in the open (OPEN_PART): a row that
// can be pressed takes a press while some of its words can be read there, and
// none while none can, so that the pointer then finds nothing there to press. A
// key it takes wherever it stands.
import type { OpenPart } from '.'
import { inject, reactive, watch } from 'vue'
import { OPEN_PART } from '.'

// The rows of which no word can be read, by what each is known by, as the block
// has it: read anew each time that the place tells what of it is in the open,
// and none where it tells nothing. The block hands over by `hold` what holds
// each row's words as it is drawn, or null as it goes.
export function useUnread<K>() {
  const rows = new Map<K, Element>()
  const unread = reactive(new Set<unknown>())
  const openPart = inject(OPEN_PART, null)
  if (openPart) {
    watch(openPart, (open) => {
      for (const [key, row] of rows) {
        if (!open || linesDrawn(row).some((line) => isRead(line, open))) unread.delete(key)
        else unread.add(key)
      }
    }, { flush: 'post' })
  }
  return {
    isUnread: (key: K) => unread.has(key),
    hold: (key: K, row: Element | null) => void (row ? rows.set(key, row) : rows.delete(key)),
  }
}

// Each line of the words drawn in a row, by its box in the window.
function linesDrawn(row: Element) {
  const words = document.createTreeWalker(row, NodeFilter.SHOW_TEXT, ({ parentElement }) => (parentElement!.closest('.sr-only') ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT))
  const range = document.createRange()
  const lines: DOMRect[] = []
  while (words.nextNode()) {
    range.selectNode(words.currentNode)
    lines.push(...range.getClientRects())
  }
  return lines
}

// Whether a line can be read: whether any of its letters' height is in the
// open. They stand in a line's box from the top of its capitals to just over
// the foot of them, in shares of its height.
const LETTERS = [0.22, 0.76] as const
function isRead({ top, height }: DOMRect, open: OpenPart) {
  const [from, to] = LETTERS.map((share) => top + height * share)
  return Math.min(to, open.bottom) > Math.max(from, open.top)
}
