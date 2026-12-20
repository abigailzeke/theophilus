// SavedLine: the line that says a change in Settings was saved, as A draws
// it: its words in the green, medium, after a check. It is a status, which
// a screen reader hears as its words come; given none, it is empty and not
// drawn, and so can stand ready before anything is said in it.

import { CheckIcon } from '@lucide/vue'
import { defineComponent, h, type PropType } from 'vue'

export default defineComponent({
  name: 'SavedLine',
  props: {
    says: { type: String as PropType<string | null>, default: null },
  },
  setup(props) {
    return () =>
      h('p', { class: 'flex items-center gap-1 text-sm font-medium text-primary-text empty:hidden', role: 'status' }, props.says
        ? [h(CheckIcon, { strokeWidth: 1.75, class: 'size-icon-sm shrink-0', 'aria-hidden': 'true' }), props.says]
        : [])
  },
})
