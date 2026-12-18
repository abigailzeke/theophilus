// RequestWarning: a line of the App's about a permission request, in red,
// as a note in the kit's band: how what the request acts on may differ
// from what it seems.

import { CircleAlertIcon } from '@lucide/vue'
import { defineComponent, h } from 'vue'
import { Alert, AlertDescription } from '@/components/ui/alert'

export default defineComponent({
  name: 'RequestWarning',
  setup(_, { slots }) {
    return () => h(Alert, { variant: 'destructive', role: 'note' }, () => [h(CircleAlertIcon, { strokeWidth: 1.75 }), h(AlertDescription, null, slots.default)])
  },
})
