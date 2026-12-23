// TwoForms: the same words in two forms (Forms, in lib/relative.ts): the
// short one drawn, and kept from a screen reader, and the long one beside
// it for a screen reader alone, which a copy of the line leaves out. Where
// the two are the same, they are drawn once, as words are. With `whole`, the
// caller's classes for the two, the long one is drawn in the short one's
// place where those classes say, and is heard as before.

import { defineComponent, h, type PropType } from 'vue'

export default defineComponent({
  name: 'TwoForms',
  props: {
    short: { type: String, required: true },
    long: { type: String, required: true },
    whole: { type: Object as PropType<{ short: string; long: string }>, default: undefined },
  },
  setup(props) {
    return () =>
      props.short === props.long
        ? props.short
        : [h('span', { 'aria-hidden': 'true', class: props.whole?.short }, props.short), h('span', { class: ['sr-only select-none', props.whole?.long] }, props.long)]
  },
})
