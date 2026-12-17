// VisibleText: a text with every character made visible (lib/visible.ts).
// A line feed is drawn as a mark and a new line, and a hidden character as
// its code point. With `ascii` set, a non-ASCII character is marked with
// its code point. With `oneLine` set, a line feed is drawn as its mark
// only.

import { computed, defineComponent, h, type VNode } from 'vue'
import { visibleParts } from '../lib/visible'

export default defineComponent({
  name: 'VisibleText',
  props: {
    text: { type: String, required: true },
    ascii: { type: Boolean, default: false },
    oneLine: { type: Boolean, default: false },
  },
  setup(props) {
    const parts = computed(() => visibleParts(props.text, { markNonAscii: props.ascii }))
    return () => {
      const children: Array<VNode | string> = []
      for (const part of parts.value) {
        if (part.kind === 'text') {
          children.push(part.text)
        } else if (part.kind === 'newline') {
          children.push(h('span', { 'data-testid': 'mark-newline', class: 'mark mark-newline', title: 'U+000A, a line feed' }, '↵'))
          if (!props.oneLine) children.push(h('br'))
        } else if (part.kind === 'hidden') {
          children.push(h('span', { 'data-testid': 'mark-hidden', class: 'mark mark-hidden', title: `${part.code}, a character that shows nothing of its own` }, part.code))
        } else {
          children.push(
            h('span', { 'data-testid': 'mark-foreign', class: 'mark mark-foreign', title: `${part.code}, a character outside ASCII` }, [
              h('span', { class: 'foreign-char' }, part.char),
              h('span', { 'data-testid': 'foreign-code', class: 'foreign-code' }, part.code),
            ]),
          )
        }
      }
      return h('span', { class: 'visible' }, children)
    }
  },
})
