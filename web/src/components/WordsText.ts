// WordsText: Words (lib/grants.ts) drawn as plain text, with each subject
// as code, its characters made visible and non-ASCII ones marked. A
// Theophilus mark in a logged command is drawn in the App's own typeface
// and words, never as code. With `capital` set, the first letter is
// capitalised. A subject keeps the App's shared class, `subject`, which
// every command, path and host in the App's words still wears.

import { defineComponent, h, type PropType, type VNode } from 'vue'
import type { Said } from '../lib/grants'
import { W } from '../lib/words'
import VisibleText from './VisibleText'

export default defineComponent({
  name: 'WordsText',
  props: {
    words: { type: Array as PropType<Said>, required: true },
    capital: { type: Boolean, default: false },
  },
  setup(props) {
    return () => {
      const children: Array<VNode | string> = props.words.map((piece, index) => {
        if ('text' in piece) {
          return props.capital && index === 0 ? `${piece.text.charAt(0).toUpperCase()}${piece.text.slice(1)}` : piece.text
        }
        if ('mark' in piece) return theoMark(piece.mark)
        return h('code', { class: 'subject' }, [h(VisibleText, { text: piece.subject, ascii: true })])
      })
      return h('span', { 'data-testid': 'words-text' }, children)
    }
  },
})

// A Theophilus mark: its words, after a label for screen readers saying
// whose mark it is, in an outlined pill of the App's own face, as A draws
// it.
export function theoMark(words: string): VNode {
  return h(
    'span',
    { 'data-testid': 'theo-mark', class: 'mx-px inline-block rounded-full border border-input px-1 font-sans text-[0.8em] whitespace-nowrap text-muted-foreground italic' },
    [h('span', { class: 'sr-only' }, W.log.markSays), words],
  )
}
