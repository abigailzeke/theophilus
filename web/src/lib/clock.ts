// The device's clock, for a component that shows something by it.

import { onBeforeUnmount, onMounted, ref } from 'vue'

// Called in a component's setup: the time now, read again every `every`
// milliseconds while the component is mounted.
export function useNow(every: number) {
  const now = ref(new Date())
  let ticking = 0
  onMounted(() => {
    ticking = window.setInterval(() => {
      now.value = new Date()
    }, every)
  })
  onBeforeUnmount(() => window.clearInterval(ticking))
  return now
}
