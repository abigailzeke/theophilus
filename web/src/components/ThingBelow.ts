// ThingBelow: the line under what a permission request acts on, when it is
// taller than its well: how many lines are below, or that its end is above.
// Plain words beside an arrow, as A draws it. Allow and Always allow,
// waiting for that end, are described by it, by its id.

import { ArrowDownIcon, ArrowUpIcon } from '@lucide/vue'
import { defineComponent, h } from 'vue'

export default defineComponent({
  name: 'ThingBelow',
  props: {
    id: { type: String, required: true },
    past: { type: Boolean, required: true },
    says: { type: String, required: true },
  },
  setup(props) {
    return () =>
      h('p', { id: props.id, 'data-testid': 'thing-below', class: '-mt-1 flex items-start gap-1.5 text-sm font-medium', role: 'status' }, [
        h(props.past ? ArrowUpIcon : ArrowDownIcon, { strokeWidth: 1.75, class: 'mt-0.5 size-icon-sm shrink-0 text-muted-foreground' }),
        h('span', props.says),
      ])
  },
})
