// TwoForms: the same words in two forms (Forms, in lib/relative.ts): the
// short one drawn, and kept from a screen reader, and the long one beside
// it for a screen reader alone, which a copy of the line leaves out. Where
// the two are the same, they are drawn once, as words are.

import { defineComponent, h } from 'vue'

export default defineComponent({
  name: 'TwoForms',
  props: {
    short: { type: String, required: true },
    long: { type: String, required: true },
  },
  setup(props) {
    return () =>
      props.short === props.long
        ? props.short
        : [h('span', { 'aria-hidden': 'true' }, props.short), h('span', { class: 'sr-only select-none' }, props.long)]
  },
})
