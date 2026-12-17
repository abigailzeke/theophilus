// WordsText: Words (lib/grants.ts) drawn as plain text, with each subject
// as a Subject. A Theophilus mark in a logged command is drawn in the App's
// own typeface and words, never as code. With `capital` set, the first
// letter is capitalised.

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
        return h(Subject, { text: piece.subject })
      })
      return h('span', { 'data-testid': 'words-text' }, children)
    }
  },
})

// A subject: a command, path or host inside the App's words, as code on
// the sunken fill with a hairline edge, as A draws it, its characters made
// visible and non-ASCII ones marked.
export const Subject = defineComponent({
  name: 'Subject',
  props: {
    text: { type: String, required: true },
  },
  setup(props) {
    return () =>
      h('code', { 'data-testid': 'subject', class: 'rounded-xs border border-border-subtle bg-sunken px-1 font-mono text-[0.9em] wrap-anywhere' }, [
        h(VisibleText, { text: props.text, ascii: true }),
      ])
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
