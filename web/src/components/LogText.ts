// LogText: one string of a log entry, drawn as text by VisibleText with
// every hidden and non-ASCII character marked. It is cut at TEXT_MOST
// characters, and the cut is stated, in the App's own face. With `marks`
// set, for a field's value, Theophilus marks are drawn in the App's own
// typeface and words, never as the value's text.

import { computed, defineComponent, h, type VNode } from 'vue'
import type { Said } from '../lib/grants'
import { cutSaid, markedSaid } from '../lib/words'
import VisibleText from './VisibleText'
import { theoMark } from './WordsText'

export default defineComponent({
  name: 'LogText',
  props: {
    text: { type: String, required: true },
    marks: { type: Boolean, default: false },
    oneLine: { type: Boolean, default: false },
  },
  setup(props) {
    const pieces = computed<Said>(() => (props.marks ? markedSaid(props.text) : cutSaid(props.text)))
    return () => {
      const children: VNode[] = pieces.value.map((piece) => {
        if ('mark' in piece) return theoMark(piece.mark)
        if ('text' in piece) return h('span', { 'data-testid': 'log-said', class: 'font-sans text-muted-foreground italic' }, piece.text)
        return h(VisibleText, { text: piece.subject, ascii: true, oneLine: props.oneLine })
      })
      return h('span', { 'data-testid': 'log-text' }, children)
    }
  },
})
