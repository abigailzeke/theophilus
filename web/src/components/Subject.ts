// Subject: a command, path or host inside the App's words, as code on the
// sunken fill with a hairline edge, as A draws it, its characters made
// visible and non-ASCII ones marked.

import { defineComponent, h } from 'vue'
import VisibleText from './VisibleText'

export default defineComponent({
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
