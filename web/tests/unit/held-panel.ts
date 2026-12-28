// A panel as the dashboard holds one, for the tests of what draws it: shaped
// from the server's JSON as the App shapes it, and read at NOW, and asked for
// last as it was read, unless told otherwise.

import { panelsOf, type HeldPanel } from '../../src/lib/dashboard'
import { NOW, type Given } from './made-up-panels'

export function heldPanel({ at = NOW, asked = at ?? NOW, unanswered = false, refreshing = false, ...given }: Given & { at?: Date | null; asked?: Date; unanswered?: boolean; refreshing?: boolean }): HeldPanel {
  const [panel] = panelsOf({ panels: [{ id: 'one', title: 'One', tool: null, state: null, shown: true, failure: null, blocks: [], ...given }] })!
  return { ...panel, at, asked, unanswered, refreshing, saving: false }
}

// The words an element draws, a run at a time, in the document's order: not
// a monogram's letters, which are cut from a name, nor what is there for a
// screen reader alone.
export function drawnRuns(element: Node): string[] {
  const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT)
  const found: string[] = []
  while (walker.nextNode()) {
    const run = walker.currentNode
    const words = run.nodeValue?.trim()
    if (words && !run.parentElement?.closest('[data-slot=monogram], .sr-only')) found.push(words)
  }
  return found
}
